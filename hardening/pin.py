"""Generate or check the installer's pinned payload hashes."""
import argparse,hashlib,json,re
from pathlib import Path
root=Path(__file__).resolve().parent.parent
names=["connect/ui.html","connect/archive.py","hub/ui.html","hub/archive.py","hub/history.py","hub/browser_bridge.py"]
pins={k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in names}
p=root/"hardening/install.py";old=p.read_text()
new,n=re.subn(r"^PINS = .*  # PAYLOAD_PINS$",lambda _: "PINS = "+json.dumps(pins,sort_keys=True)+"  # PAYLOAD_PINS",old,flags=re.M)
assert n==1
a=argparse.ArgumentParser();a.add_argument("--check",action="store_true");args=a.parse_args()
if args.check:assert old==new,"installer pins do not match"
else:p.write_text(new)
