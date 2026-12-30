#!/usr/bin/env bash
# Install only the Studio UI in the existing local RC4 deployment. No engine/source edits.
set -Eeuo pipefail
umask 077
if [[ "$(id -u)" == 0 ]]; then echo 'Eseguire come utente normale, non root.' >&2; exit 1; fi
root="${PENSAI_STUDIO_ROOT:-"$HOME/TUTTO/001-PENSAI/PENSAI-RC4-operativo"}"
src="${PENSAI_STUDIO_UI_SOURCE:-/var/lib/sentinelx/uploads/pensai-studio-0.1-ui.html}"
port="${PENSAI_STUDIO_PORT:-8766}"
package_hash=2ec162ea03857bfa14815f7c5d3ce21f9aa6d13a76c47fc52090b74445dc31cd
studio_hash=9e2f923bfdbc901d0f62cc07ef6de5f437ba4e71a2bfc701ce8bd40b67610538
ui="$root/operational/pensai_app/ui.html"
backup="$root/data/rc4-ui-original.html"
mode="${1:-install}"
if [[ "$mode" != install && "$mode" != --restore ]]; then echo 'Uso: bash install_studio.sh [--restore]' >&2; exit 1; fi
[[ -d "$root" && ! -L "$root" && -f "$ui" && ! -L "$ui" && -f "$root/pensai.tar.gz" ]]
[[ -d "$root/data" && ! -L "$root/data" ]]
url="http://127.0.0.1:$port"
[[ "$port" =~ ^[0-9]+$ ]]
printf '%s  %s\n' "$package_hash" "$root/pensai.tar.gz" | sha256sum -c
# This manifest is read from the independently pinned original package, not a mutable on-disk manifest.
manifest=$(tar -xOf "$root/pensai.tar.gz" ./SHA256SUMS)
original_hash=$(printf '%s\n' "$manifest" | awk '$2=="./operational/pensai_app/ui.html"{print $1}')
[[ "$original_hash" =~ ^[a-f0-9]{64}$ ]]
verify_engine(){
  (cd "$root"; printf '%s\n' "$manifest" | grep -v '  ./operational/pensai_app/ui.html$' | sha256sum -c --quiet)
}
verify_engine
echo 'PASS: tutti i file RC4 non-UI corrispondono al pacchetto congelato.'
get_health(){ curl --noproxy '*' -fsS --max-time 10 "$url/health" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["status"]=="alive" and v["software_version"]=="0.2.0rc4"; print(v["software_version"])'; }
get_audit(){ curl --noproxy '*' -fsS --max-time 10 "$url/v2/audit/verify" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["valid"] is True; print(json.dumps(v,sort_keys=True))'; }
get_health
before=$(get_audit)
current=$(sha256sum "$ui" | cut -d' ' -f1)
if [[ "$current" != "$original_hash" && "$current" != "$studio_hash" ]]; then echo 'UI esistente diversa da entrambe le versioni note. Non la sovrascrivo.' >&2; exit 1; fi
if [[ "$current" == "$original_hash" && "$mode" == install && ! -e "$backup" ]]; then
  install -m 0600 "$ui" "$backup"
fi
if [[ -f "$backup" && ! -L "$backup" ]]; then
  printf '%s  %s\n' "$original_hash" "$backup" | sha256sum -c
elif [[ "$mode" == --restore || "$current" != "$original_hash" ]]; then
  echo 'Copia originale mancante: interrompo.' >&2; exit 1
fi
stage=$(mktemp "$root/operational/pensai_app/.studio-next.XXXXXX")
old=$(mktemp "$root/operational/pensai_app/.studio-old.XXXXXX")
cp -- "$ui" "$old"
swapped=0
cleanup(){
  ret=$?
  if ((ret!=0 && swapped)); then mv -Tf -- "$old" "$ui" || true; echo 'Controllo fallito: ripristinata la UI precedente; il motore e il database non sono stati modificati.' >&2; fi
  rm -f -- "$stage" "$old"
}
trap cleanup EXIT
if [[ "$mode" == install ]]; then
  if [[ -r "$src" ]]; then cat "$src" > "$stage"; else sudo cat "$src" > "$stage"; fi
  printf '%s  %s\n' "$studio_hash" "$stage" | sha256sum -c
  expected_title='PENSAI STUDIO · RC4'
  target_hash="$studio_hash"
else
  if [[ "$current" == "$original_hash" ]]; then cat "$ui" > "$stage"; else cat "$backup" > "$stage"; fi
  printf '%s  %s\n' "$original_hash" "$stage" | sha256sum -c
  expected_title='PensAI MCDA 0.2 RC4'
  target_hash="$original_hash"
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
swapped=0
echo 'PASS: audit integro e invariato; motore RC4 invariato.'
echo "Audit: $after"
if [[ "$mode" == --restore ]]; then echo 'UI classica RC4 ripristinata.'; else echo 'PENSAI STUDIO ATTIVO — aprire direttamente http://127.0.0.1:8766/ e aggiornare la pagina.'; fi
