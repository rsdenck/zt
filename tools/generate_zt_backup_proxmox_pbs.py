#!/usr/bin/env python3
"""Gera o template ZT zt-backup-proxmox-pbs no formato zabbix_export 8.0.

Usa apenas biblioteca padrao. Os UUIDs sao deterministicos (uuid5 com namespace
fixo) para que regeracoes nao criem objetos novos no Zabbix. A coleta padrao
usa itens HTTP Agent nas APIs REST nativas do Proxmox Backup Server. O contrato
OTEX proxmox_pbs.inventory.v1.0.0 e documentado como canal alternativo opcional.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zbx8_compat import normalize_export

TEMPLATE = "zt-backup-proxmox-pbs"
NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
GROUP = "ztg-backup/proxmox"
VERSION = "1.0.0"
CONTRACT = "proxmox_pbs.inventory.v1.0.0"
PREFIX = "ZT_BACKUP_PROXMOX_PBS"
AVAILABILITY = "Proxmox PBS: API unavailable"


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
        f"Authorization: PBSAPIToken={macro('TOKEN')}",
        "Accept: application/json",
    ]


def default_tags() -> list[dict[str, str]]:
    return [
        {"tag": "component", "value": "backup"},
        {"tag": "class", "value": "backup"},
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

NODE_MEM_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var used = 0, total = 0;
for (var i = 0; i < a.length; i++) {
  var m = a[i].memory || {};
  used += Number(m.used || 0);
  total += Number(m.total || 0);
}
return total > 0 ? used / total * 100 : 0;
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
  if (t && t.exitstatus && t.exitstatus !== 'OK') { failed++; }
}
return failed;
"""

GC_FAIL_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var failed = 0;
for (var i = 0; i < a.length; i++) {
  var t = a[i];
  if (t && String(t.type || '').indexOf('gc') > -1 && t.exitstatus && t.exitstatus !== 'OK') {
    failed++;
  }
}
return failed;
"""

JOB_FAIL_JS = """
var a = JSON.parse(value);
if (!Array.isArray(a)) { return 0; }
var failed = 0;
for (var i = 0; i < a.length; i++) {
  var j = a[i];
  if (j && j['last-state'] && j['last-state'] !== 'ok') { failed++; }
}
return failed;
"""

ENABLED = f"{macro('HOST.STATUS')}=1 and {macro('CHANNEL.NATIVE')}=1 and "


def availability_dependency() -> list[dict]:
    return [{
        "name": AVAILABILITY,
        "expression": f"nodata(/{TEMPLATE}/proxmox-pbs.version,5m)=1",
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


def name_filter(macro_name: str, lld_macro: str) -> dict:
    return lld_filter([
        (lld_macro, macro(macro_name), None),
        (lld_macro, macro(macro_name.replace(".MATCHES", ".NOT_MATCHES")), "NOT_MATCHES_REGEX"),
    ])


# --- Itens de host ------------------------------------------------------------


def build_items() -> list[dict]:
    usage = "/status/datastore-usage"
    tasks = "/tasks"
    return [
        http_item(
            "proxmox-pbs.version", "Proxmox PBS version", "/version", "CHAR",
            "Versao da API do Proxmox Backup Server. Tambem serve como sinal de disponibilidade.",
            jsonpath="$.data.version",
        ),
        http_item(
            "proxmox-pbs.api.availability", "Proxmox PBS API availability", "/version",
            "UNSIGNED", "Valor 1 quando a API responde com uma versao.",
            jsonpath="$.data.version",
            preprocessing=[js("var s = String(value); return s.length > 0 ? 1 : 0;")],
        ),
        http_item(
            "proxmox-pbs.server.cpu", "PBS server CPU utilization", "/nodes", "FLOAT",
            "Utilizacao media de CPU entre os nos do servidor PBS.",
            jsonpath="$.data[*].cpu", preprocessing=[js(JSONPATH_AVG)], units="%",
        ),
        http_item(
            "proxmox-pbs.server.memory.util", "PBS server memory utilization", "/nodes",
            "FLOAT", "Utilizacao de memoria agregada dos nos do servidor PBS.",
            jsonpath="$.data", preprocessing=[js(NODE_MEM_JS)], units="%",
        ),
        http_item(
            "proxmox-pbs.datastore.total", "Datastore total capacity", usage, "UNSIGNED",
            "Capacidade total agregada dos datastores.",
            jsonpath="$.data", preprocessing=[js(SUM_TOTAL_JS)], units="B",
        ),
        http_item(
            "proxmox-pbs.datastore.used", "Datastore used capacity", usage, "UNSIGNED",
            "Capacidade usada agregada dos datastores.",
            jsonpath="$.data", preprocessing=[js(SUM_USED_JS)], units="B",
        ),
        http_item(
            "proxmox-pbs.tasks.failed", "Failed PBS tasks", tasks, "UNSIGNED",
            "Quantidade de tarefas recentes encerradas com erro.",
            jsonpath="$.data", preprocessing=[js(TASK_FAIL_JS)], units="count",
        ),
        http_item(
            "proxmox-pbs.gc.failed", "Failed garbage collection tasks", tasks, "UNSIGNED",
            "Quantidade de tarefas de garbage collection encerradas com erro.",
            jsonpath="$.data", preprocessing=[js(GC_FAIL_JS)], units="count",
        ),
        http_item(
            "proxmox-pbs.verify.failed", "Failed verify jobs", "/config/verify", "UNSIGNED",
            "Quantidade de verify jobs com ultimo estado diferente de ok.",
            jsonpath="$.data", preprocessing=[js(JOB_FAIL_JS)], units="count",
        ),
        http_item(
            "proxmox-pbs.sync.failed", "Failed sync jobs", "/config/sync", "UNSIGNED",
            "Quantidade de sync jobs com ultimo estado diferente de ok.",
            jsonpath="$.data", preprocessing=[js(JOB_FAIL_JS)], units="count",
        ),
        http_item(
            "proxmox-pbs.remote.count", "Configured remotes", "/config/remote", "UNSIGNED",
            "Quantidade de remotes configurados.",
            jsonpath="$.data", preprocessing=[js(JSONPATH_COUNT)], units="count",
        ),
        http_item(
            "proxmox-pbs.tape.media.count", "Configured tape media", "/config/tape/media",
            "UNSIGNED", "Quantidade de midias de fita configuradas.",
            jsonpath="$.data", preprocessing=[js(JSONPATH_COUNT)], units="count",
        ),
        http_item(
            "proxmox-pbs.backup.recent.global", "Most recent backup timestamp",
            f"/admin/datastore/{macro('DATASTORE')}/groups", "UNSIGNED",
            "Timestamp do backup mais recente entre os grupos do datastore configurado.",
            jsonpath="$.data[0]['last-backup']", units="uptime",
        ),
    ]


# --- Triggers de host ---------------------------------------------------------


def build_triggers() -> list[dict]:
    dep = availability_dependency()
    return [
        trigger(
            AVAILABILITY,
            f"nodata(/{TEMPLATE}/proxmox-pbs.version,5m)=1",
            "A API do Proxmox Backup Server nao respondeu nos ultimos 5 minutos.",
            priority="HIGH",
        ),
        trigger(
            "Proxmox PBS: high CPU utilization",
            ENABLED + f"avg(/{TEMPLATE}/proxmox-pbs.server.cpu,5m)>{macro('CPU.HIGH')}",
            "Media de uso de CPU do servidor PBS acima do limite configurado.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: high memory utilization",
            ENABLED
            + f"avg(/{TEMPLATE}/proxmox-pbs.server.memory.util,5m)>{macro('MEMORY.HIGH')}",
            "Media de uso de memoria do servidor PBS acima do limite configurado.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: datastore almost full",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox-pbs.datastore.used,5m)/"
            + f"last(/{TEMPLATE}/proxmox-pbs.datastore.total)*100>{macro('STORAGE.HIGH')})",
            "Espaco usado agregado dos datastores acima do limite configurado.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: task failed recently",
            ENABLED
            + f"avg(/{TEMPLATE}/proxmox-pbs.tasks.failed,{macro('TASK.FAILURE.WINDOW')})>0",
            "Tarefas do PBS falharam na janela configurada.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: no recent backup",
            ENABLED
            + f"nodata(/{TEMPLATE}/proxmox-pbs.backup.recent.global,{macro('BACKUP.MAX.AGE')})=1",
            "Nenhum backup recente foi encontrado no datastore configurado.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: verify job failed",
            ENABLED + f"last(/{TEMPLATE}/proxmox-pbs.verify.failed)>0",
            "Pelo menos um verify job terminou com estado diferente de ok.",
            priority="HIGH", dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: sync job failed",
            ENABLED + f"last(/{TEMPLATE}/proxmox-pbs.sync.failed)>0",
            "Pelo menos um sync job terminou com estado diferente de ok.",
            dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: garbage collection failed",
            ENABLED + f"last(/{TEMPLATE}/proxmox-pbs.gc.failed)>0",
            "Pelo menos uma tarefa de garbage collection terminou com erro.",
            priority="HIGH", dependencies=dep,
        ),
    ]


# --- Descobertas --------------------------------------------------------------


def build_discovery_rules() -> list[dict]:
    dep = availability_dependency()
    rules: list[dict] = []
    datastore = macro("DATASTORE")

    datastore_resource = "/status/datastore-usage"
    datastore_protos = [
        prototype(
            "proxmox-pbs.datastore.used[{#DATASTORE}]", "Datastore {#DATASTORE}: used",
            datastore_resource, "UNSIGNED", "Capacidade usada do datastore.",
            jsonpath="$.data[?(@.datastore=='{#DATASTORE}')].used", units="B",
        ),
        prototype(
            "proxmox-pbs.datastore.total[{#DATASTORE}]", "Datastore {#DATASTORE}: total",
            datastore_resource, "UNSIGNED", "Capacidade total do datastore.",
            jsonpath="$.data[?(@.datastore=='{#DATASTORE}')].total", units="B",
        ),
        prototype(
            "proxmox-pbs.datastore.avail[{#DATASTORE}]", "Datastore {#DATASTORE}: available",
            datastore_resource, "UNSIGNED", "Capacidade disponivel do datastore.",
            jsonpath="$.data[?(@.datastore=='{#DATASTORE}')].avail", units="B",
        ),
    ]
    datastore_triggers = [
        trigger(
            "Proxmox PBS: datastore {#DATASTORE} almost full",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox-pbs.datastore.used[{{#DATASTORE}}],5m)/"
            + f"last(/{TEMPLATE}/proxmox-pbs.datastore.total[{{#DATASTORE}}])*100>"
            + f"{macro('STORAGE.HIGH')})",
            "Uso do datastore acima do limite configurado.",
            uid_part="prototype:trigger:datastore.full", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Datastore discovery", "proxmox-pbs.datastore.discovery", datastore_resource,
        name_filter("DATASTORE.FILTER.NAME.MATCHES", "{#DATASTORE}"),
        "Descoberta de datastores via status/datastore-usage.",
        datastore_protos, datastore_triggers,
    ))

    namespace_resource = f"/admin/datastore/{datastore}/namespace"
    namespace_protos = [
        prototype(
            "proxmox-pbs.namespace.name[{#NS}]", "Namespace {#NS}: name", namespace_resource,
            "CHAR", "Nome do namespace no datastore.",
            jsonpath="$.data[?(@.name=='{#NS}')].name",
        ),
        prototype(
            "proxmox-pbs.namespace.parent[{#NS}]", "Namespace {#NS}: parent", namespace_resource,
            "CHAR", "Namespace pai, quando houver.",
            jsonpath="$.data[?(@.name=='{#NS}')].parent",
        ),
    ]
    rules.append(discovery_rule(
        "Namespace discovery", "proxmox-pbs.namespace.discovery", namespace_resource,
        name_filter("NAMESPACE.FILTER.NAME.MATCHES", "{#NS}"),
        "Descoberta de namespaces no datastore definido pela macro DATASTORE.",
        namespace_protos, [],
    ))

    snapshot_resource = f"/admin/datastore/{datastore}/snapshots?vmid={macro('VMID')}"
    snapshot_protos = [
        prototype(
            "proxmox-pbs.snapshot.size[{#SNAPSHOT}]", "Snapshot {#SNAPSHOT}: size",
            snapshot_resource, "UNSIGNED", "Tamanho do snapshot.",
            jsonpath="$.data[?(@.snapshot=='{#SNAPSHOT}')].size", units="B",
        ),
        prototype(
            "proxmox-pbs.snapshot.time[{#SNAPSHOT}]", "Snapshot {#SNAPSHOT}: backup time",
            snapshot_resource, "UNSIGNED", "Timestamp do snapshot.",
            jsonpath="$.data[?(@.snapshot=='{#SNAPSHOT}')]['backup-time']", units="uptime",
        ),
        prototype(
            "proxmox-pbs.snapshot.verify.state[{#SNAPSHOT}]", "Snapshot {#SNAPSHOT}: verify state",
            snapshot_resource, "CHAR", "Estado de verificacao do snapshot.",
            jsonpath="$.data[?(@.snapshot=='{#SNAPSHOT}')]['verify-state']",
        ),
    ]
    snapshot_triggers = [
        trigger(
            "Proxmox PBS: snapshot {#SNAPSHOT} verification failed",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox-pbs.snapshot.verify.state[{{#SNAPSHOT}}])<>'ok'",
            "A verificacao do snapshot terminou com estado diferente de ok.",
            uid_part="prototype:trigger:snapshot.verify", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Snapshot discovery", "proxmox-pbs.snapshot.discovery", snapshot_resource,
        name_filter("SNAPSHOT.FILTER.NAME.MATCHES", "{#SNAPSHOT}"),
        "Descoberta de snapshots de um vmid no datastore configurado.",
        snapshot_protos, snapshot_triggers,
    ))

    task_resource = "/tasks"
    task_protos = [
        prototype(
            "proxmox-pbs.task.status[{#UPID}]", "Task {#TYPE}: status",
            "/nodes/{#NODE}/tasks/{#UPID}/status", "UNSIGNED",
            "Estado da tarefa. Valor 1 indica tarefa encerrada.",
            jsonpath="$.data.status",
        ),
        prototype(
            "proxmox-pbs.task.exitstatus[{#UPID}]", "Task {#TYPE}: exit status",
            "/nodes/{#NODE}/tasks/{#UPID}/status", "CHAR",
            "Resultado da tarefa. Valor OK indica sucesso.",
            jsonpath="$.data.exitstatus",
        ),
    ]
    task_triggers = [
        trigger(
            "Proxmox PBS: task {#UPID} failed",
            ENABLED + "("
            + f"avg(/{TEMPLATE}/proxmox-pbs.task.status[{{#UPID}}],5m)=1 and "
            + f"last(/{TEMPLATE}/proxmox-pbs.task.exitstatus[{{#UPID}}])<>'OK')",
            "A tarefa foi encerrada com erro.",
            uid_part="prototype:trigger:task.failed", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Task discovery", "proxmox-pbs.task.discovery", task_resource,
        name_filter("TASK.FILTER.NAME.MATCHES", "{#TYPE}"),
        "Descoberta de tarefas recentes via /tasks.",
        task_protos, task_triggers,
    ))

    group_resource = f"/admin/datastore/{datastore}/groups"
    group_protos = [
        prototype(
            "proxmox-pbs.backup.group.last.backup[{#GROUP}]",
            "Backup group {#GROUP}: last backup", group_resource, "UNSIGNED",
            "Timestamp do backup mais recente do grupo.",
            jsonpath="$.data[?(@.group=='{#GROUP}')]['last-backup']", units="uptime",
        ),
        prototype(
            "proxmox-pbs.backup.group.last.verify[{#GROUP}]",
            "Backup group {#GROUP}: last verify", group_resource, "UNSIGNED",
            "Timestamp da ultima verificacao do grupo.",
            jsonpath="$.data[?(@.group=='{#GROUP}')]['last-verify']", units="uptime",
        ),
        prototype(
            "proxmox-pbs.backup.group.verify.state[{#GROUP}]",
            "Backup group {#GROUP}: verify state", group_resource, "CHAR",
            "Estado de verificacao do grupo.",
            jsonpath="$.data[?(@.group=='{#GROUP}')]['verify-state']",
        ),
        prototype(
            "proxmox-pbs.backup.group.snapshots[{#GROUP}]",
            "Backup group {#GROUP}: snapshots", group_resource, "UNSIGNED",
            "Quantidade de snapshots do grupo.",
            jsonpath="$.data[?(@.group=='{#GROUP}')].snapshots", units="count",
        ),
    ]
    group_triggers = [
        trigger(
            "Proxmox PBS: backup group {#GROUP} has no recent backup",
            ENABLED
            + f"now()-last(/{TEMPLATE}/proxmox-pbs.backup.group.last.backup[{{#GROUP}}])>"
            + f"{macro('BACKUP.MAX.AGE.SEC')}",
            "O grupo nao possui backup dentro da janela configurada.",
            uid_part="prototype:trigger:group.recent", dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: backup group {#GROUP} has no backup data",
            ENABLED
            + f"nodata(/{TEMPLATE}/proxmox-pbs.backup.group.last.backup[{{#GROUP}}],"
            + f"{macro('BACKUP.MAX.AGE')})=1",
            "Nao ha dados de backup recentes para o grupo.",
            uid_part="prototype:trigger:group.nodata", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Backup group discovery", "proxmox-pbs.backup.group.discovery", group_resource,
        name_filter("BACKUP.GROUP.FILTER.NAME.MATCHES", "{#GROUP}"),
        "Descoberta de grupos de backup no datastore configurado.",
        group_protos, group_triggers,
    ))

    remote_resource = "/config/remote"
    remote_protos = [
        prototype(
            "proxmox-pbs.remote.host[{#NAME}]", "Remote {#NAME}: host", remote_resource,
            "CHAR", "Host do remote configurado.",
            jsonpath="$.data[?(@.name=='{#NAME}')].host",
        ),
        prototype(
            "proxmox-pbs.remote.port[{#NAME}]", "Remote {#NAME}: port", remote_resource,
            "UNSIGNED", "Porta do remote configurado.",
            jsonpath="$.data[?(@.name=='{#NAME}')].port",
        ),
    ]
    rules.append(discovery_rule(
        "Remote discovery", "proxmox-pbs.remote.discovery", remote_resource,
        name_filter("REMOTE.FILTER.NAME.MATCHES", "{#NAME}"),
        "Descoberta de remotes configurados no PBS.",
        remote_protos, [],
    ))

    sync_resource = "/config/sync"
    sync_protos = [
        prototype(
            "proxmox-pbs.sync.job.last.run[{#ID}]", "Sync job {#ID}: last run", sync_resource,
            "UNSIGNED", "Timestamp da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-run']", units="uptime",
        ),
        prototype(
            "proxmox-pbs.sync.job.last.state[{#ID}]", "Sync job {#ID}: last state", sync_resource,
            "CHAR", "Estado da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-state']",
        ),
        prototype(
            "proxmox-pbs.sync.job.duration[{#ID}]", "Sync job {#ID}: last duration", sync_resource,
            "UNSIGNED", "Duracao da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-duration']", units="uptime",
        ),
    ]
    sync_triggers = [
        trigger(
            "Proxmox PBS: sync job {#ID} failed",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox-pbs.sync.job.last.state[{{#ID}}])<>'ok'",
            "O sync job terminou com estado diferente de ok.",
            uid_part="prototype:trigger:sync.failed", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Sync job discovery", "proxmox-pbs.sync.job.discovery", sync_resource,
        name_filter("SYNC.FILTER.NAME.MATCHES", "{#ID}"),
        "Descoberta de sync jobs via config/sync.",
        sync_protos, sync_triggers,
    ))

    verify_resource = "/config/verify"
    verify_protos = [
        prototype(
            "proxmox-pbs.verify.job.last.run[{#ID}]", "Verify job {#ID}: last run",
            verify_resource, "UNSIGNED", "Timestamp da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-run']", units="uptime",
        ),
        prototype(
            "proxmox-pbs.verify.job.last.state[{#ID}]", "Verify job {#ID}: last state",
            verify_resource, "CHAR", "Estado da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-state']",
        ),
        prototype(
            "proxmox-pbs.verify.job.duration[{#ID}]", "Verify job {#ID}: last duration",
            verify_resource, "UNSIGNED", "Duracao da ultima execucao.",
            jsonpath="$.data[?(@.id=='{#ID}')]['last-duration']", units="uptime",
        ),
    ]
    verify_triggers = [
        trigger(
            "Proxmox PBS: verify job {#ID} failed",
            ENABLED
            + f"last(/{TEMPLATE}/proxmox-pbs.verify.job.last.state[{{#ID}}])<>'ok'",
            "O verify job terminou com estado diferente de ok.",
            uid_part="prototype:trigger:verify.failed", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Verify job discovery", "proxmox-pbs.verify.job.discovery", verify_resource,
        name_filter("VERIFY.FILTER.NAME.MATCHES", "{#ID}"),
        "Descoberta de verify jobs via config/verify.",
        verify_protos, verify_triggers,
    ))

    tape_drive_resource = "/config/tape/drive"
    tape_drive_protos = [
        prototype(
            "proxmox-pbs.tape.drive.model[{#NAME}]", "Tape drive {#NAME}: model",
            tape_drive_resource, "CHAR", "Modelo da unidade de fita.",
            jsonpath="$.data[?(@.name=='{#NAME}')].model",
        ),
        prototype(
            "proxmox-pbs.tape.drive.empty[{#NAME}]", "Tape drive {#NAME}: empty",
            tape_drive_resource, "UNSIGNED", "Indicador de unidade vazia.",
            jsonpath="$.data[?(@.name=='{#NAME}')].empty",
        ),
    ]
    rules.append(discovery_rule(
        "Tape drive discovery", "proxmox-pbs.tape.drive.discovery", tape_drive_resource,
        name_filter("TAPE.DRIVE.FILTER.NAME.MATCHES", "{#NAME}"),
        "Descoberta de unidades de fita via config/tape/drive.",
        tape_drive_protos, [],
    ))

    tape_media_resource = "/config/tape/media"
    tape_media_protos = [
        prototype(
            "proxmox-pbs.tape.media.state[{#LABEL}]", "Tape media {#LABEL}: state",
            tape_media_resource, "CHAR", "Estado da midia de fita.",
            jsonpath="$.data[?(@.label=='{#LABEL}')].state",
        ),
        prototype(
            "proxmox-pbs.tape.media.used[{#LABEL}]", "Tape media {#LABEL}: used",
            tape_media_resource, "UNSIGNED", "Quantidade de uso da midia.",
            jsonpath="$.data[?(@.label=='{#LABEL}')].used", units="B",
        ),
    ]
    rules.append(discovery_rule(
        "Tape media discovery", "proxmox-pbs.tape.media.discovery", tape_media_resource,
        name_filter("TAPE.MEDIA.FILTER.NAME.MATCHES", "{#LABEL}"),
        "Descoberta de midias de fita via config/tape/media.",
        tape_media_protos, [],
    ))

    tape_pool_resource = "/config/tape/pool"
    tape_pool_protos = [
        prototype(
            "proxmox-pbs.tape.pool.retention[{#NAME}]", "Tape pool {#NAME}: retention",
            tape_pool_resource, "UNSIGNED", "Politica de retencao do pool.",
            jsonpath="$.data[?(@.name=='{#NAME}')].retention", units="uptime",
        ),
        prototype(
            "proxmox-pbs.tape.pool.max.growth[{#NAME}]", "Tape pool {#NAME}: max growth",
            tape_pool_resource, "UNSIGNED", "Crescimento maximo do pool.",
            jsonpath="$.data[?(@.name=='{#NAME}')]['max-growth']", units="B",
        ),
    ]
    rules.append(discovery_rule(
        "Tape pool discovery", "proxmox-pbs.tape.pool.discovery", tape_pool_resource,
        name_filter("TAPE.POOL.FILTER.NAME.MATCHES", "{#NAME}"),
        "Descoberta de pools de fita via config/tape/pool.",
        tape_pool_protos, [],
    ))

    node_resource = "/nodes"
    node_protos = [
        prototype(
            "proxmox-pbs.node.cpu[{#NODE}]", "Node {#NODE}: CPU utilization",
            node_resource, "FLOAT", "Uso de CPU do no.",
            jsonpath="$.data[?(@.node=='{#NODE}')].cpu", units="%",
        ),
        prototype(
            "proxmox-pbs.node.status[{#NODE}]", "Node {#NODE}: status",
            node_resource, "CHAR", "Estado do no.",
            jsonpath="$.data[?(@.node=='{#NODE}')].status",
        ),
        prototype(
            "proxmox-pbs.node.uptime[{#NODE}]", "Node {#NODE}: uptime",
            node_resource, "UNSIGNED", "Tempo de atividade do no.",
            jsonpath="$.data[?(@.node=='{#NODE}')].uptime", units="uptime",
        ),
    ]
    node_triggers = [
        trigger(
            "Proxmox PBS: node {#NODE} high CPU utilization",
            ENABLED + f"avg(/{TEMPLATE}/proxmox-pbs.node.cpu[{{#NODE}}],5m)>{macro('CPU.HIGH')}",
            "Media de CPU do no acima do limite configurado.",
            uid_part="prototype:trigger:pbs.node.cpu", dependencies=dep,
        ),
        trigger(
            "Proxmox PBS: node {#NODE} not online",
            ENABLED + f"last(/{TEMPLATE}/proxmox-pbs.node.status[{{#NODE}}])<>'online'",
            "O no nao esta online.",
            uid_part="prototype:trigger:pbs.node.status", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Node discovery", "proxmox-pbs.node.discovery", node_resource,
        name_filter("NODE.FILTER.NAME.MATCHES", "{#NODE}"),
        "Descoberta de nos via /nodes.", node_protos, node_triggers,
    ))

    disk_resource = f"/nodes/{macro('DISK.NODE')}/disks/list"
    disk_protos = [
        prototype(
            "proxmox-pbs.disk.size[{#DEV}]", "Disk {#DEV}: size", disk_resource,
            "UNSIGNED", "Tamanho do disco informado pelo no.",
            jsonpath="$.data[?(@.dev=='{#DEV}')].size", units="B",
        ),
        prototype(
            "proxmox-pbs.disk.health[{#DEV}]", "Disk {#DEV}: health", disk_resource,
            "CHAR", "Saude do disco informada pelo no.",
            jsonpath="$.data[?(@.dev=='{#DEV}')].health",
        ),
        prototype(
            "proxmox-pbs.disk.type[{#DEV}]", "Disk {#DEV}: type", disk_resource,
            "CHAR", "Tipo de disco informado pelo no.",
            jsonpath="$.data[?(@.dev=='{#DEV}')].type",
        ),
    ]
    disk_triggers = [
        trigger(
            "Proxmox PBS: disk {#DEV} health is not OK",
            ENABLED + f"last(/{TEMPLATE}/proxmox-pbs.disk.health[{{#DEV}}])<>'OK'",
            "O disco nao informou saude OK.",
            uid_part="prototype:trigger:pbs.disk.health", dependencies=dep,
        ),
    ]
    rules.append(discovery_rule(
        "Disk discovery", "proxmox-pbs.disk.discovery", disk_resource,
        name_filter("DISK.FILTER.NAME.MATCHES", "{#DEV}"),
        "Descoberta de discos no no definido por DISK.NODE.",
        disk_protos, disk_triggers,
    ))

    interface_resource = f"/nodes/{macro('NET.NODE')}/network"
    interface_protos = [
        prototype(
            "proxmox-pbs.interface.address[{#IFACE}]", "Interface {#IFACE}: address",
            interface_resource, "CHAR", "Endereco da interface.",
            jsonpath="$.data[?(@.iface=='{#IFACE}')].cidr",
        ),
        prototype(
            "proxmox-pbs.interface.type[{#IFACE}]", "Interface {#IFACE}: type",
            interface_resource, "CHAR", "Tipo da interface.",
            jsonpath="$.data[?(@.iface=='{#IFACE}')].type",
        ),
    ]
    rules.append(discovery_rule(
        "Interface discovery", "proxmox-pbs.interface.discovery", interface_resource,
        name_filter("INTERFACE.FILTER.NAME.MATCHES", "{#IFACE}"),
        "Descoberta de interfaces no no definido por NET.NODE.",
        interface_protos, [],
    ))

    return rules


# --- Macros -------------------------------------------------------------------


def build_macros() -> list[dict]:
    definitions = [
        ("HOST.STATUS", "1", "Habilita os triggers do template. Use 0 para silenciar."),
        ("HOST", "127.0.0.1", "Host ou IP da API do Proxmox Backup Server."),
        ("PORT", "8007", "Porta HTTPS da API do PBS."),
        ("SCHEME", "https", "Esquema da URL da API."),
        ("TOKEN", "", "Token de API no formato tokenid=segredo. Defina como macro secreta no host."),
        ("TIMEOUT", "10s", "Timeout de cada item HTTP Agent e de cada LLD."),
        ("LLD.DELAY", "1h", "Intervalo de execucao das regras de descoberta."),
        ("CPU.HIGH", "85", "Limite de utilizacao de CPU em percentual."),
        ("MEMORY.HIGH", "85", "Limite de utilizacao de memoria em percentual."),
        ("STORAGE.HIGH", "90", "Limite de uso de datastore em percentual."),
        ("DISK.HIGH", "90", "Limite de uso de disco em percentual."),
        ("BACKUP.MAX.AGE", "48h", "Janela maxima sem backup antes de alertar."),
        ("BACKUP.MAX.AGE.SEC", "172800", "Janela maxima sem backup em segundos."),
        ("TASK.FAILURE.WINDOW", "15m", "Janela de analise de tarefas falhas."),
        ("DATASTORE", "backup", "Datastore usado por LLDs de namespace, snapshot e grupo de backup."),
        ("VMID", "100", "VMID usado pela LLD de snapshots."),
        ("DISK.NODE", "pbs", "No usado pela LLD de discos."),
        ("NET.NODE", "pbs", "No usado pela LLD de interfaces."),
    ]
    filter_macros = [
        ("DATASTORE", "Inclui datastores por nome."),
        ("NAMESPACE", "Inclui namespaces por nome."),
        ("SNAPSHOT", "Inclui snapshots por nome."),
        ("TASK", "Inclui tarefas por tipo."),
        ("BACKUP.GROUP", "Inclui grupos de backup por nome."),
        ("REMOTE", "Inclui remotes por nome."),
        ("SYNC", "Inclui sync jobs por id."),
        ("VERIFY", "Inclui verify jobs por id."),
        ("TAPE.DRIVE", "Inclui unidades de fita por nome."),
        ("TAPE.MEDIA", "Inclui midias de fita por rotulo."),
        ("TAPE.POOL", "Inclui pools de fita por nome."),
        ("NODE", "Inclui nos por nome."),
        ("DISK", "Inclui discos por dispositivo."),
        ("INTERFACE", "Inclui interfaces por nome."),
    ]
    for name, description in filter_macros:
        definitions.append((f"{name}.FILTER.NAME.MATCHES", ".*", description))
        definitions.append((f"{name}.FILTER.NAME.NOT_MATCHES", "^$", "Exclui objetos da LLD por nome."))
    definitions.extend([
        ("CHANNEL.NATIVE", "1", "Flag do canal nativo HTTP Agent. Use 0 para desativar os triggers nativos."),
        ("CHANNEL.OTEX.HTTP", "0", "Flag do canal opcional otex_http. O YAML nao exige esse canal."),
        ("API.URL", "", "Endpoint HTTP/JSON OTEX opcional. Vazio por padrao."),
    ])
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
                "name": "Proxmox Backup Server by native API and OTEX",
                "description": (
                    "Observabilidade do Proxmox Backup Server via API REST nativa com HTTP Agent "
                    "e JSONPath. Gerado por tools/generate_zt_backup_proxmox_pbs.py; "
                    "nao editar UUIDs manualmente."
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
    output = Path(__file__).resolve().parents[1] / "templates" / "backup" / f"{TEMPLATE}.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    content = generate_yaml()
    output.write_text(content, encoding="utf-8")
    print(f"generated {output} ({len(content.splitlines())} lines)")


if __name__ == "__main__":
    main()
