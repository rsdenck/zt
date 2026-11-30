# zt-backup-proxmox-pbs - backup Proxmox Backup Server

Template Zabbix 8.0 para monitorar o **Proxmox Backup Server** usando a API REST nativa via itens `HTTP_AGENT` com preprocessamento `JSONPATH`. O template nao exige o exporter OTEX para funcionar. O contrato `proxmox_pbs.inventory.v1.0.0` do `otex-proxmox-pbs` 0.1.0 e documentado como canal alternativo opcional.

Arquivo canonico: [`zt-backup-proxmox-pbs.yaml`](zt-backup-proxmox-pbs.yaml). Gerado por [`tools/generate_zt_backup_proxmox_pbs.py`](../../tools/generate_zt_backup_proxmox_pbs.py), nao edite UUIDs manualmente.

Nome do template: `zt-backup-proxmox-pbs`. Grupo: `ztg-backup/proxmox`. Contrato OTEX associado: `proxmox_pbs.inventory.v1.0.0`. Exporter correspondente: `otex-proxmox-pbs` 0.1.0.

## Objetivo

- Acompanhar disponibilidade da API, versao, CPU, memoria e uso agregado de datastores.
- Descobrir datastores, namespaces, snapshots, tarefas, grupos de backup, remotes, sync jobs, verify jobs, unidades e midias de fita, pools, nos, discos e interfaces.
- Alertar para backup recente ausente, verify job falho, garbage collection com erro e tarefas falhas.
- Oferecer limiares e filtros de LLD configuraveis por macros, com dependencia do trigger de indisponibilidade.
- Manter compatibilidade futura com o contrato `proxmox_pbs.inventory.v1.0.0` sem criar dependencia de instalacao do OTEX.

## Tecnologia

| Item | Valor |
| --- | --- |
| Formato de importacao | `zabbix_export` versao `8.0` |
| Template ZT | `zt-backup-proxmox-pbs` |
| Grupo ZT | `ztg-backup/proxmox` |
| Coleta padrao | Zabbix HTTP Agent (`HTTP_AGENT`) nas APIs `/api2/json/...` do PBS |
| Preprocessamento | `JSONPATH` e `JAVASCRIPT` para agregacoes e contagens |
| Canal opcional | `otex-proxmox-pbs` 0.1.0 via HTTP/JSON |
| Contrato opcional | `proxmox_pbs.inventory.v1.0.0` |
| Tags padrao | `component=backup`, `class=backup`, `source=native+otex`, `otex.contract=proxmox_pbs.inventory.v1.0.0` |

## Arquitetura de coleta

```text
Zabbix server/proxy
   |  HTTP Agent GET https://{$HOST}:{$PORT}/api2/json/...
   v
Proxmox Backup Server API (PBSAPIToken)
   |  /version, /nodes, /status/datastore-usage, /tasks,
   |  /config/{sync,verify,remote,tape/*}, /admin/datastore/{store}/{groups,snapshots,namespace}
   v
JSONPATH + JAVASCRIPT  ->  itens, LLDs, trigger prototypes, triggers e macros do zt-backup-proxmox-pbs

Canal opcional (fora do YAML do template):
otex-proxmox-pbs  ->  contrato proxmox_pbs.inventory.v1.0.0  ->  adapter HTTP/JSON externo
                  ->  consumidor separado, sem exigencia pelo template
```

As URLs usam as macros `{$ZT_BACKUP_PROXMOX_PBS.SCHEME}`, `HOST`, `PORT` e `TOKEN`. O header `Authorization: PBSAPIToken={$ZT_BACKUP_PROXMOX_PBS.TOKEN}` e enviado em todos os itens e LLDs. Nenhum item exige `{$ZT_BACKUP_PROXMOX_PBS.API.URL}`; essa macro existe apenas para documentar o endpoint opcional do OTEX.

## Requisitos

- Zabbix 8.0 ou superior, com suporte a itens do tipo HTTP Agent.
- Proxmox Backup Server 2 ou superior com API REST `/api2/json` alcancavel pelo Zabbix server ou proxy.
- Token de API com permissoes de leitura. O valor deve estar na macro `{$ZT_BACKUP_PROXMOX_PBS.TOKEN}`.
- Conectividade HTTPS entre Zabbix server/proxy e a porta `8007` do PBS, ou a porta definida na macro `PORT`.
- Certificados autoassinados sao aceitos porque `verify_peer` e `verify_host` estao desativados no export. Ajuste esses campos apos a importacao se usar certificado valido.
- Nenhum `UserParameter` e necessario.

## Permissoes minimas do token

- Crie um token de API no PBS e armazene o valor completo `tokenid=segredo` na macro `TOKEN`.
- O minimo funcional e uma role somente leitura, por exemplo `PBSDatastoreAudit` nos datastores monitorados, com `Sys.Audit` em `/` para `/version`, `/nodes` e `/tasks`.
- Para `config/remote`, `config/sync`, `config/verify`, `config/tape/*` e `admin/datastore/*`, a role precisa de permissao de leitura nesses caminhos. Conceda apenas leitura.
- Nao conceda `Datastore.Modify`, `Datastore.AllocateSpace` ou permissoes de escrita: o template somente faz `GET`.
- Se a macro `TOKEN` estiver vazia, os itens HTTP Agent ficarao sem dados e o trigger de indisponibilidade sera o unico sinal confiavel.

## Compatibilidade

| Componente | Versao minima | Validado |
| --- | --- | --- |
| Zabbix | 8.0 | 8.0 |
| Proxmox Backup Server | 2.x | 3.x |
| Formato de importacao | `zabbix_export` 8.0 | YAML |
| Contrato OTEX opcional | `proxmox_pbs.inventory.v1.0.0` | `otex-proxmox-pbs` 0.1.0 |

## Metodos de coleta

### Nativo, usado pelo YAML

- Identidade e disponibilidade: `proxmox-pbs.version`, `proxmox-pbs.api.availability`.
- Servidor: `server.cpu`, `server.memory.util`.
- Datastores e tarefas: `datastore.total`, `datastore.used`, `proxmox-pbs.tasks.failed`, `gc.failed`, `verify.failed`, `sync.failed`, `remote.count`, `tape.media.count`.
- Backup recente: `proxmox-pbs.backup.recent.global` consulta `/admin/datastore/{#DATASTORE}/groups`.
- LLDs com `JSONPATH` em `$.data` e prototipos que leem campos como `used`, `total`, `last-backup`, `last-state`, `exitstatus`, `verify-state`, `label` e `cidr`.
- Agregacoes de CPU, memoria, capacidade, contagem e falhas usam uma etapa `JAVASCRIPT` apos o `JSONPATH`.

### OTEX, opcional e fora do YAML

O `otex-proxmox-pbs` 0.1.0 publica lotes de inventario conforme `proxmox_pbs.inventory.v1.0.0`. As entidades previstas no contrato e cobertas por este template sao `server`, `datastore`, `datastore_namespace`, `snapshot`, `backup_group`, `task`, `remote`, `sync_job`, `verify_job`, `tape_drive`, `tape_media`, `tape_pool`, `node`, `disk` e `interface`. O YAML nao interpreta esse lote: ele apenas declara a tag `otex.contract` e a macro `API.URL` para documentar a integracao. O consumidor do contrato pode ser uma pipeline separada, sem substituir os itens nativos.

## Macros

| Macro | Default | Finalidade |
| --- | --- | --- |
| `{$ZT_BACKUP_PROXMOX_PBS.HOST.STATUS}` | `1` | Habilita os triggers. Use `0` para silenciar o host. |
| `{$ZT_BACKUP_PROXMOX_PBS.HOST}` | `127.0.0.1` | Host ou IP da API do PBS. |
| `{$ZT_BACKUP_PROXMOX_PBS.PORT}` | `8007` | Porta HTTPS da API. |
| `{$ZT_BACKUP_PROXMOX_PBS.SCHEME}` | `https` | Esquema da URL. |
| `{$ZT_BACKUP_PROXMOX_PBS.TOKEN}` | vazio | Token de API completo no formato `tokenid=segredo`. |
| `{$ZT_BACKUP_PROXMOX_PBS.TIMEOUT}` | `10s` | Timeout dos itens HTTP Agent e das LLDs. |
| `{$ZT_BACKUP_PROXMOX_PBS.LLD.DELAY}` | `1h` | Intervalo das regras de descoberta. |
| `{$ZT_BACKUP_PROXMOX_PBS.CPU.HIGH}` | `85` | Limite de CPU em percentual. |
| `{$ZT_BACKUP_PROXMOX_PBS.MEMORY.HIGH}` | `85` | Limite de memoria em percentual. |
| `{$ZT_BACKUP_PROXMOX_PBS.STORAGE.HIGH}` | `90` | Limite de uso de datastore em percentual. |
| `{$ZT_BACKUP_PROXMOX_PBS.DISK.HIGH}` | `90` | Limite de uso de disco em percentual. |
| `{$ZT_BACKUP_PROXMOX_PBS.BACKUP.MAX.AGE}` | `48h` | Janela maxima sem backup. |
| `{$ZT_BACKUP_PROXMOX_PBS.BACKUP.MAX.AGE.SEC}` | `172800` | A mesma janela em segundos. |
| `{$ZT_BACKUP_PROXMOX_PBS.TASK.FAILURE.WINDOW}` | `15m` | Janela de analise de tarefas falhas. |
| `{$ZT_BACKUP_PROXMOX_PBS.DATASTORE}` | `backup` | Datastore usado pelas LLDs de namespace, snapshot e grupo. |
| `{$ZT_BACKUP_PROXMOX_PBS.VMID}` | `100` | VMID usado pela LLD de snapshots. |
| `{$ZT_BACKUP_PROXMOX_PBS.DISK.NODE}` | `pbs` | No usado pela LLD de discos. |
| `{$ZT_BACKUP_PROXMOX_PBS.NET.NODE}` | `pbs` | No usado pela LLD de interfaces. |
| `{$ZT_BACKUP_PROXMOX_PBS.DATASTORE.FILTER.NAME.MATCHES}` | `.*` | Inclui datastores por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.DATASTORE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui datastores por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.NAMESPACE.FILTER.NAME.MATCHES}` | `.*` | Inclui namespaces por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.NAMESPACE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui namespaces por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.SNAPSHOT.FILTER.NAME.MATCHES}` | `.*` | Inclui snapshots por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.SNAPSHOT.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui snapshots por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.TASK.FILTER.NAME.MATCHES}` | `.*` | Inclui tarefas por tipo. |
| `{$ZT_BACKUP_PROXMOX_PBS.TASK.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui tarefas por tipo. |
| `{$ZT_BACKUP_PROXMOX_PBS.BACKUP.GROUP.FILTER.NAME.MATCHES}` | `.*` | Inclui grupos de backup por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.BACKUP.GROUP.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui grupos de backup por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.REMOTE.FILTER.NAME.MATCHES}` | `.*` | Inclui remotes por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.REMOTE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui remotes por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.SYNC.FILTER.NAME.MATCHES}` | `.*` | Inclui sync jobs por id. |
| `{$ZT_BACKUP_PROXMOX_PBS.SYNC.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui sync jobs por id. |
| `{$ZT_BACKUP_PROXMOX_PBS.VERIFY.FILTER.NAME.MATCHES}` | `.*` | Inclui verify jobs por id. |
| `{$ZT_BACKUP_PROXMOX_PBS.VERIFY.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui verify jobs por id. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.DRIVE.FILTER.NAME.MATCHES}` | `.*` | Inclui unidades de fita por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.DRIVE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui unidades de fita por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.MEDIA.FILTER.NAME.MATCHES}` | `.*` | Inclui midias de fita por rotulo. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.MEDIA.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui midias de fita por rotulo. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.POOL.FILTER.NAME.MATCHES}` | `.*` | Inclui pools de fita por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.TAPE.POOL.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui pools de fita por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.NODE.FILTER.NAME.MATCHES}` | `.*` | Inclui nos por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.NODE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui nos por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.DISK.FILTER.NAME.MATCHES}` | `.*` | Inclui discos por dispositivo. |
| `{$ZT_BACKUP_PROXMOX_PBS.DISK.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui discos por dispositivo. |
| `{$ZT_BACKUP_PROXMOX_PBS.INTERFACE.FILTER.NAME.MATCHES}` | `.*` | Inclui interfaces por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.INTERFACE.FILTER.NAME.NOT_MATCHES}` | `^$` | Exclui interfaces por nome. |
| `{$ZT_BACKUP_PROXMOX_PBS.CHANNEL.NATIVE}` | `1` | Flag do canal `native`. Use `0` para desativar os triggers nativos. |
| `{$ZT_BACKUP_PROXMOX_PBS.CHANNEL.OTEX.HTTP}` | `0` | Flag do canal `otex_http`. Nao e exigido pelo YAML. |
| `{$ZT_BACKUP_PROXMOX_PBS.API.URL}` | vazio | Endpoint HTTP/JSON OTEX opcional, nao usado pelo YAML. |

## Itens e metricas

O template define 13 itens de host e 36 prototipos de item. Todas as chaves usam o prefixo `proxmox-pbs.`.

| Chave | Tipo | Unidade | Uso |
| --- | --- | --- | --- |
| `proxmox-pbs.version` | CHAR | - | Versao da API e disponibilidade |
| `proxmox-pbs.api.availability` | UNSIGNED | - | Sinal 1 quando a API responde |
| `proxmox-pbs.server.cpu` | FLOAT | % | Trigger de CPU alta |
| `proxmox-pbs.server.memory.util` | FLOAT | % | Trigger de memoria alta |
| `proxmox-pbs.datastore.total` | UNSIGNED | B | Denominador do trigger de datastore cheio |
| `proxmox-pbs.datastore.used` | UNSIGNED | B | Numerador do trigger de datastore cheio |
| `proxmox-pbs.tasks.failed` | UNSIGNED | count | Trigger de task falha |
| `proxmox-pbs.gc.failed` | UNSIGNED | count | Trigger de garbage collection com erro |
| `proxmox-pbs.verify.failed` | UNSIGNED | count | Trigger de verify job falho |
| `proxmox-pbs.sync.failed` | UNSIGNED | count | Trigger de sync job falho |
| `proxmox-pbs.remote.count` | UNSIGNED | count | Contexto de remotes |
| `proxmox-pbs.tape.media.count` | UNSIGNED | count | Contexto de fitas |
| `proxmox-pbs.backup.recent.global` | UNSIGNED | uptime | Trigger de backup recente ausente |
| `proxmox-pbs.datastore.used[{#DATASTORE}]` | UNSIGNED | B | Uso por datastore |
| `proxmox-pbs.datastore.total[{#DATASTORE}]` | UNSIGNED | B | Capacidade por datastore |
| `proxmox-pbs.datastore.avail[{#DATASTORE}]` | UNSIGNED | B | Espaco disponivel |
| `proxmox-pbs.namespace.name[{#NS}]` | CHAR | - | Nome do namespace |
| `proxmox-pbs.namespace.parent[{#NS}]` | CHAR | - | Namespace pai |
| `proxmox-pbs.snapshot.size[{#SNAPSHOT}]` | UNSIGNED | B | Tamanho do snapshot |
| `proxmox-pbs.snapshot.time[{#SNAPSHOT}]` | UNSIGNED | uptime | Timestamp do snapshot |
| `proxmox-pbs.snapshot.verify.state[{#SNAPSHOT}]` | CHAR | - | Verificacao do snapshot |
| `proxmox-pbs.task.status[{#UPID}]` | UNSIGNED | - | Estado da tarefa |
| `proxmox-pbs.task.exitstatus[{#UPID}]` | CHAR | - | Resultado da tarefa |
| `proxmox-pbs.backup.group.last.backup[{#GROUP}]` | UNSIGNED | uptime | Ultimo backup do grupo |
| `proxmox-pbs.backup.group.last.verify[{#GROUP}]` | UNSIGNED | uptime | Ultima verificacao |
| `proxmox-pbs.backup.group.verify.state[{#GROUP}]` | CHAR | - | Estado de verificacao |
| `proxmox-pbs.backup.group.snapshots[{#GROUP}]` | UNSIGNED | count | Quantidade de snapshots |
| `proxmox-pbs.remote.host[{#NAME}]` | CHAR | - | Host do remote |
| `proxmox-pbs.remote.port[{#NAME}]` | UNSIGNED | - | Porta do remote |
| `proxmox-pbs.sync.job.last.run[{#ID}]` | UNSIGNED | uptime | Ultima execucao do sync |
| `proxmox-pbs.sync.job.last.state[{#ID}]` | CHAR | - | Estado do sync |
| `proxmox-pbs.sync.job.duration[{#ID}]` | UNSIGNED | uptime | Duracao do sync |
| `proxmox-pbs.verify.job.last.run[{#ID}]` | UNSIGNED | uptime | Ultima execucao do verify |
| `proxmox-pbs.verify.job.last.state[{#ID}]` | CHAR | - | Estado do verify |
| `proxmox-pbs.verify.job.duration[{#ID}]` | UNSIGNED | uptime | Duracao do verify |
| `proxmox-pbs.tape.drive.model[{#NAME}]` | CHAR | - | Modelo da unidade |
| `proxmox-pbs.tape.drive.empty[{#NAME}]` | UNSIGNED | - | Unidade vazia |
| `proxmox-pbs.tape.media.state[{#LABEL}]` | CHAR | - | Estado da midia |
| `proxmox-pbs.tape.media.used[{#LABEL}]` | UNSIGNED | B | Uso da midia |
| `proxmox-pbs.tape.pool.retention[{#NAME}]` | UNSIGNED | uptime | Retencao do pool |
| `proxmox-pbs.tape.pool.max.growth[{#NAME}]` | UNSIGNED | B | Crescimento maximo |
| `proxmox-pbs.node.cpu[{#NODE}]` | FLOAT | % | CPU do no |
| `proxmox-pbs.node.status[{#NODE}]` | CHAR | - | Estado do no |
| `proxmox-pbs.node.uptime[{#NODE}]` | UNSIGNED | uptime | Tempo de atividade |
| `proxmox-pbs.disk.size[{#DEV}]` | UNSIGNED | B | Tamanho do disco |
| `proxmox-pbs.disk.health[{#DEV}]` | CHAR | - | Saude do disco |
| `proxmox-pbs.disk.type[{#DEV}]` | CHAR | - | Tipo do disco |
| `proxmox-pbs.interface.address[{#IFACE}]` | CHAR | - | Endereco da interface |
| `proxmox-pbs.interface.type[{#IFACE}]` | CHAR | - | Tipo da interface |

## Discovery

| Regra LLD | Endpoint | Macro de filtro | Prototipos de item |
| --- | --- | --- | --- |
| `proxmox-pbs.datastore.discovery` | `/status/datastore-usage` | `{#DATASTORE}` | 3 |
| `proxmox-pbs.namespace.discovery` | `/admin/datastore/{$ZT_BACKUP_PROXMOX_PBS.DATASTORE}/namespace` | `{#NS}` | 2 |
| `proxmox-pbs.snapshot.discovery` | `/admin/datastore/{DATASTORE}/snapshots?vmid={VMID}` | `{#SNAPSHOT}` | 3 |
| `proxmox-pbs.task.discovery` | `/tasks` | `{#TYPE}` | 2 |
| `proxmox-pbs.backup.group.discovery` | `/admin/datastore/{DATASTORE}/groups` | `{#GROUP}` | 4 |
| `proxmox-pbs.remote.discovery` | `/config/remote` | `{#NAME}` | 2 |
| `proxmox-pbs.sync.job.discovery` | `/config/sync` | `{#ID}` | 3 |
| `proxmox-pbs.verify.job.discovery` | `/config/verify` | `{#ID}` | 3 |
| `proxmox-pbs.tape.drive.discovery` | `/config/tape/drive` | `{#NAME}` | 2 |
| `proxmox-pbs.tape.media.discovery` | `/config/tape/media` | `{#LABEL}` | 2 |
| `proxmox-pbs.tape.pool.discovery` | `/config/tape/pool` | `{#NAME}` | 2 |
| `proxmox-pbs.node.discovery` | `/nodes` | `{#NODE}` | 3 |
| `proxmox-pbs.disk.discovery` | `/nodes/{$ZT_BACKUP_PROXMOX_PBS.DISK.NODE}/disks/list` | `{#DEV}` | 3 |
| `proxmox-pbs.interface.discovery` | `/nodes/{$ZT_BACKUP_PROXMOX_PBS.NET.NODE}/network` | `{#IFACE}` | 2 |

Todas as regras usam `HTTP_AGENT`, `JSONPATH` em `$.data`, filtro `AND` com macros `MATCHES` e `NOT_MATCHES_REGEX`, e intervalo `{$ZT_BACKUP_PROXMOX_PBS.LLD.DELAY}`.

## Triggers

O template define 9 triggers de host e 10 trigger prototypes.

| Trigger | Condicao resumida | Severidade |
| --- | --- | --- |
| `Proxmox PBS: API unavailable` | `nodata(proxmox-pbs.version,5m)=1` | High |
| `Proxmox PBS: high CPU utilization` | `avg(server.cpu,5m)` acima de `CPU.HIGH` | Warning |
| `Proxmox PBS: high memory utilization` | `avg(server.memory.util,5m)` acima de `MEMORY.HIGH` | Warning |
| `Proxmox PBS: datastore almost full` | uso agregado acima de `STORAGE.HIGH` | High |
| `Proxmox PBS: task failed recently` | `avg(tasks.failed,15m)>0` | Warning |
| `Proxmox PBS: no recent backup` | `nodata(backup.recent.global,48h)=1` | High |
| `Proxmox PBS: verify job failed` | `last(verify.failed)>0` | High |
| `Proxmox PBS: sync job failed` | `last(sync.failed)>0` | Warning |
| `Proxmox PBS: garbage collection failed` | `last(gc.failed)>0` | High |
| `Proxmox PBS: datastore {#DATASTORE} almost full` | uso do datastore acima de `STORAGE.HIGH` | Warning |
| `Proxmox PBS: snapshot {#SNAPSHOT} verification failed` | `last(verify.state)` diferente de `ok` | Warning |
| `Proxmox PBS: task {#UPID} failed` | status encerrado e `exitstatus` diferente de `OK` | Warning |
| `Proxmox PBS: backup group {#GROUP} has no recent backup` | `now()-last(last-backup)` acima de `BACKUP.MAX.AGE.SEC` | Warning |
| `Proxmox PBS: backup group {#GROUP} has no backup data` | `nodata(last-backup,48h)=1` | Warning |
| `Proxmox PBS: sync job {#ID} failed` | `last(last-state)` diferente de `ok` | Warning |
| `Proxmox PBS: verify job {#ID} failed` | `last(last-state)` diferente de `ok` | Warning |
| `Proxmox PBS: node {#NODE} high CPU utilization` | `avg(cpu,5m)` acima de `CPU.HIGH` | Warning |
| `Proxmox PBS: node {#NODE} not online` | `last(status)` diferente de `online` | Warning |
| `Proxmox PBS: disk {#DEV} health is not OK` | `last(health)` diferente de `OK` | Warning |

## Dependencias

- Todos os triggers exceto `Proxmox PBS: API unavailable` dependem desse trigger de indisponibilidade.
- Os trigger prototypes tambem dependem do trigger de indisponibilidade.
- Expressoes usam `avg()`, `last()`, `now()` e `nodata()` com a condicao `{$ZT_BACKUP_PROXMOX_PBS.HOST.STATUS}=1` e o flag `{$ZT_BACKUP_PROXMOX_PBS.CHANNEL.NATIVE}=1`.
- `BACKUP.MAX.AGE` cobre o `nodata()` e `BACKUP.MAX.AGE.SEC` cobre a comparacao com `now()`. Mantenha os dois valores coerentes.
- Nenhuma dependencia exige o OTEX.

## Integracao com o exporter OTEX

- Exporter: `otex-proxmox-pbs` 0.1.0. Contrato: `proxmox_pbs.inventory.v1.0.0`.
- Entidades do contrato cobertas pelo template: `server`, `datastore`, `datastore_namespace`, `snapshot`, `backup_group`, `task`, `remote`, `sync_job`, `verify_job`, `tape_drive`, `tape_media`, `tape_pool`, `node`, `disk` e `interface`.
- O canal `otex_http` e opcional. Habilite a flag `{$ZT_BACKUP_PROXMOX_PBS.CHANNEL.OTEX.HTTP}` apenas na documentacao da sua pipeline; o YAML nao consome diretamente o lote OTEX.
- Para usar os dois canais, mantenha `CHANNEL.NATIVE=1` para os triggers nativos e trate os alertas do OTEX em regras separadas, evitando duplicidade.
- A tag `otex.contract` facilita filtrar itens e triggers por contrato no Zabbix.

## Instalacao

1. Confirme que o Zabbix e 8.0 ou superior e que o server/proxy alcanca a API do PBS.
2. Crie um token de API somente leitura no PBS e copie o valor completo.
3. Importe `templates/backup/zt-backup-proxmox-pbs.yaml` em *Data collection -> Templates -> Import*.
4. Associe o template ao host Zabbix que representa o servidor PBS. O grupo criado e `ztg-backup/proxmox`.
5. Defina `{$ZT_BACKUP_PROXMOX_PBS.HOST}`, `PORT`, `SCHEME` e `TOKEN` no nivel de host ou template. Marque `TOKEN` como macro secreta.
6. Ajuste `DATASTORE`, `VMID`, `DISK.NODE` e `NET.NODE` para o ambiente real.
7. Ajuste limiares, filtros de LLD e a janela de backup conforme a politica de retencao.
8. Opcionalmente configure `otex-proxmox-pbs` 0.1.0 e seu adapter HTTP/JSON fora deste template.

## Testes

```bash
cd zt
python3 -m unittest tests/test_zt_virt_proxmox_ve.py tests/test_zt_backup_proxmox_pbs.py -v
```

O teste valida identidade, grupo, versao, presenca de LLDs, macros, triggers, UUIDs unicos e deterministicos, chaves unicas e a regeneracao byte a byte do YAML.

## Limitacoes

1. O template cobre telemetria de backup e infraestrutura do PBS, nao metricas internas de convidados nem conteudo de backups.
2. A API do PBS pode omitir `last-backup` ou `last-verify` para grupos sem execucoes. Nesses casos os itens ficam sem valor e os triggers de nodata podem aparecer.
3. As LLDs de namespace, snapshot e backup group usam a macro `DATASTORE`. Para varios datastores, associe o template a hosts separados ou ajuste a macro.
4. A LLD de snapshots usa um unico `VMID`. Ajuste a macro ou crie um host por VM com necessidade de inventario de snapshots.
5. `verify_peer` e `verify_host` estao desativados para aceitar certificados autoassinados padrao do PBS.
6. Alguns campos de `tape/*` e `config/verify` podem nao existir em versoes antigas; os itens correspondentes ficarao sem valor.
7. O canal OTEX e opcional; este template nao implementa parsing do lote nem conversao de contrato.

## Historico de versoes

| Versao | Data | Mudancas |
| --- | --- | --- |
| `1.0.0` | 2026-11-30 | Versao inicial com 13 itens, 14 LLDs, 36 prototipos, 19 triggers, 49 macros e tags de contrato. |
