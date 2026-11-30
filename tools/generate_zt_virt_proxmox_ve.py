#!/usr/bin/env python3
"""Gera o template ZT zt-virt-proxmox-ve no formato zabbix_export 8.0.

Usa apenas biblioteca padrao. Os UUIDs sao deterministicos (uuid5 com namespace
fixo) para que regeracoes nao criem objetos novos no Zabbix. A coleta padrao
usa itens HTTP Agent nas APIs REST nativas do Proxmox VE. O contrato OTEX
proxmox_ve.inventory.v1.0.0 e documentado como canal alternativo opcional.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zbx8_compat import normalize_export

TEMPLATE = "zt-virt-proxmox-ve"
NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
GROUP = "ztg-virt/proxmox"
VERSION = "1.0.0"
CONTRACT = "proxmox_ve.inventory.v1.0.0"
PREFIX = "ZT_VIRT_PROXMOX_VE"
AVAILABILITY = "Proxmox VE: API unavailable"


def uid(part: str) -> str:
    """UUID estavel, com bits de versao/variant no formato aceito pelo Zabbix."""
    value = list(uuid.uuid5(NAMESPACE, f"{TEMPLATE}:{part}").hex)
    value[12] = "4"
    value[16] = format((int(value[16], 16) & 3) | 8, "x")
    return "".join(value)


# --- Emissor YAML minimalista (sem dependencias externas) ---------------------


def quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def scalar(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return quote(str(value))


def block(text: str, indent: int) -> str:
    lines = text.rstrip("\n").split("\n")
    return "\n".join(" " * indent + line for line in lines)


def render_kv(key: str, value, logical_indent: int, dash: bool = False) -> str:
    pad = " " * (logical_indent - 2 if dash else logical_indent)
    prefix = "- " if dash else ""
    head = f"{pad}{prefix}{key}:"

    if isinstance(value, dict):
        if not value:
            return f"{head} {{}}"
        return head + "\n" + render_mapping(value, logical_indent + 2)
    if isinstance(value, list):
        if not value:
            return f"{head} []"
        return head + "\n" + render_sequence(value, logical_indent)
    if isinstance(value, str) and "\n" in value:
        return head + " |\n" + block(value, logical_indent + 2)
    return f"{head} {scalar(value)}"


def render_mapping(mapping: dict, indent: int) -> str:
    return "\n".join(render_kv(key, value, indent) for key, value in mapping.items())


def render_sequence(items: list, indent: int) -> str:
    out: list[str] = []
    for item in items:
        if isinstance(item, dict) and item:
            first_key, first_value = next(iter(item.items()))
            out.append(render_kv(first_key, first_value, indent + 2, dash=True))
            rest = list(item.items())[1:]
            if rest:
                out.append(render_mapping(dict(rest), indent + 2))
        elif isinstance(item, list):
            out.append(" " * indent + "-")
            out.append(render_sequence(item, indent + 2))
        elif isinstance(item, str) and "\n" in item:
            out.append(" " * indent + "- |\n" + block(item, indent + 2))
        else:
            out.append(" " * indent + "- " + scalar(item))
    return "\n".join(out)


def render_yaml(data: dict) -> str:
    return render_mapping(data, 0) + "\n"


# --- Helpers de conteudo ------------------------------------------------------


def macro(name: str) -> str:
    return f"{{${PREFIX}.{name}}}"


def api_url(endpoint: str) -> str:
    return f"{macro('SCHEME')}://{macro('HOST')}:{macro('PORT')}/api2/json{endpoint}"


def headers() -> list[str]:
    return [
        f"Authorization: PVEAPIToken={macro('TOKEN')}",
        "Accept: application/json",
    ]


def default_tags() -> list[dict[str, str]]:
    return [
        {"tag": "component", "value": "virt"},
        {"tag": "class", "value": "virtualization"},
        {"tag": "source", "value": "native+otex"},
        {"tag": "otex.contract", "value": CONTRACT},
    ]


def js(code: str) -> dict:
    return {"type": "JAVASCRIPT", "parameters": [code.strip()]}


JSONPATH_COUNT = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
return a.length;
"""

JSONPATH_AVG = """
var a = JSON.parse(value);
if (!Array.isArray(a) || a.length === 0) { return 0; }
var sum = 0;
for (var i = 0; i < a.length; i++) { sum += Number(a[i] || 0); }
return sum / a.length;
"""

CLUSTER_MEM_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var used = 0, total = 0;
for (var i = 0; i < a.length; i++) {
  used += Number(a[i].mem || 0);
  total += Number(a[i].maxmem || 0);
}
return total > 0 ? used / total * 100 : 0;
"""

QUORUM_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
for (var i = 0; i < a.length; i++) {
  if (a[i] && a[i].type === 'cluster') { return Number(a[i].quorum || 0); }
}
return 0;
"""

SUM_TOTAL_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var total = 0;
for (var i = 0; i < a.length; i++) { total += Number(a[i].total || 0); }
return total;
"""

SUM_USED_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var used = 0;
for (var i = 0; i < a.length; i++) { used += Number(a[i].used || 0); }
return used;
"""

TASK_FAIL_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var failed = 0;
for (var i = 0; i < a.length; i++) {
  var t = a[i];
  if (t && t.status === 'stopped' && t.exitstatus !== 'OK') { failed++; }
}
return failed;
"""

ENABLED = f"{macro('HOST.STATUS')}=1 and {macro('CHANNEL.NATIVE')}=1 and "


def availability_dependency() -> list[dict]:
    return [{
        "name": AVAILABILITY,
        "expression": f"nodata(/{TEMPLATE}/proxmox.ve.version,5m)=1",
    }]


def http_item(
    key: str,
    name: str,
    endpoint: str,
    value_type: str,
    description: str,
    *,
    jsonpath: str | None = None,
    preprocessing: list[dict] | None = None,
    units: str | None = None,
    history: str = "7d",
    uid_part: str | None = None,
) -> dict:
    steps: list[dict] = []
    if jsonpath:
        steps.append({"type": "JSONPATH", "parameters": [jsonpath]})
    if preprocessing:
        steps.extend(preprocessing)
    item = {
        "uuid": uid(uid_part or f"item:{key}"),
        "name": name,
        "type": "HTTP_AGENT",
        "key": key,
        "url": api_url(endpoint),
        "request_method": "GET",
        "headers": headers(),
        "timeout": macro("TIMEOUT"),
        "verify_peer": False,
        "verify_host": False,
        "history": history,
        "value_type": value_type,
        "description": description,
    }
    if units:
        item["units"] = units
    if steps:
        item["preprocessing"] = steps
    item["tags"] = default_tags()
    return item


def prototype(
    key: str,
    name: str,
    endpoint: str,
    value_type: str,
    description: str,
    **kwargs,
) -> dict:
    kwargs["uid_part"] = f"prototype:item:{key}"
    return http_item(key, name, endpoint, value_type, description, **kwargs)


def trigger(
    name: str,
    expression: str,
    description: str,
    *,
    priority: str = "WARNING",
    uid_part: str | None = None,
    dependencies: list[dict] | None = None,
) -> dict:
    out = {
        "uuid": uid(uid_part or f"trigger:{name}"),
        "name": name,
        "expression": expression,
        "priority": priority,
        "description": description,
        "tags": default_tags(),
    }
    if dependencies:
        out["dependencies"] = dependencies
    return out


def lld_filter(macros: list[tuple[str, str, str | None]]) -> dict:
    conditions: list[dict] = []
    for lld_macro, value, operator in macros:
        condition = {"macro": lld_macro, "value": value}
        if operator:
            condition["operator"] = operator
        conditions.append(condition)
    return {"evaltype": "AND", "conditions": conditions}


def discovery_rule(
    name: str,
    key: str,
    endpoint: str,
    filter_: dict,
    description: str,
    item_prototypes: list[dict],
    trigger_prototypes: list[dict],
) -> dict:
    return {
        "uuid": uid(f"lld:{key}"),
        "name": name,
        "type": "HTTP_AGENT",
        "key": key,
        "url": api_url(endpoint),
        "request_method": "GET",
        "headers": headers(),
        "timeout": macro("TIMEOUT"),
        "delay": macro("LLD.DELAY"),
        "verify_peer": False,
        "verify_host": False,
        "filter": filter_,
        "preprocessing": [{"type": "JSONPATH", "parameters": ["$.data"]}],
        "description": description,
        "item_prototypes": item_prototypes,
        "trigger_prototypes": trigger_prototypes,
        "tags": default_tags(),
    }


# --- Itens de host ------------------------------------------------------------


def build_items() -> list[dict]:
    return [
        http_item(
            "proxmox.ve.version", "Proxmox VE version", "/version", "CHAR",
            "Versao da API do Proxmox VE. Tambem serve como sinal de disponibilidade.",
            jsonpath="$.data.version",
        ),
        http_item(
            "proxmox.ve.api.availability", "Proxmox VE API availability", "/version",
            "UNSIGNED", "Valor 1 quando a API responde com uma versao.",
            jsonpath="$.data.version",
            preprocessing=[js("var s = String(value); return s.length > 0 ? 1 : 0;")],
        ),
        http_item(
            "proxmox.ve.cluster.quorum", "Cluster quorum", "/cluster/status",
            "UNSIGNED", "Quorum do cluster. Valor 1 indica quorum ativo.",
            jsonpath="$.data", preprocessing=[js(QUORUM_JS)],
        ),
        http_item(
            "proxmox.ve.cluster.cpu", "Cluster CPU utilization",
            "/cluster/resources?type=node", "FLOAT",
            "Utilizacao media de CPU entre os nos do cluster.",
            jsonpath="$.data[*].cpu", preprocessing=[js(JSONPATH_AVG)], units="%",
        ),
        http_item(
            "proxmox.ve.cluster.memory.util", "Cluster memory utilization",
            "/cluster/resources?type=node", "FLOAT",
            "Utilizacao de memoria agregada dos nos do cluster.",
            jsonpath="$.data", preprocessing=[js(CLUSTER_MEM_JS)], units="%",
        ),
        http_item(
            "proxmox.ve.cluster.nodes.total", "Cluster nodes", "/cluster/resources?type=node",
            "UNSIGNED", "Quantidade de nos descobertos no cluster.",
            jsonpath="$.data", preprocessing=[js(JSONPATH_COUNT)], units="count",
        ),
        http_item(
            "proxmox.ve.cluster.tasks.failed", "Failed cluster tasks", "/cluster/tasks",
            "UNSIGNED", "Quantidade de tarefas recentes encerradas com erro.",
            jsonpath="$.data", preprocessing=[js(TASK_FAIL_JS)], units="count",
        ),
        http_item(
            "proxmox.ve.firewall.rules.count", "Firewall rules", "/cluster/firewall/rules",
            "UNSIGNED", "Quantidade de regras de firewall do cluster.",
            jsonpath="$.data", preprocessing=[js(JSONPATH_COUNT)], units="count",
        ),
        http_item(
            "proxmox.ve.ha.resources.total", "HA resources", "/cluster/ha/resources",
            "UNSIGNED", "Quantidade de recursos configurados no HA.",
            jsonpath="$.data", preprocessing=[js(JSONPATH_COUNT)], units="count",
        ),
        http_item(
            "proxmox.ve.storage.total", "Cluster storage total",
            "/cluster/resources?type=storage", "UNSIGNED",
            "Capacidade total agregada dos storages do cluster.",
            jsonpath="$.data", preprocessing=[js(SUM_TOTAL_JS)], units="B",
        ),
        http_item(
            "proxmox.ve.storage.used", "Cluster storage used",
            "/cluster/resources?type=storage", "UNSIGNED",
            "Capacidade usada agregada dos storages do cluster.",
            jsonpath="$.data", preprocessing=[js(SUM_USED_JS)], units="B",
        ),
        http_item(
            "proxmox.ve.backup.recent.global", "Most recent backup timestamp",
            f"/nodes/{macro('BACKUP.NODE')}/storage/{macro('BACKUP.STORAGE')}/content?content=backup",
            "UNSIGNED", "Timestamp do backup mais recente no storage configurado.",
            jsonpath="$.data[0].ctime", units="uptime",
        ),
    ]


# --- Triggers de host ---------------------------------------------------------


def build_triggers() -> list[dict]:
    dep = availability_dependency()
    return [
        trigger(
            AVAILABILITY,
            f"nodata(/{TEMPLATE}/proxmox.ve.version,5m)=1",
            "A API do Proxmox VE nao respondeu nos ultimos 5 minutos.",
            priority="HIGH",
        ),
        trigger(
            "Proxmox VE: cluster quorum lost",
            ENABLED + f"last(/{TEMPLATE}/proxmox.ve.cluster.quorum)=0",
            "O cluster perdeu o quorum.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: high CPU utilization",
            ENABLED + f"avg(/{TEMPLATE}/proxmox.ve.cluster.cpu,5m)>{macro('CPU.HIGH')}",
            "Media de uso de CPU dos nos acima do limite configurado.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox VE: high memory utilization",
            ENABLED + f"avg(/{TEMPLATE}/proxmox.ve.cluster.memory.util,5m)>{macro('MEMORY.HIGH')}",
            "Media de uso de memoria dos nos acima do limite configurado.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox VE: storage almost full",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.storage.used,5m)/"
            + f"last(/{TEMPLATE}/proxmox.ve.storage.total)*100>{macro('STORAGE.HIGH')})",
            "Espaco usado agregado dos storages acima do limite configurado.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: task failed recently",
            ENABLED
            + f"avg(/{TEMPLATE}/proxmox.ve.cluster.tasks.failed,"
            + f"{macro('TASK.FAILURE.WINDOW')})>0",
            "Tarefas do cluster falharam na janela configurada.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox VE: no recent backup",
            ENABLED
            + f"nodata(/{TEMPLATE}/proxmox.ve.backup.recent.global,{macro('BACKUP.MAX.AGE')})=1",
            "Nenhum backup recente foi encontrado no storage configurado.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: HA resources not configured",
            ENABLED + f"last(/{TEMPLATE}/proxmox.ve.ha.resources.total)=0",
            "Nenhum recurso de HA foi encontrado no cluster.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox VE: firewall without rules",
            ENABLED + f"last(/{TEMPLATE}/proxmox.ve.firewall.rules.count)=0",
            "Nenhuma regra de firewall foi encontrada no cluster.",
            dependencies=dep,
        ),
    ]


# --- Descobertas --------------------------------------------------------------


def build_discovery_rules() -> list[dict]:
    dep = availability_dependency()
    rules: list[dict] = []

    vm_resource = "/cluster/resources?type=vm"
    vm_protos = [
        prototype(
            "proxmox.ve.vm.status[{#VMID}]", "VM [{#VMID}]: status", vm_resource,
            "CHAR", "Estado da maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].status",
        ),
        prototype(
            "proxmox.ve.vm.cpu[{#VMID}]", "VM [{#VMID}]: CPU utilization", vm_resource,
            "FLOAT", "Utilizacao de CPU da maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].cpu", units="%",
        ),
        prototype(
            "proxmox.ve.vm.memory.used[{#VMID}]", "VM [{#VMID}]: memory used", vm_resource,
            "UNSIGNED", "Memoria usada pela maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].mem", units="B",
        ),
        prototype(
            "proxmox.ve.vm.memory.total[{#VMID}]", "VM [{#VMID}]: memory total", vm_resource,
            "UNSIGNED", "Memoria alocada para a maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].maxmem", units="B",
        ),
        prototype(
            "proxmox.ve.vm.disk.used[{#VMID}]", "VM [{#VMID}]: disk used", vm_resource,
            "UNSIGNED", "Espaco de disco usado pela maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].disk", units="B",
        ),
        prototype(
            "proxmox.ve.vm.disk.total[{#VMID}]", "VM [{#VMID}]: disk total", vm_resource,
            "UNSIGNED", "Espaco de disco alocado para a maquina virtual.",
            jsonpath="$.data[?(@.vmid=={#VMID})].maxdisk", units="B",
        ),
    ]
    vm_triggers = [
        trigger(
            "Proxmox VE: VM {#VMID} stopped unexpectedly",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.vm.status[{{#VMID}}])<>'{macro('VM.EXPECTED.STATUS')}'",
            "A maquina virtual nao esta no estado esperado.",
            uid_part="prototype:trigger:vm.stopped", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: VM {#VMID} high CPU utilization",
            ENABLED
            + f"avg(/{TEMPLATE}/proxmox.ve.vm.cpu[{{#VMID}}],5m)>{macro('CPU.HIGH')}",
            "Media de CPU da maquina virtual acima do limite configurado.",
            uid_part="prototype:trigger:vm.cpu", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: VM {#VMID} high memory utilization",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.vm.memory.used[{{#VMID}}],5m)/"
            + f"last(/{TEMPLATE}/proxmox.ve.vm.memory.total[{{#VMID}}])*100>"
            + f"{macro('MEMORY.HIGH')})",
            "Media de memoria da maquina virtual acima do limite configurado.",
            uid_part="prototype:trigger:vm.memory", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: VM {#VMID} high disk usage",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.vm.disk.used[{{#VMID}}],5m)/"
            + f"last(/{TEMPLATE}/proxmox.ve.vm.disk.total[{{#VMID}}])*100>"
            + f"{macro('DISK.HIGH')})",
            "Uso de disco da maquina virtual acima do limite configurado.",
            uid_part="prototype:trigger:vm.disk", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Virtual machine discovery", "proxmox.ve.vm.discovery", vm_resource,
        lld_filter([
            ("{#TYPE}", macro("VM.FILTER.TYPE.MATCHES"), None),
            ("{#NAME}", macro("VM.FILTER.NAME.MATCHES"), None),
            ("{#NAME}", macro("VM.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de maquinas virtuais qemu via cluster/resources.",
        vm_protos, vm_triggers,
    ))

    ct_protos = [
        prototype(
            "proxmox.ve.container.status[{#VMID}]", "Container [{#VMID}]: status", vm_resource,
            "CHAR", "Estado do container LXC.",
            jsonpath="$.data[?(@.vmid=={#VMID})].status",
        ),
        prototype(
            "proxmox.ve.container.cpu[{#VMID}]", "Container [{#VMID}]: CPU utilization",
            vm_resource, "FLOAT", "Utilizacao de CPU do container.",
            jsonpath="$.data[?(@.vmid=={#VMID})].cpu", units="%",
        ),
        prototype(
            "proxmox.ve.container.memory.used[{#VMID}]", "Container [{#VMID}]: memory used",
            vm_resource, "UNSIGNED", "Memoria usada pelo container.",
            jsonpath="$.data[?(@.vmid=={#VMID})].mem", units="B",
        ),
        prototype(
            "proxmox.ve.container.memory.total[{#VMID}]", "Container [{#VMID}]: memory total",
            vm_resource, "UNSIGNED", "Memoria alocada para o container.",
            jsonpath="$.data[?(@.vmid=={#VMID})].maxmem", units="B",
        ),
    ]
    ct_triggers = [
        trigger(
            "Proxmox VE: container {#VMID} stopped unexpectedly",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.container.status[{{#VMID}}])<>'{macro('VM.EXPECTED.STATUS')}'",
            "O container nao esta no estado esperado.",
            uid_part="prototype:trigger:ct.stopped", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: container {#VMID} high memory utilization",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.container.memory.used[{{#VMID}}],5m)/"
            + f"last(/{TEMPLATE}/proxmox.ve.container.memory.total[{{#VMID}}])*100>"
            + f"{macro('MEMORY.HIGH')})",
            "Media de memoria do container acima do limite configurado.",
            uid_part="prototype:trigger:ct.memory", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Container discovery", "proxmox.ve.container.discovery", vm_resource,
        lld_filter([
            ("{#TYPE}", macro("CONTAINER.FILTER.TYPE.MATCHES"), None),
            ("{#NAME}", macro("CONTAINER.FILTER.NAME.MATCHES"), None),
            ("{#NAME}", macro("CONTAINER.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de containers lxc via cluster/resources.",
        ct_protos, ct_triggers,
    ))

    storage_resource = "/cluster/resources?type=storage"
    storage_protos = [
        prototype(
            "proxmox.ve.storage.used[{#NODE},{#STORAGE}]",
            "Storage [{#STORAGE}] on {#NODE}: used", "/nodes/{#NODE}/storage/{#STORAGE}/status",
            "UNSIGNED", "Espaco usado do storage no no.", jsonpath="$.data.used", units="B",
        ),
        prototype(
            "proxmox.ve.storage.total[{#NODE},{#STORAGE}]",
            "Storage [{#STORAGE}] on {#NODE}: total", "/nodes/{#NODE}/storage/{#STORAGE}/status",
            "UNSIGNED", "Capacidade total do storage no no.", jsonpath="$.data.total", units="B",
        ),
        prototype(
            "proxmox.ve.storage.active[{#NODE},{#STORAGE}]",
            "Storage [{#STORAGE}] on {#NODE}: active", storage_resource,
            "UNSIGNED", "Indicador de storage ativo.", jsonpath="$.data[?(@.storage=='{#STORAGE}')].active",
        ),
    ]
    storage_triggers = [
        trigger(
            "Proxmox VE: storage {#STORAGE} on {#NODE} almost full",
            ENABLED + "("
            + f"avg(/zt-virt-proxmox-ve/proxmox.ve.storage.used[{{#NODE}},{{#STORAGE}}],5m)/"
            + f"last(/zt-virt-proxmox-ve/proxmox.ve.storage.total[{{#NODE}},{{#STORAGE}}])*100>"
            + f"{macro('STORAGE.HIGH')})",
            "Uso do storage acima do limite configurado.",
            uid_part="prototype:trigger:storage.full", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: storage {#STORAGE} on {#NODE} inactive",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.storage.active[{{#NODE}},{{#STORAGE}}])=0",
            "O storage nao esta ativo no no.",
            uid_part="prototype:trigger:storage.inactive", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Storage discovery", "proxmox.ve.storage.discovery", storage_resource,
        lld_filter([
            ("{#STORAGE}", macro("STORAGE.FILTER.NAME.MATCHES"), None),
            ("{#STORAGE}", macro("STORAGE.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de storages via cluster/resources.", storage_protos, storage_triggers,
    ))

    node_resource = "/cluster/resources?type=node"
    node_protos = [
        prototype(
            "proxmox.ve.node.cpu[{#NODE}]", "Node {#NODE}: CPU utilization",
            "/nodes/{#NODE}/status", "FLOAT", "Uso de CPU do no.",
            jsonpath="$.data.cpu", units="%",
        ),
        prototype(
            "proxmox.ve.node.memory.used[{#NODE}]", "Node {#NODE}: memory used",
            "/nodes/{#NODE}/status", "UNSIGNED", "Memoria usada pelo no.",
            jsonpath="$.data.memory.used", units="B",
        ),
        prototype(
            "proxmox.ve.node.memory.total[{#NODE}]", "Node {#NODE}: memory total",
            "/nodes/{#NODE}/status", "UNSIGNED", "Memoria total do no.",
            jsonpath="$.data.memory.total", units="B",
        ),
        prototype(
            "proxmox.ve.node.uptime[{#NODE}]", "Node {#NODE}: uptime",
            "/nodes/{#NODE}/status", "UNSIGNED", "Tempo de atividade do no.",
            jsonpath="$.data.uptime", units="uptime",
        ),
    ]
    node_triggers = [
        trigger(
            "Proxmox VE: node {#NODE} high CPU utilization",
            ENABLED + f"avg(/{TEMPLATE}/proxmox.ve.node.cpu[{{#NODE}}],5m)>{macro('CPU.HIGH')}",
            "Media de CPU do no acima do limite configurado.",
            uid_part="prototype:trigger:node.cpu", dependencies=dep,
        ),
        trigger(
            "Proxmox VE: node {#NODE} high memory utilization",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.node.memory.used[{{#NODE}}],5m)/"
            + f"last(/{TEMPLATE}/proxmox.ve.node.memory.total[{{#NODE}}])*100>"
            + f"{macro('MEMORY.HIGH')})",
            "Media de memoria do no acima do limite configurado.",
            uid_part="prototype:trigger:node.memory", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Node discovery", "proxmox.ve.node.discovery", node_resource,
        lld_filter([
            ("{#NODE}", macro("NODE.FILTER.NAME.MATCHES"), None),
            ("{#NODE}", macro("NODE.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de nos via cluster/resources.", node_protos, node_triggers,
    ))

    disk_resource = f"/nodes/{macro('DISK.NODE')}/disks/list"
    disk_protos = [
        prototype(
            "proxmox.ve.disk.size[{#DEV}]", "Disk {#DEV}: size", disk_resource,
            "UNSIGNED", "Tamanho do disco informado pelo no.",
            jsonpath="$.data[?(@.dev=='{#DEV}')].size", units="B",
        ),
        prototype(
            "proxmox.ve.disk.health[{#DEV}]", "Disk {#DEV}: health", disk_resource,
            "CHAR", "Saude do disco informada pelo no.",
            jsonpath="$.data[?(@.dev=='{#DEV}')].health",
        ),
    ]
    disk_triggers = [
        trigger(
            "Proxmox VE: disk {#DEV} health is not OK",
            ENABLED + f"last(/{TEMPLATE}/proxmox.ve.disk.health[{{#DEV}}])<>'OK'",
            "O disco nao informou saude OK.",
            uid_part="prototype:trigger:disk.health", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Disk discovery", "proxmox.ve.disk.discovery", disk_resource,
        lld_filter([
            ("{#DEV}", macro("DISK.FILTER.NAME.MATCHES"), None),
            ("{#DEV}", macro("DISK.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de discos no no definido por DISK.NODE.",
        disk_protos, disk_triggers,
    ))

    network_resource = "/cluster/resources?type=network"
    network_protos = [
        prototype(
            "proxmox.ve.network.address[{#NODE},{#IFACE}]",
            "Network {#IFACE} on {#NODE}: address", network_resource,
            "CHAR", "Endereco da interface de rede.",
            jsonpath="$.data[?(@.iface=='{#IFACE}')].cidr",
        ),
        prototype(
            "proxmox.ve.network.active[{#NODE},{#IFACE}]",
            "Network {#IFACE} on {#NODE}: active", network_resource,
            "UNSIGNED", "Indicador de interface ativa.",
            jsonpath="$.data[?(@.iface=='{#IFACE}')].active",
        ),
    ]
    network_triggers = [
        trigger(
            "Proxmox VE: network {#IFACE} on {#NODE} inactive",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.network.active[{{#NODE}},{{#IFACE}}])=0",
            "A interface de rede nao esta ativa.",
            uid_part="prototype:trigger:network.inactive", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Network discovery", "proxmox.ve.network.discovery", network_resource,
        lld_filter([
            ("{#IFACE}", macro("NETWORK.FILTER.NAME.MATCHES"), None),
            ("{#IFACE}", macro("NETWORK.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de redes via cluster/resources.", network_protos, network_triggers,
    ))

    task_resource = "/cluster/tasks"
    task_protos = [
        prototype(
            "proxmox.ve.task.status[{#UPID}]", "Task {#TYPE}: status",
            "/nodes/{#NODE}/tasks/{#UPID}/status", "UNSIGNED",
            "Estado da tarefa. Valor 1 indica tarefa encerrada.",
            jsonpath="$.data.status",
        ),
        prototype(
            "proxmox.ve.task.exitstatus[{#UPID}]", "Task {#TYPE}: exit status",
            "/nodes/{#NODE}/tasks/{#UPID}/status", "CHAR",
            "Resultado da tarefa. Valor OK indica sucesso.",
            jsonpath="$.data.exitstatus",
        ),
    ]
    task_triggers = [
        trigger(
            "Proxmox VE: task {#UPID} failed",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox.ve.task.status[{{#UPID}}],5m)=1 and "
            + f"last(/{TEMPLATE}/proxmox.ve.task.exitstatus[{{#UPID}}])<>'OK')",
            "A tarefa foi encerrada com erro.",
            uid_part="prototype:trigger:task.failed", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Task discovery", "proxmox.ve.task.discovery", task_resource,
        lld_filter([
            ("{#TYPE}", macro("TASK.FILTER.NAME.MATCHES"), None),
            ("{#TYPE}", macro("TASK.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de tarefas recentes via cluster/tasks.", task_protos, task_triggers,
    ))

    backup_resource = "/cluster/backups"
    backup_content = (
        f"/nodes/{macro('BACKUP.NODE')}/storage/{macro('BACKUP.STORAGE')}/content?content=backup"
    )
    backup_protos = [
        prototype(
            "proxmox.ve.backup.enabled[{#ID}]", "Backup job {#ID}: enabled", backup_resource,
            "UNSIGNED", "Indicador de job de backup habilitado.",
            jsonpath="$.data[?(@.id=='{#ID}')].enabled",
        ),
        prototype(
            "proxmox.ve.backup.next.run[{#ID}]", "Backup job {#ID}: next run", backup_resource,
            "UNSIGNED", "Timestamp da proxima execucao do job.",
            jsonpath="$.data[?(@.id=='{#ID}')]['next-run']", units="uptime",
        ),
        prototype(
            "proxmox.ve.backup.recent[{#ID}]", "Backup job {#ID}: most recent backup",
            backup_content, "UNSIGNED", "Timestamp do backup mais recente no storage.",
            jsonpath="$.data[0].ctime", units="uptime",
        ),
    ]
    backup_triggers = [
        trigger(
            "Proxmox VE: backup job {#ID} has no recent backup",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.backup.enabled[{{#ID}}])=1 and "
            + f"nodata(/{TEMPLATE}/proxmox.ve.backup.recent[{{#ID}}],{macro('BACKUP.MAX.AGE')})=1",
            "O job esta habilitado, mas nao ha backup recente no storage configurado.",
            uid_part="prototype:trigger:backup.recent", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Backup job discovery", "proxmox.ve.backup.discovery", backup_resource,
        lld_filter([
            ("{#ID}", macro("BACKUP.FILTER.NAME.MATCHES"), None),
            ("{#ID}", macro("BACKUP.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de jobs de backup via cluster/backups.", backup_protos, backup_triggers,
    ))

    ha_resource = "/cluster/ha/resources"
    ha_protos = [
        prototype(
            "proxmox.ve.ha.resource.state[{#SID}]", "HA resource {#SID}: state", ha_resource,
            "CHAR", "Estado do recurso de HA.",
            jsonpath="$.data[?(@.sid=='{#SID}')].state",
        ),
        prototype(
            "proxmox.ve.ha.resource.status[{#SID}]", "HA resource {#SID}: status", ha_resource,
            "CHAR", "Status do recurso de HA.",
            jsonpath="$.data[?(@.sid=='{#SID}')].status",
        ),
    ]
    ha_triggers = [
        trigger(
            "Proxmox VE: HA resource {#SID} not started",
            ENABLED + f"last(/{TEMPLATE}/proxmox.ve.ha.resource.state[{{#SID}}])<>'started'",
            "O recurso de HA nao esta no estado started.",
            uid_part="prototype:trigger:ha.state", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "HA resource discovery", "proxmox.ve.ha.resource.discovery", ha_resource,
        lld_filter([
            ("{#SID}", macro("HA.FILTER.NAME.MATCHES"), None),
            ("{#SID}", macro("HA.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de recursos de HA via cluster/ha/resources.", ha_protos, ha_triggers,
    ))

    firewall_resource = "/cluster/firewall/rules"
    firewall_protos = [
        prototype(
            "proxmox.ve.firewall.rule.action[{#POS}]", "Firewall rule {#POS}: action",
            firewall_resource, "CHAR", "Acao da regra de firewall.",
            jsonpath="$.data[?(@.pos=={#POS})].action",
        ),
        prototype(
            "proxmox.ve.firewall.rule.enable[{#POS}]", "Firewall rule {#POS}: enabled",
            firewall_resource, "UNSIGNED", "Indicador de regra habilitada.",
            jsonpath="$.data[?(@.pos=={#POS})].enable",
        ),
    ]
    firewall_triggers = [
        trigger(
            "Proxmox VE: firewall rule {#POS} disabled",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox.ve.firewall.rule.enable[{{#POS}}])=0",
            "A regra de firewall existe, mas esta desabilitada.",
            uid_part="prototype:trigger:firewall.rule.disabled", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Firewall rule discovery", "proxmox.ve.firewall.rule.discovery", firewall_resource,
        lld_filter([
            ("{#ACTION}", macro("FIREWALL.FILTER.NAME.MATCHES"), None),
            ("{#ACTION}", macro("FIREWALL.FILTER.NAME.NOT_MATCHES"), "NOT_MATCHES_REGEX"),
        ]),
        "Descoberta de regras de firewall via cluster/firewall/rules.",
        firewall_protos, firewall_triggers,
    ))

    return rules


# --- Macros -------------------------------------------------------------------


def build_macros() -> list[dict]:
    definitions = [
        ("HOST.STATUS", "1", "Habilita os triggers do template. Use 0 para silenciar."),
        ("HOST", "127.0.0.1", "Host ou IP da API do Proxmox VE."),
        ("PORT", "8006", "Porta HTTPS da API do Proxmox VE."),
        ("SCHEME", "https", "Esquema da URL da API. Use http somente em laboratorio."),
        ("TOKEN", "", "Token de API no formato usuario@realm!tokenid=segredo. Defina como macro secreta no host."),
        ("TIMEOUT", "10s", "Timeout de cada item HTTP Agent e de cada LLD."),
        ("LLD.DELAY", "1h", "Intervalo de execucao das regras de descoberta."),
        ("CPU.HIGH", "85", "Limite de utilizacao de CPU em percentual."),
        ("MEMORY.HIGH", "85", "Limite de utilizacao de memoria em percentual."),
        ("STORAGE.HIGH", "90", "Limite de uso de storage em percentual."),
        ("DISK.HIGH", "90", "Limite de uso de disco em percentual."),
        ("BACKUP.MAX.AGE", "48h", "Janela maxima sem backup antes de alertar."),
        ("TASK.FAILURE.WINDOW", "15m", "Janela de analise de tarefas falhas."),
        ("VM.EXPECTED.STATUS", "running", "Estado esperado de VMs e containers."),
        ("VM.FILTER.TYPE.MATCHES", "qemu", "Filtra LLD de maquinas virtuais por tipo."),
        ("VM.FILTER.NAME.MATCHES", ".*", "Inclui maquinas virtuais por nome."),
        ("VM.FILTER.NAME.NOT_MATCHES", "^$", "Exclui maquinas virtuais por nome."),
        ("CONTAINER.FILTER.TYPE.MATCHES", "lxc", "Filtra LLD de containers por tipo."),
        ("CONTAINER.FILTER.NAME.MATCHES", ".*", "Inclui containers por nome."),
        ("CONTAINER.FILTER.NAME.NOT_MATCHES", "^$", "Exclui containers por nome."),
        ("NODE.FILTER.NAME.MATCHES", ".*", "Inclui nos por nome."),
        ("NODE.FILTER.NAME.NOT_MATCHES", "^$", "Exclui nos por nome."),
        ("STORAGE.FILTER.NAME.MATCHES", ".*", "Inclui storages por nome."),
        ("STORAGE.FILTER.NAME.NOT_MATCHES", "^$", "Exclui storages por nome."),
        ("NETWORK.FILTER.NAME.MATCHES", ".*", "Inclui interfaces de rede por nome."),
        ("NETWORK.FILTER.NAME.NOT_MATCHES", "^$", "Exclui interfaces de rede por nome."),
        ("DISK.NODE", "pve", "No usado pela LLD de discos. Ajuste por host quando necessario."),
        ("DISK.FILTER.NAME.MATCHES", ".*", "Inclui discos por nome de dispositivo."),
        ("DISK.FILTER.NAME.NOT_MATCHES", "^$", "Exclui discos por nome de dispositivo."),
        ("BACKUP.NODE", "pve", "No usado para consultar o storage de backups."),
        ("BACKUP.STORAGE", "backup", "Storage consultado para detectar backups recentes."),
        ("BACKUP.FILTER.NAME.MATCHES", ".*", "Inclui jobs de backup por id."),
        ("BACKUP.FILTER.NAME.NOT_MATCHES", "^$", "Exclui jobs de backup por id."),
        ("TASK.FILTER.NAME.MATCHES", ".*", "Inclui tarefas por tipo."),
        ("TASK.FILTER.NAME.NOT_MATCHES", "^$", "Exclui tarefas por tipo."),
        ("HA.FILTER.NAME.MATCHES", ".*", "Inclui recursos de HA por sid."),
        ("HA.FILTER.NAME.NOT_MATCHES", "^$", "Exclui recursos de HA por sid."),
        ("FIREWALL.FILTER.NAME.MATCHES", ".*", "Inclui regras de firewall por acao."),
        ("FIREWALL.FILTER.NAME.NOT_MATCHES", "^$", "Exclui regras de firewall por acao."),
        ("CHANNEL.NATIVE", "1", "Flag do canal nativo HTTP Agent. Use 0 para desativar os triggers nativos."),
        ("CHANNEL.OTEX.HTTP", "0", "Flag do canal opcional otex_http. O YAML nao exige esse canal."),
        ("API.URL", "", "Endpoint HTTP/JSON OTEX opcional. Vazio por padrao."),
    ]
    return [
        {"macro": macro(name), "value": value, "description": description}
        for name, value, description in definitions
    ]


# --- Export -------------------------------------------------------------------


def build() -> dict:
    return normalize_export({
        "zabbix_export": {
            "version": "8.0",
            "template_groups": [{"uuid": uid("group"), "name": GROUP}],
            "templates": [{
                "uuid": uid("template"),
                "template": TEMPLATE,
                "name": "Proxmox VE by native API and OTEX",
                "description": (
                    "Observabilidade do Proxmox VE via API REST nativa com HTTP Agent e JSONPath. "
                    "Gerado por tools/generate_zt_virt_proxmox_ve.py; nao editar UUIDs manualmente."
                ),
                "version": VERSION,
                "groups": [{"name": GROUP}],
                "items": build_items(),
                "discovery_rules": build_discovery_rules(),
                "triggers": build_triggers(),
                "macros": build_macros(),
                "tags": default_tags(),
            }],
        }
    })


def generate_yaml() -> str:
    return render_yaml(build())


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "templates" / "virt" / f"{TEMPLATE}.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    content = generate_yaml()
    output.write_text(content, encoding="utf-8")
    print(f"generated {output} ({len(content.splitlines())} lines)")


if __name__ == "__main__":
    main()
