"""Compatibilidade de exportacao Zabbix 8.0 e metadados ZT.

Este modulo e usado por todos os generators de templates ZT. Ele:

*obriga* a descricao de cada template a conter `rsdenck | provider/autor: rsdenck/zt`;
move `triggers` e `value_maps` para a raiz do `zabbix_export`;
move a versao do template para `vendor.version` com `vendor.name = rsdenck/zt`;
converte `headers`, `verify_peer`, `verify_host`, expressoes e parâmetros de
`CHECK_NOT_SUPPORTED` para o formato aceito pelo Zabbix 8.0;
remove `tags` de regras de discovery (o Zabbix 8.0 rejeita esse campo);
adiciona os itens/llds do canal OTEX quando o exporter correspondente existe.
"""

from __future__ import annotations

import re
import uuid

NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
AUTHOR = "rsdenck"
PROVIDER = "rsdenck/zt"
AUTHOR_SUFFIX = f"{AUTHOR} | provider/autor: {PROVIDER}"


def uid(template: str, part: str) -> str:
    """UUIDv4 determinístico aceito pelo importador do Zabbix."""
    value = list(uuid.uuid5(NAMESPACE, f"{template}:{part}").hex)
    value[12] = "4"
    value[16] = format((int(value[16], 16) & 3) | 8, "x")
    return "".join(value)


def fix_expression(value: str) -> str:
    """Zabbix 8.0 exige aspas duplas nos literais das expressoes."""
    value = re.sub(r"'(\{\$[^']*\})'", r'"\1"', value)
    return re.sub(r"'([^'$\{\}]*)'", r'"\1"', value)


def normalize_export(data: dict) -> dict:
    root = data["zabbix_export"]
    root_triggers = root.setdefault("triggers", [])
    root_value_maps = root.setdefault("value_maps", [])

    for template in root.get("templates", []):
        name = template["template"]
        description = template.get("description", "").rstrip()
        if AUTHOR_SUFFIX not in description:
            template["description"] = (description + " | " if description else "") + AUTHOR_SUFFIX

        version = template.pop("version", None)
        vendor = template.setdefault("vendor", {})
        vendor["name"] = PROVIDER
        vendor.setdefault("version", str(version) if version else "1.0.0")

        for trigger in template.pop("triggers", []) or []:
            root_triggers.append(trigger)
        for value_map in template.pop("value_maps", []) or []:
            root_value_maps.append(value_map)

        add_otex_channel(template)
        add_otex_macro(template)

    if not root_triggers:
        root.pop("triggers", None)
    if not root_value_maps:
        root.pop("value_maps", None)

    walk(root)
    return data


def walk(node):
    if isinstance(node, dict):
        headers = node.get("headers")
        if isinstance(headers, list):
            fixed = []
            for item in headers:
                if isinstance(item, dict):
                    fixed.append(item)
                elif "=" in item:
                    key, value = item.split("=", 1)
                    fixed.append({"name": key, "value": value})
            node["headers"] = fixed
        for key, value in list(node.items()):
            if key in ("verify_peer", "verify_host") and isinstance(value, bool):
                node[key] = "YES" if value else "NO"
            elif key in ("expression", "recovery_expression") and isinstance(value, str):
                node[key] = fix_expression(value)
            elif key == "parameters" and node.get("type") == "CHECK_NOT_SUPPORTED":
                node[key] = ["-1"]
            else:
                walk(value)
        if "item_prototypes" in node:
            node.pop("tags", None)
    elif isinstance(node, list):
        for item in node:
            walk(item)


def add_otex_macro(template: dict) -> None:
    macros = template.setdefault("macros", [])
    macro = "{$CHANNEL.OTEX.ZABBIX}"
    if any(entry.get("macro") == macro for entry in macros):
        return
    macros.append({
        "macro": macro,
        "value": "1",
        "description": "Habilita itens/LLDs alimentados pelo Zabbix sender do OTEX.",
    })
    trapper = "{$TRAPPER.ALLOWED_HOSTS}"
    if not any(entry.get("macro") == trapper for entry in macros):
        macros.append({
            "macro": trapper,
            "value": "",
            "description": "Origens autorizadas a enviar traps OTEX; sobrescrever no host.",
        })


def trapper_item(template_name: str, key: str, name: str, value_type: str = "FLOAT",
                 units: str = "", description: str = "") -> dict:
    return {
        "uuid": uid(template_name, f"otex:item:{key}"),
        "name": name,
        "type": "TRAP",
        "key": key,
        "value_type": value_type,
        "units": units,
        "description": description or f"Metrica OTEX {key}.",
        "allowed_hosts": "{$TRAPPER.ALLOWED_HOSTS}",
        "tags": [
            {"tag": "source", "value": "otex"},
            {"tag": "contract", "value": "otex"},
        ],
    }


def trapper_lld(template_name: str, key: str, name: str, macros: list[str],
                prototypes: list[dict]) -> dict:
    return {
        "uuid": uid(template_name, f"otex:lld:{key}"),
        "name": name,
        "type": "TRAP",
        "key": key,
        "allowed_hosts": "{$TRAPPER.ALLOWED_HOSTS}",
        "description": f"Descoberta OTEX via {key}.",
        "item_prototypes": prototypes,
        "lld_macro_paths": [
            {"lld_macro": "{#OTEX_" + macro + "}", "path": "$.id" if macro == "ID" else "$." + macro.lower()}
            for macro in macros
        ],
        "filter": {
            "evaltype": "AND",
            "conditions": [
                {"macro": "{#OTEX_" + macro + "}", "value": ".*"}
                for macro in macros
            ],
        },
    }


def prototype(template_name: str, key: str, name: str, value_type: str = "FLOAT",
              units: str = "") -> dict:
    item = trapper_item(template_name, key, name, value_type, units)
    item["uuid"] = uid(template_name, f"otex:prototype:{key}")
    return item


def add_otex_channel(template: dict) -> None:
    name = template["template"]
    items = template.setdefault("items", [])
    discoveries = template.setdefault("discovery_rules", [])
    existing = {item.get("key") for item in items}
    existing.update(rule.get("key") for rule in discoveries)

    def add_item(key, label, value_type="FLOAT", units="", description=""):
        if key not in existing:
            items.append(trapper_item(name, key, label, value_type, units, description))
            existing.add(key)

    def add_lld(key, label, macros, prototypes):
        if key not in existing:
            discoveries.append(trapper_lld(name, key, label, macros, prototypes))
            existing.add(key)

    if name == "zt-virt-proxmox-ve":
        add_item("otex.cluster.api_available[cluster]", "OTEX Proxmox VE: API disponível")
        add_item("otex.cluster.collector_failures[cluster]", "OTEX Proxmox VE: falhas de coleta")
        add_item("otex.cluster.collector_error[cluster]", "OTEX Proxmox VE: erro de coleta", "TEXT")
        add_item("otex.cluster.pve_version[cluster]", "OTEX Proxmox VE: versão", "CHAR")
        add_item("otex.cluster.pve_release[cluster]", "OTEX Proxmox VE: release", "CHAR")
        add_item("otex.cluster.nodes_total[cluster]", "OTEX Proxmox VE: total de nós")
        add_item("otex.cluster.nodes_online[cluster]", "OTEX Proxmox VE: nós online")
        add_item("otex.cluster.quorate[cluster]", "OTEX Proxmox VE: quórum")

        guest_macros = ["ID", "VMID", "NAME", "KIND", "NODE", "STATUS"]
        for entity, label in (("vm", "VM"), ("container", "LXC")):
            prefix = f"otex.{entity}."
            prototypes = [
                prototype(name, prefix + "cpu_usage[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: CPU", "FLOAT"),
                prototype(name, prefix + "memory_usage_bytes[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: memória usada", "FLOAT", "B"),
                prototype(name, prefix + "memory_max_bytes[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: memória máxima", "FLOAT", "B"),
                prototype(name, prefix + "disk_usage_bytes[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: disco usado", "FLOAT", "B"),
                prototype(name, prefix + "uptime_seconds[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: uptime", "FLOAT", "s"),
                prototype(name, prefix + "net_in_bytes[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: rede entrada", "FLOAT", "B"),
                prototype(name, prefix + "net_out_bytes[{#OTEX_VMID}]", f"OTEX {label} [{{#OTEX_NAME}}]: rede saída", "FLOAT", "B"),
            ]
            add_lld(prefix + "discovery", f"OTEX {label} discovery", guest_macros, prototypes)

        node_macros = ["NODE", "STATUS"]
        node_prototypes = [
            prototype(name, "otex.node.memory_used_bytes[{#OTEX_NODE}]", "OTEX Nó [{#OTEX_NODE}]: memória usada", "FLOAT", "B"),
            prototype(name, "otex.node.memory_total_bytes[{#OTEX_NODE}]", "OTEX Nó [{#OTEX_NODE}]: memória total", "FLOAT", "B"),
            prototype(name, "otex.node.disk_used_bytes[{#OTEX_NODE}]", "OTEX Nó [{#OTEX_NODE}]: disco usado", "FLOAT", "B"),
            prototype(name, "otex.node.uptime_seconds[{#OTEX_NODE}]", "OTEX Nó [{#OTEX_NODE}]: uptime", "FLOAT", "s"),
        ]
        add_lld("otex.node.discovery", "OTEX Node discovery", node_macros, node_prototypes)

    elif name == "zt-backup-proxmox-pbs":
        add_item("otex.server.api_available[server]", "OTEX PBS: API disponível")
        add_item("otex.server.collector_failures[server]", "OTEX PBS: falhas de coleta")
        add_item("otex.server.pbs_version[server]", "OTEX PBS: versão", "CHAR")
        add_item("otex.server.pbs_release[server]", "OTEX PBS: release", "CHAR")
        add_item("otex.server.datastore_usage_used_bytes[server]", "OTEX PBS: armazenamento usado", "FLOAT", "B")
        add_item("otex.server.datastore_usage_available_bytes[server]", "OTEX PBS: armazenamento disponível", "FLOAT", "B")

        prototypes = [
            prototype(name, "otex.datastore.total_bytes[{#OTEX_ID}]", "OTEX Datastore [{#OTEX_NAME}]: total", "FLOAT", "B"),
            prototype(name, "otex.datastore.used_bytes[{#OTEX_ID}]", "OTEX Datastore [{#OTEX_NAME}]: usado", "FLOAT", "B"),
            prototype(name, "otex.datastore.available_bytes[{#OTEX_ID}]", "OTEX Datastore [{#OTEX_NAME}]: disponível", "FLOAT", "B"),
            prototype(name, "otex.datastore.groups_vm[{#OTEX_ID}]", "OTEX Datastore [{#OTEX_NAME}]: grupos VM"),
        ]
        add_lld("otex.datastore.discovery", "OTEX Datastore discovery",
                ["ID", "NAME", "BACKEND_TYPE", "MOUNT_STATUS"], prototypes)

    elif name == "zt-os-linux":
        add_item("otex.host.collector_failures", "OTEX Linux: falhas de coleta")
        add_item("otex.host.cpu_busy_percent", "OTEX Linux: CPU ocupada", "FLOAT", "%")
        add_item("otex.host.memory_used_bytes", "OTEX Linux: memória usada", "FLOAT", "B")
        add_item("otex.host.uptime_seconds", "OTEX Linux: uptime", "FLOAT", "s")
