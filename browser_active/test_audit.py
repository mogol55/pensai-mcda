import base64,hashlib,io,struct,subprocess,sys,unittest
from pathlib import Path
from engine import NavError
from render import open_page,with_external_styles
from domlab import collect,hydrate,evaluate
from sessions import Session,login_forms
from dash import manifest,pump,boxes
URL="https://example.org/a/stream.mpd"
MPD=b"""<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT1S"><Period><AdaptationSet mimeType="video/mp4"><Representation id="1"><SegmentList timescale="1" duration="1"><Initialization sourceURL="init.mp4"/><SegmentURL media="s1.m4s"/></SegmentList></Representation></AdaptationSet></Period></MPD>"""
def box(t,p=b""):return struct.pack(">I4s",len(p)+8,t)+p
class Dash(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(manifest(MPD,URL),("https://example.org/a/init.mp4",["https://example.org/a/s1.m4s"]))
    def test_reject(self):
        for a,b in [(b'type="static"',b'type="dynamic"'),(b's1.m4s',b'https://other.org/s1.m4s'),(b's1.m4s',b'http://example.org/s1.m4s'),(b'<Period>',b'<Period><BaseURL>/</BaseURL>'),(b'<Representation id="1">',b'<Representation id="1"><ContentProtection/>'),(b'<SegmentURL media=',b'<SegmentURL mediaRange="1-9" media='),(b'<MPD ',b'<!DOCTYPE MPD [<!ENTITY x "x">]><MPD ')]:
            with self.subTest(b=b),self.assertRaises(NavError):manifest(MPD.replace(a,b),URL)
    def test_pump(self):
        init=box(b"ftyp")+box(b"moov");seg=box(b"moof")+box(b"mdat",b"fixture")
        def get(u,k,c):return MPD if u==URL else init if u.endswith("init.mp4") else seg
        o=io.BytesIO();self.assertEqual(pump(URL,o,get),len(init+seg));self.assertEqual(o.getvalue(),init+seg)
    def test_bad_boxes(self):
        for b in (b"",box(b"moov"),box(b"ftyp")+box(b"moov",b"pssh"),b"\x00\x00\x00\xffftyp"):
            with self.assertRaises(NavError):boxes(b,True)

class Policy(unittest.TestCase):
    def test_csp_suppresses_resources_and_css(self):
        raw=b"<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'\"><link rel='stylesheet' href='/a.css'><p style='color:red'>text</p><img src='/x.png'><form action='/search'><input name='q'></form>"
        p=open_page("example.org",lambda *a:(200,{"content-type":"text/html"},raw))
        self.assertFalse(p.style_urls or p.forms or any(s.image for s in p.spans));self.assertTrue(p.csp)
        self.assertFalse(any(s.color for s in p.spans))
        with self.assertRaises(NavError):with_external_styles(p)
    def test_header_and_base(self):
        for h,raw in [({"csp":"default-src 'none'"},b"<img src='/x'>"),({},b"<base href='https://other.org/'><img src='/x'>")]:
            p=open_page("example.org",lambda *a:(200,{"content-type":"text/html",**h},raw))
            self.assertTrue(p.csp);self.assertFalse(any(s.image for s in p.spans))
    def test_closed_session_no_revival(self):
        called=[]
        s=None
        def get(*a):
            called.append(a);s.close()
            return 200,{"content-type":"text/plain","cookies":["sid=1; Secure; HttpOnly"]},b"x"
        s=Session("example.org",get)
        with self.assertRaises(NavError):s.request("example.org")
        self.assertFalse(s.jar.cookies)
        with self.assertRaises(NavError):s.request("example.org")
        self.assertEqual(len(called),1)
    def test_form_override(self):
        raw='<form method="post"><input type="password" name="p"><input type="submit" formaction="https://other.org/"></form>'
        self.assertEqual(login_forms(raw,"https://example.org/"),[])

class ExternalScripts(unittest.TestCase):
    def test_sri_real_js(self):
        code=b"document.getElementById('msg').textContent='SRI OK';"
        digest=base64.b64encode(hashlib.sha256(code).digest()).decode()
        raw=f"<p id='msg'>old</p><script src='/app.js' integrity='sha256-{digest}'></script>"
        m=collect(raw,"https://example.org/",True)
        good,h=hydrate(m,"https://example.org/",lambda *args:(200,{"content-type":"application/javascript"},code))
        self.assertIn("SRI OK",[r["text"] for r in evaluate(good)["rows"]]);self.assertEqual(len(h),1)
        with self.assertRaises(NavError):hydrate(m,"https://example.org/",lambda *args:(200,{"content-type":"application/javascript"},b"bad"))
    def test_script_cross_host_or_unapproved(self):
        digest=base64.b64encode(b"x"*32).decode()
        raw=f'<script src="https://other.org/a.js" integrity="sha256-{digest}"></script>'
        self.assertEqual(collect(raw,"https://example.org/",True).scripts,[])
        self.assertEqual(collect(raw.replace("https://other.org","https://example.org")).scripts,[])
    def test_process_filter(self):
        p=subprocess.run([sys.executable,"-c","from confinement import restrict_sockets,probe_process_filter;restrict_sockets();probe_process_filter()"],cwd=Path(__file__).parent,capture_output=True,timeout=5)
        self.assertEqual(p.returncode,0,p.stderr)
