#!/bin/sh
# Registro en tiempo de ejecución: durante la construcción el manager no existe,
# así que la clave se pide al arrancar y se reintenta hasta lograrlo.
set -u
CLAVES=/var/ossec/etc/client.keys
if [ ! -s "$CLAVES" ]; then
    echo "registrando el agente contra ${WAZUH_MANAGER:-wazuh}…"
    for i in $(seq 1 30); do
        if /var/ossec/bin/agent-auth -m "${WAZUH_MANAGER:-wazuh}" -A "${WAZUH_AGENT_NAME:-pawspace-siem}" >/dev/null 2>&1; then
            echo "agente registrado"; break
        fi
        sleep 5
    done
fi
/var/ossec/bin/wazuh-control start
exec tail -f /dev/null
