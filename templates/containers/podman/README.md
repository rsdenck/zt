# zt-container-podman

Template Zabbix para monitoramento de containers Podman via agente OTEX.

## Tecnologia
Podman

## Agente OTEX correspondente
otex-podman

## Método de coleta
HTTP Agent - consulta endpoint `/metrics` e `/discovery/containers` exposto pelo otex-podman.

## Requisitos
- otex-podman instalado e em execução no host
- Porta 9595 acessível pelo Zabbix Server/Proxy
- Zabbix 8.0+

## Itens
- Containers descobertos via LLD
- CPU, memória, estado, reinicializações, uptime por container

## Discovery
Low-Level Discovery dinâmico de containers via endpoint `/discovery/containers`.

## Triggers
- Container parado ou com falha
- Uso de CPU acima do limite
- Uso de memória acima do limite

## Dashboards
Dashboard de visão geral dos containers Podman.
