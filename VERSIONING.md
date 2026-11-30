# Versionamento - Projeto ZT (Zabbix Templates)

## Política

Cada template ZT adota versionamento Semantic Versioning (SemVer) independente.

Formato: `MAJOR.MINOR.PATCH`

- **MAJOR**: mudanças incompatíveis (remoção de itens, triggers, macros)
- **MINOR**: novos itens, triggers, discovery rules retrocompatíveis
- **PATCH**: correções de bugs, ajustes de expressões de trigger

## Templates e versões atuais

| Template | Versão | Grupo | OTEX correspondente |
|----------|--------|-------|---------------------|
| zt-container-podman | v0.1.0 | ztg-container/podman | otex-podman |
| zt-container-docker | v0.1.0 | ztg-container/docker | otex-docker |
| zt-db-postgresql | v0.1.0 | ztg-db | otex-postgresql |
| zt-db-etcd | v0.1.0 | ztg-db | otex-etcd |
| zt-db-clickhouse | v0.1.0 | ztg-db | otex-clickhouse |
| zt-app-zabbix-server | v0.1.0 | ztg-app | — |
| zt-app-zabbix-proxy | v0.1.0 | ztg-app | — |
| zt-app-web-service | v0.1.0 | ztg-app | — |
| zt-middleware-otel-collector | v0.1.0 | ztg-middleware | — |
| zt-web-nginx | v0.1.0 | ztg-web | — |
| zt-net-haproxy | v0.1.0 | ztg-net | — |
| zt-virt-proxmox-ve | v0.1.0 | ztg-virt/proxmox | otex-proxmox-ve |
| zt-backup-proxmox-pbs | v0.1.0 | ztg-backup/proxmox | otex-proxmox-pbs |

## Processo de release

Cada release deve conter:

1. Tag Git no formato `zt-<template>/vMAJOR.MINOR.PATCH`
2. CHANGELOG.md atualizado
3. Release notes
4. Arquivo YAML de exportação do Zabbix 8.0
5. Documentação de instalação e compatibilidade

## Integração OTEX ↔ ZT

Cada template documenta seu agente OTEX correspondente, versão mínima compatível, versão do contrato de telemetria, método de exportação e frequência de coleta.
