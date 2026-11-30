#!/usr/bin/env python3
"""Gera o template ZT zt-ct-podman no formato zabbix_export 8.0.

UUIDs são determinísticos (uuid5) para que regerações não criem objetos novos
no Zabbix. Este script não altera arquivos fora do repositório ZT.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zbx8_compat import normalize_export

TEMPLATE = "zt-ct-podman"
NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
GROUP = "ztg-container/podman"
BASE = "http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod"


def uid(part: str) -> str:
    # Determinístico, mas com formato UUIDv4 como exige o importador do Zabbix.
    value = list(uuid.uuid5(NAMESPACE, f"{TEMPLATE}:{part}").hex)
    value[12] = "4"
    value[16] = format((int(value[16], 16) & 3) | 8, "x")
    return "".join(value)


def literal_representer(dumper: yaml.SafeDumper, value: str):
    if "\n" in value:
        return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", value)


yaml.SafeDumper.add_representer(str, literal_representer)
# Evita âncoras/aliases (ex.: &id002) no YAML exportado para o Zabbix.
yaml.SafeDumper.ignore_aliases = lambda self, data: True


JS_HELPERS = r"""
function g(o, p, d) {
  var parts = p.split('.'), x = o;
  for (var i = 0; i < parts.length; i++) {
    if (x === null || typeof x !== 'object' || typeof x[parts[i]] === 'undefined') {
      return d;
    }
    x = x[parts[i]];
  }
  return x;
}
function arr(v) {
  if (v === null || typeof v === 'undefined') { return []; }
  return v;
}
function join(v) {
  var a = arr(v), out = [];
  for (var i = 0; i < a.length; i++) { out.push(String(a[i])); }
  return out.join(',');
}
""".strip()

CONTAINERS_JS = JS_HELPERS + r"""

var output = {data: {containers: []}, error: ''};
try {
  var list = JSON.parse(value);
  if (list && list.error) { output.error = String(list.error); return JSON.stringify(output); }
  for (var i = 0; i < list.length; i++) {
    var c = list[i], ports = arr(g(c, 'Ports', [])), port_strings = [];
    for (var j = 0; j < ports.length; j++) {
      var p = ports[j];
      port_strings.push(g(p, 'protocol', 'tcp') + ':' + g(p, 'host_port', '') + '->' + g(p, 'container_port', ''));
    }
    output.data.containers.push({
      id: String(g(c, 'Id', '')),
      name: String(g(c, 'Names.0', g(c, 'Id', ''))),
      image: String(g(c, 'Image', '')),
      image_id: String(g(c, 'ImageID', '')),
      state: String(g(c, 'State', 'unknown')),
      pod: String(g(c, 'PodName', '')),
      pod_id: String(g(c, 'Pod', '')),
      restarts: g(c, 'Restarts', 0),
      created: String(g(c, 'Created', '')),
      started_at: g(c, 'StartedAt', 0),
      exited: g(c, 'Exited', false),
      exit_code: g(c, 'ExitCode', 0),
      is_infra: g(c, 'IsInfra', false),
      networks: join(g(c, 'Networks', [])),
      mounts: join(g(c, 'Mounts', [])),
      ports: port_strings.join(',')
    });
  }
}
catch (error) {
  output.error = String(error);
  Zabbix.log(3, '[ zt-ct-podman ] containers: ' + output.error);
}
return JSON.stringify(output);
"""

PODS_JS = JS_HELPERS + r"""

var output = {data: {pods: []}, error: ''};
try {
  var list = JSON.parse(value);
  if (list && list.error) { output.error = String(list.error); return JSON.stringify(output); }
  for (var i = 0; i < list.length; i++) {
    var p = list[i], containers = arr(g(p, 'Containers', [])), ids = [], names = [], restarts = 0;
    for (var j = 0; j < containers.length; j++) {
      var c = containers[j];
      if (g(c, 'IsInfra', false) === true || String(g(c, 'Names', '')).indexOf('-infra') > -1) {
        continue;
      }
      ids.push(String(g(c, 'Id', '')));
      names.push(String(g(c, 'Names', '')));
      restarts += Number(g(c, 'RestartCount', 0));
    }
    output.data.pods.push({
      id: String(g(p, 'Id', '')),
      name: String(g(p, 'Name', '')),
      status: String(g(p, 'Status', 'unknown')),
      namespace: String(g(p, 'Namespace', '')),
      networks: join(g(p, 'Networks', [])),
      containers: ids.length,
      restart_total: restarts,
      container_ids: ids.join(','),
      container_names: names.join(',')
    });
  }
}
catch (error) {
  output.error = String(error);
  Zabbix.log(3, '[ zt-ct-podman ] pods: ' + output.error);
}
return JSON.stringify(output);
"""

STATS_JS = JS_HELPERS + r"""

var output = {data: {stats: []}, error: ''};
try {
  var response = JSON.parse(value);
  if (response && response.error) { output.error = String(response.error); return JSON.stringify(output); }
  output.data.stats = arr(g(response, 'Stats', []));
}
catch (error) {
  output.error = String(error);
  Zabbix.log(3, '[ zt-ct-podman ] stats: ' + output.error);
}
return JSON.stringify(output);
"""

INFO_JS = JS_HELPERS + r"""

var output = {data: {info: {}}, error: ''};
try {
  var info = JSON.parse(value);
  if (info && info.error) { output.error = String(info.error); return JSON.stringify(output); }
  info.memUse = Number(g(info, 'host.memTotal', 0)) - Number(g(info, 'host.memFree', 0));
  info.swapUse = Number(g(info, 'host.swapTotal', 0)) - Number(g(info, 'host.swapFree', 0));
  output.data.info = info;
}
catch (error) {
  output.error = String(error);
  Zabbix.log(3, '[ zt-ct-podman ] info: ' + output.error);
}
return JSON.stringify(output);
"""

INSPECT_JS = JS_HELPERS + r"""

var output = {data: {}, error: ''};
try {
  var data = JSON.parse(value);
  if (data && data.error) { output.error = String(data.error); return JSON.stringify(output); }
  var mounts = arr(g(data, 'Mounts', [])), mount_list = [];
  for (var i = 0; i < mounts.length; i++) {
    var m = mounts[i];
    mount_list.push({
      destination: String(g(m, 'Destination', '')),
      source: String(g(m, 'Source', '')),
      type: String(g(m, 'Type', '')),
      rw: g(m, 'RW', false) ? 1 : 0,
      mode: String(g(m, 'Mode', '')),
      propagation: String(g(m, 'Propagation', '')),
      options: join(g(m, 'Options', []))
    });
  }
  var pm = g(data, 'NetworkSettings.Ports', {}), port_strings = [];
  for (var key in pm) {
    if (pm.hasOwnProperty(key)) {
      var binds = arr(pm[key]);
      for (var j = 0; j < binds.length; j++) {
        port_strings.push(key + '->' + String(g(binds[j], 'HostIp', '')) + ':' + String(g(binds[j], 'HostPort', '')));
      }
    }
  }
  output.data = {
    name: String(g(data, 'Name', '')),
    image: String(g(data, 'Config.Image', '')),
    state: String(g(data, 'State.Status', '')),
    health: String(g(data, 'State.Health.Status', '')),
    health_failing: g(data, 'State.Health.FailingStreak', 0),
    runtime: String(g(data, 'HostConfig.Runtime', '')),
    restart_policy: String(g(data, 'HostConfig.RestartPolicy.Name', '')),
    created: String(g(data, 'Created', '')),
    started: String(g(data, 'State.StartedAt', '')),
    finished: String(g(data, 'State.FinishedAt', '')),
    ports: port_strings.join(','),
    mounts: mount_list
  };
}
catch (error) {
  output.error = String(error);
  Zabbix.log(3, '[ zt-ct-podman ] inspect: ' + output.error);
}
return JSON.stringify(output);
"""

HEALTH_JS = r"""
var map = {healthy: 1, starting: 2, unhealthy: 0, none: 3};
if (value === 'healthy') { return 1; }
if (value === 'starting') { return 2; }
if (value === 'unhealthy') { return 0; }
return 3;
"""

POD_STATUS_JS = r"""
var v = String(value).toLowerCase();
if (v === 'running') { return 1; }
if (v === 'created') { return 2; }
if (v === 'degraded') { return 3; }
if (v === 'stopped' || v === 'exited') { return 4; }
if (v === 'removing') { return 5; }
return 0;
"""


def tags(component: str, **extra: str) -> list[dict[str, str]]:
    out = [{"tag": "component", "value": component}]
    for key, value in extra.items():
        out.append({"tag": key, "value": value})
    return out


def container_tags(component: str) -> list[dict[str, str]]:
    return tags(
        component,
        container="{#CONTAINER.NAME}",
        image="{#CONTAINER.IMAGE}",
        pod="{#CONTAINER.POD}",
        podman="container",
    )


def preprocessing_jsonpath(path: str, *, discard: bool = True, custom: str | None = None,
                           extra: list[dict] | None = None) -> list[dict]:
    step: dict = {"type": "JSONPATH", "parameters": [path]}
    if custom is not None:
        step["error_handler"] = "CUSTOM_VALUE"
        step["error_handler_params"] = custom
    elif discard:
        step["error_handler"] = "DISCARD_VALUE"
    steps = [step]
    if extra:
        steps.extend(extra)
    return steps


HEARTBEAT_12H = {"type": "DISCARD_UNCHANGED_HEARTBEAT", "parameters": ["12h"]}
HEARTBEAT_10M = {"type": "DISCARD_UNCHANGED_HEARTBEAT", "parameters": ["10m"]}


def raw_item(key: str, name: str, endpoint: str, script: str | None = None, uid_part: str | None = None) -> dict:
    steps = [{
        "type": "CHECK_NOT_SUPPORTED",
        "parameters": ["-1"],
        "error_handler": "CUSTOM_VALUE",
        "error_handler_params": '{"error":"Podman API unreachable","data":null}',
    }, {
        "type": "REGEX",
        "parameters": ["^([\\s\\S]*?)\\r?\\n\\r?\\n([\\s\\S]*)$", "\\2"],
        "error_handler": "CUSTOM_VALUE",
        "error_handler_params": '{"error":"Podman API unreachable","data":null}',
    }]
    if script:
        steps.append({"type": "JAVASCRIPT", "parameters": [script]})
    return {
        "uuid": uid(uid_part or f"item:{key}"),
        "name": name,
        "type": "ZABBIX_ACTIVE",
        "key": key,
        "history": "0",
        "value_type": "JSON",
        "description": f"Raw data from Podman API: {endpoint}.",
        "preprocessing": steps,
        "tags": tags("raw"),
    }


def dependent(key: str, name: str, master: str, path: str, *, value_type: str = "FLOAT",
              units: str | None = None, description: str = "", extra: list[dict] | None = None,
              item_tags: list[dict] | None = None, custom: str | None = None,
              triggers: list[dict] | None = None, history: str | None = None) -> dict:
    item = {
        "uuid": uid(f"item:{key}"),
        "name": name,
        "type": "DEPENDENT",
        "key": key,
        "value_type": value_type,
        "description": description,
        "preprocessing": preprocessing_jsonpath(path, custom=custom, extra=extra),
        "master_item": {"key": master},
        "tags": item_tags or tags("podman"),
    }
    if units:
        item["units"] = units
    if history:
        item["history"] = history
    if triggers:
        item["triggers"] = triggers
    return item


def trigger(name: str, expression: str, priority: str = "WARNING", description: str = "",
            opdata: str | None = None, dependencies: list[dict] | None = None) -> dict:
    out = {
        "uuid": uid(f"trigger:{name}:{expression}"),
        "expression": expression,
        "name": name,
        "priority": priority,
        "description": description,
        "tags": [{"tag": "scope", "value": "notice"}],
    }
    if opdata:
        out["opdata"] = opdata
    if dependencies:
        out["dependencies"] = dependencies
    return out


API_ERROR_EXPR = 'last(/zt-ct-podman/zt.podman.api.error)<>""'
API_ERROR_DEP = [{
    "name": "ZT Podman: API data collection failure",
    "expression": API_ERROR_EXPR,
}]


def build() -> dict:
    info = f"{BASE}/info"
    containers = f"{BASE}/containers/json?all=true"
    stats = f"{BASE}/containers/stats?stream=false"
    pods = f"{BASE}/pods/json"
    df = f"{BASE}/system/df"
    info_key = f"web.page.get[{info}]"
    containers_key = f"web.page.get[{containers}]"
    stats_key = f"web.page.get[{stats}]"
    pods_key = f"web.page.get[{pods}]"
    df_key = f"web.page.get[{df}]"

    items = [
        raw_item(info_key, "Get data [Info]", info, INFO_JS, uid_part="item:master:info"),
        raw_item(containers_key, "Get data [Containers]", containers, CONTAINERS_JS, uid_part="item:master:containers"),
        raw_item(stats_key, "Get data [Stats]", stats, STATS_JS, uid_part="item:master:stats"),
        raw_item(pods_key, "Get data [Pods]", pods, PODS_JS, uid_part="item:master:pods"),
        raw_item(df_key, "Get data [Disk usage]", df, uid_part="item:master:df"),
    ]

    items.append(dependent(
        "zt.podman.api.error", "API data collection error", containers_key, "$.error",
        value_type="CHAR", description="Non-empty when the Podman API response could not be parsed.",
        extra=[HEARTBEAT_12H], item_tags=tags("system"),
        triggers=[trigger(
            "ZT Podman: API data collection failure",
            API_ERROR_EXPR,
            "HIGH", "Podman API is unreachable or returned an unexpected payload.",
        )],
    ))

    host_fields = [
        ("zt.podman.host.version", "Podman version", "$.data.info.version.Version", "CHAR", None),
        ("zt.podman.host.api.version", "Podman API version", "$.data.info.version.APIVersion", "CHAR", None),
        ("zt.podman.host.os.arch", "Podman host architecture", "$.data.info.version.OsArch", "CHAR", None),
        ("zt.podman.host.cpu.cores", "Podman host CPU cores", "$.data.info.host.cpus", "UNSIGNED", "cores"),
        ("zt.podman.host.cpu.util.idle", "Podman host idle CPU", "$.data.info.host.cpuUtilization.idlePercent", "FLOAT", "%"),
        ("zt.podman.host.memory.total", "Podman host total memory", "$.data.info.host.memTotal", "UNSIGNED", "B"),
        ("zt.podman.host.memory.free", "Podman host free memory", "$.data.info.host.memFree", "UNSIGNED", "B"),
        ("zt.podman.host.memory.used", "Podman host used memory", "$.data.info.memUse", "UNSIGNED", "B"),
        ("zt.podman.host.swap.total", "Podman host total swap", "$.data.info.host.swapTotal", "UNSIGNED", "B"),
        ("zt.podman.host.swap.free", "Podman host free swap", "$.data.info.host.swapFree", "UNSIGNED", "B"),
        ("zt.podman.host.swap.used", "Podman host used swap", "$.data.info.swapUse", "UNSIGNED", "B"),
        ("zt.podman.containers.total", "Containers total", "$.data.info.store.containerStore.number", "UNSIGNED", None),
        ("zt.podman.containers.running", "Containers running", "$.data.info.store.containerStore.running", "UNSIGNED", None),
        ("zt.podman.containers.stopped", "Containers stopped", "$.data.info.store.containerStore.stopped", "UNSIGNED", None),
        ("zt.podman.containers.paused", "Containers paused", "$.data.info.store.containerStore.paused", "UNSIGNED", None),
        ("zt.podman.images.total", "Images total", "$.data.info.store.imageStore.number", "UNSIGNED", None),
    ]
    for key, name, path, value_type, units in host_fields:
        trs = None
        if key == "zt.podman.host.version":
            trs = [trigger(
                "ZT Podman: version changed", "change(/zt-ct-podman/zt.podman.host.version)<>0", "INFO",
                "Podman version changed.", "Podman version: {ITEM.LASTVALUE}",
            )]
        if key == "zt.podman.host.cpu.util.idle":
            trs = [trigger(
                "ZT Podman: host CPU utilization high",
                "min(/zt-ct-podman/zt.podman.host.cpu.util.idle,5m)>(100-{$ZT_CT_PODMAN.HOST.CPU.HIGH})",
                "WARNING", "Host CPU utilization is above the configured threshold.",
                "Idle CPU: {ITEM.LASTVALUE}%",
            )]
        if key == "zt.podman.host.memory.free":
            trs = [trigger(
                "ZT Podman: host memory utilization high",
                "min(/zt-ct-podman/zt.podman.host.memory.free,5m)/(last(/zt-ct-podman/zt.podman.host.memory.total)+(last(/zt-ct-podman/zt.podman.host.memory.total)=0))*100*(last(/zt-ct-podman/zt.podman.host.memory.total)>0)>{$ZT_CT_PODMAN.HOST.MEMORY.HIGH}",
                "WARNING", "Host memory utilization is above the configured threshold.",
            )]
        items.append(dependent(
            key, name, info_key, path, value_type=value_type, units=units,
            description=name, extra=[HEARTBEAT_12H], item_tags=tags("host"), triggers=trs,
        ))

    items.append(dependent(
        "zt.podman.images.size", "Images size", df_key, "$.ImagesSize",
        value_type="UNSIGNED", units="B", description="Total size of local images in bytes.",
        extra=[HEARTBEAT_12H], item_tags=tags("storage"),
    ))

    # --- Container discovery -------------------------------------------------
    container_lld_items = []

    inspect_endpoint = f"{BASE}/containers/{{#CONTAINER.NAME}}/json"
    inspect_key = f"web.page.get[{inspect_endpoint}]"
    inspect_master = raw_item(inspect_key, "Container [{#CONTAINER.NAME}]: Get inspect data",
                              inspect_endpoint, INSPECT_JS, uid_part="item:container:inspect")
    inspect_master["tags"] = container_tags("raw")
    container_lld_items.append(inspect_master)

    meta_fields = [
        ("zt.podman.container.state[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: State",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].state.first()", "CHAR", None),
        ("zt.podman.container.image[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Image",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].image.first()", "CHAR", None),
        ("zt.podman.container.image_id[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Image ID",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].image_id.first()", "CHAR", None),
        ("zt.podman.container.pod[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Pod",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].pod.first()", "CHAR", None),
        ("zt.podman.container.pod_id[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Pod ID",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].pod_id.first()", "CHAR", None),
        ("zt.podman.container.restarts[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Restarts",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].restarts.first()", "UNSIGNED", "count"),
        ("zt.podman.container.exit_code[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Last exit code",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].exit_code.first()", "UNSIGNED", None),
        ("zt.podman.container.created[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Created",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].created.first()", "CHAR", None),
        ("zt.podman.container.ports[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Published ports",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].ports.first()", "CHAR", None),
        ("zt.podman.container.infra[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Infra container",
         "$.data.containers[?(@.id=='{#CONTAINER.ID}')].is_infra.first()", "UNSIGNED", None),
    ]
    for key, name, path, value_type, units in meta_fields:
        trs = None
        custom = None
        extra = [HEARTBEAT_12H]
        if key.endswith(".state[{#CONTAINER.ID}]"):
            custom = "unknown"
            trs = [trigger(
                "ZT Podman: Container [{#CONTAINER.NAME}]: not in normal state",
                "last(/zt-ct-podman/zt.podman.container.state[{#CONTAINER.ID}])<>{$ZT_CT_PODMAN.CONTAINER.NORMAL_STATE:\"{#CONTAINER.NAME}\"}",
                "WARNING", "Container state differs from the configured normal state.",
                "State: {ITEM.LASTVALUE}", API_ERROR_DEP,
            )]
        if key.endswith(".restarts[{#CONTAINER.ID}]"):
            trs = [trigger(
                "ZT Podman: Container [{#CONTAINER.NAME}]: restarted",
                "change(/zt-ct-podman/zt.podman.container.restarts[{#CONTAINER.ID}])>0 and {$ZT_CT_PODMAN.CONTAINER.RESTART.ALERT:\"{#CONTAINER.NAME}\"}=1",
                "WARNING", "Container restart counter increased.", "Restarts: {ITEM.LASTVALUE}", API_ERROR_DEP,
            )]
        container_lld_items.append(dependent(
            key, name, containers_key, path, value_type=value_type, units=units,
            description=name, extra=extra, item_tags=container_tags("system"), custom=custom, triggers=trs,
        ))

    stat_fields = [
        ("zt.podman.container.cpu.util[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: CPU utilization",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].AvgCPU.first()", "FLOAT", "%"),
        ("zt.podman.container.memory.used[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Memory used",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].MemUsage.first()", "UNSIGNED", "B"),
        ("zt.podman.container.memory.limit[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Memory limit",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].MemLimit.first()", "UNSIGNED", "B"),
        ("zt.podman.container.memory.util[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Memory utilization",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].MemPerc.first()", "FLOAT", "%"),
        ("zt.podman.container.processes[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Processes",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].PIDs.first()", "UNSIGNED", None),
        ("zt.podman.container.uptime[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Uptime",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].UpTime.first()", "FLOAT", "s"),
        ("zt.podman.container.block.in[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Block input",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].BlockInput.first()", "UNSIGNED", "B"),
        ("zt.podman.container.block.out[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Block output",
         "$.data.stats[?(@.ContainerID=='{#CONTAINER.ID}')].BlockOutput.first()", "UNSIGNED", "B"),
    ]
    for key, name, path, value_type, units in stat_fields:
        trs = None
        extra = [HEARTBEAT_10M]
        if key.endswith(".cpu.util[{#CONTAINER.ID}]"):
            trs = [trigger(
                "ZT Podman: Container [{#CONTAINER.NAME}]: high CPU",
                "min(/zt-ct-podman/zt.podman.container.cpu.util[{#CONTAINER.ID}],5m)>{$ZT_CT_PODMAN.CONTAINER.CPU.HIGH:\"{#CONTAINER.NAME}\"}",
                "WARNING", "Average CPU utilization is above the configured threshold.",
                "CPU: {ITEM.LASTVALUE}%", API_ERROR_DEP,
            )]
        if key.endswith(".memory.util[{#CONTAINER.ID}]"):
            trs = [trigger(
                "ZT Podman: Container [{#CONTAINER.NAME}]: high memory",
                "min(/zt-ct-podman/zt.podman.container.memory.util[{#CONTAINER.ID}],5m)>{$ZT_CT_PODMAN.CONTAINER.MEMORY.HIGH:\"{#CONTAINER.NAME}\"}",
                "WARNING", "Memory utilization is above the configured threshold.",
                "Memory: {ITEM.LASTVALUE}%", API_ERROR_DEP,
            )]
        if key.endswith(".uptime[{#CONTAINER.ID}]"):
            extra = [{"type": "MULTIPLIER", "parameters": ["1.0E-9"]}, HEARTBEAT_10M]
        container_lld_items.append(dependent(
            key, name, stats_key, path, value_type=value_type, units=units,
            description=name, extra=extra, item_tags=container_tags("cpu" if "cpu" in key else "memory" if "memory" in key else "resource"),
            triggers=trs,
        ))

    inspect_fields = [
        ("zt.podman.container.health[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Health status code",
         "$.data.health", "UNSIGNED", None,
         [{"type": "JAVASCRIPT", "parameters": [HEALTH_JS]}, HEARTBEAT_12H]),
        ("zt.podman.container.health.status[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Health status",
         "$.data.health", "CHAR", None, [HEARTBEAT_12H]),
        ("zt.podman.container.health.failing[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Health failing streak",
         "$.data.health_failing", "UNSIGNED", "count", [HEARTBEAT_12H]),
        ("zt.podman.container.runtime[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Runtime",
         "$.data.runtime", "CHAR", None, [HEARTBEAT_12H]),
        ("zt.podman.container.restart_policy[{#CONTAINER.ID}]", "Container [{#CONTAINER.NAME}]: Restart policy",
         "$.data.restart_policy", "CHAR", None, [HEARTBEAT_12H]),
    ]
    for key, name, path, value_type, units, extra in inspect_fields:
        trs = None
        if key.endswith(".health[{#CONTAINER.ID}]"):
            trs = [
                trigger(
                    "ZT Podman: Container [{#CONTAINER.NAME}]: unhealthy",
                    "last(/zt-ct-podman/zt.podman.container.health[{#CONTAINER.ID}])=0",
                    "HIGH", "Container healthcheck reports unhealthy.",
                    dependencies=API_ERROR_DEP,
                ),
                trigger(
                    "ZT Podman: Container [{#CONTAINER.NAME}]: healthcheck starting",
                    "last(/zt-ct-podman/zt.podman.container.health[{#CONTAINER.ID}])=2 and {$ZT_CT_PODMAN.CONTAINER.HEALTH.ALERT_ON_STARTING:\"{#CONTAINER.NAME}\"}=1",
                    "INFO", "Container healthcheck is in starting state.",
                    dependencies=API_ERROR_DEP,
                ),
            ]
        container_lld_items.append(dependent(
            key, name, inspect_key, path, value_type=value_type, units=units,
            description=name, extra=extra, item_tags=container_tags("health"), triggers=trs,
        ))

    container_lld_items.append(dependent(
        "zt.podman.container.inspect.error[{#CONTAINER.ID}]",
        "Container [{#CONTAINER.NAME}]: Inspect error", inspect_key, "$.error",
        value_type="CHAR", description="Non-empty when container inspect data could not be parsed.",
        extra=[HEARTBEAT_12H], item_tags=container_tags("system"),
        triggers=[trigger(
            "ZT Podman: Container [{#CONTAINER.NAME}]: inspect failure",
            'last(/zt-ct-podman/zt.podman.container.inspect.error[{#CONTAINER.ID}])<>""',
            "HIGH", "Container inspect request failed.", dependencies=API_ERROR_DEP,
        )],
    ))

    containers_lld = {
        "uuid": uid("lld:containers"),
        "name": "Container discovery",
        "type": "DEPENDENT",
        "key": "zt.podman.containers.discovery",
        "filter": {
            "evaltype": "AND",
            "conditions": [
                {"macro": "{#CONTAINER.NAME}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.NAME.MATCHES}"},
                {"macro": "{#CONTAINER.NAME}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.NAME.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
                {"macro": "{#CONTAINER.IMAGE}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.IMAGE.MATCHES}"},
                {"macro": "{#CONTAINER.IMAGE}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.IMAGE.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
                {"macro": "{#CONTAINER.STATE}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.STATE.MATCHES}"},
                {"macro": "{#CONTAINER.STATE}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.STATE.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
                {"macro": "{#CONTAINER.POD}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.POD.MATCHES}"},
                {"macro": "{#CONTAINER.POD}", "value": "{$ZT_CT_PODMAN.CONTAINER.FILTER.POD.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
            ],
        },
        "description": "Discovery of all Podman containers, including stopped containers.",
        "item_prototypes": container_lld_items,
        "master_item": {"key": containers_key},
        "lld_macro_paths": [
            {"lld_macro": "{#CONTAINER.ID}", "path": "$.id"},
            {"lld_macro": "{#CONTAINER.NAME}", "path": "$.name"},
            {"lld_macro": "{#CONTAINER.IMAGE}", "path": "$.image"},
            {"lld_macro": "{#CONTAINER.STATE}", "path": "$.state"},
            {"lld_macro": "{#CONTAINER.POD}", "path": "$.pod"},
            {"lld_macro": "{#CONTAINER.PODID}", "path": "$.pod_id"},
        ],
        "preprocessing": preprocessing_jsonpath("$.data.containers", custom="[]"),
    }

    # --- Network interfaces --------------------------------------------------
    network_items = []
    net_fields = [
        ("rx_bytes", "received bytes", "RxBytes", "B"),
        ("tx_bytes", "transmitted bytes", "TxBytes", "B"),
        ("rx_packets", "received packets", "RxPackets", "packets"),
        ("tx_packets", "transmitted packets", "TxPackets", "packets"),
        ("rx_errors", "receive errors", "RxErrors", "errors"),
        ("tx_errors", "transmit errors", "TxErrors", "errors"),
        ("rx_dropped", "dropped incoming packets", "RxDropped", "packets"),
        ("tx_dropped", "dropped outgoing packets", "TxDropped", "packets"),
    ]
    for suffix, label, field, units in net_fields:
        key = f"zt.podman.container.network.{suffix}[{{#CONTAINER.ID}},{{#NETWORK.INTERFACE}}]"
        trs = None
        if suffix in ("rx_errors", "tx_errors"):
            trs = [trigger(
                "ZT Podman: Container [{#CONTAINER.NAME}]: interface [{#NETWORK.INTERFACE}] errors",
                f"change(/zt-ct-podman/zt.podman.container.network.{suffix}[{{#CONTAINER.ID}},{{#NETWORK.INTERFACE}}])>0",
                "WARNING", "Network error counter changed.", dependencies=API_ERROR_DEP,
            )]
        network_items.append(dependent(
            key, f"Container [{{#CONTAINER.NAME}}]: Interface [{{#NETWORK.INTERFACE}}] {label}",
            stats_key,
            f'$.data.stats[?(@.ContainerID=="{{#CONTAINER.ID}}")].Network["{{#NETWORK.INTERFACE}}"].{field}.first()',
            value_type="UNSIGNED", units=units, description=f"Container interface {label}.",
            extra=[HEARTBEAT_10M],
            item_tags=tags("network", container="{#CONTAINER.NAME}", interface="{#NETWORK.INTERFACE}"),
            triggers=trs,
        ))

    for suffix, label, field in (("rx_bps", "input rate", "RxBytes"), ("tx_bps", "output rate", "TxBytes")):
        key = f"zt.podman.container.network.{suffix}[{{#CONTAINER.ID}},{{#NETWORK.INTERFACE}}]"
        network_items.append(dependent(
            key, f"Container [{{#CONTAINER.NAME}}]: Interface [{{#NETWORK.INTERFACE}}] {label}",
            stats_key,
            f'$.data.stats[?(@.ContainerID=="{{#CONTAINER.ID}}")].Network["{{#NETWORK.INTERFACE}}"].{field}.first()',
            value_type="FLOAT", units="bps", description=f"Container interface {label} in bits per second.",
            extra=[{"type": "CHANGE_PER_SECOND"}, {"type": "MULTIPLIER", "parameters": ["8"]}, HEARTBEAT_10M],
            item_tags=tags("network", container="{#CONTAINER.NAME}", interface="{#NETWORK.INTERFACE}"),
        ))

    networks_lld = {
        "uuid": uid("lld:networks"),
        "name": "Network discovery for [{#CONTAINER.NAME}]",
        "type": "DEPENDENT",
        "key": "zt.podman.container.networks.discovery[{#CONTAINER.ID}]",
        "filter": {
            "evaltype": "AND",
            "conditions": [
                {"macro": "{#NETWORK.INTERFACE}", "value": "{$ZT_CT_PODMAN.NETWORK.FILTER.INTERFACE.MATCHES}"},
                {"macro": "{#NETWORK.INTERFACE}", "value": "{$ZT_CT_PODMAN.NETWORK.FILTER.INTERFACE.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
            ],
        },
        "description": "Discovery of network interfaces of a container.",
        "item_prototypes": network_items,
        "parent_discovery_rule": {"key": "zt.podman.containers.discovery"},
        "master_item": {"key": stats_key},
        "lld_macro_paths": [{"lld_macro": "{#NETWORK.INTERFACE}", "path": "$.iface"}],
        "preprocessing": [
            preprocessing_jsonpath(
                f'$.data.stats[?(@.ContainerID=="{{#CONTAINER.ID}}")].Network.first()', custom="{}"
            )[0],
            {"type": "JAVASCRIPT", "parameters": [r"""
var network;
try { network = JSON.parse(value); }
catch (error) { Zabbix.log(4, '[ zt-ct-podman ] network: ' + error); return '[]'; }
var output = [];
for (var iface in network) {
  if (network.hasOwnProperty(iface)) { output.push({iface: iface}); }
}
return JSON.stringify(output);
""".strip()]},
        ],
    }

    # --- Mounts --------------------------------------------------------------
    # LLD de mounts é uma regra Zabbix agent independente: o Zabbix não permite
    # que um LLD dependa de um item prototype de outro LLD.
    mount_lld_endpoint = f"{BASE}/containers/{{#CONTAINER.NAME}}/json?placebo=mounts"
    mount_lld_key = f"web.page.get[{mount_lld_endpoint}]"
    mount_master_item_endpoint = f"{BASE}/containers/{{#CONTAINER.NAME}}/json?placebo=item&mount={{#MOUNT.DESTINATION}}"
    mount_master_item_key = f"web.page.get[{mount_master_item_endpoint}]"
    mount_items = []
    mount_fields = [
        ("source", "source", "source", "CHAR"),
        ("destination", "destination", "destination", "CHAR"),
        ("type", "type", "type", "CHAR"),
        ("rw", "read-write flag", "rw", "UNSIGNED"),
        ("mode", "mode", "mode", "CHAR"),
        ("propagation", "propagation", "propagation", "CHAR"),
        ("options", "options", "options", "CHAR"),
    ]
    for suffix, label, field, value_type in mount_fields:
        key = f"zt.podman.container.mount.{suffix}[{{#CONTAINER.ID}},{{#MOUNT.DESTINATION}}]"
        mount_items.append(dependent(
            key, f"Container [{{#CONTAINER.NAME}}]: Mount [{{#MOUNT.DESTINATION}}] {label}",
            mount_master_item_key,
            f'$.data.mounts[?(@.destination=="{{#MOUNT.DESTINATION}}")].{field}.first()',
            value_type=value_type, description=f"Container mount {label}.",
            extra=[HEARTBEAT_12H],
            item_tags=tags("mount", container="{#CONTAINER.NAME}", mount="{#MOUNT.DESTINATION}"),
        ))

    mount_data_master = raw_item(
        mount_master_item_key,
        "Container [{#CONTAINER.NAME}]: Mount [{#MOUNT.DESTINATION}]: Get data",
        mount_master_item_endpoint,
        INSPECT_JS,
    )
    mount_data_master["tags"] = tags("raw", container="{#CONTAINER.NAME}", mount="{#MOUNT.DESTINATION}")
    mount_items.append(mount_data_master)

    mount_master = raw_item(mount_lld_key, "Mount discovery for [{#CONTAINER.NAME}]",
                            mount_lld_endpoint, INSPECT_JS)
    mounts_lld = {
        "uuid": uid("lld:mounts"),
        "name": "Mount discovery for [{#CONTAINER.NAME}]",
        "type": "ZABBIX_ACTIVE",
        "key": mount_lld_key,
        "delay": "1h",
        "filter": {
            "evaltype": "AND",
            "conditions": [
                {"macro": "{#MOUNT.DESTINATION}", "value": "{$ZT_CT_PODMAN.MOUNT.FILTER.DESTINATION.MATCHES}"},
                {"macro": "{#MOUNT.DESTINATION}", "value": "{$ZT_CT_PODMAN.MOUNT.FILTER.DESTINATION.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
                {"macro": "{#MOUNT.TYPE}", "value": "{$ZT_CT_PODMAN.MOUNT.FILTER.TYPE.MATCHES}"},
                {"macro": "{#MOUNT.TYPE}", "value": "{$ZT_CT_PODMAN.MOUNT.FILTER.TYPE.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
            ],
        },
        "description": "Discovery of mounts of a container.",
        "item_prototypes": mount_items,
        "parent_discovery_rule": {"key": "zt.podman.containers.discovery"},
        "lld_macro_paths": [
            {"lld_macro": "{#MOUNT.DESTINATION}", "path": "$.destination"},
            {"lld_macro": "{#MOUNT.SOURCE}", "path": "$.source"},
            {"lld_macro": "{#MOUNT.TYPE}", "path": "$.type"},
            {"lld_macro": "{#MOUNT.RW}", "path": "$.rw"},
        ],
        "preprocessing": mount_master["preprocessing"][1:],
    }

    # --- Pods ----------------------------------------------------------------
    pod_items = []
    pod_fields = [
        ("zt.podman.pod.status[{#POD.ID}]", "Pod [{#POD.NAME}]: Status code",
         "$.data.pods[?(@.id=='{#POD.ID}')].status.first()", "UNSIGNED", None, POD_STATUS_JS),
        ("zt.podman.pod.containers[{#POD.ID}]", "Pod [{#POD.NAME}]: Containers",
         "$.data.pods[?(@.id=='{#POD.ID}')].containers.first()", "UNSIGNED", "count", None),
        ("zt.podman.pod.restarts[{#POD.ID}]", "Pod [{#POD.NAME}]: Restarts",
         "$.data.pods[?(@.id=='{#POD.ID}')].restart_total.first()", "UNSIGNED", "count", None),
        ("zt.podman.pod.namespace[{#POD.ID}]", "Pod [{#POD.NAME}]: Namespace",
         "$.data.pods[?(@.id=='{#POD.ID}')].namespace.first()", "CHAR", None, None),
        ("zt.podman.pod.networks[{#POD.ID}]", "Pod [{#POD.NAME}]: Networks",
         "$.data.pods[?(@.id=='{#POD.ID}')].networks.first()", "CHAR", None, None),
        ("zt.podman.pod.container_names[{#POD.ID}]", "Pod [{#POD.NAME}]: Container names",
         "$.data.pods[?(@.id=='{#POD.ID}')].container_names.first()", "CHAR", None, None),
    ]
    for key, name, path, value_type, units, js in pod_fields:
        trs = None
        extra = [HEARTBEAT_12H]
        if js:
            extra = [{"type": "JAVASCRIPT", "parameters": [js]}, HEARTBEAT_12H]
            trs = [trigger(
                "ZT Podman: Pod [{#POD.NAME}]: abnormal status",
                "last(/zt-ct-podman/zt.podman.pod.status[{#POD.ID}])<>{$ZT_CT_PODMAN.POD.NORMAL_STATUS:\"{#POD.NAME}\"}",
                "WARNING", "Pod status differs from the configured normal status.",
                "Status code: {ITEM.LASTVALUE}", API_ERROR_DEP,
            )]
        pod_items.append(dependent(
            key, name, pods_key, path, value_type=value_type, units=units,
            description=name, extra=extra,
            item_tags=tags("pod", pod="{#POD.NAME}"), triggers=trs,
        ))

    pods_lld = {
        "uuid": uid("lld:pods"),
        "name": "Pod discovery",
        "type": "DEPENDENT",
        "key": "zt.podman.pods.discovery",
        "filter": {
            "evaltype": "AND",
            "conditions": [
                {"macro": "{#POD.NAME}", "value": "{$ZT_CT_PODMAN.POD.FILTER.NAME.MATCHES}"},
                {"macro": "{#POD.NAME}", "value": "{$ZT_CT_PODMAN.POD.FILTER.NAME.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
                {"macro": "{#POD.STATUS}", "value": "{$ZT_CT_PODMAN.POD.FILTER.STATUS.MATCHES}"},
                {"macro": "{#POD.STATUS}", "value": "{$ZT_CT_PODMAN.POD.FILTER.STATUS.NOT_MATCHES}", "operator": "NOT_MATCHES_REGEX"},
            ],
        },
        "description": "Discovery of Podman pods.",
        "item_prototypes": pod_items,
        "master_item": {"key": pods_key},
        "lld_macro_paths": [
            {"lld_macro": "{#POD.ID}", "path": "$.id"},
            {"lld_macro": "{#POD.NAME}", "path": "$.name"},
            {"lld_macro": "{#POD.STATUS}", "path": "$.status"},
            {"lld_macro": "{#POD.NAMESPACE}", "path": "$.namespace"},
        ],
        "preprocessing": preprocessing_jsonpath("$.data.pods", custom="[]"),
    }

    macro_defs = [
        ("ZT_CT_PODMAN.HOST", "127.0.0.1", "Host where the Podman API service listens."),
        ("ZT_CT_PODMAN.PORT", "8088", "Port of the Podman API service for this context."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.NAME.MATCHES", ".*", "Include containers by name."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.NAME.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude containers by name."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.IMAGE.MATCHES", ".*", "Include containers by image."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.IMAGE.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude containers by image."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.STATE.MATCHES", ".*", "Include containers by state."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.STATE.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude containers by state."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.POD.MATCHES", ".*", "Include containers by pod name."),
        ("ZT_CT_PODMAN.CONTAINER.FILTER.POD.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude containers by pod name."),
        ("ZT_CT_PODMAN.CONTAINER.NORMAL_STATE", "running", "Expected container state; supports context macro."),
        ("ZT_CT_PODMAN.CONTAINER.CPU.HIGH", "80", "High CPU threshold in percent; supports context macro."),
        ("ZT_CT_PODMAN.CONTAINER.MEMORY.HIGH", "80", "High memory threshold in percent; supports context macro."),
        ("ZT_CT_PODMAN.CONTAINER.RESTART.ALERT", "1", "Enable restart trigger; supports context macro."),
        ("ZT_CT_PODMAN.CONTAINER.HEALTH.ALERT_ON_STARTING", "0", "Alert while healthcheck is starting; supports context macro."),
        ("ZT_CT_PODMAN.POD.FILTER.NAME.MATCHES", ".*", "Include pods by name."),
        ("ZT_CT_PODMAN.POD.FILTER.NAME.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude pods by name."),
        ("ZT_CT_PODMAN.POD.FILTER.STATUS.MATCHES", ".*", "Include pods by status."),
        ("ZT_CT_PODMAN.POD.FILTER.STATUS.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude pods by status."),
        ("ZT_CT_PODMAN.POD.NORMAL_STATUS", "1", "Expected pod status code (1=Running); supports context macro."),
        ("ZT_CT_PODMAN.MOUNT.FILTER.DESTINATION.MATCHES", ".*", "Include mounts by destination."),
        ("ZT_CT_PODMAN.MOUNT.FILTER.DESTINATION.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude mounts by destination."),
        ("ZT_CT_PODMAN.MOUNT.FILTER.TYPE.MATCHES", ".*", "Include mounts by type."),
        ("ZT_CT_PODMAN.MOUNT.FILTER.TYPE.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude mounts by type."),
        ("ZT_CT_PODMAN.NETWORK.FILTER.INTERFACE.MATCHES", ".*", "Include network interfaces by name."),
        ("ZT_CT_PODMAN.NETWORK.FILTER.INTERFACE.NOT_MATCHES", "CHANGE_IF_NEEDED", "Exclude network interfaces by name."),
        ("ZT_CT_PODMAN.HOST.CPU.HIGH", "80", "High host CPU utilization in percent."),
        ("ZT_CT_PODMAN.HOST.MEMORY.HIGH", "80", "High host memory utilization in percent."),
    ]
    macros = [
        {"macro": f"{{${name}}}", "value": value, "description": description}
        for name, value, description in macro_defs
    ]

    discovery_rules = [containers_lld, networks_lld, mounts_lld, pods_lld]
    for rule in discovery_rules:
        for prototype in rule["item_prototypes"]:
            if "triggers" in prototype:
                prototype["trigger_prototypes"] = prototype.pop("triggers")

    return normalize_export({
        "zabbix_export": {
            "version": "8.0",
            "template_groups": [{"uuid": uid("group"), "name": GROUP}],
            "templates": [{
                "uuid": uid("template"),
                "template": TEMPLATE,
                "name": "Podman containers and pods by Zabbix Agent 2 (active)",
                "description": (
                    "Observabilidade de containers e pods Podman via API REST nativa e Zabbix Agent/Agent 2. "
                    "Gerado por tools/generate_zt_ct_podman.py; nao editar UUIDs manualmente."
                ),
                "groups": [{"name": GROUP}],
                "items": items,
                "discovery_rules": discovery_rules,
                "macros": macros,
                "tags": [
                    {"tag": "zt", "value": "template"},
                    {"tag": "family", "value": "zt-ct"},
                    {"tag": "technology", "value": "podman"},
                ],
            }],
        }
    })


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "templates" / "containers" / "zt-ct-podman.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    content = yaml.safe_dump(build(), sort_keys=False, allow_unicode=False, width=100)
    output.write_text(content, encoding="utf-8")
    print(f"generated {output} ({len(content.splitlines())} lines)")


if __name__ == "__main__":
    main()
