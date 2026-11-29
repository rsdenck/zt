# Integração ZT ↔ OTEX

## Papéis

- **OTEX** instrumenta, coleta e normaliza.
- **ZT** consome e apresenta no Zabbix.

O contrato completo está no OTEX: `docs/INTEGRATION-ZT.md`.

## Regras para templates ZT

1. Consumir apenas contratos estáveis, com `contract_version`.
2. Declarar no README do template qual versão mínima do contrato é aceita.
3. Não importar código do OTEX nem duplicar lógica de coleta.
4. Usar macros para selecionar o canal (`native`, `otex_http`, `otex_file`) quando mais de uma fonte existir.

## Canais aceitos

| Canal | Exemplo de consumo |
| --- | --- |
| Nativo | `web.page.get[...]`, `docker.*`, SNMP, JMX |
| OTEX HTTP | `http.poll[...]` / `web.page.get[...]` contra exporter OTEX |
| OTEX arquivo | `vfs.file.get[...]` com JSON normalizado |
| OTLP | consultas APM no frontend Zabbix |

## Contrato `podman.inventory.v1` (planejado)

Campos mínimos esperados pelo `zt-ct-podman` quando a fonte mudar de API nativa para OTEX:

```json
{
  "entity": "podman_context",
  "id": "root",
  "source": "otex-podman",
  "contract_version": "1.0.0",
  "timestamp": "2026-11-29T00:00:00Z",
  "containers": [],
  "pods": [],
  "stats": []
}
```

Até que esse módulo exista, o template usa diretamente:

- `/v6.0.0/libpod/info`
- `/v6.0.0/libpod/containers/json?all=true`
- `/v6.0.0/libpod/containers/stats?stream=false`
- `/v6.0.0/libpod/containers/{name}/json`
- `/v6.0.0/libpod/pods/json`
- `/v6.0.0/libpod/system/df`

Nenhum desses caminhos depende de código OTEX.

## Rootful e rootless

Uma instância do template monitora **um contexto Podman** (um socket/endpoint). Para rootful + rootless:

- rootful: `podman system service` como root em uma porta;
- rootless: `podman system service` como usuário comum em outra porta;
- crie uma instância lógica por contexto, com `{$ZT_CT_PODMAN.PORT}` diferente.

O template não inventa agregação multi-socket não suportada pelo Agent 2.
