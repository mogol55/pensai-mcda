"""Bounded subprocess codecs; never evaluate PDF actions or execute page code."""
import os,sys,subprocess,tempfile,resource,re,shutil,warnings,signal
from pathlib import Path
from io import BytesIO
from engine import NavError
from resources import RASTER,MEDIA
from confinement import abi,lock_native,clean_env
MAX_INPUT=16*1024*1024
MAX_PPM=900*900*3+100
MAX_PDF_TEXT=220000

def limits():
    # Process-level hard limits, not a complete OS security sandbox.
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(12,12))
    resource.setrlimit(resource.RLIMIT_FSIZE,(24*1024*1024,24*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def check_ppm(raw):
    m=re.match(rb"P6\s+(\d{1,4})\s+(\d{1,4})\s+255\n",raw)
    if not m:raise NavError("PPM_NON_VALIDO")
    w,h=map(int,m.groups())
    if not 1<=w<=900 or not 1<=h<=900 or len(raw)-m.end()!=w*h*3:raise NavError("PPM_NON_VALIDO")
    return raw

def raster(raw,media):
    if media not in RASTER or len(raw)>4*1024*1024:raise NavError("IMMAGINE_NON_SUPPORTATA")
    try:
        from PIL import Image,ImageOps
        Image.MAX_IMAGE_PIXELS=8_000_000
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        expected={"image/png":"PNG","image/jpeg":"JPEG","image/gif":"GIF","image/webp":"WEBP","image/bmp":"BMP"}[media]
        with Image.open(BytesIO(raw),formats=[expected]) as im:
            if im.format!=expected or im.width<1 or im.height<1 or im.width*im.height>8_000_000:raise NavError("IMMAGINE_TROPPO_GRANDE_O_NON_VALIDA")
            im.seek(0);im.load();im=ImageOps.exif_transpose(im)
            im.thumbnail((900,900))
            rgba=im.convert("RGBA");base=Image.new("RGBA",rgba.size,"white");base.alpha_composite(rgba)
            rgb=base.convert("RGB");w,h=rgb.size
            return check_ppm(f"P6\n{w} {h}\n255\n".encode()+rgb.tobytes())
    except NavError:raise
    except Exception as e:raise NavError("DECODIFICA_IMMAGINE_FALLITA") from e

def pdf(raw,mode,page=1,work=None):
    if len(raw)>8*1024*1024 or not raw.startswith(b"%PDF-") or type(page) is not int or not 1<=page<=300:
        raise NavError("PDF_NON_VALIDO_O_TROPPO_GRANDE")
    tool=shutil.which("pdftotext" if mode=="pdftext" else "pdftoppm")
    if not tool:raise NavError("POPPLER_NON_DISPONIBILE")
    # Private temporary directory; no shell, no JavaScript interpreter.
    if work is None:raise NavError("DIRECTORY_CODEC_RICHIESTA")
    src=Path(work)/"input.pdf";src.write_bytes(raw);src.chmod(0o600)
    dest=Path(work)/("text.txt" if mode=="pdftext" else "page")
    if mode=="pdftext":
        args=[tool,"-f","1","-l","30","-layout","-enc","UTF-8",str(src),str(dest)]
    else:
        args=[tool,"-f",str(page),"-l",str(page),"-scale-to","900","-singlefile",str(src),str(dest)]
    try:
        job=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=False)
        if job.returncode:raise NavError("PDF_NON_LEGGIBILE")
        if mode=="pdftext":
            with dest.open("rb") as f:return f.read(MAX_PDF_TEXT).decode("utf-8","replace").encode()
        with (Path(str(dest)+".ppm")).open("rb") as f:return check_ppm(f.read(MAX_PPM+1))
    except (OSError,subprocess.TimeoutExpired) as e:raise NavError("PDF_DECODIFICA_FALLITA") from e

def decode(raw,mode,media="",page=1):
    if len(raw)>MAX_INPUT:raise NavError("RISORSA_TROPPO_GRANDE")
    if mode=="image":
        if media not in RASTER:raise NavError("IMMAGINE_NON_SUPPORTATA")
    elif mode not in {"pdftext","pdfpage"}:raise NavError("DECODER_NON_VALIDO")
    try:
        with tempfile.TemporaryDirectory(prefix="pensai-native-") as work:
            cmd=[sys.executable,str(Path(__file__).resolve()),"--worker",mode,media,str(page),work]
            # Private bounded file instead of unbounded capture on a pipe.
            with tempfile.TemporaryFile(dir=work) as out:
                p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.DEVNULL,env=clean_env(),start_new_session=True)
                try:p.communicate(raw,timeout=18)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid,signal.SIGKILL);p.communicate();raise
                finally:
                    # No native child may leave this process group.
                    if p.returncode is not None and p.returncode!=0:
                        try:os.killpg(p.pid,signal.SIGKILL)
                        except ProcessLookupError:pass
                out.seek(0)
                data=out.read(max(MAX_PDF_TEXT*3,MAX_PPM)+1)
        if p.returncode!=0:raise NavError("DECODER_NON_DISPONIBILE_O_RISORSA_NON_VALIDA")
        if mode=="pdftext":
            if len(data)>MAX_PDF_TEXT*3:raise NavError("PDF_TROPPO_GRANDE")
            return data.decode("utf-8","strict")
        return check_ppm(data)
    except (OSError,subprocess.TimeoutExpired,UnicodeError) as e:raise NavError("DECODIFICA_FALLITA") from e

def media_format(body,media):
    if media not in MEDIA or not 0<len(body)<=MAX_INPUT:raise NavError("MEDIA_NON_SUPPORTATO")
    if media in {"video/mp4","audio/mp4"} and body[4:8]==b"ftyp":return "mov"
    if media=="video/webm" and body.startswith(b"\x1a\x45\xdf\xa3"):return "matroska"
    if media in {"audio/ogg","video/ogg"} and body.startswith(b"OggS"):return "ogg"
    if media in {"audio/wav","audio/x-wav"} and body.startswith(b"RIFF") and body[8:12]==b"WAVE":return "wav"
    if media=="audio/mpeg" and (body.startswith(b"ID3") or len(body)>2 and body[0]==255 and body[1]&224==224):return "mp3"
    raise NavError("CONTENITORE_MEDIA_NON_VALIDO")

def player_args(body,media,executable=None):
    fmt=media_format(body,media);exe=executable or shutil.which("ffplay")
    if not exe:raise NavError("FFPLAY_NON_DISPONIBILE")
    args=[exe,"-hide_banner","-loglevel","error","-autoexit","-protocol_whitelist","pipe","-f",fmt]
    if media.startswith("audio/"):args+=["-nodisp"]
    return args+["-i","pipe:0"]

def start_player(body,media):
    # Explicit playback only. Forced demuxer and pipe-only protocols: player
    # never receives the original URL or a path into the user's filesystem.
    # This is not a full OS sandbox; player inherits display/audio access.
    try:
        args=player_args(body,media)
        return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),"--play",media,args[args.index("-f")+1]],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,env=clean_env(True))
    except OSError as e:raise NavError("PLAYER_NON_DISPONIBILE") from e

if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--play":
        try:
            media,fmt=sys.argv[2:]
            allowed={"video/mp4":"mov","audio/mp4":"mov","video/webm":"matroska","video/ogg":"ogg","audio/ogg":"ogg","audio/wav":"wav","audio/x-wav":"wav","audio/mpeg":"mp3"}
            allowed["video/mp2t"]="mpegts"
            if allowed.get(media)!=fmt:raise NavError("MEDIA_NON_VALIDO")
            exe=shutil.which("ffplay")
            if not exe:raise NavError("FFPLAY_NON_DISPONIBILE")
            resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
            resource.setrlimit(resource.RLIMIT_CPU,(90,90))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            lock_native(None,player=True)
            args=[exe,"-hide_banner","-loglevel","error","-autoexit","-protocol_whitelist","pipe","-f",fmt]
            if media.startswith("audio/"):args+=["-nodisp"]
            os.execv(exe,args+["-i","pipe:0"])
        except Exception:sys.exit(2)
    try:
        if len(sys.argv)!=6 or sys.argv[1]!="--worker":raise NavError("WORKER_NON_VALIDO")
        limits();raw=sys.stdin.buffer.read(MAX_INPUT+1)
        if len(raw)>MAX_INPUT:raise NavError("RISORSA_TROPPO_GRANDE")
        mode,media,page,work=sys.argv[2:]
        if mode=="image":
            from PIL import Image,ImageOps
            Image.init()
        lock_native(work)
        out=raster(raw,media) if mode=="image" else pdf(raw,mode,int(page),work) if mode in {"pdftext","pdfpage"} else b""
        sys.stdout.buffer.write(out)
    except Exception:sys.exit(2)
