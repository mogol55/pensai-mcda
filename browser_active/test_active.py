import io,json,unittest,subprocess,os
from unittest.mock import patch,MagicMock
from engine import NavError
from jsbox import run
from domlab import collect,evaluate
from browser import dom_page
from render import open_page,prepare_html,page_from_resource
from resources import Resource
from sessions import Session,Jar,login_forms
from streaming import header,pump,CAP

FIXTURE="""<html><head><script>
document.addEventListener('DOMContentLoaded',function(){
 var n=document.getElementById('msg');n.textContent='JavaScript OK';
 var p=document.createElement('p');p.textContent='Nodo nuovo';document.body.appendChild(p);
 document.getElementById('btn').addEventListener('click',function(){n.textContent='Evento OK';});
});
</script></head><body><p id='msg'>statico</p><button id='btn'>clic</button></body></html>"""

class JS(unittest.TestCase):
    def test_native_sandbox(self):
        self.assertEqual(run("1+2"),"3")
        self.assertEqual(run("typeof require+':'+typeof process+':'+typeof fetch"),"undefined:undefined:undefined")
    def test_loop_is_killed(self):
        with self.assertRaises(NavError):run("while(true){}")
    def test_dom_and_event(self):
        m=collect(FIXTURE);r=evaluate(m)
        self.assertEqual(r["failures"],0);self.assertEqual(r["click_ids"],["btn"])
        self.assertIn("JavaScript OK",[n["text"] for n in r["rows"]]);self.assertIn("Nodo nuovo",[n["text"] for n in r["rows"]])
        r=evaluate(m,"btn");self.assertEqual(r["events"],1);self.assertIn("Evento OK",[n["text"] for n in r["rows"]])
    def test_external_module_and_csp(self):
        m=collect("<script src='https://other.org/a.js'>x</script><script type='module'>y</script><script src=''>z</script>")
        self.assertEqual(m.scripts,[]);self.assertEqual(m.omitted,3)
        m=collect("<meta http-equiv='Content-Security-Policy' content=\"script-src 'none'\"><script>1</script>")
        with self.assertRaisesRegex(NavError,"CSP"):evaluate(m)
    def test_dom_snapshot(self):
        p=open_page("example.org",lambda u,k,o:(200,{"content-type":"text/html"},FIXTURE.encode()))
        q=dom_page(p);self.assertEqual(q.kind,"dom");self.assertEqual(q.digest,p.digest);self.assertIn("JavaScript OK",q.text)
        self.assertEqual(q.js_ids,["btn"]);self.assertFalse(any(s.link for s in q.spans))
        p.csp="script-src 'none'"
        with self.assertRaises(NavError):dom_page(p)
    def test_session_js_refused(self):
        p=page_from_resource(Resource("https://example.org/","https://example.org/",[],"text/html",FIXTURE.encode()),True)
        with self.assertRaises(NavError):dom_page(p)
    def test_invalid_dom_output(self):
        with self.assertRaises(NavError):evaluate(collect("<script>1</script>"),runner=lambda s:'{"rows":[{"tag":"script","depth":0,"text":"x","id":""}],"click_ids":[],"failures":0,"events":0}')

class Sessions(unittest.TestCase):
    def test_cookie_scoping_expiry(self):
        j=Jar("example.org")
        j.receive("https://example.org/a/login",["sid=abc; Secure; HttpOnly; Path=/a; SameSite=Strict; Max-Age=10","bad=x; Domain=example.org; Secure; HttpOnly","plain=z","js=y; Secure; Path=/"],now=100)
        self.assertEqual(j.header("https://example.org/a/x",now=101),"sid=abc")
        self.assertEqual(j.header("https://example.org/ab",now=101),"")
        self.assertEqual(j.header("https://example.org/a/x",now=111),"")
        with self.assertRaises(NavError):j.header("https://other.org/")
    def test_basic_challenge_and_origin(self):
        seen=[]
        def get(u,m,b,a,k,o):
            seen.append((u,m,b,a,k,o))
            if not a and u.endswith("/"):return 401,{"challenge":['Basic realm="test"'],"cookies":[]},b""
            return 200,{"content-type":"text/plain","cookies":["sid=1; Secure; HttpOnly; Path=/"]},b"ok"
        s=Session("example.org",get)
        with self.assertRaisesRegex(NavError,"BASIC_RICHIESTA"):s.request("example.org")
        self.assertEqual(s.authenticate("example.org","test","demo").body,b"ok")
        self.assertEqual(seen[-1][3],"Basic dGVzdDpkZW1v")
        s.request("https://example.org/path");self.assertEqual(seen[-1][4],"sid=1");self.assertEqual(seen[-1][3],"")
        with self.assertRaises(NavError):s.request("other.org")
        s.close();self.assertEqual(s.auth,"");self.assertEqual(s.jar.cookies,{})
    def test_challenge_required(self):
        with self.assertRaises(NavError):Session("example.org").authenticate("example.org","user","pass")
    def test_post_redirect_303(self):
        seen=[]
        def get(u,m,b,a,k,o):
            seen.append((u,m,b,k))
            if m=="POST":return 303,{"location":"/welcome","cookies":["sid=yes; Secure; HttpOnly; Path=/"]},b""
            return 200,{"content-type":"text/plain","cookies":[]},b"welcome"
        s=Session("example.org",get);r=s.request("https://example.org/login","POST",{"user":"demo","password":"test"})
        self.assertEqual(r.body,b"welcome");self.assertEqual(seen[0][1],"POST");self.assertIn(b"password=test",seen[0][2])
        self.assertEqual(seen[1][1],"GET");self.assertEqual(seen[1][2],b"");self.assertEqual(seen[1][3],"sid=yes")
    def test_cross_origin_and_replay_blocked(self):
        for status,loc in [(303,"https://other.org/"),(307,"/replay"),(308,"/replay")]:
            seen=[]
            def get(u,m,b,a,k,o):seen.append(u);return status,{"location":loc},b""
            with self.assertRaises(NavError):Session("example.org",get).request("https://example.org/login","POST",{"password":"test"})
            self.assertEqual(len(seen),1)
    def test_post_form_discovery(self):
        raw="<form method=post action='/login'><input name=user><input type=password name=p><input type=hidden name=csrf value=token></form><form method=post action='https://other.org/'><input type=password name=x></form>"
        f=login_forms(raw,"https://example.org/")
        self.assertEqual(len(f),1);self.assertEqual(f[0].fields,[("user","text",""),("p","password",""),("csrf","hidden","token")])

class CSS(unittest.TestCase):
    def test_attributes_and_visual_styles(self):
        _,s,_,_,_=prepare_html("<style>p[data-kind=topic]{background-color:#eeeeee;margin-left:20px;font-size:1.5rem;line-height:24px}</style><p data-kind=topic>text</p>","https://example.org/")
        x=next(x for x in s if x.text=="text");self.assertEqual((x.background,x.indent,x.size,x.line_gap),("#eeeeee",20,18,10))

class Streaming(unittest.TestCase):
    def test_headers(self):
        r=MagicMock();r.status=200;r.headers.get_all.return_value=[]
        r.getheader.side_effect=lambda n,d=None:{"Content-Type":"video/webm","Content-Length":"500"}.get(n,d)
        self.assertEqual(header(r),("video/webm",500))
        r.status=302
        with self.assertRaises(NavError):header(r)
    def test_pump_and_boundary(self):
        f=io.BytesIO(b"def");out=io.BytesIO();self.assertEqual(pump(f,out,b"abc",6),6);self.assertEqual(out.getvalue(),b"abcdef")
        with self.assertRaises(NavError):pump(io.BytesIO(b"d"),io.BytesIO(),b"abc",5)
        with patch("streaming.CAP",4):
            with self.assertRaises(NavError):pump(io.BytesIO(b"def"),io.BytesIO(),b"abc",6)
if __name__=="__main__":unittest.main()
