import hashlib
import json
import socket
import tempfile
import unittest
from unittest.mock import patch,MagicMock
from pathlib import Path
from engine import (NavError,address,public_ip,resolve,request,read_document,search_web,local_search,
                    PinnedHTTPS,transport,LIMIT)
from app import Session,save_private
from install import install

def page(body,ctype="text/html; charset=utf-8",**headers):
    return 200,{"content-type":ctype,**headers},body
class TestURL(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(address("EXAMPLE.org/caffè?q=à e b#top"),"https://example.org/caff%C3%A8?q=%C3%A0%20e%20b")
    def test_reject(self):
        for url in ["http://example.org","file:///etc/passwd","https://127.0.0.1/","https://[::1]/","https://example.local/","https://a.com:8080/","https://me:pass@a.com/","https://a.com/%0d%0a","https://a.com/%2e%2e/x","https://a.com/%ZZ","https://a.com/%5c","https://a.com\\@b.com","https://localhost/","https://a.com\n/"]:
            with self.subTest(url=url),self.assertRaises(NavError):address(url)
    def test_public_ip(self):
        for ip in ["127.0.0.1","10.0.0.1","192.168.0.1","169.254.169.254","100.64.0.1","224.0.0.1","::1","fc00::1","::ffff:8.8.8.8","64:ff9b::a00:1","2002:0a00:0001::1"]:
            with self.subTest(ip=ip):self.assertFalse(public_ip(ip))
        self.assertTrue(public_ip("8.8.8.8"));self.assertTrue(public_ip("2606:4700:4700::1111"))
    @patch("engine.socket.getaddrinfo")
    def test_mixed_dns_rejected(self,dns):
        dns.return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443)),(socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443))]
        with self.assertRaisesRegex(NavError,"DNS_NON_PUBBLICO"):resolve("example.org")
    @patch("engine.socket.socket")
    def test_pinned_tls(self,sock):
        row=(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443))
        c=PinnedHTTPS("example.org",row)
        self.assertTrue(c._context.check_hostname)
        self.assertEqual(c._context.verify_mode,2)
        with patch.object(c._context,"wrap_socket",return_value=MagicMock()) as wrap:
            c.connect();sock.return_value.connect.assert_called_once_with(("8.8.8.8",443))
            wrap.assert_called_once_with(sock.return_value,server_hostname="example.org")
    @patch("engine.resolve")
    @patch("engine.PinnedHTTPS")
    def test_query_on_wire(self,pinned,dns):
        r=pinned.return_value.getresponse.return_value;r.status=200;r.headers.get_all.return_value=[]
        r.getheader.side_effect=lambda n,d=None:{"Content-Type":"text/plain","Content-Length":"2"}.get(n,d);r.read.return_value=b"ok"
        dns.return_value=(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443))
        self.assertEqual(transport("https://example.org/?q=hello%20world","application/json")[2],b"ok")
        args,kw=pinned.return_value.request.call_args
        self.assertEqual(args,("GET","/?q=hello%20world"));self.assertNotIn("Cookie",kw["headers"])
class TestRequests(unittest.TestCase):
    def test_same_host_redirect(self):
        seen=[]
        def get(u,a):
            seen.append(u);return ((302,{"location":"/new"},b"") if u.endswith("/") else page(b"ok","text/plain"))
        q=request("example.org",get=get)
        self.assertEqual(q[1],"https://example.org/new");self.assertEqual(len(seen),2)
    def test_cross_host_redirect_no_fetch(self):
        seen=[]
        def get(u,a):seen.append(u);return 302,{"location":"https://other.org/x"},b""
        with self.assertRaisesRegex(NavError,"REDIRECT_ALTRO_DOMINIO"):request("example.org",get=get)
        self.assertEqual(seen,["https://example.org/"])
    def test_private_redirect(self):
        with self.assertRaises(NavError):request("example.org",get=lambda u,a:(302,{"location":"https://127.0.0.1/"},b""))
    def test_refused_http(self):
        for code in (401,403,429,500):
            with self.assertRaisesRegex(NavError,str(code)):request("example.org",get=lambda u,a:(code,{},b""))
    def test_redirect_loop(self):
        with self.assertRaisesRegex(NavError,"CICLICO"):request("example.org",get=lambda u,a:(302,{"location":"/"},b""))
    def test_body_limit(self):
        with self.assertRaisesRegex(NavError,"TROPPO_GRANDE"):request("example.org",get=lambda u,a:page(b"a"*(LIMIT+1)))
    def test_inert_page(self):
        raw=b'<html><head><title>Test</title><meta name="robots" content="noindex"></head><body><h1>Read</h1><p>Hello <script>EVIL</script> world</p><form>SECRET</form><a href="/news?q=1">News</a><a href="javascript:alert(1)">bad</a><a href="https://127.0.0.1/">local</a><div hidden>HIDDEN</div></body></html>'
        d=read_document("example.org",get=lambda u,a:page(raw))
        self.assertEqual(d.title,"Test");self.assertIn("Hello",d.text)
        for word in ("EVIL","SECRET","HIDDEN"):self.assertNotIn(word,d.text)
        self.assertEqual(d.links,[{"title":"News","url":"https://example.org/news?q=1"}])
        self.assertEqual(d.sha256,hashlib.sha256(raw).hexdigest());self.assertEqual(d.restrictions,["noindex"])
        self.assertNotIn("text",d.evidence());self.assertNotIn("links",d.evidence())
    def test_plain(self):
        d=read_document("example.org",get=lambda u,a:page("caffè".encode(),"text/plain; charset=utf-8"))
        self.assertEqual(d.text,"caffè")
    def test_not_json_document(self):
        with self.assertRaisesRegex(NavError,"NON_LEGGIBILE"):read_document("example.org",get=lambda u,a:page(b"{}","application/json"))
class TestSearch(unittest.TestCase):
    def mock(self,value):return lambda u,a:page(json.dumps(value).encode(),"application/json; charset=utf-8")
    def test_wikipedia(self):
        seen=[]
        def get(u,a):
            seen.append(u);return self.mock({"query":{"search":[{"title":"Caffè","pageid":123}]}})(u,a)
        r=search_web("caffè","Wikipedia IT",get=get)
        self.assertEqual(r[0]["url"],"https://it.wikipedia.org/?curid=123")
        self.assertIn("srsearch=caff%C3%A8",seen[0])
    def test_crossref(self):
        r=search_web("AI","Crossref",get=self.mock({"message":{"items":[{"title":["Paper"],"DOI":"10.12/abc","publisher":"P"}]}}))
        self.assertEqual(r[0]["url"],"https://doi.org/10.12/abc")
    def test_searx_no_dangerous_links(self):
        r=search_web("test","SearXNG","https://search.example.org",get=self.mock({"results":[{"title":"ok","url":"https://example.org/"},{"title":"bad","url":"http://example.org/"},{"title":"bad","url":"https://127.0.0.1/"}]}))
        self.assertEqual(len(r),1)
    def test_searx_no_arbitrary_path(self):
        with self.assertRaises(NavError):search_web("test","SearXNG","https://example.org/anything",get=self.mock({}))
    def test_empty_query(self):
        with self.assertRaises(NavError):search_web("   ",get=self.mock({}))
    def test_no_html_search(self):
        with self.assertRaises(NavError):search_web("test",get=lambda u,a:page(b"<html/>"))
class TestSession(unittest.TestCase):
    def doc(self,url,txt):return read_document(url,get=lambda u,a:page(txt.encode(),"text/plain"))
    def test_history_and_branch(self):
        s=Session();d1=self.doc("one.org","first");d2=self.doc("two.org","second");d3=self.doc("three.org","third")
        s.add(d1);s.add(d2);self.assertEqual(s.move(-1),d1);s.add(d3);self.assertIsNone(s.move(1));self.assertEqual(s.current(),d3)
        s.mark();self.assertIn(d3.url,s.bookmarks);self.assertEqual(len(s.evidence()["sources"]),3)
        self.assertFalse(s.evidence()["decision_authorized"]);self.assertEqual(len(local_search("second",s.visited.values())),1)
    def test_replace(self):
        s=Session();s.add(self.doc("one.org","first"));s.add(self.doc("one.org","changed"),True)
        self.assertEqual(len(s.history),1);self.assertEqual(s.current().text,"changed")
    def test_private_export(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"out.json";save_private(p,{"x":1})
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):save_private(p,{"x":2})
            self.assertEqual(json.loads(p.read_text()),{"x":1})
class TestInstall(unittest.TestCase):
    def test_isolated_install_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            home=Path(td)
            target,launcher=install(home,Path(__file__).parent,Path("/usr/bin/python3"))
            self.assertTrue((target/"app.py").is_file());self.assertEqual(target.stat().st_mode&0o777,0o700)
            self.assertIn("PENSAI Navigator",launcher.read_text());self.assertIn(str(target/"app.py"),launcher.read_text())
            self.assertFalse((home/"TUTTO").exists())
            with self.assertRaises(FileExistsError):install(home,Path(__file__).parent,Path("/usr/bin/python3"))
if __name__=="__main__":unittest.main()
