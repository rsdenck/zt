#!/usr/bin/env python3
"""Testes estáticos do template zt-ct-podman e das fixtures reais da API Podman."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_FILE = ROOT / "templates" / "containers" / "zt-ct-podman.yaml"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

BASE_URL = 'http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod'
EXPECTED_MASTER_KEYS = {
    f'web.page.get[{BASE_URL}/info]',
    f'web.page.get[{BASE_URL}/containers/json?all=true]',
    f'web.page.get[{BASE_URL}/containers/stats?stream=false]',
    f'web.page.get[{BASE_URL}/pods/json]',
    f'web.page.get[{BASE_URL}/system/df]',
}

EXPECTED_LLD_KEYS = {
    "zt.podman.containers.discovery",
    "zt.podman.container.networks.discovery[{#CONTAINER.ID}]",
    "web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/containers/{#CONTAINER.NAME}/json?placebo=mounts]",
    "zt.podman.pods.discovery",
}


def load_template() -> dict:
    return yaml.safe_load(TEMPLATE_FILE.read_text(encoding="utf-8"))


def template_object(export: dict) -> dict:
    return export["zabbix_export"]["templates"][0]


def all_items(template: dict) -> list[dict]:
    items = list(template.get("items", []))
    for rule in template.get("discovery_rules", []):
        items.extend(rule.get("item_prototypes", []))
    return items


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class TemplateStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.export = load_template()
        cls.template = template_object(cls.export)

    def test_export_version_and_identity(self) -> None:
        self.assertEqual(self.export["zabbix_export"]["version"], "8.0")
        self.assertEqual(self.template["template"], "zt-ct-podman")
        self.assertTrue(self.template["name"])
        self.assertEqual(self.template["vendor"]["name"], "rsdenck/zt")
        self.assertIn("rsdenck | provider/autor: rsdenck/zt", self.template["description"])

    def test_canonical_template_group(self) -> None:
        expected = "ztg-container/podman"
        groups = [entry["name"] for entry in self.export["zabbix_export"]["template_groups"]]
        self.assertIn(expected, groups)
        self.assertNotIn("ZT/Containers", groups)
        self.assertEqual([entry["name"] for entry in self.template["groups"]], [expected])

    def test_all_uuids_are_unique_and_valid(self) -> None:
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
        self.assertEqual(len(uuids), len(set(uuids)), "UUIDs duplicados no export")

    def test_item_keys_are_unique(self) -> None:
        keys = [item["key"] for item in all_items(self.template)]
        self.assertEqual(len(keys), len(set(keys)), "Keys de item duplicadas")

    def test_master_items_present(self) -> None:
        keys = {item["key"] for item in self.template["items"] if item["type"] == "ZABBIX_ACTIVE"}
        self.assertEqual(EXPECTED_MASTER_KEYS, keys)
        for item in self.template["items"]:
            if item.get("type") != "ZABBIX_ACTIVE":
                continue
            self.assertEqual(item["value_type"], "JSON")
            self.assertEqual(item["history"], "0")
            steps = item["preprocessing"]
            self.assertEqual(steps[0]["type"], "CHECK_NOT_SUPPORTED")
            self.assertEqual(steps[0]["error_handler"], "CUSTOM_VALUE")
            self.assertEqual(steps[1]["type"], "REGEX")

    def test_lld_rules_present_with_macro_paths(self) -> None:
        rules = {rule["key"]: rule for rule in self.template["discovery_rules"]}
        self.assertEqual(EXPECTED_LLD_KEYS, set(rules))
        for rule in rules.values():
            self.assertTrue(rule.get("lld_macro_paths"))
            self.assertTrue(rule.get("preprocessing"))
            if rule.get("type") == "DEPENDENT":
                self.assertTrue(rule.get("master_item", {}).get("key"))
            else:
                self.assertEqual(rule.get("delay"), "1h")
                self.assertTrue(rule["key"].startswith("web.page.get["))

    def test_macros_referenced_are_declared(self) -> None:
        declared = {macro["macro"][2:-1] for macro in self.template["macros"]}
        used: set[str] = set()
        pattern = re.compile(r"\{\$([A-Z0-9_.]+)")

        def walk(value) -> None:
            if isinstance(value, str):
                used.update(pattern.findall(value))
            elif isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        walk(self.template)
        missing = used - declared
        self.assertFalse(missing, f"Macros não declaradas: {sorted(missing)}")

    def test_error_handling_paths(self) -> None:
        items = {item["key"]: item for item in all_items(self.template)}
        api_error = items["zt.podman.api.error"]
        containers_key = f'web.page.get[{BASE_URL}/containers/json?all=true]'
        self.assertEqual(api_error["master_item"]["key"], containers_key)
        self.assertEqual(api_error["preprocessing"][0]["type"], "JSONPATH")
        self.assertTrue(api_error.get("triggers"))

        for rule in self.template["discovery_rules"]:
            first_step = rule["preprocessing"][0]
            self.assertEqual(first_step.get("error_handler"), "CUSTOM_VALUE")
            if rule.get("type") == "DEPENDENT":
                self.assertEqual(first_step["type"], "JSONPATH")
                self.assertIn(first_step.get("error_handler_params"), ("[]", "{}"))
            else:
                self.assertEqual(first_step["type"], "REGEX")

        for key, item in items.items():
            if item.get("type") != "DEPENDENT" or key == "zt.podman.api.error":
                continue
            first = item["preprocessing"][0]
            self.assertEqual(first["type"], "JSONPATH", key)
            self.assertTrue(
                first.get("error_handler") in ("DISCARD_VALUE", "CUSTOM_VALUE"),
                f"{key} sem tratamento de erro",
            )

    def test_required_metric_keys(self) -> None:
        keys = {item["key"] for item in all_items(self.template)}
        required = {
            "zt.podman.container.state[{#CONTAINER.ID}]",
            "zt.podman.container.restarts[{#CONTAINER.ID}]",
            "zt.podman.container.cpu.util[{#CONTAINER.ID}]",
            "zt.podman.container.memory.used[{#CONTAINER.ID}]",
            "zt.podman.container.processes[{#CONTAINER.ID}]",
            "zt.podman.container.uptime[{#CONTAINER.ID}]",
            "zt.podman.container.block.in[{#CONTAINER.ID}]",
            "zt.podman.container.block.out[{#CONTAINER.ID}]",
            "zt.podman.container.health[{#CONTAINER.ID}]",
            "zt.podman.container.image[{#CONTAINER.ID}]",
            "zt.podman.container.pod[{#CONTAINER.ID}]",
            "zt.podman.container.network.rx_bytes[{#CONTAINER.ID},{#NETWORK.INTERFACE}]",
            "zt.podman.container.network.tx_bytes[{#CONTAINER.ID},{#NETWORK.INTERFACE}]",
            "zt.podman.container.mount.source[{#CONTAINER.ID},{#MOUNT.DESTINATION}]",
            "zt.podman.pod.status[{#POD.ID}]",
            "zt.podman.pod.containers[{#POD.ID}]",
        }
        self.assertFalse(required - keys, f"Métricas ausentes: {sorted(required - keys)}")


class FixtureTests(unittest.TestCase):
    def test_containers_fixture_has_fields_used_by_lld(self) -> None:
        containers = load_fixture("containers.json")
        self.assertTrue(containers)
        for field in ("Id", "Names", "Image", "State", "Restarts", "Ports"):
            self.assertIn(field, containers[0])
        self.assertTrue(any(c.get("PodName") for c in containers), "fixture sem container em pod")
        self.assertTrue(any(c.get("Mounts") for c in containers), "fixture sem mounts")
        self.assertTrue(any(c.get("Ports") for c in containers), "fixture sem portas publicadas")

    def test_stats_fixture_has_fields_used_by_items(self) -> None:
        stats = load_fixture("stats.json")["Stats"]
        self.assertTrue(stats)
        first = stats[0]
        for field in (
            "ContainerID", "AvgCPU", "MemUsage", "MemLimit", "MemPerc",
            "PIDs", "UpTime", "BlockInput", "BlockOutput", "Network",
        ):
            self.assertIn(field, first)
        iface = next(iter(first["Network"].values()))
        for field in ("RxBytes", "TxBytes", "RxPackets", "TxPackets", "RxErrors", "TxErrors", "RxDropped", "TxDropped"):
            self.assertIn(field, iface)

    def test_pods_fixture_has_fields_used_by_lld(self) -> None:
        pods = load_fixture("pods.json")
        self.assertTrue(pods)
        for field in ("Id", "Name", "Status", "Containers", "Networks"):
            self.assertIn(field, pods[0])
        self.assertIn("RestartCount", pods[0]["Containers"][0])

    def test_inspect_fixture_has_health_and_mounts(self) -> None:
        data = load_fixture("container_inspect.json")
        self.assertEqual(data["State"]["Health"]["Status"], "healthy")
        self.assertIn("FailingStreak", data["State"]["Health"])
        self.assertIn("Ports", data["NetworkSettings"])
        self.assertIsInstance(data["Mounts"], list)

    def test_info_and_df_fixtures(self) -> None:
        info = load_fixture("info.json")
        for path in (
            ("version", "Version"), ("host", "cpus"), ("host", "cpuUtilization"),
            ("host", "memTotal"), ("host", "memFree"), ("store", "containerStore"),
        ):
            current = info
            for key in path:
                self.assertIn(key, current)
                current = current[key]
        self.assertIn("ImagesSize", load_fixture("df.json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
