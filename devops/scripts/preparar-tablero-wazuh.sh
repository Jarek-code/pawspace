#!/usr/bin/env bash
# Prepara el tablero de Wazuh: certificados, índice de seguridad y arranque.
#
#     ./devops/scripts/preparar-tablero-wazuh.sh            # todo
#     ./devops/scripts/preparar-tablero-wazuh.sh --solo-certificados
#
# Tres pasos, en este orden y por una razón:
#
#   1. Certificados. El indexador y el tablero no arrancan sin TLS, y el
#      indexador exige que el certificado del nodo lleve el CN que declara
#      plugins.security.nodes_dn (node-1). Los emite openssl del equipo y no la
#      herramienta wazuh-certs-tool.sh que viene en la imagen: esa herramienta
#      aborta con «OpenSSL not installed», porque la imagen del indexador no
#      lleva el binario.
#   2. Índice de seguridad. Los usuarios, roles y tenants viven en el índice
#      .opensearch-security, y ese índice no existe hasta que securityadmin.sh
#      lo crea. Sin este paso el indexador responde pero nadie puede entrar.
#   3. Arranque. Primero el indexador y después el tablero; el tablero consulta
#      el índice al arrancar y se queda en bucle de reintento si no está.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .env.local ] && set -a && . ./.env.local && set +a

IMG_INDEXER="wazuh/wazuh-indexer:4.9.2"
CERTS="$RAIZ/devops/wazuh/certificados"
NODO="pawspace-wazuh-indexer"
USUARIO="${WAZUH_INDEXER_USER:-admin}"
CLAVE="${WAZUH_INDEXER_PASSWORD:-admin}"

log() { printf '  %-26s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

SOLO_CERTS=0
[ "${1:-}" = "--solo-certificados" ] && SOLO_CERTS=1

# Los sujetos no son arbitrarios: el opensearch.yml de la imagen declara
#     plugins.security.authcz.admin_dn : CN=admin,OU=Wazuh,...
#     plugins.security.nodes_dn         : CN=node-1,OU=Wazuh,...
# y compara el sujeto del certificado tal cual, así que estos valores se copian
# de ahí. El nombre node-1 para el indexador y el SAN con wazuh-indexer cubren
# los dos nombres con los que se le llama: por DNS dentro del compose y por
# 127.0.0.1 desde el equipo.
COMUNES=(-sha256 -days 3650 -utf8 -batch)

# Los usos importan: el indexador rechaza con «certificate_unknown» un
# certificado de cliente que sólo sirve para servidor, que es lo que le pasa a
# securityadmin.sh si el admin.pem se emite con serverAuth.
certificado() {
    local nombre="$1" sujeto="$2" san="$3" usos="${4:-serverAuth}"
    openssl req -new "${COMUNES[@]}" -newkey rsa:2048 -nodes -subj "$sujeto" \
        -out "$CERTS/$nombre.csr" -keyout "$CERTS/$nombre-key.pem" >/dev/null 2>&1 || return 1
    openssl x509 -req -in "$CERTS/$nombre.csr" -CA "$CERTS/root-ca.pem" \
        -CAkey "$CERTS/root-ca.key" -CAcreateserial -sha256 -days 3650 \
        -extfile <(printf 'subjectAltName=%s\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=%s\n' "$san" "$usos") \
        -out "$CERTS/$nombre.pem" >/dev/null 2>&1 || return 1
    chmod 644 "$CERTS/$nombre.pem"
}

echo "### 1. certificados"
if [ -f "$CERTS/root-ca.pem" ] && [ -f "$CERTS/indexer.pem" ]; then
    log "certificados" "ya existen, no se tocan"
else
    rm -rf "$CERTS"; mkdir -p "$CERTS"

    # Autoridad raíz. No lleva SAN: sólo firma.
    openssl genrsa -out "$CERTS/root-ca.key" 4096 >/dev/null 2>&1 \
        || fallo "no se pudo crear la clave de la CA"
    openssl req -x509 -new "${COMUNES[@]}" -key "$CERTS/root-ca.key" \
        -subj "/C=US/L=California/O=Wazuh/OU=Wazuh/CN=root-ca" \
        -out "$CERTS/root-ca.pem" >/dev/null 2>&1 || fallo "no se pudo crear la CA"

    certificado indexer   "/C=US/L=California/O=Wazuh/OU=Wazuh/CN=node-1" \
        "DNS:node-1,DNS:wazuh-indexer,DNS:localhost,IP:127.0.0.1" \
        "serverAuth,clientAuth" \
        || fallo "no se pudo emitir el certificado del indexador"
    certificado dashboard "/C=US/L=California/O=Wazuh/OU=Wazuh/CN=dashboard" \
        "DNS:dashboard,DNS:wazuh-dashboard,DNS:localhost,IP:127.0.0.1" \
        || fallo "no se pudo emitir el certificado del tablero"
    # El administrador es el que usa securityadmin.sh para crear el índice de
    # seguridad; no se presenta ante nadie, así que no necesita SAN.
    certificado admin     "/C=US/L=California/O=Wazuh/OU=Wazuh/CN=admin" \
        "DNS:admin" "clientAuth" || fallo "no se pudo emitir el certificado de administración"

    rm -f "$CERTS"/*.csr "$CERTS"/root-ca.srl
    chmod 644 "$CERTS"/*.pem
    log "generados" "$(ls -1 "$CERTS" | wc -l) archivos en devops/wazuh/certificados"
fi
log "autoridad" "$(openssl x509 -in "$CERTS/root-ca.pem" -noout -subject | sed 's/^subject=//')"
log "sujeto del indice" "$(openssl x509 -in "$CERTS/indexer.pem" -noout -subject | sed 's/^subject=//')"

[ "$SOLO_CERTS" = 1 ] && exit 0

echo "### 2. indice de seguridad"
docker compose --profile seguridad up -d wazuh-indexer >/dev/null 2>&1 \
    || fallo "no se pudo arrancar wazuh-indexer"
log "indexador" "arrancando"

# El índice no existe hasta que securityadmin.sh lo crea, así que todavía no se
# puede consultar con credenciales: se espera al puerto, no a una respuesta 200.
for _ in $(seq 1 60); do
    if docker exec "$NODO" bash -c 'exec 3<>/dev/tcp/127.0.0.1/9200' 2>/dev/null; then break; fi
    sleep 3
done
docker exec "$NODO" bash -c 'exec 3<>/dev/tcp/127.0.0.1/9200' 2>/dev/null \
    || fallo "el indexador no abrió el puerto 9200"
log "indexador" "puerto 9200 a la escucha"

# securityadmin.sh se ejecuta siempre, no sólo la primera vez: sube los YAML de
# usuarios, roles y tenants al índice .opensearch-security con -icl (ignore
# cluster), así que también sirve para volver a aplicar un cambio de permisos.
# El índice ya suele existir al llegar aquí porque opensearch.yml lleva
# allow_default_init_securityindex: true; esta pasada es la que deja constancia.
docker exec \
    -e JAVA_HOME=/usr/share/wazuh-indexer/jdk \
    -e OPENSEARCH_PATH_CONF=/usr/share/wazuh-indexer \
    "$NODO" bash /usr/share/wazuh-indexer/plugins/opensearch-security/tools/securityadmin.sh \
    -cd /usr/share/wazuh-indexer/opensearch-security/ \
    -nhnv \
    -cacert /usr/share/wazuh-indexer/certs/root-ca.pem \
    -cert /usr/share/wazuh-indexer/certs/admin.pem \
    -key /usr/share/wazuh-indexer/certs/admin-key.pem \
    -p 9200 -icl >/tmp/securityadmin.log 2>&1 \
    || fallo "securityadmin.sh falló (ver /tmp/securityadmin.log)"
log "indice de seguridad" "$(grep -cE 'SUCC|Done with success' /tmp/securityadmin.log) bloques aplicados"

echo "### 3. arranque del tablero"
docker compose --profile seguridad up -d wazuh-dashboard >/dev/null 2>&1 \
    || fallo "no se pudo arrancar wazuh-dashboard"
for _ in $(seq 1 40); do
    if curl -sk -o /dev/null "https://127.0.0.1:5601/api/status" 2>/dev/null; then break; fi
    sleep 3
done
ESTADO="$(curl -sk "https://127.0.0.1:5601/api/status" 2>/dev/null \
    | grep -oE '"level":"[a-z]+"|"state":"[a-z]+"' | head -4 | tr '\n' ' ')"
log "tablero" "${ESTADO:-sin respuesta en 5601}"

echo
echo "  Índice:    https://127.0.0.1:9200  ($USUARIO)"
echo "  Tablero:   https://127.0.0.1:5601  ($USUARIO / DASHBOARD_PASSWORD)"
echo "  El certificado lo firma nuestra propia CA: el navegador avisará."
