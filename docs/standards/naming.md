# Padrão oficial de nomenclatura ZT

Esta convenção é obrigatória para grupos de templates, templates, arquivos de distribuição e documentação do ZT. Ela se aplica a todos os templates atuais e futuros.

## Regra canônica

| Elemento | Padrão | Exemplo |
| --- | --- | --- |
| Grupo raiz | `ztg-<area>` | `ztg-sec` |
| Subgrupo | `ztg-<area>/<subarea>` | `ztg-sec/threat-intel` |
| Template | `zt-<area>-<servico>` | `zt-sec-zeek` |

Regras:

- grupos de templates sempre usam o prefixo `ztg-`;
- templates sempre usam o prefixo `zt-`;
- subgrupos usam `/` para representar hierarquia;
- cada template representa uma tecnologia ou finalidade específica;
- nomes são consistentes, previsíveis e estáveis;
- não usar nomes diferentes para a mesma tecnologia sem justificativa arquitetural.

## Exceções de categoria

Algumas categorias mantêm um prefixo próprio no nome do template, preservando a correspondência com sua família:

| Categoria | Grupo | Padrão do template | Exemplo |
| --- | --- | --- | --- |
| Sistemas operacionais | `ztg-os` | `zt-os-*` | `zt-os-linux` |
| Containers | `ztg-container` | `zt-ct-*` | `zt-ct-podman` |
| Rede | `ztg-net` | `zt-net-*` | `zt-net-firewall-pfsense` |
| Segurança | `ztg-sec` | `zt-sec-*` | `zt-sec-zeek` |
| Bancos de dados | `ztg-db` | `zt-db-*` | `zt-db-pgsql` |
| Virtualização | `ztg-virt` | `zt-virt-*` | `zt-virt-proxmox-ve` |
| Storage | `ztg-stg` | `zt-stg-*` | `zt-stg-ceph` |
| Backup | `ztg-backup` | `zt-backup-*` | `zt-backup-proxmox-pbs` |

O grupo raiz de rede é `ztg-net`. Um template de rede segue o padrão `zt-net-*`, por exemplo `zt-net-firewall-pfsense`, alocado em `ztg-net/firewalls`.

## Catálogo de grupos raiz

| Grupo raiz | Finalidade |
| --- | --- |
| `ztg-os` | Sistemas operacionais |
| `ztg-container` | Containers e runtimes |
| `ztg-app` | Aplicações |
| `ztg-web` | Servidores web |
| `ztg-mail` | Serviços de e-mail |
| `ztg-sec` | Segurança |
| `ztg-db` | Bancos de dados |
| `ztg-net` | Redes |
| `ztg-integ` | Integrações |
| `ztg-virt` | Virtualização |
| `ztg-stg` | Storage |
| `ztg-backup` | Backup e proteção de dados |
| `ztg-cloud` | Plataformas cloud |
| `ztg-middleware` | Middleware |
| `ztg-apm` | Application Performance Monitoring |

Subgrupos são criados de acordo com a tecnologia. Exemplos: `ztg-os/linux`, `ztg-container/podman`, `ztg-container/docker`, `ztg-container/kubernetes`, `ztg-sec/ids`, `ztg-db/pgsql`, `ztg-net/firewalls`, `ztg-virt/proxmox`, `ztg-stg/ceph`, `ztg-backup/proxmox`. Não criar grupos desnecessários: um subgrupo existe quando há organização real de templates daquela tecnologia.

## Exemplos aplicados

| Tecnologia | Grupo canônico | Template canônico | Estado |
| --- | --- | --- | --- |
| Podman | `ztg-container/podman` | `zt-ct-podman` | ativo |
| Linux | `ztg-os/linux` | `zt-os-linux` | ativo |
| Segurança Linux | `ztg-sec/linux` | `zt-sec-linux` | reservado |
| Ceph | `ztg-stg/ceph` | `zt-stg-ceph` | planejado |
| NFS | `ztg-stg/nfs` | `zt-stg-nfs` | planejado |
| S3 | `ztg-stg/s3` | `zt-stg-s3` | planejado |
| iSCSI | `ztg-stg/iscsi` | `zt-stg-iscsi` | planejado |
| Docker | `ztg-container/docker` | `zt-ct-docker` | planejado |
| Kubernetes | `ztg-container/kubernetes` | `zt-ct-kubernetes` | planejado |
| Proxmox VE | `ztg-virt/proxmox` | `zt-virt-proxmox-ve` | planejado |
| Proxmox Backup Server | `ztg-backup/proxmox` | `zt-backup-proxmox-pbs` | planejado |
| Zeek | `ztg-sec/ids` | `zt-sec-zeek` | planejado |
| Suricata | `ztg-sec/ids` | `zt-sec-suricata` | planejado |
| PostgreSQL | `ztg-db/pgsql` | `zt-db-pgsql` | planejado |
| Redis | `ztg-db/redis` | `zt-db-redis` | planejado |

A lista completa de correspondências, estados e contratos está em [`template-catalog.md`](template-catalog.md). O estado "reservado" indica nome canônico reservado no catálogo, sem template criado até existir contrato de telemetria validado.
