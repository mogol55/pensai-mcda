#!/usr/bin/env bash
# Install Hub on Connect 0.1; RC4 engine and audit are read-only.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" != 0 ]] || { echo 'Eseguire come utente normale.' >&2; exit 1; }
root="${PENSAI_HUB_ROOT:-"$HOME/TUTTO/001-PENSAI/PENSAI-RC4-operativo"}"
src="${PENSAI_HUB_STAGE:-/var/lib/sentinelx/uploads}"
port="${PENSAI_HUB_PORT:-8766}"
ui="$root/operational/pensai_app/ui.html"
backup="$root/data/connect-0.1-ui.html"
adir="$root/data/hub-0.2"
mode="${1:-install}"
[[ "$mode" == install || "$mode" == --restore ]] || { echo 'Uso: bash install_hub.sh [--restore]' >&2; exit 1; }
[[ -d "$root" && ! -L "$root" && -d "$root/data" && ! -L "$root/data" && -f "$ui" && ! -L "$ui" && -f "$root/pensai.tar.gz" && "$port" =~ ^[0-9]+$ ]]
package_hash=2ec162ea03857bfa14815f7c5d3ce21f9aa6d13a76c47fc52090b74445dc31cd
connect_hash=7a8409e34070b1234daed835d75b746aec55b64750a04d61e8a02a80970fd65c
hub_hash=c0e25aea027dffbeb4c7972a19aea5bd48550662f9f06269e9c5f15aadc50404
studio_hash=9e2f923bfdbc901d0f62cc07ef6de5f437ba4e71a2bfc701ce8bd40b67610538
url="http://127.0.0.1:$port"
printf '%s  %s\n' "$package_hash" "$root/pensai.tar.gz" | sha256sum -c
manifest=$(tar -xOf "$root/pensai.tar.gz" ./SHA256SUMS)
original_hash=$(printf '%s\n' "$manifest" | awk '$2=="./operational/pensai_app/ui.html"{print $1}')
[[ "$original_hash" =~ ^[a-f0-9]{64}$ ]]
verify_engine(){ (cd "$root"; printf '%s\n' "$manifest" | grep -v '  ./operational/pensai_app/ui.html$' | sha256sum -c --quiet); }
verify_engine
echo 'PASS: RC4 congelato, tutti i file non-UI identici.'
for pair in "$original_hash:rc4-ui-original.html" "$studio_hash:studio-0.1-ui.html"; do
  f="$root/data/${pair#*:}"; [[ -f "$f" && ! -L "$f" ]]; printf '%s  %s\n' "${pair%%:*}" "$f" | sha256sum -c
done
get_health(){ curl --noproxy '*' -fsS --max-time 10 "$url/health" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["status"]=="alive" and v["software_version"]=="0.2.0rc4"; print(v["software_version"])'; }
get_audit(){ curl --noproxy '*' -fsS --max-time 10 "$url/v2/audit/verify" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["valid"] is True; print(json.dumps(v,sort_keys=True))'; }
get_health
before=$(get_audit)
current=$(sha256sum "$ui" | cut -d' ' -f1)
[[ "$current" == "$connect_hash" || "$current" == "$hub_hash" ]] || { echo 'UI diversa da Connect 0.1 e Hub 0.2: stop.' >&2; exit 1; }
if [[ ! -e "$backup" && ! -L "$backup" && "$current" == "$connect_hash" ]]; then (set -o noclobber; cat "$ui" > "$backup"); fi
[[ -f "$backup" && ! -L "$backup" ]]
printf '%s  %s\n' "$connect_hash" "$backup" | sha256sum -c
stage=$(mktemp "$root/operational/pensai_app/.hub-next.XXXXXX")
old=$(mktemp "$root/operational/pensai_app/.hub-old.XXXXXX")
scratch=$(mktemp -d "$root/data/.hub-stage.XXXXXX")
swapped=0
cleanup(){ ret=$?; if ((ret!=0&&swapped)); then mv -Tf -- "$old" "$ui" || true; echo 'Controllo fallito: ripristino UI precedente tentato; audit e motore non modificati.' >&2; fi; rm -f -- "$stage" "$old"; rm -rf -- "$scratch"; }
trap cleanup EXIT
cp "$ui" "$old"
read_stage(){ if [[ -r "$1" ]]; then cat "$1" > "$2"; else sudo cat "$1" > "$2"; fi; }
if [[ "$mode" == install ]]; then
  read_stage "$src/pensai-hub-0.2-ui.html" "$stage"
  printf '%s  %s\n' "$hub_hash" "$stage" | sha256sum -c
  expected_title='PENSAI HUB · RC4'
  target_hash="$hub_hash"
  if [[ ! -e "$adir" && ! -L "$adir" ]]; then mkdir -m 0700 "$adir"; fi
  [[ -d "$adir" && ! -L "$adir" && -O "$adir" && "$(stat -c %a "$adir")" == 700 ]]
  for pair in bba31091e47269e45b2cd07a8e5d9c2c9d70e71b5ffd110647bada3351592bd3:archive.py 445bf2fe46bad3d96e9c5cb60c430bf34ebdca23b98620833272062809f46a84:history.py bc2febe22b1878b3f5066cb57f127ba138fbf51063b25a8acbf47b3dc1910c4c:browser_bridge.py; do
    f="${pair#*:}"; h="${pair%%:*}"
    if [[ -e "$adir/$f" || -L "$adir/$f" ]]; then [[ -f "$adir/$f" && ! -L "$adir/$f" ]]; printf '%s  %s\n' "$h" "$adir/$f" | sha256sum -c
    else read_stage "$src/pensai-hub-0.2-$f" "$scratch/$f"; printf '%s  %s\n' "$h" "$scratch/$f" | sha256sum -c; fi
  done
else
  cat "$backup" > "$stage"
  expected_title='PENSAI STUDIO CONNECT · RC4'
  target_hash="$connect_hash"
fi
chmod --reference="$ui" "$stage"; chmod --reference="$ui" "$old"
mv -Tf "$stage" "$ui"; swapped=1
verify_engine
printf '%s  %s\n' "$target_hash" "$ui" | sha256sum -c
get_health
curl --noproxy '*' -fsS --max-time 10 "$url/" | python3 -c 'import sys; s=sys.stdin.read(); assert "<title>"+sys.argv[1]+"</title>" in s; print("Interfaccia verificata: "+sys.argv[1])' "$expected_title"
after=$(get_audit); [[ "$before" == "$after" ]] || { echo 'Audit cambiato durante installazione; interrompo senza rimuovere eventi.' >&2; exit 1; }
if [[ "$mode" == install ]]; then
  for f in archive.py history.py browser_bridge.py; do if [[ -f "$scratch/$f" ]]; then ln -T "$scratch/$f" "$adir/$f"; fi; done
fi
swapped=0
echo 'PASS: motore RC4 e audit invariati.'
echo "$after"
if [[ "$mode" == --restore ]]; then echo 'Connect 0.1 ripristinato. Hub e memoria conservati.'; else
  echo "PENSAI HUB ATTIVO — aprire direttamente $url/"
  # Optional snapshot only: source is opened read-only; never overwrite an existing report.
  if [[ -n "${PENSAI_HUB_HISTORY_SOURCE_DB:-}" ]]; then
    dest="$adir/history-snapshot.json"
    if [[ ! -e "$dest" && ! -L "$dest" ]]; then
      if python3 "$adir/history.py" "$PENSAI_HUB_HISTORY_SOURCE_DB" --out "$dest"; then echo "Inventario storico disponibile: $dest"; else echo 'Inventario non acquisito; Hub resta attivo. Riprova separatamente.' >&2; fi
    else echo "Inventario già presente, conservato: $dest"; fi
  fi
fi
