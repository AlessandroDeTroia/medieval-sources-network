#!/usr/bin/env bash
# Aggiunge un nome di dominio al portale già installato, in un comando solo (REQ-NF-11):
#   1. Caddy: il nome si aggiunge al blocco che inoltra al portale; Caddy chiede e rinnova da solo il certificato;
#   2. Django: il nome entra in DJANGO_ALLOWED_HOSTS e https://nome in DJANGO_CSRF_TRUSTED_ORIGINS (.env);
#   3. il portale riparte con docker compose, e si controlla che il nuovo indirizzo risponda in HTTPS.
# Prima di ogni modifica si fa una copia del file (.bak-AAAAMMGG-HHMMSS); se Caddy rifiuta la nuova configurazione,
# si rimette la copia e non si cambia nient'altro. Rilanciarlo con un nome già presente non cambia nulla.
#
# Uso, sul server, dalla cartella del portale:
#   sudo scripts/aggiungi_dominio.sh network.cesura.info
# Opzioni: --caddyfile PERCORSO (predefinito /etc/caddy/Caddyfile), --env PERCORSO (predefinito .env),
#          --senza-riavvio (non riavvia il portale), --senza-verifica (non controlla l'indirizzo).
#
# Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
set -euo pipefail

CADDYFILE=/etc/caddy/Caddyfile
ENVFILE=.env
RIAVVIA=1
VERIFICA=1
DOMINIO=""
while [ $# -gt 0 ]; do
  case "$1" in
    --caddyfile) CADDYFILE="$2"; shift 2 ;;
    --env) ENVFILE="$2"; shift 2 ;;
    --senza-riavvio) RIAVVIA=0; shift ;;
    --senza-verifica) VERIFICA=0; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    -*) echo "Opzione sconosciuta: $1" >&2; exit 2 ;;
    *) DOMINIO="$1"; shift ;;
  esac
done

if [ -z "$DOMINIO" ]; then
  echo "Indica il nome da aggiungere, per esempio: sudo scripts/aggiungi_dominio.sh network.cesura.info" >&2
  exit 2
fi
DOMINIO=$(printf '%s' "$DOMINIO" | tr 'A-Z' 'a-z')
if ! printf '%s' "$DOMINIO" | grep -Eq '^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$'; then
  echo "«$DOMINIO» non è un nome di dominio valido (niente https://, niente barre)." >&2
  exit 2
fi
for f in "$CADDYFILE" "$ENVFILE"; do
  [ -f "$f" ] || { echo "Non trovo $f." >&2; exit 1; }
done

ORA=$(date +%Y%m%d-%H%M%S)

# --- 0. il nome deve già puntare a questo server, altrimenti Let's Encrypt non rilascia il certificato
IP_NOME=$(getent hosts "$DOMINIO" | awk '{print $1; exit}' || true)
if [ -z "$IP_NOME" ]; then
  echo "Attenzione: $DOMINIO non risolve ancora. Crea il record DNS di tipo A verso l'IP del server e riprova." >&2
  exit 1
fi
echo "DNS: $DOMINIO → $IP_NOME"

# --- 1. Caddy
if grep -Eq "(^|[[:space:],])${DOMINIO//./\\.}([[:space:],{]|$)" "$CADDYFILE"; then
  echo "Caddy: $DOMINIO c'è già."
else
  # il blocco del portale è quello che contiene reverse_proxy verso la porta del portale
  RIGA=$(awk '
    /^[^#[:space:]].*\{[[:space:]]*$/ { testa = NR }
    /reverse_proxy[[:space:]]+(localhost|127\.0\.0\.1):/ && testa { print testa; exit }
  ' "$CADDYFILE")
  if [ -z "$RIGA" ]; then
    echo "Non trovo in $CADDYFILE il blocco con «reverse_proxy localhost:…»: aggiungi il nome a mano." >&2
    exit 1
  fi
  cp -p "$CADDYFILE" "$CADDYFILE.bak-$ORA"
  sed -i "${RIGA}s/[[:space:]]*{[[:space:]]*\$/, $DOMINIO {/" "$CADDYFILE"
  echo "Caddy: riga $RIGA ora è «$(sed -n "${RIGA}p" "$CADDYFILE")» (copia in $CADDYFILE.bak-$ORA)."
  if ! caddy validate --config "$CADDYFILE" --adapter caddyfile >/dev/null 2>&1; then
    cp -p "$CADDYFILE.bak-$ORA" "$CADDYFILE"
    echo "Caddy rifiuta la nuova configurazione: ho rimesso la copia, nulla è cambiato." >&2
    caddy validate --config "$CADDYFILE.bak-$ORA" --adapter caddyfile >&2 || true
    exit 1
  fi
  systemctl reload caddy
  echo "Caddy ricaricato: chiede da solo il certificato per $DOMINIO."
fi

# --- 2. Django (.env)
aggiungi_a() {   # variabile, valore: aggiunge il valore alla lista separata da virgole, se manca
  local var="$1" val="$2" attuale
  attuale=$(grep -E "^${var}=" "$ENVFILE" | tail -1 | cut -d= -f2- || true)
  if printf ',%s,' "$attuale" | grep -Fq ",$val,"; then
    echo ".env: $var contiene già $val."
    return 1
  fi
  if grep -Eq "^${var}=" "$ENVFILE"; then
    sed -i "s|^${var}=.*|${var}=${attuale:+$attuale,}${val}|" "$ENVFILE"
  else
    printf '%s=%s\n' "$var" "$val" >> "$ENVFILE"
  fi
  echo ".env: $var = $(grep -E "^${var}=" "$ENVFILE" | tail -1 | cut -d= -f2-)"
}
manca() {   # variabile, valore: vero se il valore non è ancora nella lista
  local attuale
  attuale=$(grep -E "^${1}=" "$ENVFILE" | tail -1 | cut -d= -f2- || true)
  ! printf ',%s,' "$attuale" | grep -Fq ",$2,"
}
CAMBIATO=0
if manca DJANGO_ALLOWED_HOSTS "$DOMINIO" || manca DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMINIO"; then
  cp -p "$ENVFILE" "$ENVFILE.bak-$ORA"           # la copia solo se qualcosa cambia
  echo ".env: copia in $ENVFILE.bak-$ORA."
  CAMBIATO=1
fi
aggiungi_a DJANGO_ALLOWED_HOSTS "$DOMINIO" || true
aggiungi_a DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMINIO" || true

# --- 3. riavvio e verifica
if [ "$CAMBIATO" = 1 ] && [ "$RIAVVIA" = 1 ]; then
  (cd "$(dirname "$ENVFILE")" && docker compose up -d)
fi
if [ "$VERIFICA" = 1 ]; then
  for i in 1 2 3 4 5 6; do
    CODICE=$(curl -s -o /dev/null -w '%{http_code}' "https://$DOMINIO/" || true)
    case "$CODICE" in
      2??|3??) echo "Fatto: https://$DOMINIO risponde ($CODICE)."; exit 0 ;;
    esac
    sleep 10
  done
  echo "https://$DOMINIO non risponde ancora (ultimo codice: ${CODICE:-nessuno}). Il certificato può richiedere un minuto:" >&2
  echo "riprova con  curl -I https://$DOMINIO  e, se serve, guarda  journalctl -u caddy -n 50" >&2
  exit 1
fi
echo "Fatto."
