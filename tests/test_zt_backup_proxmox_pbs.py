#!/usr/bin/env python3
"""Testes estaticos do template zt-backup-proxmox-pbs e do gerador deterministico."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_FILE = ROOT / "templates" / "backup" / "zt-backup-proxmox-pbs.yaml"
GENERATOR_FILE = ROOT / "tools" / "generate_zt_backup_proxmox_pbs.py"
README_FILE = ROOT / "templates" / "backup" / "README.md"

TEMPLATE_NAME = "zt-backup-proxmox-pbs"
GROUP = "ztg-backup/proxmox"
CONTRACT = "proxmox_pbs.inventory.v1.0.0"
PREFIX = "ZT_BACKUP_PROXMOX_PBS"
AVAILABILITY = "Proxmox PBS: API unavailable"

REQUIRED_LLDS = {
    "proxmox-pbs.datastore.discovery",
    "proxmox-pbs.namespace.discovery",
    "proxmox-pbs.snapshot.discovery",
    "proxmox-pbs.task.discovery",
    "proxmox-pbs.backup.group.discovery",
    "proxmox-pbs.remote.discovery",
    "proxmox-pbs.sync.job.discovery",
    "proxmox-pbs.verify.job.discovery",
    "proxmox-pbs.tape.drive.discovery",
    "proxmox-pbs.tape.media.discovery",
    "proxmox-pbs.tape.pool.discovery",
    "proxmox-pbs.node.discovery",
    "proxmox-pbs.disk.discovery",
    "proxmox-pbs.interface.discovery",
}
REQUIRED_LLDS.add('otex.datastore.discovery')

REQUIRED_MACROS = {
    f"{{${PREFIX}.{name}}}"
    for name in (
        "HOST.STATUS", "HOST", "PORT", "SCHEME", "TOKEN", "TIMEOUT", "LLD.DELAY",
        "CPU.HIGH", "MEMORY.HIGH", "STORAGE.HIGH", "DISK.HIGH", "BACKUP.MAX.AGE",
        "BACKUP.MAX.AGE.SEC", "TASK.FAILURE.WINDOW", "DATASTORE", "VMID",
        "DISK.NODE", "NET.NODE",
        "DATASTORE.FILTER.NAME.MATCHES", "DATASTORE.FILTER.NAME.NOT_MATCHES",
        "NAMESPACE.FILTER.NAME.MATCHES", "NAMESPACE.FILTER.NAME.NOT_MATCHES",
        "SNAPSHOT.FILTER.NAME.MATCHES", "SNAPSHOT.FILTER.NAME.NOT_MATCHES",
        "TASK.FILTER.NAME.MATCHES", "TASK.FILTER.NAME.NOT_MATCHES",
        "BACKUP.GROUP.FILTER.NAME.MATCHES", "BACKUP.GROUP.FILTER.NAME.NOT_MATCHES",
        "REMOTE.FILTER.NAME.MATCHES", "REMOTE.FILTER.NAME.NOT_MATCHES",
        "SYNC.FILTER.NAME.MATCHES", "SYNC.FILTER.NAME.NOT_MATCHES",
        "VERIFY.FILTER.NAME.MATCHES", "VERIFY.FILTER.NAME.NOT_MATCHES",
        "TAPE.DRIVE.FILTER.NAME.MATCHES", "TAPE.DRIVE.FILTER.NAME.NOT_MATCHES",
        "TAPE.MEDIA.FILTER.NAME.MATCHES", "TAPE.MEDIA.FILTER.NAME.NOT_MATCHES",
        "TAPE.POOL.FILTER.NAME.MATCHES", "TAPE.POOL.FILTER.NAME.NOT_MATCHES",
        "NODE.FILTER.NAME.MATCHES", "NODE.FILTER.NAME.NOT_MATCHES",
        "DISK.FILTER.NAME.MATCHES", "DISK.FILTER.NAME.NOT_MATCHES",
        "INTERFACE.FILTER.NAME.MATCHES", "INTERFACE.FILTER.NAME.NOT_MATCHES",
        "CHANNEL.NATIVE", "CHANNEL.OTEX.HTTP", "API.URL",
    )
}
REQUIRED_MACROS.add('{$CHANNEL.OTEX.ZABBIX}')
REQUIRED_MACROS.add('{$TRAPPER.ALLOWED_HOSTS}')

REQUIRED_ITEMS = {
    "proxmox-pbs.version",
    "proxmox-pbs.api.availability",
    "proxmox-pbs.server.cpu",
    "proxmox-pbs.server.memory.util",
    "proxmox-pbs.datastore.total",
    "proxmox-pbs.datastore.used",
    "proxmox-pbs.tasks.failed",
    "proxmox-pbs.gc.failed",
    "proxmox-pbs.verify.failed",
    "proxmox-pbs.sync.failed",
    "proxmox-pbs.remote.count",
    "proxmox-pbs.tape.media.count",
    "proxmox-pbs.backup.recent.global",
}

REQUIRED_TRIGGERS = {
    AVAILABILITY,
    "Proxmox PBS: high CPU utilization",
    "Proxmox PBS: high memory utilization",
    "Proxmox PBS: datastore almost full",
    "Proxmox PBS: task failed recently",
    "Proxmox PBS: no recent backup",
    "Proxmox PBS: verify job failed",
    "Proxmox PBS: sync job failed",
    "Proxmox PBS: garbage collection failed",
}

DEFAULT_TAGS = {
    ("component", "backup"),
    ("class", "backup"),
    ("source", "native+otex"),
    ("otex.contract", CONTRACT),
}


def load_generator():
    spec = importlib.util.spec_from_file_location(
        "generate_zt_backup_proxmox_pbs", GENERATOR_FILE
    )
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


class ZtBackupProxmoxPbsTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.export = load_template()
        cls.template = template_object(cls.export)

    def test_export_identity_and_group(self) -> None:
        self.assertEqual(self.export["zabbix_export"]["version"], "8.0")
        self.assertEqual(self.template["template"], TEMPLATE_NAME)
        self.assertEqual(self.template["name"], "Proxmox Backup Server by native API and OTEX")
        self.assertEqual(self.template["vendor"]["name"], "rsdenck/zt")
        self.assertEqual(self.template["vendor"]["version"], "1.0.0")
        self.assertIn("rsdenck | provider/autor: rsdenck/zt", self.template["description"])
        self.assertEqual(self.export["zabbix_export"]["template_groups"][0]["name"], GROUP)
        self.assertEqual(self.template["groups"][0]["name"], GROUP)
        self.assertIn("tools/generate_zt_backup_proxmox_pbs.py", self.template["description"])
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
            self.assertIn(value[16], "89ab")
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
            self.assertIn("PBSAPIToken=", " ".join(f"{h['name']}={h['value']}" for h in item["headers"]))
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
            self.assertEqual(len(rule["filter"]["conditions"]), 2)
            self.assertTrue(rule["item_prototypes"], f"sem prototipo de item em {key}")

        datastore = rules["proxmox-pbs.datastore.discovery"]
        self.assertEqual(datastore["filter"]["conditions"][0]["macro"], "{#DATASTORE}")
        self.assertIn(
            f"{{${PREFIX}.DATASTORE.FILTER.NAME.MATCHES}}",
            datastore["filter"]["conditions"][0]["value"],
        )
        self.assertEqual(datastore["filter"]["conditions"][1]["operator"], "NOT_MATCHES_REGEX")

        have_triggers = {
            key for key, rule in rules.items() if rule.get("trigger_prototypes", [])
        }
        self.assertTrue(have_triggers)
        for key in have_triggers:
            for proto in rules[key]["trigger_prototypes"]:
                self.assertEqual(tags_as_set(proto["tags"]), DEFAULT_TAGS)
                self.assertEqual(len(proto["dependencies"]), 1)

    def test_prototypes_use_jsonpath(self) -> None:
        for rule in self.template["discovery_rules"]:
            if rule["type"] == "TRAP":
                continue
            for item in rule["item_prototypes"]:
                self.assertEqual(item["type"], "HTTP_AGENT")
                self.assertEqual(item["preprocessing"][0]["type"], "JSONPATH")
                self.assertEqual(tags_as_set(item["tags"]), DEFAULT_TAGS)

    def test_macros_declared_and_referenced(self) -> None:
        declared = {macro["macro"] for macro in self.template["macros"]}
        self.assertEqual(declared, REQUIRED_MACROS)
        values = {macro["macro"]: macro["value"] for macro in self.template["macros"]}
        self.assertEqual(values[f"{{${PREFIX}.HOST}}"], "127.0.0.1")
        self.assertEqual(values[f"{{${PREFIX}.PORT}}"], "8007")
        self.assertEqual(values[f"{{${PREFIX}.TOKEN}}"], "")
        self.assertEqual(values[f"{{${PREFIX}.TIMEOUT}}"], "10s")
        self.assertEqual(values[f"{{${PREFIX}.BACKUP.MAX.AGE}}"], "48h")
        self.assertEqual(values[f"{{${PREFIX}.BACKUP.MAX.AGE.SEC}}"], "172800")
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
        self.assertIn("avg(", expressions["Proxmox PBS: high CPU utilization"])
        self.assertIn("last(", expressions["Proxmox PBS: garbage collection failed"])
        self.assertIn("nodata(", expressions["Proxmox PBS: no recent backup"])

        prototype_names = " ".join(
            proto["name"]
            for rule in self.template["discovery_rules"]
            for proto in rule.get("trigger_prototypes", [])
        )
        prototype_text = " ".join(
            proto["expression"]
            for rule in self.template["discovery_rules"]
            for proto in rule.get("trigger_prototypes", [])
        )
        all_trigger_text = " ".join(names) + " " + prototype_names + " " + prototype_text
        for fragment in (
            "no recent backup",
            "verify job",
            "garbage collection",
            "sync job",
            "datastore",
        ):
            self.assertIn(fragment, all_trigger_text)
        for function in ("avg(", "last(", "nodata("):
            self.assertIn(function, prototype_text + " " + " ".join(expressions.values()))

    def test_all_item_keys_unique(self) -> None:
        keys = [item["key"] for item in all_items(self.template)]
        keys.extend(rule["key"] for rule in self.template["discovery_rules"])
        self.assertEqual(len(keys), len(set(keys)), "Keys de item ou LLD duplicadas")
        self.assertEqual(len(all_items(self.template)), 59)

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
                out.extend(ZtBackupProxmoxPbsTemplateTests._all_strings(key))
                out.extend(ZtBackupProxmoxPbsTemplateTests._all_strings(item))
        elif isinstance(value, list):
            for item in value:
                out.extend(ZtBackupProxmoxPbsTemplateTests._all_strings(item))
        return out


if __name__ == "__main__":
    unittest.main(verbosity=2)
