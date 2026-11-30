# Changelog - ZT (Zabbix Template Collection)

Todas as mudancas relevantes sao documentadas aqui. Formato baseado em Keep a Changelog e SemVer.

## [1.0.0] - 2026-11-30

### Adicionado
- `zt-ct-podman` - Template de observabilidade para containers e pods Podman
- `zt-os-linux` - Template de observabilidade para sistema operacional Linux
- `zt-virt-proxmox-ve` - Template de observabilidade para Proxmox VE
- `zt-backup-proxmox-pbs` - Template de observabilidade para Proxmox Backup Server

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
