#!/usr/bin/env python3
"""Gera o template ZT zt-os-linux no formato zabbix_export 8.0.

Usa apenas biblioteca padrao. Os UUIDs sao deterministicos (uuid5 com namespace
fixo) para que regeracoes nao criem objetos novos no Zabbix. O YAML nao exige
OTEX: a coleta usa chaves nativas do Zabbix Agent 2. O macro API.URL fica
reservado para um canal HTTP/JSON opcional, documentado no README.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zbx8_compat import normalize_export

TEMPLATE = "zt-os-linux"
NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
GROUP = "ztg-os/linux"
VERSION = "1.0.0"
CONTRACT = "linux.inventory.v1.0.0"


def uid(part: str) -> str:
    """UUID estavel, com bits de versao/variant no formato aceito pelo Zabbix."""
    value = list(uuid.uuid5(NAMESPACE, f"{TEMPLATE}:{part}").hex)
    value[12] = "4"
    value[16] = format((int(value[16], 16) & 3) | 8, "x")
    return "".join(value)


# --- Emissor YAML minimalista (sem dependencias externas) --------------------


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
    """Renderiza 'chave: valor'.

    logical_indent e a coluna onde a chave comeca. Em itens de lista o prefixo
    '- ' ocupa duas colunas antes dessa posicao.
    """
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
        # Listas filhas sao alinhadas com a chave, como no export do Zabbix.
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


# --- Blocos helper -----------------------------------------------------------


def default_tags() -> list[dict[str, str]]:
    return [
        {"tag": "component", "value": "os"},
        {"tag": "class", "value": "os"},
        {"tag": "source", "value": "native+otex"},
        {"tag": "otex.contract", "value": CONTRACT},
    ]


def discard_empty() -> dict:
    return {
        "type": "CHECK_NOT_SUPPORTED",
        "parameters": ["^$"],
        "error_handler": "DISCARD_VALUE",
    }


FD_JS = r"""
var fields = String(value).trim().split(/\s+/);
if (fields.length < 3) { return 0; }
var used = Number(fields[0]);
var maximum = Number(fields[2]);
if (!isFinite(used) || !isFinite(maximum) || maximum <= 0) { return 0; }
return String(used / maximum * 100);
""".strip()

AGENT_EXPR = (
    f"{{$ZT_OS_LINUX.HOST.STATUS}}=1 and nodata(/{TEMPLATE}/agent.ping,5m)=1"
)
AGENT_DEP = [{"name": "Linux: agent unavailable", "expression": AGENT_EXPR}]
ENABLED = "{$ZT_OS_LINUX.HOST.STATUS}=1 and "


def native_item(
    key: str,
    name: str,
    value_type: str,
    description: str,
    *,
    units: str | None = None,
    preprocessing: list[dict] | None = None,
    history: str = "7d",
) -> dict:
    item = {
        "uuid": uid(f"item:{key}"),
        "name": name,
        "type": "ZABBIX_PASSIVE",
        "key": key,
        "history": history,
        "value_type": value_type,
        "description": description,
        "tags": default_tags(),
    }
    if units:
        item["units"] = units
    if preprocessing:
        item["preprocessing"] = preprocessing
    return item


def item_prototype(
    key: str,
    name: str,
    value_type: str,
    description: str,
    *,
    units: str | None = None,
) -> dict:
    item = native_item(key, name, value_type, description, units=units)
    item["uuid"] = uid(f"prototype:item:{key}")
    return item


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


def lld_filter(macro: str, match_macro: str, not_match_macro: str) -> dict:
    return {
        "evaltype": "AND",
        "conditions": [
            {"macro": macro, "value": f"{{${match_macro}}}"},
            {
                "macro": macro,
                "value": f"{{${not_match_macro}}}",
                "operator": "NOT_MATCHES_REGEX",
            },
        ],
    }


# --- Conteudo do template ----------------------------------------------------


def build_items() -> list[dict]:
    definitions = [
        ("agent.ping", "Agent availability", "UNSIGNED", None,
         "Zabbix Agent 2 ping. Valor 1 indica agente disponivel.", None),
        ("system.hostname", "Host name", "CHAR", None,
         "Nome de host informado pelo Zabbix Agent 2.", None),
        ("system.uname", "Operating system information", "CHAR", None,
         "Informacao de kernel e sistema operacional.", None),
        ("system.uptime", "System uptime", "UNSIGNED", "uptime",
         "Tempo de atividade do sistema em segundos.", None),
        ("system.cpu.util[]", "CPU utilization", "FLOAT", "%",
         "Utilizacao total de CPU informada pelo agente.", None),
        ("system.cpu.load[percpu,avg1]", "CPU load, 1 min average per CPU", "FLOAT", None,
         "Media de carga de 1 minuto por CPU.", None),
        ("system.cpu.load[percpu,avg5]", "CPU load, 5 min average per CPU", "FLOAT", None,
         "Media de carga de 5 minutos por CPU.", None),
        ("system.cpu.load[percpu,avg15]", "CPU load, 15 min average per CPU", "FLOAT", None,
         "Media de carga de 15 minutos por CPU.", None),
        ("vm.memory.util[]", "Memory utilization", "FLOAT", "%",
         "Utilizacao de memoria fisica informada pelo agente.", None),
        ("vm.memory.size[total]", "Total physical memory", "UNSIGNED", "B",
         "Memoria fisica total.", None),
        ("vm.memory.size[available]", "Available physical memory", "UNSIGNED", "B",
         "Memoria fisica disponivel para novos processos.", None),
        ("vm.memory.size[pavailable]", "Available physical memory percentage", "FLOAT", "%",
         "Percentual de memoria fisica disponivel.", None),
        ("vm.memory.size[free]", "Free physical memory", "UNSIGNED", "B",
         "Memoria fisica livre.", None),
        ("swap.size[]", "Total swap size", "UNSIGNED", "B",
         "Espaco total de swap.", None),
        ("system.swap.size[pused]", "Swap utilization", "FLOAT", "%",
         "Percentual de swap em uso.", None),
        ("proc.num[]", "Processes", "UNSIGNED", "count",
         "Quantidade total de processos.", None),
        ("system.cpu.num", "CPU cores", "UNSIGNED", None,
         "Quantidade de CPUs logicas informada pelo agente.", None),
        ("vfs.file.contents[/sys/fs/selinux/enforce]", "SELinux enforcing mode", "UNSIGNED", None,
         "Modo SELinux lido de sysfs. Valores vazios sao descartados.", [discard_empty()]),
        ("vfs.file.contents[/proc/sys/kernel/random/entropy_avail]", "Available entropy", "UNSIGNED", "bits",
         "Entropia disponivel lida de procfs. Valores vazios sao descartados.", [discard_empty()]),
        ("vfs.file.contents[/proc/sys/fs/file-nr]", "File descriptor utilization", "FLOAT", "%",
         "Percentual de descritores usados. JavaScript extrai o primeiro e o terceiro campo.",
         [discard_empty(), {"type": "JAVASCRIPT", "parameters": [FD_JS]}]),
    ]
    return [
        native_item(key, name, value_type, description, units=units, preprocessing=steps)
        for key, name, value_type, units, description, steps in definitions
    ]


def build_triggers() -> list[dict]:
    return [
        trigger(
            "Linux: agent unavailable",
            AGENT_EXPR,
            "Zabbix Agent 2 parou de responder nos ultimos 5 minutos.",
            priority="HIGH",
        ),
        trigger(
            "Linux: high CPU utilization",
            ENABLED + f"avg(/{TEMPLATE}/system.cpu.util[],5m)>{{$ZT_OS_LINUX.CPU.HIGH}}",
            "Utilizacao media de CPU acima do limite configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: high memory utilization",
            ENABLED + f"avg(/{TEMPLATE}/vm.memory.util[],5m)>{{$ZT_OS_LINUX.MEMORY.HIGH}}",
            "Utilizacao media de memoria acima do limite configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: low available memory",
            ENABLED
            + f"avg(/{TEMPLATE}/vm.memory.size[pavailable],5m)<100-{{$ZT_OS_LINUX.MEMORY.HIGH}}",
            "Memoria disponivel abaixo do complemento do limite de memoria configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: high swap usage",
            ENABLED + f"avg(/{TEMPLATE}/system.swap.size[pused],5m)>{{$ZT_OS_LINUX.SWAP.HIGH}}",
            "Uso medio de swap acima do limite configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: high load average",
            ENABLED
            + "("
            + f"avg(/{TEMPLATE}/system.cpu.load[percpu,avg1],5m)>{{$ZT_OS_LINUX.LOAD.HIGH}} or "
            + f"avg(/{TEMPLATE}/system.cpu.load[percpu,avg5],10m)>{{$ZT_OS_LINUX.LOAD.HIGH}} or "
            + f"avg(/{TEMPLATE}/system.cpu.load[percpu,avg15],15m)>{{$ZT_OS_LINUX.LOAD.HIGH}}"
            + ")",
            "Media de carga por CPU acima do limite configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: SELinux not enforcing",
            ENABLED
            + f"last(/{TEMPLATE}/vfs.file.contents[/sys/fs/selinux/enforce])<>"
            + "{$ZT_OS_LINUX.SELINUX.EXPECTED}",
            "Modo SELinux diferente do valor esperado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: low entropy",
            ENABLED
            + f"avg(/{TEMPLATE}/vfs.file.contents[/proc/sys/kernel/random/entropy_avail],5m)<"
            + "{$ZT_OS_LINUX.ENTROPY.LOW}",
            "Entropia disponivel media abaixo do limite configurado.",
            dependencies=AGENT_DEP,
        ),
        trigger(
            "Linux: high file descriptor usage",
            ENABLED
            + f"avg(/{TEMPLATE}/vfs.file.contents[/proc/sys/fs/file-nr],5m)>"
            + "{$ZT_OS_LINUX.FD.HIGH}",
            "Percentual medio de descritores em uso acima do limite configurado.",
            dependencies=AGENT_DEP,
        ),
    ]


def build_discovery_rules() -> list[dict]:
    fs_prototypes = [
        item_prototype("vfs.fs.size[{#FSNAME},total]", "Filesystem [{#FSNAME}]: Total space",
                       "UNSIGNED", "Espaco total do sistema de arquivos.", units="B"),
        item_prototype("vfs.fs.size[{#FSNAME},free]", "Filesystem [{#FSNAME}]: Free space",
                       "UNSIGNED", "Espaco livre do sistema de arquivos.", units="B"),
        item_prototype("vfs.fs.size[{#FSNAME},pused]", "Filesystem [{#FSNAME}]: Used space percentage",
                       "FLOAT", "Percentual de espaco usado do sistema de arquivos.", units="%"),
    ]
    fs_trigger = trigger(
        "Linux: high filesystem usage on {#FSNAME}",
        ENABLED + f"avg(/{TEMPLATE}/vfs.fs.size[{{#FSNAME}},pused],5m)>{{$ZT_OS_LINUX.FS.HIGH}}",
        "Uso medio do sistema de arquivos acima do limite configurado.",
        uid_part="prototype:trigger:fs.high",
        dependencies=AGENT_DEP,
    )

    if_prototypes = [
        item_prototype("net.if.in[{#IFNAME},bytes]", "Interface [{#IFNAME}]: Bytes received",
                       "UNSIGNED", "Bytes recebidos pela interface.", units="B"),
        item_prototype("net.if.out[{#IFNAME},bytes]", "Interface [{#IFNAME}]: Bytes sent",
                       "UNSIGNED", "Bytes enviados pela interface.", units="B"),
        item_prototype("net.if.in[{#IFNAME},errors]", "Interface [{#IFNAME}]: Incoming errors",
                       "UNSIGNED", "Erros de entrada na interface.", units="count"),
        item_prototype("net.if.out[{#IFNAME},errors]", "Interface [{#IFNAME}]: Outgoing errors",
                       "UNSIGNED", "Erros de saida na interface.", units="count"),
        item_prototype("net.if.status[{#IFNAME}]", "Interface [{#IFNAME}]: Status",
                       "UNSIGNED", "Estado operacional da interface. Valor 2 indica down."),
    ]
    if_errors_trigger = trigger(
        "Linux: network errors on {#IFNAME}",
        ENABLED
        + "("
        + f"avg(/{TEMPLATE}/net.if.in[{{#IFNAME}},errors],5m)>0 or "
        + f"avg(/{TEMPLATE}/net.if.out[{{#IFNAME}},errors],5m)>0"
        + ")",
        "Erros de rede medio acima de zero nos ultimos 5 minutos.",
        uid_part="prototype:trigger:if.errors",
        dependencies=AGENT_DEP,
    )
    if_down_trigger = trigger(
        "Linux: interface {#IFNAME} is down",
        ENABLED + f"last(/{TEMPLATE}/net.if.status[{{#IFNAME}}])=2",
        "Estado operacional da interface indica down.",
        uid_part="prototype:trigger:if.down",
        dependencies=AGENT_DEP,
    )

    return [
        {
            "uuid": uid("lld:fs"),
            "name": "Filesystem discovery",
            "type": "ZABBIX_PASSIVE",
            "key": "vfs.fs.discovery",
            "delay": "1h",
            "filter": lld_filter(
                "{#FSNAME}",
                "ZT_OS_LINUX.FS.FILTER.NAME.MATCHES",
                "ZT_OS_LINUX.FS.FILTER.NAME.NOT_MATCHES",
            ),
            "description": "Descoberta nativa de sistemas de arquivos via vfs.fs.discovery.",
            "item_prototypes": fs_prototypes,
            "trigger_prototypes": [fs_trigger],
            "tags": default_tags(),
        },
        {
            "uuid": uid("lld:if"),
            "name": "Network interface discovery",
            "type": "ZABBIX_PASSIVE",
            "key": "net.if.discovery",
            "delay": "1h",
            "filter": lld_filter(
                "{#IFNAME}",
                "ZT_OS_LINUX.IF.FILTER.NAME.MATCHES",
                "ZT_OS_LINUX.IF.FILTER.NAME.NOT_MATCHES",
            ),
            "description": "Descoberta nativa de interfaces de rede via net.if.discovery.",
            "item_prototypes": if_prototypes,
            "trigger_prototypes": [if_errors_trigger, if_down_trigger],
            "tags": default_tags(),
        },
    ]


def build_macros() -> list[dict]:
    definitions = [
        ("HOST.STATUS", "1", "Habilita os triggers do template. Use 0 para silenciar."),
        ("CPU.HIGH", "80", "Limite de utilizacao de CPU em percentual."),
        ("MEMORY.HIGH", "80", "Limite de utilizacao de memoria em percentual."),
        ("SWAP.HIGH", "80", "Limite de uso de swap em percentual."),
        ("LOAD.HIGH", "2", "Limite de carga por CPU."),
        ("FS.HIGH", "90", "Limite de uso de sistema de arquivos em percentual."),
        ("FS.FILTER.NAME.MATCHES", ".*", "Inclui sistemas de arquivos por nome."),
        ("FS.FILTER.NAME.NOT_MATCHES", "^$", "Exclui sistemas de arquivos por nome."),
        ("IF.FILTER.NAME.MATCHES", ".*", "Inclui interfaces de rede por nome."),
        ("IF.FILTER.NAME.NOT_MATCHES", "^$", "Exclui interfaces de rede por nome."),
        ("ENTROPY.LOW", "1000", "Limite minimo de entropia disponivel em bits."),
        ("FD.HIGH", "80", "Limite de uso de descritores em percentual."),
        ("SELINUX.EXPECTED", "1", "Modo SELinux esperado. 1 significa enforcing."),
        ("SYSTEMD.UNITS.WARN", "0", "Reservado para limite opcional de unidades systemd."),
        ("API.URL", "", "Opcional. Endpoint HTTP/JSON OTEX, vazio por padrao."),
    ]
    return [
        {"macro": f"{{$ZT_OS_LINUX.{name}}}", "value": value, "description": description}
        for name, value, description in definitions
    ]


def build() -> dict:
    return normalize_export({
        "zabbix_export": {
            "version": "8.0",
            "template_groups": [{"uuid": uid("group"), "name": GROUP}],
            "templates": [
                {
                    "uuid": uid("template"),
                    "template": TEMPLATE,
                    "name": "Linux OS by Zabbix Agent 2 and OTEX",
                    "description": (
                        "Observabilidade do sistema operacional Linux via Zabbix Agent 2. "
                        "Gerado por tools/generate_zt_os_linux.py; nao editar UUIDs manualmente."
                    ),
                    "version": VERSION,
                    "groups": [{"name": GROUP}],
                    "items": build_items(),
                    "discovery_rules": build_discovery_rules(),
                    "triggers": build_triggers(),
                    "macros": build_macros(),
                    "tags": default_tags(),
                }
            ],
        }
    })


def generate_yaml() -> str:
    return render_yaml(build())


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "templates" / "os" / f"{TEMPLATE}.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    content = generate_yaml()
    output.write_text(content, encoding="utf-8")
    print(f"generated {output} ({len(content.splitlines())} lines)")


if __name__ == "__main__":
    main()
