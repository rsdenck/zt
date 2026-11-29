# ZT — Zabbix Template Collection

ZT é a coleção de templates Zabbix profissionais, padronizados e reutilizáveis da plataforma. Ele representa a camada de **monitoramento e observabilidade**, consumindo dados coletados por Zabbix Agent/Agent 2, SNMP, HTTP/APIs e integrações produzidas pelo repositório **[OTEX](https://github.com/rsdenck/otex)**.

## Responsabilidades

| Camada | Repositório | Responsabilidade |
| --- | --- | --- |
| Instrumentação/coleta | OTEX | Exporters, collectors, OTEL, adapters e normalização |
| Monitoramento/observabilidade | ZT | Templates, LLD, itens, triggers, macros, gráficos e dashboards |

ZT **não duplica** instrumentação. Sempre que possível, o template consome mecanismos nativos da tecnologia monitorada ou contratos públicos do OTEX.

## Nomenclatura por famílias

| Família | Uso |
| --- | --- |
| `zt-ct-*` | Containers e pods (Podman, Docker, Kubernetes, etc.) |
| `zt-db-*` | Bancos de dados |
| `zt-os-*` | Sistemas operacionais e hosts |
| `zt-net-*` | Rede e balanceadores |
| `zt-app-*` | Aplicações e serviços |
| `zt-apm-*` | Integrações APM/OpenTelemetry |

O primeiro template da coleção é [`zt-ct-podman`](templates/containers/zt-ct-podman.yaml).

## Estrutura

```text
zt/
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── INTEGRATION-OTEX.md
│   └── TESTING.md
├── templates/
│   └── containers/
│       ├── README.md
│       ├── zt-ct-podman.yaml
│       └── examples/
│           ├── podman-api.service
│           ├── podman-api-rootless.service
│           └── zabbix_agent2.conf
├── tools/
│   └── generate_zt_ct_podman.py
└── tests/
    ├── README.md
    ├── test_zt_ct_podman.py
    └── fixtures/
```

## Compatibilidade

- Zabbix **8.0+**
- Zabbix Agent 2 **8.0+** (active checks no template `zt-ct-podman`)
- Podman **5.0+** (validado em 5.8.2 com API `v6.0.0`)
- Formato de importação: `zabbix_export` YAML, versão `8.0`

## Instalação rápida

1. Configure a API REST do Podman no host (ver [`templates/containers/README.md`](templates/containers/README.md)).
2. Ajuste `{$ZT_CT_PODMAN.PORT}` no host/template.
3. Importe `templates/containers/zt-ct-podman.yaml` em *Data collection → Templates → Import*.
4. Associe o template ao host Zabbix cujo nome seja igual ao `Hostname` do Agent 2 (active checks).

## Contrato OTEX ↔ ZT

Resumo em [`docs/INTEGRATION-OTEX.md`](docs/INTEGRATION-OTEX.md). O contrato completo é mantido no OTEX em `docs/INTEGRATION-ZT.md`.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Consulte [`docs/TESTING.md`](docs/TESTING.md) para testes ao vivo com API do Podman e Zabbix.

## Contribuição

- Use a família correta no nome do template.
- Todo template deve ter README com pré-requisitos, macros, limitações e compatibilidade.
- Gere YAML pelo script em `tools/` quando aplicável; não edite UUIDs manualmente.
- Não adicione código de instrumentação neste repositório; contribua no OTEX.

## Licença

Consulte `LICENSE` quando presente. Templates derivados de fontes oficiais mantêm os respectivos créditos no cabeçalho do arquivo.
