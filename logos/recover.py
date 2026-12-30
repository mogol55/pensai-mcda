"""Private offline lexical recovery. Never evaluate HTML/JavaScript or execute imported content."""
import argparse, hashlib, json, os, re, unicodedata
from pathlib import Path
SOURCE_SHA = "53a194faff7457e262287d3b49c51642d7b68617ad1aa53f9d7a035b5a61805f"
FORMAT = "PENSAI_LOGOS_LOCAL_LEXICON_1.0"
def normalize(s):
    return unicodedata.normalize("NFC", s.strip().lower())
def safe(s):
    return 0 < len(s) <= 128 and all(c.isalpha() or c in "-'’ " for c in s) and re.fullmatch(r"[^\W\d_]+(?:[-'’ ][^\W\d_]+)*", s) is not None
def extract(raw, expected=SOURCE_SHA):
    if len(raw)>2_000_000 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Impronta o dimensione della sorgente non valida")
    src=raw.decode("utf-8")
    def literal(name):
        matches=list(re.finditer(r"\bconst\s+"+name+r"\s*=\s*",src))
        if len(matches)!=1: raise ValueError("Assegnazione assente o ambigua")
        return json.JSONDecoder().raw_decode(src[matches[0].end():])[0]
    common, compressed=literal("COMMON"),literal("compressed")
    if not isinstance(common,list) or not all(isinstance(s,str) for s in common) or not isinstance(compressed,str):
        raise ValueError("Formato lessicale inatteso")
    forms={normalize(s) for s in common+compressed.split(chr(92)+"n") if s.strip()}
    clean=sorted(s for s in forms if safe(s))
    return {"format":FORMAT,"status":"LOCAL_UNREVIEWED","source_sha256":expected,"count":len(clean),"forms":clean}, {"unique":len(forms),"excluded":len(forms)-len(clean),"recovered":len(clean)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("html",type=Path);p.add_argument("--output",type=Path,help="Nuovo file JSON privato: mai sovrascritto");a=p.parse_args()
    with a.html.open("rb") as f:raw=f.read(2_000_001)
    pack,report=extract(raw)
    if a.output:
        # Never overwrite existing files or follow final symlinks.
        b=json.dumps(pack,ensure_ascii=False,separators=(",",":")).encode()
        with os.fdopen(os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:f.write(b)
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
