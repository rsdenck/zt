# zt-virt-proxmox-ve - virtualizacao Proxmox VE

Template Zabbix 8.0 para monitorar um cluster **Proxmox VE** usando a API REST nativa via itens `HTTP_AGENT` com preprocessamento `JSONPATH`. O template nao exige o exporter OTEX para funcionar. O contrato `proxmox_ve.inventory.v1.0.0` do `otex-proxmox-ve` 0.1.0 e documentado como canal alternativo opcional.

Arquivo canonico: [`zt-virt-proxmox-ve.yaml`](zt-virt-proxmox-ve.yaml). Gerado por [`tools/generate_zt_virt_proxmox_ve.py`](../../tools/generate_zt_virt_proxmox_ve.py), nao edite UUIDs manualmente.

Nome do template: `zt-virt-proxmox-ve`. Grupo: `ztg-virt/proxmox`. Contrato OTEX associado: `proxmox_ve.inventory.v1.0.0`. Exporter correspondente: `otex-proxmox-ve` 0.1.0.

## Objetivo

- Acompanhar disponibilidade da API, versao, quorum e saude agregada do cluster.
- Medir CPU e memoria de nos, maquinas virtuais e containers, além de uso de storage e disco.
- Descobrir automaticamente VMs, containers, storages, nos, discos, redes, tarefas, jobs de backup, recursos de HA e regras de firewall.
- Alertar com triggers configuraveis por macros, todas dependentes do trigger de indisponibilidade da API.
- Manter compatibilidade futura com o contrato `proxmox_ve.inventory.v1.0.0` sem criar dependencia de instalacao do OTEX.

## Tecnologia

| Item | Valor |
| --- | --- |
| Formato de importacao | `zabbix_export` versao `8.0` |
| Template ZT | `zt-virt-proxmox-ve` |
| Grupo ZT | `ztg-virt/proxmox` |
| Coleta padrao | Zabbix HTTP Agent (`HTTP_AGENT`) nas APIs `/api2/json/...` do Proxmox VE |
| Preprocessamento | `JSONPATH` e, quando necessario, `JAVASCRIPT` para agregacoes |
| Canal opcional | `otex-proxmox-ve` 0.1.0 via HTTP/JSON |
| Contrato opcional | `proxmox_ve.inventory.v1.0.0` |
| Tags padrao | `component=virt`, `class=virtualization`, `source=native+otex`, `otex.contract=proxmox_ve.inventory.v1.0.0` |

## Arquitetura de coleta

```text
Zabbix server/proxy
   |  HTTP Agent GET https://{$HOST}:{$PORT}/api2/json/...
   v
Proxmox VE API (PVEAPIToken)
   |  /version, /cluster/status, /cluster/resources, /cluster/tasks,
   |  /nodes/{node}/status, /nodes/{node}/storage/{storage}/status, ...
   v
JSONPATH + JAVASCRIPT  ->  itens, LLDs, trigger prototypes, triggers e macros do zt-virt-proxmox-ve

Canal opcional (fora do YAML do template):
otex-proxmox-ve  ->  contrato proxmox_ve.inventory.v1.0.0  ->  adapter HTTP/JSON externo
                 ->  consumidor separado, sem exigencia pelo template
```

As URLs usam as macros `{$ZT_VIRT_PROXMOX_VE.SCHEME}`, `HOST`, `PORT` e `TOKEN`. O header `Authorization: PVEAPIToken={$ZT_VIRT_PROXMOX_VE.TOKEN}` e enviado em todos os itens e LLDs. Nenhum item exige `{$ZT_VIRT_PROXMOX_VE.API.URL}`; essa macro existe apenas para documentar o endpoint opcional do OTEX.

## Requisitos

- Zabbix 8.0 ou superior, com suporte a itens do tipo HTTP Agent.
- Proxmox VE 7 ou superior com API REST `/api2/json` alcancavel pelo Zabbix server ou proxy.
- Token de API com permissoes de leitura. O valor deve estar na macro `{$ZT_VIRT_PROXMOX_VE.TOKEN}`.
- Conectividade HTTPS entre Zabbix server/proxy e a porta `8006` do Proxmox VE, ou a porta definida na macro `PORT`.
- Certificados autoassinados sao aceitos porque `verify_peer` e `verify_host` estao desativados no export. Em ambiente com certificado publico, ajuste esses campos apos a importacao.
- Nenhum `UserParameter` e necessario.

## Permissoes minimas do token

- Crie um token de API no Proxmox VE e armazene o valor completo `usuario@realm!tokenid=segredo` na macro `TOKEN`.
- O minimo funcional e uma role somente leitura, por exemplo `PVEAuditor`, atribuida em `/`. Ela cobre `/version`, `/cluster`, `/nodes` e os endpoints de storage usados pelo template.
- Para ambientes com escopo mais restrito, conceda `Sys.Audit` em `/`, `VM.Audit` em `/vms`, `Datastore.Audit` em `/storage` e auditoria de firewall/HA nos respectivos caminhos.
- Nao conceda `Sys.Modify`, `VM.Allocate` ou permissoes de escrita: o template somente faz `GET`.
- Se a macro `TOKEN` estiver vazia, os itens HTTP Agent ficarao sem dados e o trigger de indisponibilidade sera o unico sinal confiavel.

## Compatibilidade

| Componente | Versao minima | Validado |
| --- | --- | --- |
| Zabbix | 8.0 | 8.0 |
| Proxmox VE | 7.x | 8.x |
| Formato de importacao | `zabbix_export` 8.0 | YAML |
| Contrato OTEX opcional | `proxmox_ve.inventory.v1.0.0` | `otex-proxmox-ve` 0.1.0 |

## Metodos de coleta

### Nativo, usado pelo YAML

- Identidade e disponibilidade: `proxmox.ve.version`, `proxmox.ve.api.availability`.
- Cluster: `proxmox.ve.cluster.quorum`, `cluster.cpu`, `cluster.memory.util`, `cluster.nodes.total`, `cluster.tasks.failed`.
- Storage: `proxmox.ve.storage.total`, `storage.used`, `proxmox.ve.backup.recent.global`.
- Seguranca e HA: `proxmox.ve.firewall.rules.count`, `proxmox.ve.ha.resources.total`.
- LLDs com `JSONPATH` em `$.data`, usando endpoints `/cluster/resources`, `/nodes`, `/cluster/tasks`, `/cluster/backups`, `/cluster/ha/resources` e `/cluster/firewall/rules`.
- Prototipos consultam endpoints por objeto, por exemplo `/nodes/{#NODE}/status`, `/nodes/{#NODE}/storage/{#STORAGE}/status` e `/nodes/{#NODE}/tasks/{#UPID}/status`.

A preprocessamento `JSONPATH` extrai os campos das respostas. Quando a resposta e um array de nos ou storages, uma etapa `JAVASCRIPT` calcula medias, somas ou contagens antes de gravar o item.

### OTEX, opcional e fora do YAML

O `otex-proxmox-ve` 0.1.0 publica lotes de inventario conforme `proxmox_ve.inventory.v1.0.0`. As entidades previstas no contrato sao `cluster`, `node`, `vm`, `container`, `storage`, `network`, `disk`, `task`, `backup`, `ha_resource` e `firewall_rule`. O YAML nao interpreta esse lote: ele apenas declara a tag `otex.contract` e a macro `API.URL` para documentar a integracao. O consumidor do contrato pode ser uma pipeline separada, sem substituir os itens nativos.

## Macros

| Macro | Default | Finalidade |
| --- | --- | --- |
| `{$ZT_VIRT_PROXMOX_VE.HOST.STATUS}` | `1` | Habilita os triggers. Use `0` para silenciar o host. |
| `{$ZT_VIRT_PROXMOX_VE.HOST}` | `127.0.0.1` | Host ou IP da API do Proxmox VE. |
| `{$ZT_VIRT_PROXMOX_VE.PORT}` | `8006` | Porta HTTPS da API. |
| `{$ZT_VIRT_PROXMOX_VE.SCHEME}` | `https` | Esquema da URL. |
| `{$ZT_VIRT_PROXMOX_VE.TOKEN}` | vazio | Token de API completo no formato `usuario@realm!tokenid=segredo`. |
| `{$ZT_VIRT_PROXMOX_VE.TIMEOUT}` | `10s` | Timeout dos itens HTTP Agent e das LLDs. |
| `{$ZT_VIRT_PROXMOX_VE.LLD.DELAY}` | `1h` | Intervalo das regras de descoberta. |
| `{$ZT_VIRT_PROXMOX_VE.CPU.HIGH}` | `85` | Limite de CPU em percentual. |
| `{$ZT_VIRT_PROXMOX_VE.MEMORY.HIGH}` | `85` | Limite de memoria em percentual. |
| `{$ZT_VIRT_PROXMOX_VE.STORAGE.HIGH}` | `90` | Limite de uso de storage em percentual. |
| `{$ZT_VIRT_PROXMOX_VE.DISK.HIGH}` | `90` | Limite de uso de disco em percentual. |
| `{$ZT_VIRT_PROXMOX_VE.BACKUP.MAX.AGE}` | `48h` | Janela maxima sem backup. |
| `{$ZT_VIRT_PROXMOX_VE.TASK.FAILURE.WINDOW}` | `15m` | Janela de analise de tarefas falhas. |
| `{$ZT_VIRT_PROXMOX_VE.VM.EXPECTED.STATUS}` | `running` | Estado esperado de VMs e containers. |
| `{$ZT_VIRT_PROXMOX_VE.VM.FILTER.TYPE.MATCHES}` | `qemu` | Seleciona VMs na LLD. |
| `{$ZT_VIRT_PROXMOX_VE.VM.FILTER.NAME.MATCHES}` | `.*` | Inclui VMs por nome. |
| `{$ZT_VIRT_PROXMOX_VE.VM.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui VMs por nome. |
| `{$ZT_VIRT_PROXMOX_VE.CONTAINER.FILTER.TYPE.MATCHES}` | `lxc` | Seleciona containers na LLD. |
| `{$ZT_VIRT_PROXMOX_VE.CONTAINER.FILTER.NAME.MATCHES}` | `.*` | Inclui containers por nome. |
| `{$ZT_VIRT_PROXMOX_VE.CONTAINER.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui containers por nome. |
| `{$ZT_VIRT_PROXMOX_VE.NODE.FILTER.NAME.MATCHES}` | `.*` | Inclui nos por nome. |
| `{$ZT_VIRT_PROXMOX_VE.NODE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui nos por nome. |
| `{$ZT_VIRT_PROXMOX_VE.STORAGE.FILTER.NAME.MATCHES}` | `.*` | Inclui storages por nome. |
| `{$ZT_VIRT_PROXMOX_VE.STORAGE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui storages por nome. |
| `{$ZT_VIRT_PROXMOX_VE.NETWORK.FILTER.NAME.MATCHES}` | `.*` | Inclui interfaces por nome. |
| `{$ZT_VIRT_PROXMOX_VE.NETWORK.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui interfaces por nome. |
| `{$ZT_VIRT_PROXMOX_VE.DISK.NODE}` | `pve` | No consultado pela LLD de discos. |
| `{$ZT_VIRT_PROXMOX_VE.DISK.FILTER.NAME.MATCHES}` | `.*` | Inclui discos por dispositivo. |
| `{$ZT_VIRT_PROXMOX_VE.DISK.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui discos por dispositivo. |
| `{$ZT_VIRT_PROXMOX_VE.BACKUP.NODE}` | `pve` | No usado para consultar backups. |
| `{$ZT_VIRT_PROXMOX_VE.BACKUP.STORAGE}` | `backup` | Storage usado para detectar backups recentes. |
| `{$ZT_VIRT_PROXMOX_VE.BACKUP.FILTER.NAME.MATCHES}` | `.*` | Inclui jobs de backup por id. |
| `{$ZT_VIRT_PROXMOX_VE.BACKUP.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui jobs de backup por id. |
| `{$ZT_VIRT_PROXMOX_VE.TASK.FILTER.NAME.MATCHES}` | `.*` | Inclui tarefas por tipo. |
| `{$ZT_VIRT_PROXMOX_VE.TASK.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui tarefas por tipo. |
| `{$ZT_VIRT_PROXMOX_VE.HA.FILTER.NAME.MATCHES}` | `.*` | Inclui recursos de HA por sid. |
| `{$ZT_VIRT_PROXMOX_VE.HA.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui recursos de HA por sid. |
| `{$ZT_VIRT_PROXMOX_VE.FIREWALL.FILTER.NAME.MATCHES}` | `.*` | Inclui regras de firewall por acao. |
| `{$ZT_VIRT_PROXMOX_VE.FIREWALL.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui regras de firewall por acao. |
| `{$ZT_VIRT_PROXMOX_VE.CHANNEL.NATIVE}` | `1` | Flag do canal `native`. Use `0` para desativar os triggers nativos. |
| `{$ZT_VIRT_PROXMOX_VE.CHANNEL.OTEX.HTTP}` | `0` | Flag do canal `otex_http`. Nao e exigido pelo YAML. |
| `{$ZT_VIRT_PROXMOX_VE.API.URL}` | vazio | Endpoint HTTP/JSON OTEX opcional, nao usado pelo YAML. |

## Itens e metricas

O template define 12 itens de host e 30 prototipos de item. Todas as chaves usam o prefixo `proxmox.ve.`.

| Chave | Tipo | Unidade | Uso |
| --- | --- | --- | --- |
| `proxmox.ve.version` | CHAR | - | Versao da API e disponibilidade |
| `proxmox.ve.api.availability` | UNSIGNED | - | Sinal 1 quando a API responde |
| `proxmox.ve.cluster.quorum` | UNSIGNED | - | Trigger de quorum perdido |
| `proxmox.ve.cluster.cpu` | FLOAT | % | Trigger de CPU alta |
| `proxmox.ve.cluster.memory.util` | FLOAT | % | Trigger de memoria alta |
| `proxmox.ve.cluster.nodes.total` | UNSIGNED | count | Contexto do cluster |
| `proxmox.ve.cluster.tasks.failed` | UNSIGNED | count | Trigger de task falha |
| `proxmox.ve.firewall.rules.count` | UNSIGNED | count | Trigger de firewall sem regras |
| `proxmox.ve.ha.resources.total` | UNSIGNED | count | Trigger de HA sem recursos |
| `proxmox.ve.storage.total` | UNSIGNED | B | Denominador do trigger de storage cheio |
| `proxmox.ve.storage.used` | UNSIGNED | B | Numerador do trigger de storage cheio |
| `proxmox.ve.backup.recent.global` | UNSIGNED | uptime | Trigger de backup recente ausente |
| `proxmox.ve.vm.status[{#VMID}]` | CHAR | - | VM parada inesperadamente |
| `proxmox.ve.vm.cpu[{#VMID}]` | FLOAT | % | CPU alta da VM |
| `proxmox.ve.vm.memory.used[{#VMID}]` | UNSIGNED | B | Memoria da VM |
| `proxmox.ve.vm.memory.total[{#VMID}]` | UNSIGNED | B | Denominador de memoria da VM |
| `proxmox.ve.vm.disk.used[{#VMID}]` | UNSIGNED | B | Uso de disco da VM |
| `proxmox.ve.vm.disk.total[{#VMID}]` | UNSIGNED | B | Disco alocado da VM |
| `proxmox.ve.container.status[{#VMID}]` | CHAR | - | Container parado inesperadamente |
| `proxmox.ve.container.cpu[{#VMID}]` | FLOAT | % | CPU do container |
| `proxmox.ve.container.memory.used[{#VMID}]` | UNSIGNED | B | Memoria do container |
| `proxmox.ve.container.memory.total[{#VMID}]` | UNSIGNED | B | Denominador de memoria do container |
| `proxmox.ve.storage.used[{#NODE},{#STORAGE}]` | UNSIGNED | B | Uso por storage |
| `proxmox.ve.storage.total[{#NODE},{#STORAGE}]` | UNSIGNED | B | Capacidade por storage |
| `proxmox.ve.storage.active[{#NODE},{#STORAGE}]` | UNSIGNED | - | Storage inativo |
| `proxmox.ve.node.cpu[{#NODE}]` | FLOAT | % | CPU do no |
| `proxmox.ve.node.memory.used[{#NODE}]` | UNSIGNED | B | Memoria do no |
| `proxmox.ve.node.memory.total[{#NODE}]` | UNSIGNED | B | Capacidade de memoria do no |
| `proxmox.ve.node.uptime[{#NODE}]` | UNSIGNED | uptime | Tempo de atividade do no |
| `proxmox.ve.disk.size[{#DEV}]` | UNSIGNED | B | Tamanho do disco |
| `proxmox.ve.disk.health[{#DEV}]` | CHAR | - | Saude do disco |
| `proxmox.ve.network.address[{#NODE},{#IFACE}]` | CHAR | - | Endereco da interface |
| `proxmox.ve.network.active[{#NODE},{#IFACE}]` | UNSIGNED | - | Interface inativa |
| `proxmox.ve.task.status[{#UPID}]` | UNSIGNED | - | Estado da tarefa |
| `proxmox.ve.task.exitstatus[{#UPID}]` | CHAR | - | Resultado da tarefa |
| `proxmox.ve.backup.enabled[{#ID}]` | UNSIGNED | - | Job habilitado |
| `proxmox.ve.backup.next.run[{#ID}]` | UNSIGNED | uptime | Proxima execucao |
| `proxmox.ve.backup.recent[{#ID}]` | UNSIGNED | uptime | Backup mais recente |
| `proxmox.ve.ha.resource.state[{#SID}]` | CHAR | - | Estado do recurso HA |
| `proxmox.ve.ha.resource.status[{#SID}]` | CHAR | - | Status do recurso HA |
| `proxmox.ve.firewall.rule.action[{#POS}]` | CHAR | - | Acao da regra |
| `proxmox.ve.firewall.rule.enable[{#POS}]` | UNSIGNED | - | Regra habilitada |

## Discovery

| Regra LLD | Endpoint | Macro de filtro | Prototipos de item |
| --- | --- | --- | --- |
| `proxmox.ve.vm.discovery` | `/cluster/resources?type=vm` | `{#TYPE}`, `{#NAME}` | 6 |
| `proxmox.ve.container.discovery` | `/cluster/resources?type=vm` | `{#TYPE}`, `{#NAME}` | 4 |
| `proxmox.ve.storage.discovery` | `/cluster/resources?type=storage` | `{#STORAGE}` | 3 |
| `proxmox.ve.node.discovery` | `/cluster/resources?type=node` | `{#NODE}` | 4 |
| `proxmox.ve.disk.discovery` | `/nodes/{$ZT_VIRT_PROXMOX_VE.DISK.NODE}/disks/list` | `{#DEV}` | 2 |
| `proxmox.ve.network.discovery` | `/cluster/resources?type=network` | `{#IFACE}` | 2 |
| `proxmox.ve.task.discovery` | `/cluster/tasks` | `{#TYPE}` | 2 |
| `proxmox.ve.backup.discovery` | `/cluster/backups` | `{#ID}` | 3 |
| `proxmox.ve.ha.resource.discovery` | `/cluster/ha/resources` | `{#SID}` | 2 |
| `proxmox.ve.firewall.rule.discovery` | `/cluster/firewall/rules` | `{#ACTION}` | 2 |

Todas as regras usam `HTTP_AGENT`, `JSONPATH` em `$.data`, filtro `AND` com macros `MATCHES` e `NOT_MATCHES_REGEX`, e intervalo `{$ZT_VIRT_PROXMOX_VE.LLD.DELAY}`.

## Triggers

O template define 9 triggers de host e 16 trigger prototypes.

| Trigger | Condicao resumida | Severidade |
| --- | --- | --- |
| `Proxmox VE: API unavailable` | `nodata(proxmox.ve.version,5m)=1` | High |
| `Proxmox VE: cluster quorum lost` | `last(proxmox.ve.cluster.quorum)=0` | High |
| `Proxmox VE: high CPU utilization` | `avg(proxmox.ve.cluster.cpu,5m)` acima de `CPU.HIGH` | Warning |
| `Proxmox VE: high memory utilization` | `avg(proxmox.ve.cluster.memory.util,5m)` acima de `MEMORY.HIGH` | Warning |
| `Proxmox VE: storage almost full` | uso agregado acima de `STORAGE.HIGH` | High |
| `Proxmox VE: task failed recently` | `avg(proxmox.ve.cluster.tasks.failed,15m)>0` | Warning |
| `Proxmox VE: no recent backup` | `nodata(proxmox.ve.backup.recent.global,48h)=1` | High |
| `Proxmox VE: HA resources not configured` | `last(proxmox.ve.ha.resources.total)=0` | Warning |
| `Proxmox VE: firewall without rules` | `last(proxmox.ve.firewall.rules.count)=0` | Warning |
| `Proxmox VE: VM {#VMID} stopped unexpectedly` | `last(status)` diferente de `VM.EXPECTED.STATUS` | Warning |
| `Proxmox VE: VM {#VMID} high CPU utilization` | `avg(cpu,5m)` acima de `CPU.HIGH` | Warning |
| `Proxmox VE: VM {#VMID} high memory utilization` | uso de memoria acima de `MEMORY.HIGH` | Warning |
| `Proxmox VE: VM {#VMID} high disk usage` | uso de disco acima de `DISK.HIGH` | Warning |
| `Proxmox VE: container {#VMID} stopped unexpectedly` | `last(status)` diferente de `VM.EXPECTED.STATUS` | Warning |
| `Proxmox VE: container {#VMID} high memory utilization` | uso de memoria acima de `MEMORY.HIGH` | Warning |
| `Proxmox VE: storage {#STORAGE} on {#NODE} almost full` | uso por storage acima de `STORAGE.HIGH` | Warning |
| `Proxmox VE: storage {#STORAGE} on {#NODE} inactive` | `last(active)=0` | Warning |
| `Proxmox VE: node {#NODE} high CPU utilization` | `avg(cpu,5m)` acima de `CPU.HIGH` | Warning |
| `Proxmox VE: node {#NODE} high memory utilization` | uso de memoria acima de `MEMORY.HIGH` | Warning |
| `Proxmox VE: disk {#DEV} health is not OK` | `last(health)` diferente de `OK` | Warning |
| `Proxmox VE: network {#IFACE} on {#NODE} inactive` | `last(active)=0` | Warning |
| `Proxmox VE: task {#UPID} failed` | status encerrado e `exitstatus` diferente de `OK` | Warning |
| `Proxmox VE: backup job {#ID} has no recent backup` | job habilitado e `nodata(recent,BACKUP.MAX.AGE)` | High |
| `Proxmox VE: HA resource {#SID} not started` | `last(state)` diferente de `started` | Warning |
| `Proxmox VE: firewall rule {#POS} disabled` | `last(enable)=0` | Warning |

## Dependencias

- Todos os triggers exceto `Proxmox VE: API unavailable` dependem desse trigger de indisponibilidade.
- Os trigger prototypes tambem dependem do trigger de indisponibilidade para evitar ruido durante falha da API.
- Expressoes usam `avg()`, `last()` e `nodata()` com a condicao `{$ZT_VIRT_PROXMOX_VE.HOST.STATUS}=1` e o flag `{$ZT_VIRT_PROXMOX_VE.CHANNEL.NATIVE}=1`.
- Nenhuma dependencia exige o OTEX.

## Integracao com o exporter OTEX

- Exporter: `otex-proxmox-ve` 0.1.0. Contrato: `proxmox_ve.inventory.v1.0.0`.
- Entidades do contrato: `cluster`, `node`, `vm`, `container`, `storage`, `network`, `disk`, `task`, `backup`, `ha_resource` e `firewall_rule`.
- O canal `otex_http` e opcional. Habilite a flag `{$ZT_VIRT_PROXMOX_VE.CHANNEL.OTEX.HTTP}` apenas na documentacao da sua pipeline; o YAML nao consome diretamente o lote OTEX.
- Para usar os dois canais, mantenha `CHANNEL.NATIVE=1` para os triggers nativos e trate os alertas do OTEX em regras separadas, evitando duplicidade.
- A tag `otex.contract` facilita filtrar itens e triggers por contrato no Zabbix.

## Instalacao

1. Confirme que o Zabbix e 8.0 ou superior e que o server/proxy alcanca a API do Proxmox VE.
2. Crie um token de API somente leitura no Proxmox VE e copie o valor completo.
3. Importe `templates/virt/zt-virt-proxmox-ve.yaml` em *Data collection -> Templates -> Import*.
4. Associe o template ao host Zabbix que representa o cluster. O grupo criado e `ztg-virt/proxmox`.
5. Defina `{$ZT_VIRT_PROXMOX_VE.HOST}`, `PORT`, `SCHEME` e `TOKEN` no nivel de host ou template. Marque `TOKEN` como macro secreta.
6. Ajuste `DISK.NODE`, `BACKUP.NODE` e `BACKUP.STORAGE` para os nos e storage reais do ambiente.
7. Ajuste limiares, filtros de LLD e `VM.EXPECTED.STATUS` conforme a politica operacional.
8. Opcionalmente configure `otex-proxmox-ve` 0.1.0 e seu adapter HTTP/JSON fora deste template.

## Testes

```bash
cd zt
python3 -m unittest tests/test_zt_virt_proxmox_ve.py tests/test_zt_backup_proxmox_pbs.py -v
```

O teste valida identidade, grupo, versao, presenca de LLDs, macros, triggers, UUIDs unicos e deterministicos, chaves unicas e a regeneracao byte a byte do YAML.

## Limitacoes

1. O template cobre telemetria de infraestrutura Proxmox VE, nao metricas internas de convidados. Para convidados Linux, use `zt-os-linux`.
2. A API do Proxmox VE nao fornece uma unica visao de discos de todos os nos. A LLD de discos usa a macro `DISK.NODE`; para multiplos nos, associe o template a hosts separados ou ajuste a macro.
3. A deteccao de backup recente depende dos macros `BACKUP.NODE` e `BACKUP.STORAGE`. Jobs com storage diferente exigem ajuste ou templates separados.
4. O trigger de VM/container parado usa `VM.EXPECTED.STATUS`. Maquinas mantidas desligadas de proposito devem ser excluidas pelos filtros de LLD ou ter a macro ajustada.
5. `verify_peer` e `verify_host` estao desativados para aceitar certificados autoassinados padrao do Proxmox VE.
6. Alguns campos de `next-run` e `exitstatus` podem ser omitidos pela API em versoes antigas; nesses casos os itens ficam sem valor.
7. O canal OTEX e opcional; este template nao implementa parsing do lote nem conversao de contrato.

## Historico de versoes

| Versao | Data | Mudancas |
| --- | --- | --- |
| `1.0.0` | 2026-11-30 | Versao inicial com 12 itens, 10 LLDs, 30 prototipos, 25 triggers, 42 macros e tags de contrato. |
