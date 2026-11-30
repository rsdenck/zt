# Arquitetura ZT

## Propósito

ZT traduz dados operacionais em configuração Zabbix: templates, itens, discovery, triggers, macros, gráficos e dashboards.

## Escopo

- templates versionados no formato `zabbix_export`;
- convenções oficiais de nomenclatura para grupos (`ztg-*`) e templates (`zt-*`);
- documentação de instalação, permissões e segurança;
- testes de importação, discovery, coleta e tratamento de falhas;
- exemplos de configuração de Agent/Agent 2, HTTP Agent e fontes nativas.

## Nomenclatura oficial

A regra obrigatória está em [`standards/naming.md`](standards/naming.md) e o inventário em [`standards/template-catalog.md`](standards/template-catalog.md).

| Elemento | Padrão | Exemplo |
| --- | --- | --- |
| Grupo raiz | `ztg-<area>` | `ztg-container` |
| Subgrupo | `ztg-<area>/<subarea>` | `ztg-container/podman` |
| Template | `zt-<area>-<servico>` | `zt-ct-podman`, `zt-os-linux` |
| Rede | `ztg-net` | `ztg-net/firewalls` |
| Containers | `zt-ct-*` | `zt-ct-podman` |
| Storage | `zt-stg-*` | `zt-stg-ceph` |

Exemplos aplicados: `zt-ct-podman` pertence a `ztg-container/podman`; `zt-os-linux` pertence a `ztg-os/linux`. `zt-sec-linux` é nome reservado no catálogo, sem template criado até existir contrato de telemetria validado.

## Limites

ZT não implementa exporters, coletores ou SDKs. Quando uma fonte não possui API/suporte nativo, o dado pode ser produzido pelo OTEX e consumido aqui por contrato versionado. ZT e OTEX são projetos independentes: a correspondência entre um template e um exporter não obriga o uso do OTEX.

## Modelo de camadas

```text
Fonte nativa ou OTEX
        │  API / OTLP / JSON / Agent 2
        ▼
Item mestre (raw) no template ZT
        │  preprocessing (JSONPath/JS)
        ▼
Itens dependentes + LLD
        │
        ▼
Triggers, gráficos, dashboards
```

## Convenções

### Nomes

- Template: `zt-<area>-<servico>`, ex.: `zt-ct-podman` e `zt-os-linux`; categorias especiais mantêm `zt-ct-*` e `zt-stg-*`.
- Grupo de templates: `ztg-container/podman` para `zt-ct-podman` e `ztg-os/linux` para `zt-os-linux`.
- Item key: `zt.<tecnologia>.<objeto>.<métrica>[...]`, ex.: `zt.podman.container.state[{#CONTAINER.ID}]`.
- LLD key: `zt.<tecnologia>.<objeto>.discovery[...]`, ex.: `zt.podman.containers.discovery`.
- Macros: `{$ZT_<AREA>_<TECNOLOGIA>_...}`, ex.: `{$ZT_CT_PODMAN.PORT}`.

### Estrutura de template

1. **Item mestre raw**: uma chamada por endpoint, com `history: '0'`.
2. **Normalização**: JS/JSONPath transforma a resposta em estrutura estável.
3. **LLD**: dependentes do item normalizado, com `lld_macro_paths` explícitos.
4. **Itens dependentes**: um campo por métrica, com `error_handler` adequado.
5. **Triggers**: configuráveis por macros, com dependências para erros de coleta.

### Tratamento de falhas

- API indisponível: item mestre com valor de erro; trigger global de coleta.
- Campo ausente: `DISCARD_VALUE` ou valor padrão documentado.
- LLD sem dados: `[]`, nunca `ZBX_NOTSUPPORTED` em massa.
- Containers/pods removidos: itens expiram pelo mecanismo de LLD do Zabbix.

## Versionamento

Cada template declara:

- versão mínima do Zabbix;
- versão mínima da tecnologia monitorada;
- versão do contrato de dados consumido, quando aplicável.

Mudanças em chaves de itens são quebráveis e exigem nova versão do template.

## Relação com o OTEX

- OTEX publica contratos em `docs/TELEMETRY-CONTRACT.md`; ZT consome apenas o contrato, sem importar código do exporter.
- `zt-ct-podman` usa a API nativa do Podman como canal padrão. Seu exporter correspondente é `otex-podman`, com contrato ativo `podman.inventory.v2.0.0`.
- `zt-os-linux` corresponde a `otex-linux`, com contrato ativo `linux.inventory.v1.0.0`.
- `zt-sec-linux` corresponde a `otex-cyber-linux`, mas está reservado: sem template e sem contrato definido, não implementar ainda.
- Canais aceitos quando validados para cada template: nativo, HTTP Agent, trapper/sender e OTLP. O nativo continua sendo o padrão.
- Não duplicar coleta: para a mesma métrica, uma única fonte por host/instância do template.
- Detalhes em [`INTEGRATION-OTEX.md`](INTEGRATION-OTEX.md) e no catálogo oficial.
