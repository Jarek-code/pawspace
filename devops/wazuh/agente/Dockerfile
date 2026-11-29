# Agente de Wazuh para el SIEM. Se instala el paquete 4.9.2, el mismo que el
# manager: un agente de version mayor no es aceptado por el servidor.
FROM debian:bookworm-slim

ARG VERSION=4.9.2-1
ARG MANAGER=wazuh

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates procps \
 && curl -sO "https://packages.wazuh.com/4.x/apt/pool/main/w/wazuh-agent/wazuh-agent_${VERSION}_amd64.deb" \
 && apt-get install -y "./wazuh-agent_${VERSION}_amd64.deb" \
 && rm -f "wazuh-agent_${VERSION}_amd64.deb" \
 && rm -rf /var/lib/apt/lists/*

COPY agente-ossec.conf /var/ossec/etc/ossec.conf
COPY entrypoint.sh /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
