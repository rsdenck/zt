# zt-os-linux - sistema operacional Linux

Template Zabbix para monitorar o **sistema operacional Linux**, com foco em RHEL e derivados, usando mecanismos nativos do **Zabbix Agent 2**. O template nao exige o exporter OTEX para funcionar. O exporter `otex-linux` e documentado abaixo apenas como canal alternativo opcional via HTTP/JSON.

Arquivo canonico: [`zt-os-linux.yaml`](zt-os-linux.yaml). Gerado por [`tools/generate_zt_os_linux.py`](../../tools/generate_zt_os_linux.py), nao edite UUIDs manualmente.

Nome do template: `zt-os-linux`. Grupo: `ztg-os/linux`. Correspondencia oficial de coleta: `otex-linux` (RHEL e derivados) -> `zt-os-linux`. Contrato OTEX associado: `linux.inventory.v1.0.0`.

## Objetivo

- Cobrir saude basica do host: disponibilidade do agente, hostname, kernel, uptime e numero de CPUs.
- Medir CPU, memoria, swap, carga, processos e descritores de arquivo.
- Descobrir automaticamente sistemas de arquivos e interfaces de rede.
- Alertar com triggers configuraveis por macros, com dependencia do trigger de agente indisponivel.
- Manter compatibilidade futura com o contrato `linux.inventory.v1.0.0` sem criar dependencia artificial do OTEX.

## Tecnologia

| Item | Valor |
| --- | --- |
| Formato de importacao | `zabbix_export` versao `8.0` |
| Templates ZT | `zt-<area>-<servico>` |
| Grupos ZT | `ztg-<area>` com subgrupo opcional `ztg-<area>/<subarea>` |
| Coletado por padrao | Zabbix Agent 2, itens do tipo `ZABBIX_PASSIVE` |
| Canal opcional | OTEX `linux-exporter` via HTTP/JSON |
| Contrato opcional | `linux.inventory.v1.0.0` |

O projeto ZT nao duplica instrumentacao. A coleta nativa do Zabbix e a fonte primaria; o OTEX entra apenas como outro canal de telemetria.

## Arquitetura de coleta

```text
Zabbix Agent 2 no host Linux
   |  agent.ping, system.*, vm.memory.*, proc.num[], vfs.*, net.if.*
   v
Zabbix server/proxy  ->  itens, LLD, triggers, macros e tags do zt-os-linux

Canal opcional (fora do YAML do template):
otex-linux  ->  /proc, /sys, /etc, /run  ->  batch linux.inventory.v1.0.0
            ->  adapter HTTP/JSON  ->  consumidor externo ou pipeline do usuario
```

O YAML nao contem itens que exijam `{$ZT_OS_LINUX.API.URL}`. O macro existe, vazio por padrao, apenas para documentar o endpoint opcional.

## Requisitos

- Zabbix 8.0 ou superior.
- Zabbix Agent 2 8.0 ou superior instalado no host Linux e alcancavel pelo Zabbix server/proxy via checks passivos (`Server` configurado no agente).
- Permissao de leitura em `/proc` e `/sys` para os itens `vfs.file.contents[]`.
- SELinux e entropy dependem de `/sys/fs/selinux/enforce` e `/proc/sys/kernel/random/entropy_avail`. Em ambientes onde esses arquivos nao existem, os itens ficam sem valor e os respectivos triggers nao disparam.
- Nenhum `UserParameter` e necessario.

## Compatibilidade

| Componente | Versao minima | Validado |
| --- | --- | --- |
| Zabbix | 8.0 | 8.0 |
| Zabbix Agent 2 | 8.0 | 8.0 |
| Linux RHEL e derivados | kernel com `/proc` e `/sys` | RHEL 8/9 |
| Formato de importacao | `zabbix_export` 8.0 | YAML |
| Contrato OTEX opcional | `linux.inventory.v1.0.0` | otex-linux 0.1.0 |

## Metodos de coleta

### Nativo, usado pelo YAML

- Identidade e disponibilidade: `agent.ping`, `system.hostname`, `system.uname`.
- Tempo e CPU: `system.uptime`, `system.cpu.util[]`, `system.cpu.load[percpu,avg1]`, `avg5`, `avg15`, `system.cpu.num`.
- Memoria e swap: `vm.memory.util[]`, `vm.memory.size[total]`, `available`, `pavailable`, `free`, `swap.size[]`, `system.swap.size[pused]`.
- Processos: `proc.num[]`.
- Arquivos do kernel: `vfs.file.contents[/sys/fs/selinux/enforce]`, `vfs.file.contents[/proc/sys/kernel/random/entropy_avail]`, `vfs.file.contents[/proc/sys/fs/file-nr]`.
- Descoberta: `vfs.fs.discovery` e `net.if.discovery`.
- Metricas descobertas: `vfs.fs.size[]`, `net.if.in[]`, `net.if.out[]`, `net.if.status[]`.

Itens de arquivo usam preprocessamento `CHECK_NOT_SUPPORTED` com padrao `^$` e `DISCARD_VALUE` para descartar conteudo vazio. O item de descritores aplica JavaScript para ler o primeiro campo de `/proc/sys/fs/file-nr` e dividir pelo terceiro campo.

### OTEX, opcional e fora do YAML

O `otex-linux` publica um lote com `source=otex-linux` e `contract_version=linux.inventory.v1.0.0`. Os coletores cobrem, entre outros, `cpu_busy_percent`, `memory_available_percent`, `swap_used_percent`, `load_average_1m`, `load_average_5m`, `load_average_15m`, `processes_total`, `used_percent` por filesystem, `rx_bytes`, `tx_bytes`, `rx_errors`, `tx_errors`, `selinux_enforcing`, `entropy_available_bits` e `fd_used_percent`. Esses campos podem ser consumidos por uma pipeline separada. O template nao os exige.

## Macros

| Macro | Default | Finalidade |
| --- | --- | --- |
| `{$ZT_OS_LINUX.HOST.STATUS}` | `1` | Habilita os triggers. Use `0` para silenciar o host. |
| `{$ZT_OS_LINUX.CPU.HIGH}` | `80` | Limite de CPU em percentual. |
| `{$ZT_OS_LINUX.MEMORY.HIGH}` | `80` | Limite de memoria em percentual. |
| `{$ZT_OS_LINUX.SWAP.HIGH}` | `80` | Limite de swap em percentual. |
| `{$ZT_OS_LINUX.LOAD.HIGH}` | `2` | Limite de carga por CPU. |
| `{$ZT_OS_LINUX.FS.HIGH}` | `90` | Limite de uso de filesystem em percentual. |
| `{$ZT_OS_LINUX.FS.FILTER.NAME.MATCHES}` | `.*` | Inclui filesystems por nome na LLD. |
| `{$ZT_OS_LINUX.FS.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui filesystems por nome na LLD. |
| `{$ZT_OS_LINUX.IF.FILTER.NAME.MATCHES}` | `.*` | Inclui interfaces por nome na LLD. |
| `{$ZT_OS_LINUX.IF.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui interfaces por nome na LLD. |
| `{$ZT_OS_LINUX.ENTROPY.LOW}` | `1000` | Limite minimo de entropia em bits. |
| `{$ZT_OS_LINUX.FD.HIGH}` | `80` | Limite de descritores em percentual. |
| `{$ZT_OS_LINUX.SELINUX.EXPECTED}` | `1` | Modo SELinux esperado. `1` e enforcing. |
| `{$ZT_OS_LINUX.SYSTEMD.UNITS.WARN}` | `0` | Reservado para limite opcional de unidades systemd. |
| `{$ZT_OS_LINUX.API.URL}` | vazio | Endpoint HTTP/JSON OTEX opcional. Nao usado pelo YAML. |

O trigger de memoria disponivel usa o complemento de `{$ZT_OS_LINUX.MEMORY.HIGH}`: com o default `80`, ele dispara quando a memoria disponivel fica abaixo de `20%`.

## Itens e metricas

| Chave | Tipo | Unidade | Uso |
| --- | --- | --- | --- |
| `agent.ping` | UNSIGNED | - | Disponibilidade do agente e trigger global |
| `system.hostname` | CHAR | - | Identidade do host |
| `system.uname` | CHAR | - | Kernel e distribuicao |
| `system.uptime` | UNSIGNED | uptime | Tempo de atividade |
| `system.cpu.util[]` | FLOAT | % | Trigger de CPU alta |
| `system.cpu.load[percpu,avg1/avg5/avg15]` | FLOAT | - | Trigger de carga alta |
| `system.cpu.num` | UNSIGNED | - | Contexto para carga por CPU |
| `vm.memory.util[]` | FLOAT | % | Trigger de memoria alta |
| `vm.memory.size[total/available/free]` | UNSIGNED | B | Capacidade e memoria livre/disponivel |
| `vm.memory.size[pavailable]` | FLOAT | % | Trigger de memoria disponivel baixa |
| `swap.size[]` | UNSIGNED | B | Capacidade de swap |
| `system.swap.size[pused]` | FLOAT | % | Trigger de swap alto |
| `proc.num[]` | UNSIGNED | count | Quantidade de processos |
| `vfs.file.contents[/sys/fs/selinux/enforce]` | UNSIGNED | - | Trigger de SELinux fora do modo esperado |
| `vfs.file.contents[/proc/sys/kernel/random/entropy_avail]` | UNSIGNED | bits | Trigger de entropia baixa |
| `vfs.file.contents[/proc/sys/fs/file-nr]` | FLOAT | % | Trigger de descritores altos |

Chaves padrao conhecidas foram priorizadas. `kernel.maxfiles` e `system.processes.num` nao foram usados por nao fazerem parte do conjunto padrao seguro do Agent 2; a contagem de processos usa `proc.num[]`.

## Discovery

| Regra LLD | Macro | Filtro | Prototipos de item |
| --- | --- | --- | --- |
| `vfs.fs.discovery` | `{#FSNAME}` | `FS.FILTER.NAME.MATCHES` e `NOT_MATCHES` | `vfs.fs.size[{#FSNAME},total]`, `free`, `pused` |
| `net.if.discovery` | `{#IFNAME}` | `IF.FILTER.NAME.MATCHES` e `NOT_MATCHES` | `net.if.in[{#IFNAME},bytes]`, `net.if.out[{#IFNAME},bytes]`, `net.if.in[{#IFNAME},errors]`, `net.if.out[{#IFNAME},errors]`, `net.if.status[{#IFNAME}]` |

Ambas as regras usam o tipo nativo `ZABBIX_PASSIVE` e intervalo de descoberta de `1h`.

## Triggers

| Trigger | Condicao resumida | Severidade |
| --- | --- | --- |
| `Linux: agent unavailable` | `nodata(agent.ping,5m)` | High |
| `Linux: high CPU utilization` | `avg(system.cpu.util[],5m)` acima de `CPU.HIGH` | Warning |
| `Linux: high memory utilization` | `avg(vm.memory.util[],5m)` acima de `MEMORY.HIGH` | Warning |
| `Linux: low available memory` | `avg(vm.memory.size[pavailable],5m)` abaixo de `100 - MEMORY.HIGH` | Warning |
| `Linux: high swap usage` | `avg(system.swap.size[pused],5m)` acima de `SWAP.HIGH` | Warning |
| `Linux: high load average` | medias de 1, 5 e 15 min acima de `LOAD.HIGH` | Warning |
| `Linux: SELinux not enforcing` | `last(selinux enforce)` diferente de `SELINUX.EXPECTED` | Warning |
| `Linux: low entropy` | media de entropia abaixo de `ENTROPY.LOW` | Warning |
| `Linux: high file descriptor usage` | media de uso de descritores acima de `FD.HIGH` | Warning |
| `Linux: high filesystem usage on {#FSNAME}` | `avg(vfs.fs.size[{#FSNAME},pused],5m)` acima de `FS.HIGH` | Warning |
| `Linux: network errors on {#IFNAME}` | erros de entrada ou saida acima de zero | Warning |
| `Linux: interface {#IFNAME} is down` | `last(net.if.status[{#IFNAME}])=2` | Warning |

Todos os triggers incluem a condicao `{$ZT_OS_LINUX.HOST.STATUS}=1`.

## Dependencias

- Os trigger prototypes de filesystem e de interface dependem de `Linux: agent unavailable`.
- Os triggers de host tambem dependem de `Linux: agent unavailable` para evitar ruido enquanto o agente nao responde.
- Nenhuma dependencia exige o OTEX.

## Instalacao

1. Instale e configure o Zabbix Agent 2 no host Linux, com `Server` apontando para o Zabbix server ou proxy.
2. Confirme a coleta nativa com `zabbix_agent2 -t agent.ping` e `zabbix_agent2 -t system.cpu.util[]`.
3. Importe `templates/os/zt-os-linux.yaml` em *Data collection -> Templates -> Import*.
4. Associe o template ao host Zabbix. O grupo criado na importacao e `ztg-os/linux`.
5. Ajuste limiares e filtros de LLD nas macros do template ou do host.
6. Opcionalmente, configure o `otex-linux` e seu adapter HTTP/JSON fora deste template. Preencha `{$ZT_OS_LINUX.API.URL}` apenas se a pipeline externa usar essa macro.

## Testes

```bash
cd zt
python3 -m unittest tests/test_zt_os_linux.py -v
```

O teste valida identidade, grupo, versao, LLDs, macros, triggers, UUIDs deterministicos e a regeneracao exata do YAML pelo script.

## Limitacoes

1. O template cobre saude do sistema operacional, nao instrumentacao de aplicacoes.
2. Itens `vfs.file.contents[]` dependem da existencia dos arquivos em `/proc` e `/sys`. Em containers com montagens limitadas, os itens podem ficar vazios.
3. O trigger de load usa valores por CPU; o limite padrao `2` pode precisar de ajuste em hosts com poucas CPUs.
4. O trigger de erro de interface usa media de 5 minutos e nao distingue erros temporarios de falhas continuas.
5. `net.if.status[{#IFNAME}]` segue a convencao Zabbix em que `2` indica down.
6. `SYSTEMD.UNITS.WARN` e `API.URL` estao declarados para compatibilidade, mas nao sao usados pelo YAML.
7. O canal OTEX e opcional; este template nao implementa parsing de JSON nem conversao de contrato.

## Historico de versoes

| Versao | Data | Mudancas |
| --- | --- | --- |
| `1.0.0` | 2026-11-30 | Versao inicial com itens nativos, duas LLDs, triggers, macros e tags de contrato. |
