# ZT: Zabbix Template Collection

ZT é a coleção de templates Zabbix 8.0, padronizados e reutilizáveis. Ele representa a camada de **monitoramento e observabilidade**, consumindo dados de mecanismos nativos do Zabbix (Agent/Agent 2, HTTP Agent, trapper/sender, SNMP, APIs) e, quando aplicável, de contratos publicados pelo repositório **[OTEX](https://github.com/rsdenck/otex)**.

## Responsabilidades

| Camada | Repositório | Responsabilidade |
| --- | --- | --- |
| Instrumentação/coleta | OTEX | Exporters em Go, collectors, OTLP, adapters e normalização |
| Monitoramento/observabilidade | ZT | Templates, LLD, itens, triggers, macros, gráficos e dashboards |

Os projetos são independentes. Sempre que a coleta nativa do Zabbix for suficiente, o template a utiliza e não cria dependência do OTEX. Quando um contrato OTEX é consumido, o ZT usa apenas o contrato versionado, sem duplicar instrumentação.

## Nomenclatura oficial

| Elemento | Padrão | Exemplo |
| --- | --- | --- |
| Grupo raiz | `ztg-<area>` | `ztg-container` |
| Subgrupo | `ztg-<area>/<subarea>` | `ztg-container/podman` |
| Template | `zt-<area>-<servico>` | `zt-ct-podman` |
| Rede | `ztg-net` | `ztg-net/firewalls` |
| Containers | `zt-ct-*` | `zt-ct-podman` |
| Storage | `zt-stg-*` | `zt-stg-ceph` |

A regra completa está em [`docs/standards/naming.md`](docs/standards/naming.md). O inventário de templates, grupos, estados e contratos está em [`docs/standards/template-catalog.md`](docs/standards/template-catalog.md).

## Estado atual do catálogo

| Template | Grupo | Estado |
| --- | --- | --- |
| `zt-ct-podman` | `ztg-container/podman` | ativo |
| `zt-os-linux` | `ztg-os/linux` | ativo |
| `zt-virt-proxmox-ve` | `ztg-virt/proxmox` | ativo |
| `zt-backup-proxmox-pbs` | `ztg-backup/proxmox` | ativo |
| `zt-sec-linux` | `ztg-sec/linux` | reservado, sem contrato definido |

`zt-sec-linux` é apenas um nome canônico reservado no catálogo: não há template criado até existir contrato de telemetria validado, e não devem ser inventadas métricas para ele. As demais correspondências, incluindo os itens planejados, estão no catálogo oficial.

## Estrutura

```text
zt/
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── INTEGRATION-OTEX.md
│   ├── TESTING.md
│   └── standards/
│       ├── naming.md
│       └── template-catalog.md
├── templates/
│   ├── containers/
│   │   ├── README.md
│   │   ├── zt-ct-podman.yaml
│   │   └── examples/
│   └── os/
│       └── zt-os-linux.yaml
│   ├── virt/
│   │   ├── README.md
│   │   └── zt-virt-proxmox-ve.yaml
│   └── backup/
│       ├── README.md
│       └── zt-backup-proxmox-pbs.yaml
├── tools/
│   ├── generate_zt_ct_podman.py
│   └── generate_zt_os_linux.py
└── tests/
    ├── README.md
    ├── test_zt_ct_podman.py
    ├── test_zt_os_linux.py
    └── fixtures/
```

## Compatibilidade

- Zabbix **8.0+**
- Zabbix Agent 2 **8.0+** (active checks no template `zt-ct-podman`)
- Podman **5.0+** (validado em 5.8.2 com API `v6.0.0`)
- Formato de importação: `zabbix_export` YAML, versão `8.0`
- Contratos OTEX ativos: `podman.inventory.v2.0.0` e `linux.inventory.v1.0.0`

## Instalação rápida

1. Configure a API REST do Podman no host (ver [`templates/containers/README.md`](templates/containers/README.md)).
2. Ajuste `{$ZT_CT_PODMAN.PORT}` no host/template.
3. Importe `templates/containers/zt-ct-podman.yaml` em *Data collection → Templates → Import*.
4. Associe o template ao host Zabbix cujo nome seja igual ao `Hostname` do Agent 2 (active checks).
5. Para hosts Linux, importe `templates/os/zt-os-linux.yaml` e associe-o ao host correspondente.

## Contrato OTEX ↔ ZT

Resumo em [`docs/INTEGRATION-OTEX.md`](docs/INTEGRATION-OTEX.md). O contrato Podman ativo é `podman.inventory.v2.0.0` e o contrato Linux ativo é `linux.inventory.v1.0.0`; a fonte canônica é `docs/TELEMETRY-CONTRACT.md` no repositório OTEX. O canal nativo continua sendo o padrão, com suporte a HTTP Agent, trapper/sender e OTLP quando aplicável e validado.

## Testes

```bash
python3 -m unittest tests/test_zt_ct_podman.py -v
python3 -m unittest tests/test_zt_os_linux.py -v
```

Consulte [`docs/TESTING.md`](docs/TESTING.md) para testes ao vivo com API do Podman e Zabbix.

## Contribuição

- Use o grupo e o nome canônicos definidos em `docs/standards/naming.md`.
- Todo template deve ter README com pré-requisitos, macros, limitações e compatibilidade.
- Gere YAML pelo script em `tools/` quando aplicável; não edite UUIDs manualmente.
- Não adicione código de instrumentação neste repositório; contribua no OTEX.
- Não crie templates nem métricas para entradas reservadas ou planejadas sem contrato validado.
- Não duplique coleta entre o canal nativo e o OTEX.

## Licença

Consulte `LICENSE` quando presente. Templates derivados de fontes oficiais mantêm os respectivos créditos no cabeçalho do arquivo.
