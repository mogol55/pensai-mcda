"""Verifica offline degli artefatti registrati, non dello stato reale WordPress."""
from pathlib import Path
from hashlib import sha256
import json
import zipfile

root = Path(__file__).resolve().parents[1]
record = json.loads((root / "reference-2027-01-01.json").read_text())
package = root / "PENSAI-Site-Guardian-3.0.0.zip"
expected = {
    "pensai-link-guard/pensai-link-guard.php",
    "pensai-link-guard/inc/site-guardian.php",
    "pensai-link-guard/inc/antiregression.php",
    "pensai-link-guard/inc/rc4-draft.json",
    "pensai-link-guard/readme.txt",
}
assert sha256(package.read_bytes()).hexdigest() == record["plugin_zip_sha256"]
with zipfile.ZipFile(package) as z:
    assert z.testzip() is None
    files = [i.filename for i in z.infolist() if not i.is_dir()]
    assert len(files) == len(expected) and set(files) == expected
    for name in files:
        assert z.read(name) == (root / name).read_bytes(), name
assert {p.relative_to(root).as_posix() for p in (root / "pensai-link-guard").rglob("*") if p.is_file()} == expected
assert record["baseline_sha256"] == record["observed_sha256"]
assert len(record["mandatory_checks"]) == 20 and all(v is True for v in record["mandatory_checks"].values())
assert len(record["changes"]) == 7 and all(v == 0 for group in record["changes"].values() for v in group.values())
assert record["risk_level"] is None and record["execution_authorized"] is False
print("ZIP, sorgenti e coerenza dei metadati: OK (non verifica WordPress)")
