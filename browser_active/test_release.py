import io,os,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
from engine import NavError
from confinement import abi,clean_env,selftest
from hls import playlist,pump,ts
from decoders import decode
from test_next import pdf_fixture

URL="https://example.org/a/demo.m3u8"
GOOD=b"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:5\n#EXTINF:4.5,\nsegment1.ts\n#EXTINF:3,\nsegment2.ts\n#EXT-X-ENDLIST\n"
PACKET=b"\x47"+b"\x00"*187
class HLS(unittest.TestCase):
    def test_vod(self):
        self.assertEqual(playlist(GOOD,URL),["https://example.org/a/segment1.ts","https://example.org/a/segment2.ts"])
    def test_reject_unsafe(self):
        for old,new in [(b"segment1.ts",b"https://other.org/a.ts"),(b"segment1.ts",b"http://example.org/a.ts"),
            (b"#EXT-X-VERSION:3",b'#EXT-X-KEY:METHOD=AES-128,URI="key"'),(b"#EXT-X-VERSION:3",b"#EXT-X-STREAM-INF:BANDWIDTH=4000"),
            (b"#EXT-X-VERSION:3",b"#EXT-X-BYTERANGE:20"),(b"#EXT-X-ENDLIST",b""),(b"segment2.ts",b"segment1.ts"),(b"4.5",b"99"),
            (b"segment1.ts",b"//127.0.0.1/a"),(b"segment1.ts",b"file:///tmp/x")]:
            with self.subTest(new=new),self.assertRaises(NavError):playlist(GOOD.replace(old,new),URL)
    def test_transport_to_pipe(self):
        calls=[]
        def fetch(u,k,cap):
            calls.append(u);return GOOD if u==URL else PACKET*3
        out=io.BytesIO()
        self.assertEqual(pump(URL,out,fetch),188*6);self.assertEqual(out.getvalue(),PACKET*6)
        self.assertEqual(len(calls),3)
    def test_invalid_ts(self):
        for x in (b"",PACKET,PACKET*3+b"extra",b"X"+PACKET[1:]+PACKET*2):
            with self.assertRaises(NavError):ts(x)
    def test_timeout(self):
        with self.assertRaises(NavError):pump(URL,io.BytesIO(),lambda *args:GOOD,clock=iter([0,121]).__next__)

class Confinement(unittest.TestCase):
    def test_env_minimized(self):
        with patch.dict(os.environ,{"TOKEN":"secret","LD_PRELOAD":"unsafe","HTTPS_PROXY":"evil","DISPLAY":":0"}):
            env=clean_env(True)
            for name in ("TOKEN","LD_PRELOAD","HTTPS_PROXY"):self.assertNotIn(name,env)
            self.assertEqual(env["DISPLAY"],":0")
    def test_network_filter_real(self):
        p=subprocess.run([sys.executable,"-c","from confinement import restrict_sockets;restrict_sockets();print('DENIED')"],cwd=Path(__file__).parent,capture_output=True,timeout=5)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(p.stdout.strip(),b"DENIED")
    @unittest.skipUnless(abi()>=3,"Landlock ABI 3 non disponibile sul runner")
    def test_native_isolation_real(self):self.assertTrue(selftest())
    def test_missing_landlock_fails_closed(self):
        if abi()>=3:
            self.assertTrue(selftest());return
        with self.assertRaises(NavError):decode(pdf_fixture(),"pdftext")

class DOMAdditions(unittest.TestCase):
    def test_class_list_compound_and_remove(self):
        from domlab import collect,evaluate
        m=collect("""<div id='a' class='x'><span id='b'>remove</span></div><script>
        var a=document.querySelector('div#a.x');a.classList.add('y');
        if(!a.classList.contains('y'))throw Error('class');a.firstChild.remove();
        document.querySelector('div.y').textContent='OK';</script>""")
        r=evaluate(m);self.assertEqual(r["failures"],0)
        self.assertIn("OK",[x["text"] for x in r["rows"]])
        self.assertNotIn("remove",[x["text"] for x in r["rows"]])

class BasicScope(unittest.TestCase):
    def test_exact_challenge_url_and_no_replay(self):
        from sessions import Session
        seen=[]
        def get(u,m,b,a,c,o):
            seen.append((u,a))
            if u.endswith("/private") and not a:return 401,{"challenge":['Basic realm="demo"']},b""
            return 200,{"content-type":"text/plain"},b"ok"
        s=Session("https://example.org/",get)
        with self.assertRaises(NavError):s.request("https://example.org/private")
        with self.assertRaises(NavError):s.authenticate("https://example.org/other","demo","test")
        s.authenticate("https://example.org/private","demo","test")
        s.request("https://example.org/other")
        self.assertTrue(seen[-2][1]);self.assertEqual(seen[-1][1],"")

class CSSAdditions(unittest.TestCase):
    def test_important_and_quoted_attr(self):
        from styles import parse_css,cascade
        rules=parse_css("p {color: #123 !important} p[data-kind='x'] {font-weight:bold} #id{color:red}")
        got=cascade(rules,[("p",{"id":"id","data-kind":"x"})],"color:blue")
        self.assertEqual(got["color"],"#112233");self.assertTrue(got["bold"])
        got=cascade(rules,[("p",{"id":"id"})],"color: #234 !important")
        self.assertEqual(got["color"],"#223344")
