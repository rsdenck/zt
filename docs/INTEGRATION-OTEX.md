# Integração ZT ↔ OTEX

## Papéis e independência

- **OTEX** instrumenta, coleta e normaliza, com componentes próprios de execução em Go.
- **ZT** consome e apresenta no Zabbix por templates, itens, LLD, triggers, macros e dashboards.

Os projetos são independentes. O ZT continua funcional com mecanismos nativos do Zabbix (Agent/Agent 2, HTTP Agent, trapper/sender, SNMP, APIs) mesmo sem o OTEX instalado. A correspondência entre templates ZT e exporters OTEX é obrigatória como catálogo lógico, mas não cria dependência de build, instalação ou execução.

O catálogo completo, com grupos e estados, está em [`standards/template-catalog.md`](standards/template-catalog.md).

## Correspondência obrigatória

| Template ZT | Exporter OTEX | Estado | Contrato |
| --- | --- | --- | --- |
| zt-ct-podman | otex-podman | ativo | podman.inventory.v2.0.0 |
| zt-os-linux | otex-linux | ativo | linux.inventory.v1.0.0 |
| zt-sec-linux | otex-cyber-linux | reservado, sem contrato definido | nao implementar ainda |
| zt-stg-ceph | otex-ceph | planejado | nao definido |
| zt-stg-nfs | otex-nfs | planejado | nao definido |
| zt-stg-s3 | otex-s3 | planejado | nao definido |
| zt-stg-iscsi | otex-iscsi | planejado | nao definido |
| zt-ct-docker | otex-docker | planejado | nao definido |
| zt-ct-kubernetes | otex-kubernetes | planejado | nao definido |
| zt-virt-proxmox-ve | otex-proxmox-ve | ativo | proxmox_ve.inventory.v1.0.0 |
| zt-backup-proxmox-pbs | otex-proxmox-pbs | ativo | proxmox_pbs.inventory.v1.0.0 |
| zt-sec-zeek | otex-zeek | planejado | nao definido |
| zt-sec-suricata | otex-suricata | planejado | nao definido |
| zt-db-pgsql | otex-postgresql | planejado | nao definido |
| zt-db-redis | otex-redis | planejado | nao definido |

Significado dos estados:

- **ativo**: template implementado e contrato publicado e validado.
- **reservado**: nome canônico reservado no catálogo, sem template criado até existir contrato de telemetria validado. Não implementar ainda e não inventar métricas.
- **planejado**: correspondência futura, sem template e sem contrato definido. Não criar itens nem métricas inventadas.

## Fonte dos contratos

O contrato completo é publicado no repositório OTEX em `docs/TELEMETRY-CONTRACT.md`, não mais em `docs/INTEGRATION-ZT.md`. O ZT declara apenas a versão mínima do contrato que aceita, sem conhecer a implementação interna do exporter.

### Contrato Podman (ativo)

- Módulo: `otex-podman` `0.2.0`.
- Contrato: `podman.inventory.v2.0.0`, publicado em `docs/TELEMETRY-CONTRACT.md`; detalhes do catálogo em `podman/contract/README.md` no OTEX.
- O lote declara `source`, `contract_version`, `timestamp`, `observations`, `discoveries`, `logs` e `traces`. Cada observação identifica `entity` e `id` e carrega `metrics`, com `labels` opcional.
- `v2.0.0` é uma versão major em relação à `v1.0.0`: a forma do lote mudou e consumidores que validam a estrutura devem usar a versão atual.
- O template `zt-ct-podman` continua usando a API nativa do Podman como canal padrão. A adoção do contrato OTEX é opcional e não altera as chaves públicas do template.

### Contrato Linux (ativo)

- Módulo: `otex-linux` `0.1.0`.
- Contrato: `linux.inventory.v1.0.0`, publicado no mesmo documento `docs/TELEMETRY-CONTRACT.md` do OTEX.
- O template `zt-os-linux` corresponde a esse exporter. A lista de entidades e descobertas publicadas é mantida no contrato do OTEX, sem duplicação neste repositório.

## Canais de coleta aceitos

O canal nativo continua sendo o padrão sempre que a coleta nativa do Zabbix for suficiente. Quando tecnicamente validado para um template, os demais canais são aceitos:

| Canal | Uso no ZT | Exemplo |
| --- | --- | --- |
| Nativo (padrão) | API da tecnologia, Agent/Agent 2, SNMP, JMX ou endpoint próprio | `web.page.get[...]`, `http.poll[...]`, SNMP |
| HTTP Agent | JSON normalizado publicado pelo OTEX | `http.poll[...]` ou `web.page.get[...]` contra endpoint HTTP/JSON |
| Trapper/sender | OTEX envia o lote ao Zabbix | item trapper alimentado por Zabbix Sender |
| OTLP | Métricas, logs e traces via collector | integração com Zabbix APM/OTLP |

## Regras para templates ZT

1. Consumir apenas contratos publicados e com `contract_version` explícita, declarando no README do template a versão mínima aceita.
2. Não importar código do OTEX nem duplicar lógica de coleta.
3. **Não duplicar coleta**: para uma mesma métrica, existe uma única fonte por host/instância do template. O canal nativo é o padrão; o OTEX é opcional.
4. Usar macros para selecionar o canal quando mais de uma fonte existir, sem alterar chaves públicas.
5. Documentar no README do template o canal padrão, os canais suportados e a necessidade ou não de Zabbix Agent.
6. Não criar template, item ou métrica para integrações reservadas ou planejadas enquanto não houver contrato validado.

## Canal nativo do zt-ct-podman

Atualmente o template consulta diretamente:

- `/v6.0.0/libpod/info`
- `/v6.0.0/libpod/containers/json?all=true`
- `/v6.0.0/libpod/containers/stats?stream=false`
- `/v6.0.0/libpod/containers/{name}/json`
- `/v6.0.0/libpod/pods/json`
- `/v6.0.0/libpod/system/df`

Nenhum desses caminhos depende de código OTEX.

## Rootful e rootless

Uma instância do template monitora **um contexto Podman** (um socket/endpoint). Para rootful + rootless:

- rootful: `podman system service` como root em uma porta;
- rootless: `podman system service` como usuário comum em outra porta;
- crie uma instância lógica por contexto, com `{$ZT_CT_PODMAN.PORT}` diferente.

O template não inventa agregação multi-socket não suportada pelo Agent 2.
