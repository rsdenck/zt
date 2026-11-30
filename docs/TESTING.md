# Testes do ZT

## Níveis de validação

| Nível | Comando | Objetivo |
| --- | --- | --- |
| Estático | `python3 -m unittest discover -s tests -v` | estrutura do export, UUIDs, macros, keys e fixtures reais |
| Estático (Linux) | `python3 -m unittest tests/test_zt_os_linux.py -v` | estrutura do template `zt-os-linux`, UUIDs, macros e contrato `linux.inventory.v1.0.0` |
| Item nativo | `zabbix_agent2 -t 'web.page.get[...]'` | confirmar que o agente acessa a API no host |
| Importação | `configuration.import` via API Zabbix 8 | confirmar que o YAML é aceito sem erros |
| Coleta | itens/LLD no frontend | confirmar dados e discovery |
| Falha | parar a API | confirmar trigger de erro e LLD vazio |

## Pré-requisitos para testes ao vivo

- Zabbix 8.0 com API JSON-RPC acessível.
- Agent 2 8.0 instalado no host Podman, com `ServerActive` apontando para o Zabbix server/proxy e `Hostname` igual ao host lógico no Zabbix.
- API REST do Podman em `127.0.0.1:<porta>`.
- Token de API com permissão para importar templates e criar hosts (quando aplicável).

## 1. Teste estático

```bash
cd zt
python3 -m unittest discover -s tests -v
```

Fixtures em `tests/fixtures/` foram capturadas de Podman 5.8.2 e contêm: containers em pod, portas publicadas, mounts, healthcheck, pods, stats de rede/block I/O e `/system/df`.

### 1.1. Teste estático do zt-os-linux

O teste do template Linux é independente e pode ser executado isoladamente, sem depender da sequência de execução de outros testes nem da presença prévia de fixtures do Podman:

```bash
cd zt
python3 -m unittest tests/test_zt_os_linux.py -v
```

Ele valida a estrutura do export `templates/os/zt-os-linux.yaml`, os UUIDs, as macros e o contrato ativo `linux.inventory.v1.0.0`. Quando todos os arquivos de teste estiverem presentes, `python3 -m unittest discover -s tests -v` executa esse teste junto com os demais.

## 2. Teste de item nativo

No host Podman:

```bash
curl -fsS http://127.0.0.1:8088/v6.0.0/libpod/_ping
zabbix_agent2 -t 'web.page.get[http://127.0.0.1:8088/v6.0.0/libpod/_ping]'
```

Esperado: saída HTTP com `200 OK` e corpo `OK`.

## 3. Importação via API

```bash
TOKEN="$(cat /tmp/opencode/zbx_token)"
API="http://<frontend>/api_jsonrpc.php"

python3 - <<'PY'
import json, urllib.request
source = open('templates/containers/zt-ct-podman.yaml', encoding='utf-8').read()
payload = {
    'jsonrpc': '2.0',
    'method': 'configuration.import',
    'params': {
        'format': 'yaml',
        'source': source,
        'rules': {
            'templates': {'createMissing': True, 'updateExisting': True},
            'items': {'createMissing': True, 'updateExisting': True},
            'discoveryRules': {'createMissing': True, 'updateExisting': True},
            'triggers': {'createMissing': True, 'updateExisting': True},
            'templateLinkage': {'createMissing': True, 'deleteMissing': False},
        },
    },
    'id': 1,
}
req = urllib.request.Request(
    '<frontend>/api_jsonrpc.php',
    data=json.dumps(payload).encode(),
    headers={'Content-Type': 'application/json-rpc', 'Authorization': 'Bearer <token>'},
)
print(urllib.request.urlopen(req).read().decode())
PY
```

> No Zabbix 8 use `source` (não `data`) e regras em camelCase.

## 4. Coleta e discovery

- Associar o template a um host Zabbix cujo nome seja igual ao `Hostname` do Agent 2.
- Ajustar `{$ZT_CT_PODMAN.PORT}` no host.
- Aguardar 2 minutos.
- Verificar em *Monitoring → Latest data*:
  - `zt.podman.api.error` vazio;
  - itens mestres `web.page.get[...]` com `history=0` (sem último valor, esperado);
  - `zt.podman.host.version`, `zt.podman.containers.total` e `zt.podman.images.size` preenchidos;
  - itens de container com valores numéricos;
  - LLDs de containers, pods, redes e mounts com itens descobertos.

## 5. Tratamento de falhas

```bash
systemctl stop zt-podman-api
# aguardar ~2 minutos
systemctl start zt-podman-api
```

Esperado durante a parada:

- `zt.podman.api.error` preenchido;
- trigger `ZT Podman: API data collection failure` em problema;
- LLDs de containers e pods retornam `[]`/`{}` em vez de `ZBX_NOTSUPPORTED`;
- itens dependentes não geram erro em massa.

Ao restaurar, o trigger deve voltar a OK.

## Resultados da validação no laboratório

Executado em 2026-11-29 contra Zabbix 8.0.0 e Podman 5.8.2 (API `v6.0.0`), com Agent 2 8.0.0 em `zbx-db`:

- 13 testes estáticos aprovados.
- Importação via `configuration.import`: `result: true`.
- Template associado ao host `zbx-db` com `{$ZT_CT_PODMAN.PORT}=8899`.
- Coleta ativa confirmada: `zt.podman.host.version=5.8.2`, `zt.podman.containers.total=7`, `zt.podman.images.size` preenchido.
- Discovery confirmado: 7 containers, 1 pod, 168 itens de container, 6 itens de pod, LLDs de redes e mounts com itens descobertos.
- Healthcheck: container com `--health-cmd` retornou código `1` (`healthy`); containers sem healthcheck retornaram `3` (`none`).
- Falha da API: `zt.podman.api.error=Podman API unreachable` e trigger `ZT Podman: API data collection failure` em problema (`value=1`).
- Recuperação: após restaurar a API, `zt.podman.api.error` voltou a vazio e o trigger voltou a OK (`value=0`).

Limitação observada: o LLD de mounts é uma regra ativa e, com a API indisponível, fica `NOTSUPPORTED` (o Zabbix não aceita `CHECK_NOT_SUPPORTED` em regras de descoberta). Os LLDs de containers e pods, por serem dependentes de itens com `CHECK_NOT_SUPPORTED`, degradam para `[]` sem erro.

## Limitações dos testes

- O template cobre um contexto por endpoint. Com active checks, testes com rootful e rootless exigem duas portas e dois hostnames no Agent 2.
- Healthcheck só produz código significativo em containers com `--health-cmd`.
- `/system/df` pode exceder o timeout padrão em hosts com muitos layers; nesse caso o item deve ser desabilitado ou ter timeout maior, sem remover funcionalidade existente.
