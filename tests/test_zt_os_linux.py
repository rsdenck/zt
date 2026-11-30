#!/usr/bin/env python3
"""Testes estaticos do template zt-os-linux e do gerador determinstico."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_FILE = ROOT / "templates" / "os" / "zt-os-linux.yaml"
GENERATOR_FILE = ROOT / "tools" / "generate_zt_os_linux.py"
README_FILE = ROOT / "templates" / "os" / "README.md"

TEMPLATE_NAME = "zt-os-linux"
GROUP = "ztg-os/linux"
CONTRACT = "linux.inventory.v1.0.0"

REQUIRED_MACROS = {
    f"{{$ZT_OS_LINUX.{name}}}"
    for name in (
        "HOST.STATUS",
        "CPU.HIGH",
        "MEMORY.HIGH",
        "SWAP.HIGH",
        "LOAD.HIGH",
        "FS.HIGH",
        "FS.FILTER.NAME.MATCHES",
        "FS.FILTER.NAME.NOT_MATCHES",
        "IF.FILTER.NAME.MATCHES",
        "IF.FILTER.NAME.NOT_MATCHES",
        "ENTROPY.LOW",
        "FD.HIGH",
        "SELINUX.EXPECTED",
        "SYSTEMD.UNITS.WARN",
        "API.URL",
    )
}
REQUIRED_MACROS.add('{$CHANNEL.OTEX.ZABBIX}')
REQUIRED_MACROS.add('{$TRAPPER.ALLOWED_HOSTS}')

REQUIRED_ITEMS = {
    "agent.ping",
    "system.hostname",
    "system.uname",
    "system.uptime",
    "system.cpu.util[]",
    "system.cpu.load[percpu,avg1]",
    "system.cpu.load[percpu,avg5]",
    "system.cpu.load[percpu,avg15]",
    "vm.memory.util[]",
    "vm.memory.size[total]",
    "vm.memory.size[available]",
    "vm.memory.size[pavailable]",
    "vm.memory.size[free]",
    "swap.size[]",
    "system.swap.size[pused]",
    "proc.num[]",
    "system.cpu.num",
    "vfs.file.contents[/sys/fs/selinux/enforce]",
    "vfs.file.contents[/proc/sys/kernel/random/entropy_avail]",
    "vfs.file.contents[/proc/sys/fs/file-nr]",
}

REQUIRED_FS_PROTOTYPES = {
    "vfs.fs.size[{#FSNAME},total]",
    "vfs.fs.size[{#FSNAME},free]",
    "vfs.fs.size[{#FSNAME},pused]",
}

REQUIRED_IF_PROTOTYPES = {
    "net.if.in[{#IFNAME},bytes]",
    "net.if.out[{#IFNAME},bytes]",
    "net.if.in[{#IFNAME},errors]",
    "net.if.out[{#IFNAME},errors]",
    "net.if.status[{#IFNAME}]",
}

REQUIRED_TRIGGERS = {
    "Linux: agent unavailable",
    "Linux: high CPU utilization",
    "Linux: high memory utilization",
    "Linux: low available memory",
    "Linux: high swap usage",
    "Linux: high load average",
    "Linux: SELinux not enforcing",
    "Linux: low entropy",
    "Linux: high file descriptor usage",
}

DEFAULT_TAGS = {
    ("component", "os"),
    ("class", "os"),
    ("source", "native+otex"),
    ("otex.contract", CONTRACT),
}


def load_generator():
    spec = importlib.util.spec_from_file_location("generate_zt_os_linux", GENERATOR_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"nao foi possivel carregar {GENERATOR_FILE}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_template() -> dict:
    return yaml.safe_load(TEMPLATE_FILE.read_text(encoding="utf-8"))


def template_object(export: dict) -> dict:
    return export["zabbix_export"]["templates"][0]


def all_items(template: dict) -> list[dict]:
    items = list(template.get("items", []))
    for rule in template.get("discovery_rules", []):
        items.extend(rule.get("item_prototypes", []))
    return items


def tags_as_set(values: list[dict]) -> set[tuple[str, str]]:
    return {(item["tag"], item["value"]) for item in values}


class ZtOsLinuxTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.export = load_template()
        cls.template = template_object(cls.export)

    def test_export_identity_and_group(self) -> None:
        self.assertEqual(self.export["zabbix_export"]["version"], "8.0")
        self.assertEqual(self.template["template"], TEMPLATE_NAME)
        self.assertEqual(self.template["name"], "Linux OS by Zabbix Agent 2 and OTEX")
        self.assertEqual(self.template["vendor"]["name"], "rsdenck/zt")
        self.assertEqual(self.template["vendor"]["version"], "1.0.0")
        self.assertIn("rsdenck | provider/autor: rsdenck/zt", self.template["description"])
        self.assertEqual(self.export["zabbix_export"]["template_groups"][0]["name"], GROUP)
        self.assertEqual(self.template["groups"][0]["name"], GROUP)
        self.assertIn("tools/generate_zt_os_linux.py", self.template["description"])
        self.assertNotIn("\u2014", self.template["description"])

    def test_tags_are_the_official_defaults(self) -> None:
        self.assertEqual(tags_as_set(self.template["tags"]), DEFAULT_TAGS)

    def test_all_uuids_are_unique_and_deterministic(self) -> None:
        uuids: list[str] = []

        def walk(value) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key == "uuid":
                        uuids.append(item)
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        walk(self.export)
        self.assertTrue(uuids)
        for value in uuids:
            self.assertRegex(value, r"^[0-9a-f]{32}$")
            self.assertEqual(value[12], "4")
        self.assertEqual(len(uuids), len(set(uuids)), "UUIDs duplicados no export")

    def test_native_master_items_present(self) -> None:
        keys = {item["key"] for item in self.template["items"]}
        self.assertFalse(REQUIRED_ITEMS - keys, f"Itens ausentes: {sorted(REQUIRED_ITEMS - keys)}")
        for item in self.template["items"]:
            if item["type"] == "TRAP":
                continue
            self.assertEqual(item["type"], "ZABBIX_PASSIVE")
            self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_file_items_discard_empty_values(self) -> None:
        items = {item["key"]: item for item in self.template["items"]}
        for key in (
            "vfs.file.contents[/sys/fs/selinux/enforce]",
            "vfs.file.contents[/proc/sys/kernel/random/entropy_avail]",
            "vfs.file.contents[/proc/sys/fs/file-nr]",
        ):
            steps = items[key]["preprocessing"]
            self.assertEqual(steps[0]["type"], "CHECK_NOT_SUPPORTED")
            self.assertEqual(steps[0]["error_handler"], "DISCARD_VALUE")
            self.assertEqual(steps[0]["parameters"], ["-1"])

        steps = items["vfs.file.contents[/proc/sys/fs/file-nr]"]["preprocessing"]
        self.assertEqual(steps[1]["type"], "JAVASCRIPT")
        self.assertIn("fields[0]", steps[1]["parameters"][0])
        self.assertIn("fields[2]", steps[1]["parameters"][0])

    def test_discovery_rules_and_prototypes(self) -> None:
        rules = {rule["key"]: rule for rule in self.template["discovery_rules"]}
        self.assertEqual(set(rules), {"vfs.fs.discovery", "net.if.discovery"})
        for rule in rules.values():
            self.assertEqual(rule["type"], "ZABBIX_PASSIVE")
            self.assertEqual(rule["delay"], "1h")
            self.assertEqual(len(rule["filter"]["conditions"]), 2)

        fs = rules["vfs.fs.discovery"]
        fs_keys = {item["key"] for item in fs["item_prototypes"]}
        self.assertEqual(fs_keys, REQUIRED_FS_PROTOTYPES)
        self.assertEqual(fs["filter"]["conditions"][0]["macro"], "{#FSNAME}")
        self.assertIn("FS.FILTER.NAME.MATCHES", fs["filter"]["conditions"][0]["value"])
        self.assertEqual(fs["filter"]["conditions"][1]["operator"], "NOT_MATCHES_REGEX")

        net = rules["net.if.discovery"]
        net_keys = {item["key"] for item in net["item_prototypes"]}
        self.assertEqual(net_keys, REQUIRED_IF_PROTOTYPES)
        self.assertEqual(net["filter"]["conditions"][0]["macro"], "{#IFNAME}")
        self.assertIn("IF.FILTER.NAME.MATCHES", net["filter"]["conditions"][0]["value"])

    def test_trigger_prototypes_depend_on_agent_unavailable(self) -> None:
        agent_name = "Linux: agent unavailable"
        for rule in self.template["discovery_rules"]:
            prototypes = rule.get("trigger_prototypes", [])
            self.assertTrue(prototypes, f"sem trigger prototype em {rule['key']}")
            for item in prototypes:
                deps = item.get("dependencies", [])
                self.assertEqual(len(deps), 1)
                self.assertEqual(deps[0]["name"], agent_name)
                self.assertIn("nodata(", deps[0]["expression"])
                self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_macros_declared_and_referenced(self) -> None:
        declared = {macro["macro"] for macro in self.template["macros"]}
        self.assertEqual(declared, REQUIRED_MACROS)

        values = {macro["macro"]: macro["value"] for macro in self.template["macros"]}
        self.assertEqual(values["{$ZT_OS_LINUX.API.URL}"], "")
        self.assertEqual(values["{$ZT_OS_LINUX.SELINUX.EXPECTED}"], "1")

        used: set[str] = set()
        pattern = re.compile(r"\{\$([A-Z0-9_.]+)")
        for text in self._all_strings(self.template):
            used.update(f"{{${name}}}" for name in pattern.findall(text))
        self.assertFalse(used - declared, f"Macros nao declaradas: {sorted(used - declared)}")

    def test_host_triggers_present(self) -> None:
        triggers = self.export["zabbix_export"]["triggers"]
        names = {item["name"] for item in triggers}
        self.assertEqual(names, REQUIRED_TRIGGERS)
        agent = next(item for item in triggers if item["name"] == "Linux: agent unavailable")
        self.assertIn("nodata(", agent["expression"])
        self.assertNotIn("dependencies", agent)

        for item in triggers:
            if item is agent:
                continue
            self.assertTrue(item.get("dependencies"))
            self.assertEqual(item["dependencies"][0]["name"], "Linux: agent unavailable")
            self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)
            self.assertIn("{$ZT_OS_LINUX.HOST.STATUS}=1", item["expression"])

        by_name = {item["name"]: item["expression"] for item in triggers}
        self.assertIn("avg(", by_name["Linux: high CPU utilization"])
        self.assertIn("last(", by_name["Linux: SELinux not enforcing"])
        self.assertIn("system.swap.size[pused]", by_name["Linux: high swap usage"])
        self.assertIn("net.if.status", " ".join(
            proto["expression"]
            for rule in self.template["discovery_rules"]
            for proto in rule["trigger_prototypes"]
        ))

    def test_all_item_keys_unique(self) -> None:
        keys = [item["key"] for item in all_items(self.template)]
        self.assertEqual(len(keys), len(set(keys)), "Keys de item duplicadas")

    def test_regeneration_is_byte_identical(self) -> None:
        module = load_generator()
        first = module.generate_yaml()
        second = module.generate_yaml()
        self.assertEqual(first, second)
        self.assertEqual(first, TEMPLATE_FILE.read_text(encoding="utf-8"))

        parsed = yaml.safe_load(first)
        self.assertEqual(template_object(parsed)["template"], TEMPLATE_NAME)
        self.assertEqual(parsed["zabbix_export"]["version"], "8.0")

    def test_readme_forbids_em_dash(self) -> None:
        content = README_FILE.read_text(encoding="utf-8")
        self.assertNotIn("\u2014", content)
        for section in (
            "## Objetivo",
            "## Tecnologia",
            "## Arquitetura de coleta",
            "## Requisitos",
            "## Compatibilidade",
            "## Metodos de coleta",
            "## Macros",
            "## Itens e metricas",
            "## Discovery",
            "## Triggers",
            "## Dependencias",
            "## Instalacao",
            "## Testes",
            "## Limitacoes",
            "## Historico de versoes",
        ):
            self.assertIn(section, content)

    @staticmethod
    def _all_strings(value) -> list[str]:
        out: list[str] = []
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                out.extend(ZtOsLinuxTemplateTests._all_strings(key))
                out.extend(ZtOsLinuxTemplateTests._all_strings(item))
        elif isinstance(value, list):
            for item in value:
                out.extend(ZtOsLinuxTemplateTests._all_strings(item))
        return out


if __name__ == "__main__":
    unittest.main(verbosity=2)
