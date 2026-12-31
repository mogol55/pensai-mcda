"""Actual TLS I/O and progressive playback using only a local synthetic TLS fixture.
Production origin/DNS checks are not relaxed: the connector is patched in this test only.
"""
import base64,io,os,ssl,subprocess,tempfile,threading,wave
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.client import HTTPSConnection
from unittest.mock import patch
from sessions import Session,single
from streaming import stream,stream_hls,stream_dash
from confinement import abi
import hls,dash
from test_audit import MPD

def silent_wav():
    f=io.BytesIO()
    with wave.open(f,"wb") as w:w.setparams((1,2,8000,8000,"NONE","not compressed"));w.writeframes(b"\0"*16000)
    return f.getvalue()

def smoke():
    data=silent_wav();received=[]
    segment=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i","color=c=teal:s=64x64:r=10:d=0.4","-an","-c:v","mpeg2video","-f","mpegts","pipe:1"],capture_output=True,check=True,timeout=15).stdout
    mp4=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i","color=c=teal:s=64x64:r=10:d=0.4","-an","-c:v","libx264","-movflags","frag_keyframe+empty_moov+default_base_moof+skip_trailer","-f","mp4","pipe:1"],capture_output=True,check=True,timeout=15).stdout
    offset=mp4.index(b"moof")-4
    init,fragment=mp4[:offset],mp4[offset:]
    listing=b"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n#EXTINF:0.4,\nclip.ts\n#EXT-X-ENDLIST\n"
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send(self,status,body=b"",media="text/plain",headers=()):
            self.send_response(status)
            self.send_header("Content-Type",media);self.send_header("Content-Length",str(len(body)))
            for k,v in headers:self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if self.path=="/basic":
                if self.headers.get("Authorization")!="Basic "+base64.b64encode(b"demo:fixture").decode():
                    self.send(401,headers=[("WWW-Authenticate",'Basic realm="fixture"')]);return
                self.send(200,b"basic ok",headers=[("Set-Cookie","sid=fixture; Path=/; Secure; HttpOnly; SameSite=Strict")]);return
            if self.path=="/welcome":
                self.send(200,b"post ok" if "sid=fixture" in (self.headers.get("Cookie") or "") else b"missing");return
            if self.path=="/demo.m3u8":self.send(200,listing,"application/vnd.apple.mpegurl");return
            if self.path=="/clip.ts":self.send(200,segment,"video/mp2t");return
            if self.path=="/demo.mpd":self.send(200,MPD,"application/dash+xml");return
            if self.path=="/init.mp4":self.send(200,init,"video/mp4");return
            if self.path=="/s1.m4s":self.send(200,fragment,"video/iso.segment");return
            if self.path=="/media":self.send(200,data,"audio/wav");return
            self.send(404)
        def do_POST(self):
            raw=self.rfile.read(int(self.headers.get("Content-Length","0")));received.append(raw)
            self.send(303,headers=[("Location","/welcome"),("Set-Cookie","sid=fixture; Secure; HttpOnly; Path=/")])
    with tempfile.TemporaryDirectory() as td:
        key=Path(td)/"key.pem";cert=Path(td)/"cert.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-keyout",str(key),"-out",str(cert),"-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost"],capture_output=True,check=True,timeout=10)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key);server.socket=ctx.wrap_socket(server.socket,server_side=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        client=ssl.create_default_context(cafile=str(cert))
        assert client.check_hostname
        def connect(_host,_row):return HTTPSConnection("localhost",server.server_port,context=client,timeout=3)
        try:
            # Patch connector only; Session single() performs real TLS HTTP
            # serialization, response parsing, cookie handling and redirect logic.
            with patch("sessions.PinnedHTTPS",connect),patch("sessions.resolve",return_value=None):
                s=Session("https://example.org/",get=single)
                from engine import NavError
                try:s.request("https://example.org/basic");raise AssertionError("challenge missing")
                except NavError as e:assert e.code=="SESSIONE_BASIC_RICHIESTA"
                assert s.authenticate("https://example.org/basic","demo","fixture").body==b"basic ok"
                assert s.request("https://example.org/login","POST",{"user":"demo","password":"fixture"}).body==b"post ok"
                assert received==[b"user=demo&password=fixture"]
                s.close();assert not s.auth and not s.jar.cookies
                print("SESSION_TLS_FIXTURE_OK")
            with patch("hls.PinnedHTTPS",connect),patch("hls.resolve",return_value=None):
                out=io.BytesIO()
                assert hls.pump("https://example.org/demo.m3u8",out)==len(segment)
                assert out.getvalue()==segment
                print("HLS_TLS_TRANSPORT_OK",len(segment))
            with patch("hls.PinnedHTTPS",connect),patch("hls.resolve",return_value=None):
                out=io.BytesIO()
                assert dash.pump("https://example.org/demo.mpd",out)==len(mp4)
                assert out.getvalue()==mp4
                print("DASH_TLS_TRANSPORT_OK",len(mp4))
            if abi()<3:
                print("NATIVE_MEDIA_SKIPPED_LANDLOCK_UNAVAILABLE");return
            os.environ["SDL_AUDIODRIVER"]="dummy";os.environ["SDL_VIDEODRIVER"]="dummy"
            with patch("streaming.PinnedHTTPS",connect),patch("streaming.resolve",return_value=None):
                result=stream("https://example.org/media")
                assert result=={"bytes":len(data),"media":"audio/wav"}
                print("STREAM_TLS_FIXTURE_OK",result)
            with patch("hls.PinnedHTTPS",connect),patch("hls.resolve",return_value=None):
                result=stream_hls("https://example.org/demo.m3u8")
                assert result=={"bytes":len(segment),"media":"video/mp2t"}
                print("HLS_TLS_FIXTURE_OK",result)
            with patch("hls.PinnedHTTPS",connect),patch("hls.resolve",return_value=None):
                result=stream_dash("https://example.org/demo.mpd")
                assert result=={"bytes":len(mp4),"media":"video/mp4"}
                print("DASH_TLS_PLAYBACK_OK",result)
        finally:
            server.shutdown();server.server_close();worker.join(timeout=3)
if __name__=="__main__":smoke()
