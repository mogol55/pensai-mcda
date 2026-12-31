import gzip,io,os,tempfile,unittest,wave,hashlib
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from engine import NavError
from resources import fetch,unpack_gzip,validate_request,Resource
from styles import parse_css,cascade,discover,form_url
from render import open_page,prepare_html,with_external_styles
from decoders import decode,check_ppm,media_format,player_args
from browser import save_download
from confinement import abi

def pdf_fixture():
    stream=b"BT /F1 14 Tf 50 700 Td (PENSAI PDF TEST) Tj ET"
    obj=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
         b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
         b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
         b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    raw=b"%PDF-1.4\n";off=[]
    for i,b in enumerate(obj,1):
        off.append(len(raw));raw+=str(i).encode()+b" 0 obj\n"+b+b"\nendobj\n"
    xref=len(raw);raw+=b"xref\n0 6\n0000000000 65535 f \n"
    for n in off:raw+=f"{n:010d} 00000 n \n".encode()
    return raw+b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(xref).encode()+b"\n%%EOF\n"

def wav_fixture():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:w.setparams((1,2,8000,1600,"NONE","not compressed"));w.writeframes(b"\0"*3200)
    return out.getvalue()

class Network(unittest.TestCase):
    def test_gzip(self):
        self.assertEqual(unpack_gzip(gzip.compress(b"hello"),10),b"hello")
        for raw in [gzip.compress(b"a"*100), gzip.compress(b"abc")[:-1],gzip.compress(b"a")+gzip.compress(b"b")]:
            with self.assertRaises(NavError):unpack_gzip(raw,10)
    def test_resource_same_host(self):
        for k in ("css","image"):
            with self.assertRaises(NavError):validate_request("https://other.org/a",k,"https://example.org/")
            with self.assertRaises(NavError):validate_request("https://example.org/a",k)
    def test_redirect(self):
        called=[]
        def get(u,k,o):
            called.append(u);return 302,{"location":"https://other.org/"},b""
        with self.assertRaisesRegex(NavError,"REDIRECT_ALTRO_DOMINIO"):fetch("example.org",get=get)
        self.assertEqual(called,["https://example.org/"])
    def test_cross_resource_redirect(self):
        with self.assertRaisesRegex(NavError,"RISORSA_ALTRO_DOMINIO"):fetch("https://example.org/a.css","css","https://example.org/",lambda u,k,o:(302,{"location":"https://other.org/"},b""))
    def test_mime_reject(self):
        with self.assertRaises(NavError):fetch("example.org","page",get=lambda u,k,o:(200,{"content-type":"application/javascript"},b"bad"))
    def test_download_digest(self):
        r=fetch("example.org","download",get=lambda u,k,o:(200,{"content-type":"application/octet-stream"},b"abc"))
        self.assertEqual(r.digest,hashlib.sha256(b"abc").hexdigest())

class CSSForms(unittest.TestCase):
    def test_specificity(self):
        rules=parse_css("p {color:red} .a {color:green} #x {font-size:20pt;color:navy} main > p.a {font-style:italic}")
        got=cascade(rules,[("main",{}),("p",{"class":"a","id":"x"})],"color:teal")
        self.assertEqual(got["size"],20);self.assertEqual(got["color"],"#166a70");self.assertTrue(got["italic"])
    def test_styles_render(self):
        title,spans,_,sheets,forms=prepare_html("<head><title>A</title><style>p.a{color:navy;font-size:21pt;text-align:center}.hide{display:none}</style><link rel='stylesheet' href='/a.css'><link rel='stylesheet' href='https://other.org/a.css'></head><p class=a>visible</p><p class=hide>secret</p>","https://example.org/")
        self.assertEqual(sheets,["https://example.org/a.css"]);span=next(s for s in spans if s.text=="visible")
        self.assertEqual(span.size,21);self.assertEqual(span.align,"center");self.assertNotIn("secret","".join(s.text for s in spans))
    def test_external_css(self):
        p=open_page("example.org",lambda u,k,o:(200,{"content-type":"text/html"},b"<link rel='stylesheet' href='/a.css'><p class='a'>test</p>"))
        q=with_external_styles(p,lambda u,k,o:(200,{"content-type":"text/css"},b".a{font-weight:bold}"))
        self.assertEqual(p.digest,q.digest);self.assertTrue(next(x for x in q.spans if x.text=="test").bold);self.assertEqual(len(q.resource_hashes),1)
    def test_forms_allowed(self):
        _,_,fs=discover("<form action='/search'><input type='search' name='q'><input type='submit'></form>","https://example.org/")
        self.assertTrue(fs[0].valid);self.assertEqual(form_url(fs[0],{"q":"caffè & web"}),"https://example.org/search?q=caff%C3%A8+%26+web")
        _,spans,_,_,_=prepare_html("<form action='/search'><input type='search' name='q'></form>","https://example.org/")
        self.assertTrue(any(x.form==0 for x in spans))
    def test_forms_refused(self):
        for html in ["<form method='post'><input name='q'></form>","<form action='https://other.org/'><input name='q'></form>","<form><input type='password' name='p'></form>","<form><input type='hidden' name='token'></form>"]:
            f=discover(html,"https://example.org/")[2][0]
            self.assertFalse(f.valid)
            with self.assertRaises(NavError):form_url(f,{})
    def test_no_css_import(self):
        self.assertEqual(len(parse_css("@import url(https://evil.org); @media screen{p{color:red}}")),0)

class Codecs(unittest.TestCase):
    @unittest.skipUnless(abi()>=3,"Landlock ABI 3 non disponibile sul runner")
    def test_raster_real_subprocess(self):
        for fmt,ct in [("PNG","image/png"),("JPEG","image/jpeg"),("GIF","image/gif"),("WEBP","image/webp"),("BMP","image/bmp")]:
            with self.subTest(fmt=fmt):
                f=io.BytesIO();Image.new("RGB",(3,2),(22,160,91)).save(f,format=fmt)
                raw=decode(f.getvalue(),"image",ct);self.assertTrue(raw.startswith(b"P6\n3 2\n255\n"))
    def test_wrong_mime(self):
        f=io.BytesIO();Image.new("RGB",(2,2)).save(f,format="PNG")
        with self.assertRaises(NavError):decode(f.getvalue(),"image","image/jpeg")
    @unittest.skipUnless(abi()>=3,"Landlock ABI 3 non disponibile sul runner")
    def test_pdf_real(self):
        data=pdf_fixture()
        self.assertIn("PENSAI PDF TEST",decode(data,"pdftext"))
        self.assertTrue(check_ppm(decode(data,"pdfpage",page=1)).startswith(b"P6"))
        p=open_page("https://example.org/test.pdf",lambda u,k,o:(200,{"content-type":"application/pdf"},data))
        self.assertEqual(p.kind,"pdf");self.assertIn("PENSAI PDF TEST",p.text)
    def test_media(self):
        data=wav_fixture();self.assertEqual(media_format(data,"audio/wav"),"wav")
        args=player_args(data,"audio/wav",executable="/usr/bin/ffplay")
        self.assertIn("pipe:0",args);self.assertEqual(args[args.index("-protocol_whitelist")+1],"pipe")
        with self.assertRaises(NavError):media_format(b"#EXTM3U","audio/mpeg")
    def test_exclusive_save(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test";save_download(p,b"abc");self.assertEqual(p.read_bytes(),b"abc");self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):save_download(p,b"other")
            self.assertEqual(p.read_bytes(),b"abc")
if __name__=="__main__":unittest.main()
