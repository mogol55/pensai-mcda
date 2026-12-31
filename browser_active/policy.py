"""Conservative document policy: never interpret unknown CSP as permission."""
from html.parser import HTMLParser
from engine import NavError
class PolicyScan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.csp=False;self.base=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("http-equiv") or "").strip().lower()=="content-security-policy":self.csp=True
        if tag=="base" and "href" in a:self.base=True
def document_policy(raw,header=""):
    p=PolicyScan();p.feed(raw);p.close()
    # We do not implement full CSP source expressions or HTML base resolution.
    # An explicit policy or base therefore suppresses resource/form operations.
    return ("CSP_HEADER" if header else "CSP_META" if p.csp else "BASE_NON_SUPPORTATO" if p.base else "")
