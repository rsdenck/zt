#!/usr/bin/env python3
"""Testes estaticos do template zt-virt-proxmox-ve e do gerador deterministico."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_FILE = ROOT / "templates" / "virt" / "zt-virt-proxmox-ve.yaml"
GENERATOR_FILE = ROOT / "tools" / "generate_zt_virt_proxmox_ve.py"
README_FILE = ROOT / "templates" / "virt" / "README.md"

TEMPLATE_NAME = "zt-virt-proxmox-ve"
GROUP = "ztg-virt/proxmox"
CONTRACT = "proxmox_ve.inventory.v1.0.0"
PREFIX = "ZT_VIRT_PROXMOX_VE"
AVAILABILITY = "Proxmox VE: API unavailable"

REQUIRED_LLDS = {
    "proxmox.ve.vm.discovery",
    "proxmox.ve.container.discovery",
    "proxmox.ve.storage.discovery",
    "proxmox.ve.node.discovery",
    "proxmox.ve.disk.discovery",
    "proxmox.ve.network.discovery",
    "proxmox.ve.task.discovery",
    "proxmox.ve.backup.discovery",
    "proxmox.ve.ha.resource.discovery",
    "proxmox.ve.firewall.rule.discovery",
}
REQUIRED_LLDS.add('otex.vm.discovery')
REQUIRED_LLDS.add('otex.container.discovery')
REQUIRED_LLDS.add('otex.node.discovery')

REQUIRED_MACROS = {
    f"{{${PREFIX}.{name}}}"
    for name in (
        "HOST.STATUS", "HOST", "PORT", "SCHEME", "TOKEN", "TIMEOUT", "LLD.DELAY",
        "CPU.HIGH", "MEMORY.HIGH", "STORAGE.HIGH", "DISK.HIGH", "BACKUP.MAX.AGE",
        "TASK.FAILURE.WINDOW", "VM.EXPECTED.STATUS",
        "VM.FILTER.TYPE.MATCHES", "VM.FILTER.NAME.MATCHES", "VM.FILTER.NAME.NOT_MATCHES",
        "CONTAINER.FILTER.TYPE.MATCHES", "CONTAINER.FILTER.NAME.MATCHES",
        "CONTAINER.FILTER.NAME.NOT_MATCHES",
        "NODE.FILTER.NAME.MATCHES", "NODE.FILTER.NAME.NOT_MATCHES",
        "STORAGE.FILTER.NAME.MATCHES", "STORAGE.FILTER.NAME.NOT_MATCHES",
        "NETWORK.FILTER.NAME.MATCHES", "NETWORK.FILTER.NAME.NOT_MATCHES",
        "DISK.NODE", "DISK.FILTER.NAME.MATCHES", "DISK.FILTER.NAME.NOT_MATCHES",
        "BACKUP.NODE", "BACKUP.STORAGE",
        "BACKUP.FILTER.NAME.MATCHES", "BACKUP.FILTER.NAME.NOT_MATCHES",
        "TASK.FILTER.NAME.MATCHES", "TASK.FILTER.NAME.NOT_MATCHES",
        "HA.FILTER.NAME.MATCHES", "HA.FILTER.NAME.NOT_MATCHES",
        "FIREWALL.FILTER.NAME.MATCHES", "FIREWALL.FILTER.NAME.NOT_MATCHES",
        "CHANNEL.NATIVE", "CHANNEL.OTEX.HTTP", "API.URL",
    )
}
REQUIRED_MACROS.add('{$CHANNEL.OTEX.ZABBIX}')
REQUIRED_MACROS.add('{$TRAPPER.ALLOWED_HOSTS}')

REQUIRED_ITEMS = {
    "proxmox.ve.version",
    "proxmox.ve.api.availability",
    "proxmox.ve.cluster.quorum",
    "proxmox.ve.cluster.cpu",
    "proxmox.ve.cluster.memory.util",
    "proxmox.ve.cluster.nodes.total",
    "proxmox.ve.cluster.tasks.failed",
    "proxmox.ve.firewall.rules.count",
    "proxmox.ve.ha.resources.total",
    "proxmox.ve.storage.total",
    "proxmox.ve.storage.used",
    "proxmox.ve.backup.recent.global",
}

REQUIRED_TRIGGERS = {
    AVAILABILITY,
    "Proxmox VE: cluster quorum lost",
    "Proxmox VE: high CPU utilization",
    "Proxmox VE: high memory utilization",
    "Proxmox VE: storage almost full",
    "Proxmox VE: task failed recently",
    "Proxmox VE: no recent backup",
    "Proxmox VE: HA resources not configured",
    "Proxmox VE: firewall without rules",
}

DEFAULT_TAGS = {
    ("component", "virt"),
    ("class", "virtualization"),
    ("source", "native+otex"),
    ("otex.contract", CONTRACT),
}


def load_generator():
    spec = importlib.util.spec_from_file_location("generate_zt_virt_proxmox_ve", GENERATOR_FILE)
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


class ZtVirtProxmoxVeTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.export = load_template()
        cls.template = template_object(cls.export)

    def test_export_identity_and_group(self) -> None:
        self.assertEqual(self.export["zabbix_export"]["version"], "8.0")
        self.assertEqual(self.template["template"], TEMPLATE_NAME)
        self.assertEqual(self.template["name"], "Proxmox VE by native API and OTEX")
        self.assertEqual(self.template["vendor"]["name"], "rsdenck/zt")
        self.assertEqual(self.template["vendor"]["version"], "1.0.0")
        self.assertIn("rsdenck | provider/autor: rsdenck/zt", self.template["description"])
        self.assertEqual(self.export["zabbix_export"]["template_groups"][0]["name"], GROUP)
        self.assertEqual(self.template["groups"][0]["name"], GROUP)
        self.assertIn("tools/generate_zt_virt_proxmox_ve.py", self.template["description"])
        self.assertNotIn("\u2014", self.template["description"])

    def test_tags_are_the_official_defaults(self) -> None:
        self.assertEqual(tags_as_set(self.template["tags"]), DEFAULT_TAGS)

    def test_all_uuids_are_unique_and_deterministic(self) -> None:
        module = load_generator()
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
            self.assertEqual(value[16] in "89ab", True)
        self.assertEqual(len(uuids), len(set(uuids)), "UUIDs duplicados no export")
        self.assertEqual(module.generate_yaml(), TEMPLATE_FILE.read_text(encoding="utf-8"))

    def test_native_master_items_present(self) -> None:
        keys = {item["key"] for item in self.template["items"]}
        self.assertFalse(REQUIRED_ITEMS - keys, f"Itens ausentes: {sorted(REQUIRED_ITEMS - keys)}")
        for item in self.template["items"]:
            if item["type"] == "TRAP":
                continue
            self.assertEqual(item["type"], "HTTP_AGENT")
            self.assertIn("/api2/json/", item["url"])
            self.assertIn("PVEAPIToken=", " ".join(f"{h['name']}={h['value']}" for h in item["headers"]))
            self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_discovery_rules_and_prototypes(self) -> None:
        rules = {rule["key"]: rule for rule in self.template["discovery_rules"]}
        self.assertEqual(set(rules), REQUIRED_LLDS)
        for key, rule in rules.items():
            if rule["type"] == "TRAP":
                continue
            self.assertEqual(rule["type"], "HTTP_AGENT")
            self.assertEqual(rule["delay"], f"{{${PREFIX}.LLD.DELAY}}")
            self.assertEqual(rule["preprocessing"][0]["type"], "JSONPATH")
            self.assertEqual(rule["preprocessing"][0]["parameters"], ["$.data"])
            self.assertGreaterEqual(len(rule["filter"]["conditions"]), 2)
            self.assertTrue(rule["item_prototypes"], f"sem prototipo de item em {key}")
            self.assertTrue(rule.get("trigger_prototypes", []), f"sem trigger prototype em {key}")

        vm = rules["proxmox.ve.vm.discovery"]
        self.assertEqual(vm["filter"]["conditions"][0]["macro"], "{#TYPE}")
        self.assertIn(f"{{${PREFIX}.VM.FILTER.TYPE.MATCHES}}", vm["filter"]["conditions"][0]["value"])
        self.assertEqual(vm["filter"]["conditions"][2]["operator"], "NOT_MATCHES_REGEX")
        self.assertIn(
            "proxmox.ve.vm.status[{#VMID}]",
            {item["key"] for item in vm["item_prototypes"]},
        )

    def test_prototypes_use_jsonpath_and_otex_tags(self) -> None:
        for rule in self.template["discovery_rules"]:
            if rule["type"] == "TRAP":
                continue
            for item in rule["item_prototypes"]:
                self.assertEqual(item["type"], "HTTP_AGENT")
                steps = item["preprocessing"]
                self.assertEqual(steps[0]["type"], "JSONPATH")
                self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_macros_declared_and_referenced(self) -> None:
        declared = {macro["macro"] for macro in self.template["macros"]}
        self.assertEqual(declared, REQUIRED_MACROS)
        values = {macro["macro"]: macro["value"] for macro in self.template["macros"]}
        self.assertEqual(values[f"{{${PREFIX}.HOST}}"], "127.0.0.1")
        self.assertEqual(values[f"{{${PREFIX}.PORT}}"], "8006")
        self.assertEqual(values[f"{{${PREFIX}.TOKEN}}"], "")
        self.assertEqual(values[f"{{${PREFIX}.TIMEOUT}}"], "10s")
        self.assertEqual(values[f"{{${PREFIX}.CHANNEL.NATIVE}}"], "1")
        self.assertEqual(values[f"{{${PREFIX}.CHANNEL.OTEX.HTTP}}"], "0")

        used: set[str] = set()
        pattern = re.compile(r"\{\$([A-Z0-9_.]+)")
        for text in self._all_strings(self.template):
            used.update(f"{{${name}}}" for name in pattern.findall(text))
        self.assertFalse(used - declared, f"Macros nao declaradas: {sorted(used - declared)}")

    def test_host_triggers_and_dependencies(self) -> None:
        triggers = self.export["zabbix_export"]["triggers"]
        names = {item["name"] for item in triggers}
        self.assertEqual(names, REQUIRED_TRIGGERS)
        availability = next(item for item in triggers if item["name"] == AVAILABILITY)
        self.assertIn("nodata(", availability["expression"])
        self.assertNotIn("dependencies", availability)

        for item in triggers:
            if item is availability:
                continue
            self.assertEqual(item["dependencies"][0]["name"], AVAILABILITY)
            self.assertIn(f"{{${PREFIX}.HOST.STATUS}}=1", item["expression"])
            self.assertIn(f"{{${PREFIX}.CHANNEL.NATIVE}}=1", item["expression"])
            self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

        expressions = {item["name"]: item["expression"] for item in triggers}
        self.assertIn("last(", expressions["Proxmox VE: cluster quorum lost"])
        self.assertIn("avg(", expressions["Proxmox VE: high CPU utilization"])
        self.assertIn("nodata(", expressions["Proxmox VE: no recent backup"])

        prototype_names = " ".join(
            proto["name"]
            for rule in self.template["discovery_rules"] if rule["type"] != "TRAP"
            for proto in rule.get("trigger_prototypes", [])
        )
        prototype_text = " ".join(
            proto["expression"]
            for rule in self.template["discovery_rules"]
            for proto in rule.get("trigger_prototypes", [])
        )
        all_trigger_text = " ".join(names) + " " + prototype_names + " " + prototype_text
        for fragment in (
            "stopped unexpectedly",
            "task failed",
            "no recent backup",
            "HA resource",
            "firewall without rules",
        ):
            self.assertIn(fragment, all_trigger_text)
        self.assertIn("nodata(", prototype_text)
        self.assertIn("last(", prototype_text)
        self.assertIn("avg(", prototype_text)

    def test_prototype_triggers_depend_on_availability(self) -> None:
        for rule in self.template["discovery_rules"]:
            if rule["type"] == "TRAP":
                continue
            for item in rule.get("trigger_prototypes", []):
                deps = item.get("dependencies", [])
                self.assertEqual(len(deps), 1)
                self.assertEqual(deps[0]["name"], AVAILABILITY)
                self.assertIn("nodata(", deps[0]["expression"])
                self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_all_item_keys_unique(self) -> None:
        keys = [item["key"] for item in all_items(self.template)]
        keys.extend(rule["key"] for rule in self.template["discovery_rules"])
        self.assertEqual(len(keys), len(set(keys)), "Keys de item ou LLD duplicadas")
        self.assertEqual(len(all_items(self.template)), 68)

    def test_regeneration_is_byte_identical(self) -> None:
        module = load_generator()
        first = module.generate_yaml()
        self.assertEqual(first, module.generate_yaml())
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
            "## Permissoes minimas do token",
            "## Compatibilidade",
            "## Metodos de coleta",
            "## Macros",
            "## Itens e metricas",
            "## Discovery",
            "## Triggers",
            "## Dependencias",
            "## Integracao com o exporter OTEX",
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
                out.extend(ZtVirtProxmoxVeTemplateTests._all_strings(key))
                out.extend(ZtVirtProxmoxVeTemplateTests._all_strings(item))
        elif isinstance(value, list):
            for item in value:
                out.extend(ZtVirtProxmoxVeTemplateTests._all_strings(item))
        return out


if __name__ == "__main__":
    unittest.main(verbosity=2)
