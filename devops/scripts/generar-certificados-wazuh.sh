#!/usr/bin/env bash
# Genera los certificados TLS del nodo del SIEM (Wazuh).
#
# `devops/wazuh/certificados/` NO se versiona: son claves privadas. En una
# instalación nueva el índice no arranca sin ellas, así que este guion las crea
# con la misma forma que espera `devops/wazuh/opensearch.yml`: el nodo se
# identifica como `CN=node-1` en `nodes_dn` y necesita `wazuh-indexer` y
# `localhost` en el SAN.
#
#     ./devops/scripts/generar-certificados-wazuh.sh
#
# Si los certificados ya existen no toca nada; para rehacerlos, borra el
# directorio antes de ejecutarlo.

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DESTINO="$RAIZ/devops/wazuh/certificados"
DN="/OU=Wazuh/O=Wazuh/L=California/C=US"

if [ -f "$DESTINO/indexer.pem" ]; then
    echo "Los certificados ya están en $DESTINO (no se tocan)."
    exit 0
fi

mkdir -p "$DESTINO"
cd "$DESTINO"

firmar() {  # firmar <nombre> <CN> [SAN]
    local nombre="$1" cn="$2" san="${3:-}"

    openssl genrsa -out "$nombre-key.pem" 2048 2>/dev/null
    openssl req -new -key "$nombre-key.pem" -out "$nombre.csr" -subj "/CN=$cn$DN" 2>/dev/null

    if [ -n "$san" ]; then
        printf 'subjectAltName=%s\n' "$san" > "$nombre.ext"
        openssl x509 -req -in "$nombre.csr" -CA root-ca.pem -CAkey root-ca.key -CAcreateserial \
            -out "$nombre.pem" -days 3650 -sha256 -extfile "$nombre.ext" 2>/dev/null
        rm -f "$nombre.ext"
    else
        openssl x509 -req -in "$nombre.csr" -CA root-ca.pem -CAkey root-ca.key -CAcreateserial \
            -out "$nombre.pem" -days 3650 -sha256 2>/dev/null
    fi

    rm -f "$nombre.csr"
}

openssl genrsa -out root-ca.key 2048 2>/dev/null
openssl req -new -x509 -sha256 -key root-ca.key -out root-ca.pem -days 3650 \
    -subj "/CN=root-ca$DN" 2>/dev/null

firmar indexer node-1 "DNS:node-1,DNS:wazuh-indexer,DNS:localhost,IP:127.0.0.1"
firmar dashboard wazuh-dashboard "DNS:wazuh-dashboard,DNS:localhost,IP:127.0.0.1"
firmar admin admin

# Los contenedores los leen como usuario propio: tienen que ser legibles.
chmod 644 ./*.pem ./*.key

echo "Certificados en $DESTINO:"
ls -1 "$DESTINO"
echo
echo "Reinicia el índice para que los tome:"
echo "  docker compose --profile seguridad restart wazuh-indexer wazuh-dashboard"
