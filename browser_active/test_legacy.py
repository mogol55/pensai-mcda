import binascii,struct,zlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from browser import TabState,BookmarkStore,classify
from engine import NavError
from render import parse_html,open_page,home_page,results_page,Page,Span,flags
from pngsafe import ppm
from install import install

def chunk(kind,body):return struct.pack(">I",len(body))+kind+body+struct.pack(">I",binascii.crc32(kind+body)&0xffffffff)
def png(w,h,raw,color=2):
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,color,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
class Render(unittest.TestCase):
    def test_title_headings_inline(self):
        title,spans,_=parse_html("<head><title>Site</title></head><h1>Title</h1><p>Hello <b>world</b> <em>italics</em></p>","https://example.org/")
        self.assertEqual(title,"Site");self.assertTrue(any(x.role=="h1" and x.text=="Title" for x in spans))
        self.assertTrue(any(x.bold and "world" in x.text for x in spans));self.assertTrue(any(x.italic for x in spans))
        self.assertIn("Hello world italics","".join(x.text for x in spans))
    def test_implicit_head_closure(self):
        title,spans,_=parse_html("<html><head><title>Implicit</title><body><h1>Visible</h1></body>","https://example.org/")
        self.assertEqual(title,"Implicit");self.assertTrue(any(x.role=="h1" and "Visible" in x.text for x in spans))
    def test_no_active_content(self):
        _,s,_=parse_html("<script>bad</script><iframe>bad2</iframe><form>bad3</form><div style='display:none'>bad4</div><p>visible</p>","https://example.org/")
        self.assertIn("visible","".join(x.text for x in s))
        self.assertNotIn("bad","".join(x.text for x in s))
    def test_links_and_images(self):
        _,s,_=parse_html("<a href='/next?q=1'>next</a><a href='javascript:alert(1)'>x</a><a href='https://127.0.0.1/'>y</a><img src='/x.png' alt='Photo'><img src='https://other.org/a.png'>","https://example.org/")
        self.assertEqual([x.link for x in s if x.link],["https://example.org/next?q=1"])
        self.assertEqual([x.image for x in s if x.image],["https://example.org/x.png"])
    def test_inline_style_allowlist(self):
        self.assertEqual(flags("color:#ffffff;background:url(https://evil.org);font-weight:bold"),{"bold":True})
        self.assertEqual(flags("color:teal;font-style:italic"),{"color":"#166a70","italic":True})
    def test_document_metadata(self):
        body=b"<title>Title</title><p>Hello</p>"
        p=open_page("example.org",get=lambda u,a,o:(200,{"content-type":"text/html","x-robots-tag":"noindex"},body))
        self.assertEqual(p.title,"Title");self.assertEqual(p.bytes_received,len(body));self.assertEqual(len(p.digest),64);self.assertEqual(p.restrictions,["noindex"])
    def test_plain(self):
        p=open_page("example.org",get=lambda u,a,o:(200,{"content-type":"text/plain"},b"plain text"))
        self.assertEqual(p.text,"plain text")
    def test_results(self):
        p=results_page("test","Wikipedia IT",[{"title":"Test","url":"https://example.org/","source":"Wiki"}])
        self.assertEqual(p.kind,"search");self.assertTrue(any(s.link=="https://example.org/" for s in p.spans))
    def test_nesting_bound(self):
        with self.assertRaises(NavError):parse_html("<div>"*129,"https://example.org/")
class PNG(unittest.TestCase):
    def test_rgb(self):
        self.assertEqual(ppm(png(1,1,b"\0\xff\0\0")),b"P6\n1 1\n255\n\xff\0\0")
    def test_rgba(self):
        self.assertEqual(ppm(png(1,1,b"\0\x00\x00\x00\x00",6)),b"P6\n1 1\n255\n\xff\xff\xff")
    def test_filter(self):
        self.assertEqual(ppm(png(2,1,b"\1\x0a\x14\x1e\x01\x02\x03")),b"P6\n2 1\n255\n\x0a\x14\x1e\x0b\x16\x21")
    def test_limits_and_corruption(self):
        for raw in [png(801,1,b"\0"),png(1,1,b"\0"*10000),png(1,1,b"\5abc"),png(1,1,b"\0abc")[:-1],b"gif"]:
            with self.subTest(raw=raw[:12]),self.assertRaises(NavError):ppm(raw)
    def test_no_cross_host_fetch(self):
        from pngsafe import fetch
        with patch("pngsafe.resolve") as dns:
            with self.assertRaises(NavError):fetch("https://other.org/a.png","https://example.org/")
            dns.assert_not_called()
class Session(unittest.TestCase):
    def test_history_isolation(self):
        a,b=TabState(),TabState();p=Page("Test","https://example.org/")
        a.visit(p);self.assertEqual(b.page.kind,"home");self.assertTrue(a.shift(-1));self.assertEqual(a.page.kind,"home");self.assertTrue(a.shift(1));self.assertEqual(a.page,p)
        a.shift(-1);a.visit(Page("New"));self.assertFalse(a.shift(1))
    def test_history_bound(self):
        a=TabState()
        for i in range(50):a.visit(Page(str(i)))
        self.assertEqual(len(a.history),10);self.assertEqual(a.page.title,"49")
    def test_classify(self):
        self.assertEqual(classify("example.org"),("url","https://example.org/"))
        self.assertEqual(classify("ricerca scientifica"),("search","ricerca scientifica"))
        for q in ["http://example.org","file:///etc/passwd","localhost","https://127.0.0.1/"]:
            with self.assertRaises(NavError):classify(q)
    def test_bookmarks(self):
        with tempfile.TemporaryDirectory() as td:
            store=BookmarkStore(Path(td)/"private")
            self.assertEqual(store.load(),{});store.save({"https://example.org/":"Example"})
            self.assertEqual(store.load(),{"https://example.org/":"Example"});self.assertEqual(store.path.stat().st_mode&0o777,0o600)
    def test_install(self):
        with tempfile.TemporaryDirectory() as td:
            home=Path(td);target,launcher=install(home,Path(__file__).parent,Path("/usr/bin/python3"))
            self.assertTrue((target/"browser.py").is_file());self.assertIn("PENSAI Browser",launcher.read_text());self.assertFalse((home/"TUTTO").exists())
            with self.assertRaises(FileExistsError):install(home,Path(__file__).parent,Path("/usr/bin/python3"))
if __name__=="__main__":unittest.main()
