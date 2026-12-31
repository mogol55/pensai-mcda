import copy,hashlib,ipaddress,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import network as net
import navigator as n
HOSTS=["example.org","example.com"]
class Fake:
 def __init__(self,rows):self.rows=rows;self.calls=[];self.t=0
 def request(self,url,limit):
  self.calls.append(url);r=self.rows[url]
  if isinstance(r,Exception):raise r
  assert len(r[2])<=limit;return r
 def clock(self):return self.t
 def sleep(self,x):self.t+=x
 def nav(self):return net.Navigator(HOSTS,self.request,self.clock,self.sleep)
def plain(text):return 200,{"content-type":"text/plain; charset=utf-8"},text.encode()
def html(text):return 200,{"content-type":"text/html; charset=utf-8"},text.encode()
def robots_missing():return 404,{},b""
class NavigatorTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/"index.sqlite3"
 def basic(self):
  return Fake({"https://example.org/robots.txt":robots_missing(),"https://example.org/":html('<html><head><title>Fonte A</title></head><body>albero bosco <script>secretneedle</script><form>hiddenneedle</form><a href="/page">albero</a><a href="https://example.com/">albero</a></body></html>'),"https://example.org/page":plain("albero verde"),"https://example.com/robots.txt":robots_missing(),"https://example.com/":plain("albero bosco")})
 def build(self):
  f=self.basic();docs,errors=n.crawl(f.nav(),["https://example.org/"],1,4);self.assertEqual(errors,{});self.assertEqual(len(docs),3);n.build_index(self.p,docs);return f
 def test_public_urls(self):
  self.assertEqual(net.canonical("https://example.org:443",net.allowlist(HOSTS)),"https://example.org/")
 def test_reject_urls(self):
  for u in ["http://example.org/","https://127.0.0.1/","https://169.254.169.254/","https://[::1]/","https://example.org.evil.com/","https://example.org:444/","https://u@example.org/","https://example.org/?secret=1","https://example.org/#x","https://example.org//x","https://example.org/%2fprivate","https://example.org/a/../b","https://example.org/\\evil","https://example.org/\n"]:
   with self.subTest(u=u),self.assertRaises(net.Rejected):net.canonical(u,net.allowlist(HOSTS))
 def test_address_classes(self):
  for ip in ["127.0.0.1","10.0.0.1","169.254.169.254","100.64.0.1","192.0.2.1","224.0.0.1","0.0.0.0","255.255.255.255","::ffff:8.8.8.8"]:
   self.assertFalse(net.public_ipv4(ip))
  self.assertTrue(net.public_ipv4("93.184.216.34"))
 def test_dns_mixed_rejected(self):
  with patch("network.socket.getaddrinfo",return_value=[(2,1,6,"",("8.8.8.8",443)),(2,1,6,"",("127.0.0.1",443))]):
   with self.assertRaises(net.Rejected):net.resolve("example.org")
 def test_pinned_connection(self):
  with patch("network.socket.socket") as sock,patch("network.ssl.create_default_context") as ctx:
   conn=net.PinnedHTTPS("example.org","8.8.8.8");conn.connect()
   sock.return_value.connect.assert_called_once_with(("8.8.8.8",443))
   ctx.return_value.wrap_socket.assert_called_once_with(sock.return_value,server_hostname="example.org")
 def test_robots_deny(self):
  f=Fake({"https://example.org/robots.txt":plain("User-agent: *\nDisallow: /private\nAllow: /private/ok")})
  with self.assertRaisesRegex(net.Rejected,"ROBOTS_DENIED"):f.nav().fetch("https://example.org/private/ok")
  self.assertEqual(f.calls,["https://example.org/robots.txt"])
 def test_robots_wildcard_fail_closed(self):
  f=Fake({"https://example.org/robots.txt":plain("User-agent: *\nDisallow: /*secret")})
  with self.assertRaises(net.Rejected):f.nav().fetch("https://example.org/")
  self.assertEqual(len(f.calls),1)
 def test_robots_unreachable_deny(self):
  f=Fake({"https://example.org/robots.txt":(503,{},b"")})
  with self.assertRaisesRegex(net.Rejected,"ROBOTS_DENIED"):f.nav().fetch("https://example.org/")
 def test_robots_crawl_delay(self):
  f=Fake({"https://example.org/robots.txt":plain("User-agent: *\nCrawl-delay: 3"),"https://example.org/":plain("albero")});f.nav().fetch("https://example.org/");self.assertGreaterEqual(f.t,3)
 def test_redirect_private_deny(self):
  f=Fake({"https://example.org/robots.txt":robots_missing(),"https://example.org/":(302,{"location":"https://127.0.0.1/"},b"")})
  with self.assertRaises(net.Rejected):f.nav().fetch("https://example.org/")
  self.assertEqual(len(f.calls),2)
 def test_redirect_approved_and_robots(self):
  f=Fake({"https://example.org/robots.txt":robots_missing(),"https://example.org/":(302,{"location":"https://example.com/page"},b""),"https://example.com/robots.txt":robots_missing(),"https://example.com/page":plain("albero")})
  x=f.nav().fetch("https://example.org/");self.assertEqual(x["redirects"],["https://example.org/"]);self.assertEqual(f.calls[2],"https://example.com/robots.txt")
 def test_redirect_loop(self):
  f=Fake({"https://example.org/robots.txt":robots_missing(),"https://example.org/":(302,{"location":"/"},b"")})
  with self.assertRaisesRegex(net.Rejected,"REDIRECT_LOOP"):f.nav().fetch("https://example.org/")
 def test_robots_meta_and_header(self):
  for b,header in [('<meta name="robots" content="noindex">hello',""),("hello","noarchive")]:
   with self.assertRaises(net.Rejected):n.extract({"body":b.encode(),"content_type":"text/html","robots_tag":header})
 def test_script_and_form_ignored(self):
  f=self.basic();page=f.nav().fetch("https://example.org/");title,terms,links=n.extract(page);self.assertEqual(title,"Fonte A");self.assertNotIn("secretneedle",terms);self.assertNotIn("hiddenneedle",terms);self.assertEqual(len(links),2)
 def test_search_and_integrity(self):
  self.build();h,docs=n.verify_index(self.p);self.assertEqual(len(docs),3);self.assertEqual(self.p.stat().st_mode&0o777,0o600)
  x=n.search(self.p,"albero bosco",h);self.assertEqual(x["matched_count"],2);self.assertEqual(x["distinct_hosts"],2);self.assertEqual(x["independence"],"NOT_ESTABLISHED");self.assertFalse(x["decision_authorized"]);self.assertNotIn("query",x)
  self.assertEqual(n.search(self.p,"ignoto")["matched_count"],0)
  with self.assertRaises(net.Rejected):n.verify_index(self.p,"0"*64)
 def test_repeat_identity(self):
  f=self.build();self.assertEqual(n.recheck(f.nav(),self.p,"https://example.org/")["status"],"UNCHANGED_BYTES")
  f.rows["https://example.org/"]=plain("changed");self.assertEqual(n.recheck(f.nav(),self.p,"https://example.org/")["status"],"CHANGED_OR_REDIRECTED")
 def test_tamper(self):
  self.build()
  with sqlite3.connect(self.p) as c:c.execute("UPDATE terms SET count=count+1")
  with self.assertRaises(net.Rejected):n.verify_index(self.p)
 def test_no_overwrite(self):
  self.build();h=n.file_digest(self.p)
  with self.assertRaises(FileExistsError):n.build_index(self.p,[(None,None)])
  self.assertEqual(h,n.file_digest(self.p))
 def test_no_source(self):
  with self.assertRaises(net.Rejected):n.build_index(self.p,[])
  self.assertFalse(self.p.exists())
 def test_bounded_transport_timeout(self):
  import subprocess
  with patch("network.subprocess.run",side_effect=subprocess.TimeoutExpired("test",15)):
   with self.assertRaises(net.Rejected):net.bounded_transport("https://example.org/",1024)
 def test_html_limit(self):
  with self.assertRaises(net.Rejected):n.extract({"body":b"<div>"*129,"content_type":"text/html","robots_tag":""})
 def test_rejected_encoding(self):
  with self.assertRaises(net.Rejected):n.extract({"body":b"hello","content_type":"text/html; charset=utf-16","robots_tag":""})
 def test_no_follow_links(self):
  _,_,links=n.extract({"body":b'<a href="/a" rel="nofollow">x</a><a href="/b">y</a>',"content_type":"text/html"});self.assertEqual(links,["/b"])
if __name__=="__main__":unittest.main()
