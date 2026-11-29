# Arquitetura ZT

## Propósito

ZT traduz dados operacionais em configuração Zabbix: templates, itens, discovery, triggers, macros, gráficos e dashboards.

## Escopo

- templates versionados no formato `zabbix_export`;
- convenções de nomenclatura por família;
- documentação de instalação, permissões e segurança;
- testes de importação, discovery, coleta e tratamento de falhas;
- exemplos de configuração de Agent/Agent 2 e fontes nativas.

## Limites

ZT não implementa exporters, coletores ou SDKs. Quando uma fonte não possui API/suporte nativo, o dado deve ser produzido pelo OTEX e consumido aqui.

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

- Template: `zt-<família>-<tecnologia>`, ex.: `zt-ct-podman`.
- Item key: `zt.<família>.<tecnologia>.<objeto>.<métrica>[...]`.
- LLD key: `zt.<família>.<tecnologia>.<objeto>.discovery[...]`.
- Macros: `{$ZT_<FAMÍLIA>_<TECNOLOGIA>_...}`.

### Estrutura de template

1. **Item mestre raw**: uma chamada por endpoint, com `history: '0'`.
2. **Normalização**: JS/JSONPath transforma a resposta em estrutura estável.
3. **LLD**: dependentes do item normalizado, com `lld_macro_paths` explícitos.
4. **Itens dependentes**: um campo por métrica, com `error_handler` adequado.
5. **Triggers**: configuráveis por macros, com dependências para erros de coleta.

### Tratamento de falhas

- API indisponível → item mestre com valor de erro; trigger global de coleta.
- Campo ausente → `DISCARD_VALUE` ou valor padrão documentado.
- LLD sem dados → `[]`, nunca `ZBX_NOTSUPPORTED` em massa.
- Containers/pods removidos → itens expiram pelo mecanismo de LLD do Zabbix.

## Versionamento

Cada template declara:

- versão mínima do Zabbix;
- versão mínima da tecnologia monitorada;
- versão do contrato de dados consumido, quando aplicável.

Mudanças em chaves de itens são quebráveis e exigem nova versão do template.

## Relação com o OTEX

- OTEX publica contratos; ZT consome.
- O template `zt-ct-podman` usa a API nativa do Podman enquanto o contrato `podman.inventory.v1` do OTEX não é implementado.
- Quando o contrato existir, o mesmo template poderá alternar de fonte via macro, sem mudar chaves públicas.
