# Testes automatizados

Execute na raiz do repositório:

```bash
python3 -m unittest discover -s tests -v
```

## Conteúdo

- `test_zt_ct_podman.py`: valida o export YAML, unicidade de UUIDs/chaves, presença de macros, LLDs, tratamento de erros e campos exigidos nas métricas.
- `fixtures/*.json`: respostas reais e sanitizadas da API do Podman 5.8.2 usadas para validar os campos consumidos pelo template.

## Fixtures

| Arquivo | Endpoint |
| --- | --- |
| `info.json` | `/v6.0.0/libpod/info` |
| `containers.json` | `/v6.0.0/libpod/containers/json?all=true` |
| `stats.json` | `/v6.0.0/libpod/containers/stats?stream=false` |
| `pods.json` | `/v6.0.0/libpod/pods/json` |
| `container_inspect.json` | `/v6.0.0/libpod/containers/{name}/json` |
| `df.json` | `/v6.0.0/libpod/system/df` |

Dados sensíveis (comandos, variáveis de ambiente e labels) foram removidos.

## Testes ao vivo

Consulte [`../docs/TESTING.md`](../docs/TESTING.md) para importação no Zabbix 8, validação de itens e simulação de falha da API.
