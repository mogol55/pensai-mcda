"""Public HTTPS and actual rendering, no fabricated fallback."""
from render import open_page
from engine import search_web
p=open_page("https://www.iana.org/domains/reserved")
assert p.digest and p.text and any(s.role=="h1" for s in p.spans) and any(s.link for s in p.spans)
print("BROWSER_NEXT_HTTPS_OK",p.url,p.bytes_received,p.digest)
r=search_web("intelligenza artificiale","Wikipedia IT")
assert r
print("BROWSER_NEXT_SEARCH_OK",len(r),r[0]["url"])
