"""Real, user-initiated test; external service failures remain visible."""
from engine import read_document, search_web, NavError
import argparse
p=argparse.ArgumentParser()
p.add_argument("--provider",choices=["Wikipedia IT","Wikipedia EN","Crossref"])
a=p.parse_args()
try:
    if a.provider:
        results=search_web("intelligenza artificiale" if a.provider.startswith("Wikipedia") else "machine learning",a.provider)
        assert results, "Nessun risultato reale"
        print("RICERCA_REALE_OK",a.provider,len(results),results[0]["url"])
    else:
        d=read_document("https://example.org/")
        assert d.size>0 and d.text and len(d.sha256)==64
        print("HTTPS_REALE_OK",d.url,d.size,d.sha256)
except NavError as e:
    print("SMOKE_REALE_FALLITO",e)
    raise SystemExit(2)
