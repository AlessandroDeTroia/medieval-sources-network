#!/usr/bin/env bash
# Prova completa di un'installazione con Docker Compose, con i soli dati di prova:
#   avvio (accesso riservato) → verifica di salute → account di prova e accesso → interfaccia e API
#   attraverso nginx → dati di prova → esplorazione →
#   worker Celery → copia (pg_dump + archivio degli originali) → installazione azzerata → ripristino →
#   stessi dati e ricontrollo degli originali ripristinati.
#
# Usa un progetto Compose separato (msn-prova), una porta separata (MSN_PROVA_PORT, 8090) e un file di
# configurazione generato con una chiave segreta casuale: non tocca un'installazione già presente.
# Alla fine cancella contenitori e volumi della prova (anche se fallisce).
#
#   bash scripts/prova_installazione.sh
#
# Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=msn-prova
export MSN_ENV_FILE=.env.prova
export MSN_PORT="${MSN_PROVA_PORT:-8090}"
# Come in produzione: un solo nome pubblico (più «web» per i controlli interni), senza localhost tra gli host
# ammessi. curl raggiunge quel nome sulla macchina locale.
NOME="portale.prova"
URL="http://${NOME}:${MSN_PORT}"
curl() { command curl --resolve "${NOME}:${MSN_PORT}:127.0.0.1" "$@"; }
LAVORO="$(mktemp -d)"

chiave=$(python3 -c "import secrets; print(secrets.token_urlsafe(64))")
sed -e "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=${chiave}|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(16))')|" \
    -e "s|^DJANGO_CSRF_TRUSTED_ORIGINS=.*|DJANGO_CSRF_TRUSTED_ORIGINS=${URL}|" \
    -e "s|^DJANGO_ALLOWED_HOSTS=.*|DJANGO_ALLOWED_HOSTS=${NOME},web|" \
    -e "s|^MSN_PORT=.*|MSN_PORT=${MSN_PORT}|" \
    -e "s|^MSN_ACCESSO_RISERVATO=.*|MSN_ACCESSO_RISERVATO=True|" \
    .env.example > "$MSN_ENV_FILE"
dc() { docker compose --env-file "$MSN_ENV_FILE" "$@"; }
set -a; . "./$MSN_ENV_FILE"; set +a

pulisci() {
  local esito=$?
  if [ $esito -ne 0 ]; then echo "::group::Registri"; dc logs --tail=200 || true; echo "::endgroup::"; fi
  dc down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$LAVORO" "$MSN_ENV_FILE"
  exit $esito
}
trap pulisci EXIT

passo() { echo; echo "== $*"; }
attendi_portale() {   # fino a 5 minuti: migrazioni e avvio di gunicorn, poi nginx
  for _ in $(seq 1 100); do curl -fs "$URL/api/salute/" >/dev/null 2>&1 && return 0; sleep 3; done
  echo "Il portale non risponde su $URL/api/salute/"; return 1
}
attendi_db() {   # via TCP: il server temporaneo della prima inizializzazione ascolta solo sul socket locale
  for _ in $(seq 1 60); do dc exec -T db pg_isready -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1 && return 0; sleep 2; done
  echo "PostgreSQL non è pronto"; return 1
}
BISCOTTI="$LAVORO/biscotti"
api() { curl -fsS -b "$BISCOTTI" -c "$BISCOTTI" "$URL/api/$1"; }   # con la sessione del tester
accedi() {
  curl -fsS -c "$BISCOTTI" "$URL/api/sessione/" >/dev/null
  local token; token=$(awk '$6 == "csrftoken" {print $7}' "$BISCOTTI")
  curl -fsS -b "$BISCOTTI" -c "$BISCOTTI" -H "X-CSRFToken: $token" -H "Content-Type: application/json" \
       -d "{\"utente\": \"tester\", \"password\": \"$PASSWORD_TESTER\"}" "$URL/api/sessione/accedi/" \
    | grep -q '"autenticato":true'
}
conta() { python3 -c "import json,sys; d=json.load(sys.stdin); print(d['count'] if isinstance(d, dict) and 'count' in d else len(d))"; }

passo "Costruzione e avvio (attende la verifica di salute)"
dc up -d --build
attendi_portale

passo "Verifica di salute, attribuzione, interfaccia e file statici attraverso nginx"
curl -fsS "$URL/api/salute/" | tee "$LAVORO/salute.json"; echo
grep -q '"database":true' "$LAVORO/salute.json"
curl -fsS "$URL/api/progetto/" | grep -q "Alessandro De Troia"
curl -fsS "$URL/" | grep -q "Medieval Sources Network"
curl -fsSI "$URL/static/admin/css/base.css" >/dev/null
curl -fsS "$URL/privacy" | grep -q 'class="senza-js"'                      # il testo scritto da Django arriva nella pagina
test "$(curl -s -o /dev/null -w '%{http_code}' "$URL/pagina-inesistente")" = 404

passo "Accesso riservato: senza accesso l'API risponde 401; account di prova e accesso"
test "$(curl -s -o /dev/null -w '%{http_code}' "$URL/api/fonti/")" = 401
PASSWORD_TESTER=$(dc exec -T web python manage.py crea_tester tester | sed -n 's/.*: \(\S*\)$/\1/p' | tr -d '\r')
accedi

passo "Dati di prova"
dc exec -T web python manage.py carica_dati_di_prova
test "$(api fonti/ | conta)" = 2
test "$(api reti/ | conta)" = 1
api "esplora/?portale=Textor" | python3 -c \
  "import json,sys; d=json.load(sys.stdin); n=len(d['nodes']); print('nodi esplorati:', n); assert n > 0"

passo "API pubblica: solo con una chiave, attraverso i limiti di nginx"
test "$(curl -s -o /dev/null -w '%{http_code}' "$URL/api/pubblica/v1/schede/")" = 401
CHIAVE_API=$(dc exec -T web python manage.py shell -c "from apps.publicapi.chiavi import rilascia; print(rilascia(None, responsabile='Prova', indirizzo='prova@example.org')[1])" | grep -o 'msn_[A-Za-z0-9_-]*' | tr -d '\r')
curl -fsS -H "Authorization: Bearer $CHIAVE_API" "$URL/api/pubblica/v1/schede/" | python3 -c \
  "import json,sys; n=json.load(sys.stdin)['totale']; print('schede:', n); assert n > 0"
test "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $CHIAVE_API" "$URL/api/pubblica/v1/passi/?q=rex")" = 200
dc exec -T frontend grep -q "limit_conn api_contemporanee 2;" /etc/nginx/conf.d/default.conf

passo "Worker Celery raggiungibile"
dc exec -T worker celery -A config inspect ping --timeout 10

passo "Copia: base di dati e archivio degli originali"
dc exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl' > "$LAVORO/msn.dump"
dc exec -T web tar -czf - -C /data/fonti . > "$LAVORO/originali.tar.gz"
ls -l "$LAVORO"

# La copia notturna vera e propria, con una cartella locale al posto di Drive; il ripristino parte dai suoi file
if command -v rclone >/dev/null; then
  passo "Copia notturna (scripts/copia_notturna.sh)"
  mkdir "$LAVORO/drive"
  printf '[prova]\ntype = alias\nremote = %s\n' "$LAVORO/drive" > "$LAVORO/rclone.conf"
  RCLONE_CONFIG="$LAVORO/rclone.conf" MSN_COPIA_REMOTO=prova MSN_COPIA_LOCALE="$LAVORO/copie" \
    bash scripts/copia_notturna.sh
  mv "$LAVORO"/drive/msn-db-*.dump "$LAVORO/msn.dump"
  mv "$LAVORO"/drive/msn-originali-*.tar.gz "$LAVORO/originali.tar.gz"
else
  echo "rclone non c'è: la copia notturna non viene provata"
fi

passo "Installazione nuova già avviata (volumi cancellati, migrazioni applicate), poi ripristino come nella guida"
dc down -v
dc up -d
attendi_portale
dc stop frontend web worker beat
dc exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "DROP SCHEMA IF EXISTS public, tiger, tiger_data, topology CASCADE; CREATE SCHEMA public;"'
dc exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-acl' < "$LAVORO/msn.dump"
dc up -d
attendi_portale
dc exec -T web tar -xzf - -C /data/fonti < "$LAVORO/originali.tar.gz"

passo "Stessi dati e stesso account dopo il ripristino, originali riletti dall'archivio ripristinato"
rm -f "$BISCOTTI"
accedi
test "$(api fonti/ | conta)" = 2
test "$(api reti/ | conta)" = 1
dc exec -T web python manage.py esegui_controlli --solo-versioni

passo "web ricreato (nuovo indirizzo interno) senza riavviare l'interfaccia: nginx deve ritrovarlo"
dc up -d --force-recreate --no-deps web
attendi_portale
test "$(api fonti/ | conta)" = 2

echo; echo "Installazione, copia e ripristino: tutto a posto."
