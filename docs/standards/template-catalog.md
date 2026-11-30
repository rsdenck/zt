# Catálogo oficial de templates ZT

Este catálogo é a lista canônica de templates do ZT e de sua correspondência com os exporters do OTEX. Nomenclatura obrigatória: [`naming.md`](naming.md). Detalhes de integração: [`../INTEGRATION-OTEX.md`](../INTEGRATION-OTEX.md).

> A correspondência ZT ↔ OTEX é uma relação lógica entre projetos independentes. Ela não cria dependência de instalação, build ou execução: o ZT continua funcional com os mecanismos nativos do Zabbix.

## Correspondência obrigatória

| Template ZT | Grupo ZT | Exporter OTEX | Estado | Contrato |
| --- | --- | --- | --- | --- |
| `zt-ct-podman` | `ztg-container/podman` | `otex-podman` | ativo | `podman.inventory.v2.0.0` |
| `zt-os-linux` | `ztg-os/linux` | `otex-linux` | ativo | `linux.inventory.v1.0.0` |
| `zt-sec-linux` | `ztg-sec/linux` | `otex-cyber-linux` | reservado, sem contrato definido | `nao implementar ainda` |
| `zt-stg-ceph` | `ztg-stg/ceph` | `otex-ceph` | planejado | `nao definido` |
| `zt-stg-nfs` | `ztg-stg/nfs` | `otex-nfs` | planejado | `nao definido` |
| `zt-stg-s3` | `ztg-stg/s3` | `otex-s3` | planejado | `nao definido` |
| `zt-stg-iscsi` | `ztg-stg/iscsi` | `otex-iscsi` | planejado | `nao definido` |
| `zt-ct-docker` | `ztg-container/docker` | `otex-docker` | planejado | `nao definido` |
| `zt-ct-kubernetes` | `ztg-container/kubernetes` | `otex-kubernetes` | planejado | `nao definido` |
| `zt-virt-proxmox-ve` | `ztg-virt/proxmox` | `otex-proxmox-ve` | ativo | `proxmox_ve.inventory.v1.0.0` |
| `zt-backup-proxmox-pbs` | `ztg-backup/proxmox` | `otex-proxmox-pbs` | ativo | `proxmox_pbs.inventory.v1.0.0` |
| `zt-sec-zeek` | `ztg-sec/ids` | `otex-zeek` | planejado | `nao definido` |
| `zt-sec-suricata` | `ztg-sec/ids` | `otex-suricata` | planejado | `nao definido` |
| `zt-db-pgsql` | `ztg-db/pgsql` | `otex-postgresql` | planejado | `nao definido` |
| `zt-db-redis` | `ztg-db/redis` | `otex-redis` | planejado | `nao definido` |

## Estados

| Estado | Significado |
| --- | --- |
| ativo | Template implementado e contrato de telemetria publicado e validado. O ZT pode consumir o contrato quando o canal OTEX for escolhido. |
| reservado | Nome canônico reservado no catálogo, sem template criado até existir contrato de telemetria validado. Não implementar ainda. |
| planejado | Correspondência futura. Sem template e sem contrato definido. Não criar itens nem métricas inventadas. |

Nenhum item de estado "reservado" ou "planejado" deve ser implementado apenas para preencher o catálogo. Um novo template entra no catálogo como ativo somente após a validação do contrato de telemetria e dos testes do template no Zabbix 8.0.

## Contratos ativos

| Módulo OTEX | Contrato | Fonte canônica |
| --- | --- | --- |
| `otex-podman` `0.2.0` | `podman.inventory.v2.0.0` | `docs/TELEMETRY-CONTRACT.md` no repositório OTEX |
| `otex-linux` `0.1.0` | `linux.inventory.v1.0.0` | `docs/TELEMETRY-CONTRACT.md` no repositório OTEX |

O contrato Podman `v2.0.0` é uma versão major em relação à `v1.0.0`: a forma do lote mudou e consumidores que validam a estrutura devem usar a versão atual. O ZT não duplica coleta: para uma mesma métrica, existe uma única fonte por instância do template, com o canal nativo como padrão.
