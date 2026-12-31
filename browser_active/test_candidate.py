import io,unittest
from engine import NavError
from parserbox import parse,_validate
from hls import master,pump
class ParserIsolation(unittest.TestCase):
    def test_isolated_render(self):
        title,spans,_,sheets,forms,policy=parse("<title>Fixture</title><p style='color:red'>ciao</p><a href='/next'>link</a>","https://example.org/")
        self.assertEqual(title,"Fixture");self.assertTrue(any(x.link=="https://example.org/next" for x in spans));self.assertFalse(policy)
    def test_untrusted_output_rejected(self):
        with self.assertRaises(NavError):_validate({"title":"x","spans":[],"restrictions":[],"sheets":["https://other.org/a.css"],"forms":[],"policy":""},"https://example.org/")
    def test_policy_worker(self):
        _,spans,_,sheets,forms,p=parse("<img src='/a.png'><style>p{color:red}</style><form action='/test'><input name='q'></form>","https://example.org/",header="default-src 'none'")
        self.assertEqual(p,"CSP_HEADER");self.assertFalse(sheets or forms or any(s.image for s in spans))
class Master(unittest.TestCase):
    url="https://example.org/master.m3u8"
    raw=b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000\nhi.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=100000\nlow.m3u8\n"
    def test_select_lowest(self):
        self.assertEqual(master(self.raw,self.url),"https://example.org/low.m3u8")
        calls=[]
        def get(u,types,cap):
            calls.append(u)
            if u==self.url:return self.raw
            if u.endswith("low.m3u8"):return b"#EXTM3U\n#EXTINF:1,\nclip.ts\n#EXT-X-ENDLIST\n"
            return (b"\x47"+b"\x00"*187)*3
        out=io.BytesIO();self.assertEqual(pump(self.url,out,get),564);self.assertEqual(len(calls),3)
    def test_reject_cross_origin_and_groups(self):
        for raw in (self.raw.replace(b"hi.m3u8",b"https://other.org/a.m3u8"),self.raw.replace(b"BANDWIDTH=200000",b'BANDWIDTH=200000,AUDIO="x"'),self.raw.replace(b"hi.m3u8",b"master.m3u8")):
            with self.assertRaises(NavError):master(raw,self.url)
