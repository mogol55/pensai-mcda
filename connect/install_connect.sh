#!/usr/bin/env bash
# Install the reversible Studio CONNECT overlay; never edit RC4 or its audit.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" != 0 ]] || { echo 'Eseguire come utente normale, non root.' >&2; exit 1; }
root="${PENSAI_CONNECT_ROOT:-"$HOME/TUTTO/001-PENSAI/PENSAI-RC4-operativo"}"
src="${PENSAI_CONNECT_UI_SOURCE:-/var/lib/sentinelx/uploads/pensai-connect-0.1-ui.html}"
archive_src="${PENSAI_CONNECT_ARCHIVE_SOURCE:-/var/lib/sentinelx/uploads/pensai-connect-0.1-archive.py}"
port="${PENSAI_CONNECT_PORT:-8766}"
package_hash=2ec162ea03857bfa14815f7c5d3ce21f9aa6d13a76c47fc52090b74445dc31cd
studio_hash=9e2f923bfdbc901d0f62cc07ef6de5f437ba4e71a2bfc701ce8bd40b67610538
connect_hash=7a8409e34070b1234daed835d75b746aec55b64750a04d61e8a02a80970fd65c
archive_hash=cfb20a96561305d883be907d99b394d0886083c178a9819b88e6662c13ef326a
ui="$root/operational/pensai_app/ui.html"
backup="$root/data/studio-0.1-ui.html"
adir="$root/data/connect-0.1"
archive="$adir/archive.py"
mode="${1:-install}"
[[ "$mode" == install || "$mode" == --restore ]] || { echo 'Uso: bash install_connect.sh [--restore]' >&2; exit 1; }
[[ -d "$root" && ! -L "$root" && -d "$root/data" && ! -L "$root/data" && -f "$ui" && ! -L "$ui" && -f "$root/pensai.tar.gz" ]]
[[ "$port" =~ ^[0-9]+$ ]]
url="http://127.0.0.1:$port"
printf '%s  %s\n' "$package_hash" "$root/pensai.tar.gz" | sha256sum -c
manifest=$(tar -xOf "$root/pensai.tar.gz" ./SHA256SUMS)
original_hash=$(printf '%s\n' "$manifest" | awk '$2=="./operational/pensai_app/ui.html"{print $1}')
[[ "$original_hash" =~ ^[a-f0-9]{64}$ ]]
verify_engine(){ (cd "$root"; printf '%s\n' "$manifest" | grep -v '  ./operational/pensai_app/ui.html$' | sha256sum -c --quiet); }
verify_engine
echo 'PASS: tutti i file RC4 non-UI corrispondono al pacchetto congelato.'
[[ -f "$root/data/rc4-ui-original.html" && ! -L "$root/data/rc4-ui-original.html" ]]
printf '%s  %s\n' "$original_hash" "$root/data/rc4-ui-original.html" | sha256sum -c
get_health(){ curl --noproxy '*' -fsS --max-time 10 "$url/health" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["status"]=="alive" and v["software_version"]=="0.2.0rc4"; print(v["software_version"])'; }
get_audit(){ curl --noproxy '*' -fsS --max-time 10 "$url/v2/audit/verify" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["valid"] is True; print(json.dumps(v,sort_keys=True))'; }
get_health
before=$(get_audit)
current=$(sha256sum "$ui" | cut -d' ' -f1)
[[ "$current" == "$studio_hash" || "$current" == "$connect_hash" ]] || { echo 'UI diversa da Studio 0.1 e CONNECT 0.1: non la sovrascrivo.' >&2; exit 1; }
if [[ ! -e "$backup" && ! -L "$backup" && "$current" == "$studio_hash" ]]; then
  (set -o noclobber; cat "$ui" > "$backup")
fi
[[ -f "$backup" && ! -L "$backup" ]]
printf '%s  %s\n' "$studio_hash" "$backup" | sha256sum -c
stage=$(mktemp "$root/operational/pensai_app/.connect-next.XXXXXX")
old=$(mktemp "$root/operational/pensai_app/.connect-old.XXXXXX")
astage=
swapped=0
cleanup(){
  ret=$?
  if ((ret!=0 && swapped)); then mv -Tf -- "$old" "$ui" || true; echo 'Controllo fallito: tentato ripristino della UI precedente; nessuna modifica al motore o al suo audit.' >&2; fi
  rm -f -- "$stage" "$old"
  if [[ -n "$astage" ]]; then rm -f -- "$astage"; fi
}
trap cleanup EXIT
cp -- "$ui" "$old"
read_stage(){ if [[ -r "$1" ]]; then cat "$1" > "$2"; else sudo cat "$1" > "$2"; fi; }
if [[ "$mode" == install ]]; then
  read_stage "$src" "$stage"
  printf '%s  %s\n' "$connect_hash" "$stage" | sha256sum -c
  expected_title='PENSAI STUDIO CONNECT · RC4'
  target_hash="$connect_hash"
  if [[ ! -e "$adir" && ! -L "$adir" ]]; then mkdir -m 0700 "$adir"; fi
  [[ -d "$adir" && ! -L "$adir" && -O "$adir" ]]
  if [[ -e "$archive" || -L "$archive" ]]; then
    [[ -f "$archive" && ! -L "$archive" ]]
    printf '%s  %s\n' "$archive_hash" "$archive" | sha256sum -c
  else
    astage=$(mktemp "$adir/.archive.XXXXXX")
    read_stage "$archive_src" "$astage"
    printf '%s  %s\n' "$archive_hash" "$astage" | sha256sum -c
  fi
else
  cat "$backup" > "$stage"
  expected_title='PENSAI STUDIO · RC4'
  target_hash="$studio_hash"
fi
chmod --reference="$ui" "$stage"
chmod --reference="$ui" "$old"
mv -Tf -- "$stage" "$ui"
swapped=1
verify_engine
printf '%s  %s\n' "$target_hash" "$ui" | sha256sum -c
get_health
curl --noproxy '*' -fsS --max-time 10 "$url/" | python3 -c 'import sys; s=sys.stdin.read(); assert "<title>"+sys.argv[1]+"</title>" in s; print("Interfaccia verificata: "+sys.argv[1])' "$expected_title"
after=$(get_audit)
[[ "$before" == "$after" ]] || { echo 'Audit cambiato durante installazione: interrompo, nessun evento rimosso.' >&2; exit 1; }
if [[ -n "$astage" ]]; then
  ln -T -- "$astage" "$archive"  # atomic, refuses existing files
  printf '%s  %s\n' "$archive_hash" "$archive" | sha256sum -c
fi
swapped=0
echo 'PASS: audit integro e invariato; motore RC4 invariato.'
echo "Audit: $after"
if [[ "$mode" == --restore ]]; then echo 'Studio 0.1 ripristinato. Archivio separato conservato.'; else echo "PENSAI CONNECT ATTIVO — aprire direttamente $url/ e aggiornare."; fi
