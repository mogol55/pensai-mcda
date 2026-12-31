"""Bounded progressive media streaming through the independent HTTPS transport."""
import json,os,signal,subprocess,sys,time
from pathlib import Path
from urllib.parse import urlsplit
from engine import address,PinnedHTTPS,resolve,AGENT,NavError
from resources import MEDIA
from decoders import media_format,player_args
from confinement import clean_env
import hls,dash

CAP=128*1024*1024
DURATION=120

def header(response):
    if response.status!=200:raise NavError("STREAM_HTTP_"+str(response.status))
    for k in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
        if len(response.headers.get_all(k,[]))>1:raise NavError("STREAM_HEADER_AMBIGUO")
    media=response.getheader("Content-Type","").split(";",1)[0].strip().lower()
    if media not in MEDIA or response.getheader("Content-Encoding","identity").strip().lower()!="identity":raise NavError("STREAM_FORMATO_NON_SUPPORTATO")
    length=response.getheader("Content-Length");te=response.getheader("Transfer-Encoding")
    if te and (te.strip().lower()!="chunked" or length is not None):raise NavError("STREAM_HEADER_AMBIGUO")
    if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>CAP or int(length)<12):raise NavError("STREAM_DIMENSIONE_NON_VALIDA")
    return media,int(length) if length is not None else None

def pump(response,output,first,length,clock=time.monotonic):
    start=clock();n=0
    data=first
    while data:
        if n+len(data)>CAP or clock()-start>DURATION:raise NavError("STREAM_LIMITE")
        output.write(data);output.flush();n+=len(data)
        data=response.read(65536)
    if length is not None and n!=length:raise NavError("STREAM_INCOMPLETO")
    return n

def child_player(first,media):
    fmt=media_format(first,media)
    # Reuse the codec wrapper, but inherit streaming worker's process group
    # so the parent can terminate network and player together.
    codec=Path(__file__).with_name("decoders.py").resolve()
    return subprocess.Popen([sys.executable,str(codec),"--play",media,fmt],stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=clean_env(True))

def stream(url):
    u=address(url);p=urlsplit(u);conn=PinnedHTTPS(p.hostname,resolve(p.hostname));player=None
    try:
        conn.request("GET",p.path+("?" + p.query if p.query else ""),headers={"User-Agent":AGENT,"Accept":", ".join(sorted(MEDIA)),"Accept-Encoding":"identity","Connection":"close"})
        r=conn.getresponse();media,length=header(r)
        first=r.read(4096)
        if not first:raise NavError("STREAM_VUOTO")
        player=child_player(first,media)
        count=pump(r,player.stdin,first,length)
        player.stdin.close();player.stdin=None
        if player.wait(timeout=15)!=0:raise NavError("STREAM_PLAYER_FALLITO")
        return {"bytes":count,"media":media}
    except (OSError,subprocess.TimeoutExpired) as e:raise NavError("STREAM_INTERROTTO") from e
    finally:
        conn.close()
        if player and player.poll() is None:player.kill();player.wait()

def stream_segments(url,format="hls"):
    url=address(url)
    module,media,demux=(hls,"video/mp2t","mpegts") if format=="hls" else (dash,"video/mp4","mov")
    codec=Path(__file__).with_name("decoders.py").resolve()
    player=subprocess.Popen([sys.executable,str(codec),"--play",media,demux],stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=clean_env(True))
    try:
        count=module.pump(url,player.stdin)
        player.stdin.close();player.stdin=None
        if player.wait(timeout=15)!=0:raise NavError("HLS_PLAYER_FALLITO")
        return {"bytes":count,"media":media}
    except (OSError,subprocess.TimeoutExpired) as e:raise NavError("HLS_INTERROTTO") from e
    finally:
        if player.poll() is None:player.kill();player.wait()

def stream_hls(url):return stream_segments(url,"hls")
def stream_dash(url):return stream_segments(url,"dash")

def start(url):
    url=address(url)
    try:return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),"--worker"],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
    except OSError as e:raise NavError("STREAM_WORKER_NON_DISPONIBILE") from e

def stop(proc):
    try:os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:pass

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("WORKER_NON_VALIDO")
        url=json.loads(sys.stdin.buffer.read(20000))
        path=urlsplit(url).path.lower()
        result=stream_hls(url) if path.endswith(".m3u8") else stream_dash(url) if path.endswith(".mpd") else stream(url)
        print(json.dumps(result))
    except NavError as e:
        print(json.dumps({"error":e.code}));sys.exit(2)
    except Exception:
        print(json.dumps({"error":"STREAM_NON_DISPONIBILE"}));sys.exit(2)
