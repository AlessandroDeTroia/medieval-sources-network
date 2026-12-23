#!/usr/bin/env bash
# Copia notturna del portale su Google Drive (REQ-NF-18): base di dati ogni notte, archivio degli originali solo
# quando è cambiato. La lancia cron, quindi parte anche se worker e beat sono spenti. Guida: docs/installazione.md
#
#   scripts/copia_notturna.sh configura   una volta sola: collega Drive, crea la cartella, prova una copia, attiva cron
#   scripts/copia_notturna.sh             fa una copia adesso (è il comando che usa cron)
#
# L'accesso a Drive ha il permesso «drive.file»: il server vede e cancella solo i file che ha caricato lui, mai il
# resto del Drive. Ogni copia si controlla prima di caricarla, e le vecchie si tolgono solo dopo un caricamento
# riuscito: restano quelle degli ultimi 14 giorni e la prima di ogni mese per 12 mesi.
#
# Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
set -euo pipefail
umask 077
CARTELLA="$(cd "$(dirname "$0")/.." && pwd)"
cd "$CARTELLA"

REMOTO="${MSN_COPIA_REMOTO:-msn-drive}"          # nome del collegamento in rclone
COPIE="${MSN_COPIA_LOCALE:-$CARTELLA/copie}"     # copie recenti sul server, e registro
NOME_CARTELLA="Copie Medieval Sources Network"
ORA="45 0 * * *"                                 # prima dei lavori notturni di beat (dall'1:29)
GIORNI=14
MESI=12
SUL_SERVER=3

errore() { echo "ERRORE: $*" >&2; exit 1; }
dice() { echo "$(date '+%F %T') $*"; }

# Dai nomi msn-db-AAAA-MM-GG-OOMM.dump scrive quelli da togliere
da_togliere() {
  { grep -E '^msn-db-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}\.dump$' || true; } | LC_ALL=C sort | awk -v giorni="$GIORNI" -v mesi="$MESI" '
    { nome[NR] = $0; g[NR] = substr($0, 8, 10); m[NR] = substr($0, 8, 7) }
    END {
      for (i = NR; i >= 1; i--) {
        if (!(g[i] in visto_g)) { visto_g[g[i]] = 1; ng++ }
        if (!(m[i] in visto_m)) { visto_m[m[i]] = 1; nm++ }
        prima_del_mese = (i == 1 || m[i-1] != m[i])
        if (ng > giorni && !(prima_del_mese && nm <= mesi)) print nome[i]
      }
    }'
}

copia() {
  command -v rclone >/dev/null || errore "manca rclone: sudo apt install rclone"
  rclone listremotes | grep -x "$REMOTO:" >/dev/null || errore "Drive non è collegato: scripts/copia_notturna.sh configura"
  mkdir -p "$COPIE"
  exec 9> "$COPIE/.blocco"
  flock -n 9 || errore "un'altra copia è in corso"
  # shellcheck disable=SC2154  # esito si assegna dentro la trap
  trap 'esito=$?; rm -f "$COPIE"/*.parziale; [ $esito -eq 0 ] || dice "COPIA NON RIUSCITA (codice $esito)" >&2' EXIT

  local dump
  dump="msn-db-$(date +%F-%H%M).dump"
  dice "copia della base di dati"
  # shellcheck disable=SC2016  # le variabili si leggono dentro il contenitore
  docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl' \
    < /dev/null > "$COPIE/$dump.parziale"
  # pg_restore rilegge tutta la copia, dati compresi, senza toccare la base: una copia troncata si scopre qui
  docker compose exec -T db pg_restore -f /dev/null < "$COPIE/$dump.parziale" || errore "la copia non si rilegge"
  mv "$COPIE/$dump.parziale" "$COPIE/$dump"
  rclone copyto "$COPIE/$dump" "$REMOTO:$dump"
  dice "caricata $dump ($(du -h "$COPIE/$dump" | cut -f1))"

  local nome
  rclone lsf --files-only "$REMOTO:" | da_togliere | while read -r nome; do
    rclone deletefile "$REMOTO:$nome" < /dev/null
    dice "tolta $nome (resta 30 giorni nel cestino di Drive)"
  done
  find "$COPIE" -maxdepth 1 -name 'msn-db-*.dump' | LC_ALL=C sort | head -n "-$SUL_SERVER" | xargs -r -d '\n' rm -f

  # Gli originali non si modificano mai: basta l'elenco di nomi e dimensioni per sapere se ce ne sono di nuovi
  local impronta archivio
  impronta=$(docker compose exec -T web sh -c 'cd /data/fonti && find . -type f -printf "%P %s\n"' < /dev/null \
             | LC_ALL=C sort | sha256sum | cut -c1-12)
  if rclone lsf --files-only "$REMOTO:" | grep -- "^msn-originali-.*-$impronta\.tar\.gz$" >/dev/null; then
    dice "originali senza novità: l'archivio su Drive è aggiornato"
  else
    archivio="msn-originali-$(date +%F-%H%M)-$impronta.tar.gz"
    docker compose exec -T web tar -czf - -C /data/fonti . < /dev/null > "$COPIE/$archivio.parziale"
    gzip -t "$COPIE/$archivio.parziale"
    rclone copyto "$COPIE/$archivio.parziale" "$REMOTO:$archivio"
    dice "caricato $archivio ($(du -h "$COPIE/$archivio.parziale" | cut -f1))"
    rm -f "$COPIE/$archivio.parziale"
    # restano gli ultimi due archivi
    rclone lsf --files-only "$REMOTO:" | { grep '^msn-originali-' || true; } | LC_ALL=C sort | head -n -2 \
      | while read -r nome; do rclone deletefile "$REMOTO:$nome" < /dev/null; done
  fi
  dice "COPIA RIUSCITA"
}

configura() {
  command -v rclone >/dev/null || errore "manca rclone: sudo apt install rclone"
  command -v crontab >/dev/null || errore "manca cron: sudo apt install cron"
  # senza token il consenso non c'è ancora o si è interrotto a metà: si ripete da capo
  if ! rclone config show "$REMOTO" 2>/dev/null | grep '^token = .' >/dev/null; then
    local id segreto
    read -rp "ID client di Google: " id
    read -rsp "Client secret (non si vede mentre lo incolli): " segreto; echo
    if [ -z "$id" ] || [ -z "$segreto" ]; then errore "servono l'ID client e il client secret"; fi
    echo "Ora rclone scrive un indirizzo http://127.0.0.1:53682/…: aprilo nel browser del tuo computer e consenti"
    echo "l'accesso con l'account dell'associazione. Funziona solo se ti sei collegato con ssh -L (vedi la guida)."
    rclone config create "$REMOTO" drive client_id="$id" client_secret="$segreto" scope=drive.file > /dev/null
  fi
  if ! rclone config show "$REMOTO" | grep '^root_folder_id = .' >/dev/null; then
    rclone mkdir "$REMOTO:$NOME_CARTELLA"
    local cartella
    cartella=$(rclone lsf --dirs-only --format ip --separator '|' "$REMOTO:" | grep -F "|$NOME_CARTELLA/" | head -1 | cut -d'|' -f1)
    [ -n "$cartella" ] || errore "la cartella «$NOME_CARTELLA» non si trova su Drive"
    # da qui in poi conta l'identificativo: la cartella si può spostare o rinominare senza rompere le copie
    rclone config update "$REMOTO" root_folder_id="$cartella" config_refresh_token=false > /dev/null
    echo "Creata su Drive la cartella «$NOME_CARTELLA»: https://drive.google.com/drive/folders/$cartella"
  fi
  "$CARTELLA/scripts/copia_notturna.sh"
  local comando="\"$CARTELLA/scripts/copia_notturna.sh\" >> \"$COPIE/copia.log\" 2>&1"
  local altre
  altre=$(crontab -l 2>/dev/null | grep -vF "scripts/copia_notturna.sh" || true)     # le altre righe restano
  printf '%s\n' ${altre:+"$altre"} "$ORA $comando" | crontab -
  echo "Fatto: una copia ogni notte alle 0:45. Il registro è in $COPIE/copia.log"
}

case "${1:-}" in
  "") copia ;;
  configura) configura ;;
  da-togliere) da_togliere ;;      # legge i nomi dall'ingresso: serve alle prove
  *) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; [ "$1" = --help ] || exit 2 ;;
esac
