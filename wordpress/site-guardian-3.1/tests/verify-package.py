"""Verifica pacchetto, manifest, contratto RC4 e conservazione della versione precedente."""
from pathlib import Path
import hashlib, json, zipfile, re

root = Path(__file__).resolve().parents[1]
old = root.parent / "site-guardian"
package = root / "PENSAI-Site-Guardian-3.1.0.zip"
files = {
    "pensai-link-guard/pensai-link-guard.php",
    "pensai-link-guard/inc/site-guardian.php",
    "pensai-link-guard/inc/antiregression.php",
    "pensai-link-guard/inc/rc4-draft.json",
    "pensai-link-guard/inc/ecosystem-registry.php",
    "pensai-link-guard/inc/ecosystem-registry.json",
    "pensai-link-guard/readme.txt",
}
with zipfile.ZipFile(package) as z:
    assert z.testzip() is None
    names = [i.filename for i in z.infolist() if not i.is_dir()]
    assert set(names) == files and len(names) == len(files)
    for name in names:
        assert z.read(name) == (root/name).read_bytes(), name
assert {p.relative_to(root).as_posix() for p in (root/"pensai-link-guard").rglob("*") if p.is_file()} == files
data = (root/"pensai-link-guard/inc/ecosystem-registry.json").read_bytes()
php = (root/"pensai-link-guard/inc/ecosystem-registry.php").read_text()
assert hashlib.sha256(data).hexdigest() == re.search(r"PENSAI_ER_SHA256 = '([a-f0-9]{64})'",php).group(1)
d=json.loads(data)
assert len(d["records"])==18 and len({r["id"] for r in d["records"]})==18
assert d["records"][0]["id"]=="rc4" and d["records"][0]["commit"]=="b0a36cf064c6aa9053db14c8f15e8e5838156aaa"
assert all(r["gate"] in {"NON_ATTESTATO","APERTO","BLOCCATO"} for r in d["records"])
assert (root/"pensai-link-guard/inc/rc4-draft.json").read_bytes() == (old/"pensai-link-guard/inc/rc4-draft.json").read_bytes()
assert hashlib.sha256((old/"PENSAI-Site-Guardian-3.0.0.zip").read_bytes()).hexdigest()=="2661c721dd5cf29cc664f79dde47cd1f2881a284d7f0b67f2a2629121d7bbe14"
# Check exact old control implementation after reversing the small intentional additions.
p="pensai-link-guard/inc/antiregression.php"
new=(root/p).read_text().replace(",'inc/ecosystem-registry.php','inc/ecosystem-registry.json'","").replace("    if (!pensai_er_load()) { pensai_sg_ar_problem($problems,'Ecosystem Registry non verificabile: confronto incompleto.'); }\n","")
assert new==(old/p).read_text()
p="pensai-link-guard/inc/site-guardian.php"
new=(root/p).read_text().replace("const PENSAI_SG_VERSION = '3.1.0';","const PENSAI_SG_VERSION = '3.0.0';")
new=re.sub(r'^      <p><a class="button button-secondary" href="<\?php echo esc_url\(admin_url\(\'tools.php\?page=pensai-ecosystem-registry\'\)\); \?>">Apri PENSAI Ecosystem Registry 1.0</a> — registro GitHub in sola lettura\.</p>\n','',new,flags=re.M)
assert new==(old/p).read_text()
# Link Guard logic unchanged: compare the full body between intro and module loading.
p="pensai-link-guard/pensai-link-guard.php"
def core(path):
    t=path.read_text()
    return t[t.index("/** Mapping verificato"):t.index("add_action('template_redirect','pensai_lg_redirect_legacy',1);")+len("add_action('template_redirect','pensai_lg_redirect_legacy',1);")]
assert core(root/p)==core(old/p)
assert "wp_remote_" not in php and "update_option(" not in php and "wp_insert_post(" not in php
print("ZIP, manifesto, sorgenti e invarianti 3.0/3.1: OK")
