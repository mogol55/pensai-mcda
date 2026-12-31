"""Opt-in public HTTPS smoke, no private data; independent of hermetic tests."""
from pathlib import Path
import tempfile
from network import Navigator
from navigator import crawl,build_index,verify_index,search
def main():
    for host in ("example.org","example.com"):
        docs,errors=crawl(Navigator([host]),["https://"+host+"/"],0,1)
        if not docs:
            print("LIVE_SOURCE_UNAVAILABLE",host,errors,flush=True);continue
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"index.sqlite3";build_index(p,docs);h,rows=verify_index(p)
            if not rows[0][1]:
                print("LIVE_EMPTY_INDEX",host,flush=True);continue
            query=next(iter(rows[0][1]))
            result=search(p,query,h)
            assert result["matched_count"]==1 and not result["decision_authorized"]
            print("NAVIGATOR LIVE HTTPS PASS",host,"documents",len(rows),"match",result["matched_count"],flush=True)
            return 0
    return 2
if __name__=="__main__":raise SystemExit(main())
