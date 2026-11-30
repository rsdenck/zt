# zt-ct-podman: containers e pods Podman

Template Zabbix para monitorar **containers e pods Podman** a partir do host, usando a API REST nativa do Podman e **active checks** do Zabbix Agent 2 (`web.page.get`). Não é necessário instalar agente Zabbix dentro dos containers.

Arquivo canônico: [`zt-ct-podman.yaml`](zt-ct-podman.yaml). Gerado por [`tools/generate_zt_ct_podman.py`](../../tools/generate_zt_ct_podman.py). Não edite UUIDs manualmente.

Grupo canônico: `ztg-container/podman` (grupo raiz `ztg-container`, subgrupo `podman`), conforme [`docs/standards/naming.md`](../../docs/standards/naming.md). Nome do template: `zt-ct-podman`.

## Propósito e escopo

Monitorar, por contexto Podman (rootful ou rootless):

- descoberta dinâmica de containers (inclusive parados) e pods;
- estado/ciclo de vida, exit code, uptime e contador de reinicializações;
- CPU, memória, processos, block I/O;
- rede por interface (RX/TX bytes, pacotes, erros, drops e taxas);
- healthcheck, runtime, política de restart, imagem, ID, portas publicadas;
- mounts (origem, destino, tipo, RW, modo, propagação, opções);
- associação container ↔ pod;
- indicadores do host Podman (versão, CPU, memória, swap, totais de containers/imagens);
- triggers configuráveis por macros e com dependência do trigger de falha de coleta.

## Limites de responsabilidade

Este template **não instrumenta aplicações** e **não substitui o OTEX**. Ele apenas traduz campos já expostos pela API do Podman em itens/triggers Zabbix. Para telemetria de aplicação, use OTEX + APM/OTLP.

O exporter correspondente é `otex-podman`, com contrato ativo `podman.inventory.v2.0.0`, publicado no OTEX em `docs/TELEMETRY-CONTRACT.md`. O canal padrão deste template continua sendo a API nativa do Podman via Agent 2, sem exigir o exporter. Não há coleta duplicada: cada métrica tem uma única fonte por instância do template. O mapa completo de correspondências está em [`docs/standards/template-catalog.md`](../../docs/standards/template-catalog.md).

## Compatibilidade

| Componente | Versão mínima | Validado |
| --- | --- | --- |
| Zabbix | 8.0 | 8.0.0 |
| Zabbix Agent 2 (active checks) | 8.0 | Agent 2 8.0.0 |
| Podman | 5.x com API `v6.0.0` | 5.8.2 |
| Formato de importação | `zabbix_export` 8.0 | YAML |

## Instalação

### 1. Expor a API local do Podman

**Rootful (systemd):**

```ini
# /etc/systemd/system/zt-podman-api.service
[Unit]
Description=Podman REST API for ZT zt-ct-podman
After=network.target

[Service]
ExecStart=/usr/bin/podman system service --time=0 tcp:127.0.0.1:8088
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now zt-podman-api
curl -fsS http://127.0.0.1:8088/v6.0.0/libpod/_ping
```

**Rootless (systemd --user):**

```ini
# ~/.config/systemd/user/zt-podman-api.service
[Unit]
Description=Podman REST API (rootless) for ZT zt-ct-podman

[Service]
ExecStart=/usr/bin/podman system service --time=0 tcp:127.0.0.1:8089
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
```

```bash
loginctl enable-linger "$USER"
systemctl --user enable --now zt-podman-api
curl -fsS http://127.0.0.1:8089/v6.0.0/libpod/_ping
```

Use portas diferentes para cada contexto. O template monitora **um endpoint por instância**.

### 2. Segurança

A API do Podman escuta em localhost e **não possui autenticação**. Qualquer processo local com acesso ao porto pode executar ações permitidas ao usuário do serviço.

Recomendações:

- vincular sempre a `127.0.0.1`, nunca `0.0.0.0`;
- rodar rootless sempre que possível;
- restringir o usuário do serviço com `sudo -u <usuario>` ou `User=` no unit;
- não expor o porto via firewall/port forwarding;
- auditar o unit e o socket com `ss -ltnp`.

### 3. Agente Zabbix

Nenhum `UserParameter` é necessário: o template usa **active checks** e o item nativo `web.page.get[]` do Agent 2. O agente deve estar instalado **no mesmo host** da API para que `127.0.0.1` seja o host correto. Se o agente rodar em container, ajuste `{$ZT_CT_PODMAN.HOST}` para um endpoint alcançável.

Como são active checks, o `Hostname` configurado no `zabbix_agent2.conf` precisa ser igual ao nome do host no Zabbix e `ServerActive` precisa apontar para o Zabbix server/proxy. Se o agente estiver em container, use o IP/host do endpoint conforme topologia.

### 4. Importar e associar

1. Zabbix → *Data collection* → *Templates* → *Import*.
2. Selecione `zt-ct-podman.yaml` com regras de importação padrão.
3. Abra o template → *Macros* → ajuste `{$ZT_CT_PODMAN.PORT}`.
4. Associe o template ao host Zabbix que representa o host Podman.

## Rootful + rootless no mesmo host

Uma instância do template observa exatamente um contexto Podman. Para monitorar rootful e rootless no mesmo servidor:

| Contexto | API | Host lógico Zabbix | Macro |
| --- | --- | --- | --- |
| rootful | `127.0.0.1:8088` | `srv01-podman-root` | `{$ZT_CT_PODMAN.PORT}=8088` |
| rootless `user1` | `127.0.0.1:8089` | `srv01-podman-user1` | `{$ZT_CT_PODMAN.PORT}=8089` |

Cada host lógico usa o mesmo template. Como o template usa active checks, cada contexto precisa de um `Hostname` distinto no Agent 2 (ou instâncias separadas do agente); um único processo de Agent 2 só responde por um hostname. Isso evita inventar agregação multi-socket que o Agent 2 não fornece nativamente.

## Macros principais

| Macro | Default | Finalidade |
| --- | --- | --- |
| `{$ZT_CT_PODMAN.HOST}` | `127.0.0.1` | Host do endpoint da API |
| `{$ZT_CT_PODMAN.PORT}` | `8088` | Porto do contexto Podman |
| `{$ZT_CT_PODMAN.CONTAINER.FILTER.NAME.MATCHES}` | `.*` | Filtro LLD por nome |
| `{$ZT_CT_PODMAN.CONTAINER.FILTER.NAME.NOT_MATCHES}` | `CHANGE_IF_NEEDED` | Exclusão LLD por nome |
| `{$ZT_CT_PODMAN.CONTAINER.FILTER.IMAGE.MATCHES}` | `.*` | Filtro LLD por imagem |
| `{$ZT_CT_PODMAN.CONTAINER.FILTER.POD.MATCHES}` | `.*` | Filtro LLD por pod |
| `{$ZT_CT_PODMAN.CONTAINER.NORMAL_STATE}` | `running` | Estado esperado; aceita macro contextual por container |
| `{$ZT_CT_PODMAN.CONTAINER.CPU.HIGH}` | `80` | Limite de CPU (%) por container |
| `{$ZT_CT_PODMAN.CONTAINER.MEMORY.HIGH}` | `80` | Limite de memória (%) por container |
| `{$ZT_CT_PODMAN.CONTAINER.RESTART.ALERT}` | `1` | Habilita trigger de restart |
| `{$ZT_CT_PODMAN.CONTAINER.HEALTH.ALERT_ON_STARTING}` | `0` | Alerta enquanto healthcheck está `starting` |
| `{$ZT_CT_PODMAN.POD.NORMAL_STATUS}` | `1` | Código normal do pod (1=Running) |
| `{$ZT_CT_PODMAN.POD.FILTER.NAME.MATCHES}` | `.*` | Filtro LLD por pod |
| `{$ZT_CT_PODMAN.MOUNT.FILTER.DESTINATION.MATCHES}` | `.*` | Filtro LLD por mount |
| `{$ZT_CT_PODMAN.NETWORK.FILTER.INTERFACE.MATCHES}` | `.*` | Filtro LLD por interface |
| `{$ZT_CT_PODMAN.HOST.CPU.HIGH}` | `80` | Limite de CPU do host |
| `{$ZT_CT_PODMAN.HOST.MEMORY.HIGH}` | `80` | Limite de memória do host |

Macros com suporte contextual podem ser sobrescritas por container/pod, por exemplo:

```text
{$ZT_CT_PODMAN.CONTAINER.CPU.HIGH:"zbx-pgsql-01"} = 90
{$ZT_CT_PODMAN.CONTAINER.NORMAL_STATE:"zbx-etcd-01"} = exited
```

## Chaves e LLDs

### Itens mestres (raw/history 0)

- `web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/info]`
- `web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/containers/json?all=true]`
- `web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/containers/stats?stream=false]`
- `web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/pods/json]`
- `web.page.get[http://{$ZT_CT_PODMAN.HOST}:{$ZT_CT_PODMAN.PORT}/v6.0.0/libpod/system/df]`

### Regras de descoberta

- `zt.podman.containers.discovery`: containers, inclusive parados;
- `zt.podman.container.networks.discovery[{#CONTAINER.ID}]`: interfaces de rede;
- `web.page.get[.../containers/{#CONTAINER.NAME}/json?placebo=mounts]`: mounts (LLD ativo filho);
- `zt.podman.pods.discovery`: pods.

### Famílias de itens dependentes

- `zt.podman.container.*`: estado, imagem, pod, portas, restarts, CPU, memória, processos, uptime, block I/O, health;
- `zt.podman.container.network.*`: RX/TX bytes/pacotes/erros/drops e taxas;
- `zt.podman.container.mount.*`: detalhes de montagem;
- `zt.podman.pod.*`: status, containers, restarts, namespace, redes;
- `zt.podman.host.*`, `zt.podman.containers.*`, `zt.podman.images.*`: visão do host;
- `zt.podman.api.error`: erro de coleta da API.

## Triggers

| Trigger | Condição resumida | Severidade |
| --- | --- | --- |
| API data collection failure | `zt.podman.api.error` não vazio | High |
| Container not in normal state | state ≠ macro | Warning |
| Container restarted | contador aumentou e macro habilitada | Warning |
| High CPU / Memory | média em 5 min > limite | Warning |
| Unhealthy | código de health = 0 | High |
| Healthcheck starting | código = 2 e macro habilitada | Info |
| Network errors | contador de erros variou | Warning |
| Pod abnormal status | status ≠ macro | Warning |
| Host CPU / Memory high | limites do host | Warning |
| Podman version changed | `change()` na versão | Info |

Todos os triggers de container/pod dependem de `ZT Podman: API data collection failure`.

## Tratamento de falhas

- Resposta HTTP inesperada → item mestre vira JSON `{"error":...,"data":null}` e o trigger global dispara.
- LLD vazio ou inválido → `[]`/`{}`; itens órfãos expiram pelo LLD nativo do Zabbix.
- Campo ausente em item dependente → `DISCARD_VALUE` ou valor padrão documentado (`unknown` para estado).
- `State.Health` ausente → health code `3` (`none`), sem alarme por padrão.

## Limitações conhecidas

1. Um template monitora um contexto Podman/endpoint; com active checks, multi-contexto exige múltiplos hosts lógicos com hostnames distintos no Agent 2.
2. A API local não tem autenticação; a segurança depende de bind em localhost e permissões do usuário.
3. Health é obtido de `/containers/{name}/json` e só é significativo se o container tiver healthcheck.
4. Estatísticas de pod são derivadas da lista de containers; não há endpoint único de estatísticas agregadas por pod.
5. `/system/df` pode ser lento em hosts com muitos layers; o item tem intervalo de 1 min e pode gerar valor em atraso nesses casos.
6. Campos ausentes em versões antigas do Podman são descartados, não inventados.
7. Sem agente dentro dos containers; a coleta ocorre no host.
8. Com a API indisponível, os LLDs de containers e pods retornam `[]` (via `CHECK_NOT_SUPPORTED`), mas o LLD filho de mounts fica `NOTSUPPORTED`: o Zabbix não aceita `CHECK_NOT_SUPPORTED` em regras de descoberta.

## Validação

```bash
cd zt
python3 -m unittest discover -s tests -v
```

Consulte [`../../docs/TESTING.md`](../../docs/TESTING.md) para o procedimento de importação e validação ao vivo no Zabbix 8.
