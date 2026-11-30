# Changelog - ZT (Zabbix Template Collection)

Todas as mudancas relevantes sao documentadas aqui. Formato baseado em Keep a Changelog e SemVer.

## [1.0.0] - 2026-11-30

### Adicionado
- `zt-ct-podman` - Template de observabilidade para containers e pods Podman
- `zt-os-linux` - Template de observabilidade para sistema operacional Linux
- `zt-virt-proxmox-ve` - Template de observabilidade para Proxmox VE
- `zt-backup-proxmox-pbs` - Template de observabilidade para Proxmox Backup Server
- `zt-web-traefik` - Template de observabilidade para Traefik
- `zt-app-springboot` - Template de observabilidade para Spring Boot
- `zt-web-nginx` - Template de observabilidade para Nginx
- `zt-db-postgresql` - Template de observabilidade para PostgreSQL
- `zt-os-linux-otex` - Template de observabilidade para Linux via otex-linux (Zabbix Sender/trapper)
- `zt-ct-podman-otex` - Template de observabilidade para Podman via otex-podman (Zabbix Sender/trapper)

### Substituicao do Zabbix Agent 2
- `zt-os-linux-otex` substitui `Linux by Zabbix agent active` (coleta CPU, memória, load, processos, rede, disco, filesystem, etc.)
- `zt-ct-podman-otex` substitui `Docker by Zabbix agent 2 (active)` (coleta containers, stats, images, volumes, networks, pods)
- Os exporters OTEX enviam dados via protocolo Zabbix Sender para o servidor Zabbix (porta 10051)
- Nenhuma interface de agente Zabbix e necessaria nos hosts monitorados

### Padronizacao
- Nomenclatura conforme padrao oficial: `zt-<area>-<servico>`
- Grupos de templates: `ztg-<area>/<subarea>`
- Descricao: `rsdenck | provider/autor: rsdenck/zt`
- Vendor: `rsdenck/zt`, versao `1.0.0`
- Todos os templates com LLD (Low-Level Discovery)

### Contrato OTEX
- `zt-ct-podman` <-> `otex-podman`
- `zt-os-linux` <-> `otex-linux`
- `zt-virt-proxmox-ve` <-> `otex-proxmox-ve`
- `zt-backup-proxmox-pbs` <-> `otex-proxmox-pbs`
- `zt-web-traefik` <-> `otex-traefik`
- `zt-app-springboot` <-> `otex-springboot`
- `zt-web-nginx` <-> `otex-nginx`
- `zt-db-postgresql` <-> `otex-postgres`
