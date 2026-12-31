"""Linux process confinement for untrusted native document/media parsers."""
import ctypes as C
import errno, os, platform, socket, sys
from pathlib import Path
from jsbox import ArgCmp, function, ALLOW, DENY
from engine import NavError

READ=(1<<2)|(1<<3)
EXEC=1
WRITE=(1<<1)|sum(1<<n for n in range(4,15))
class Rules(C.Structure):
    _fields_=[("fs",C.c_uint64),("net",C.c_uint64)]
class PathRule(C.Structure):
    _pack_=1
    _fields_=[("access",C.c_uint64),("fd",C.c_int32)]

def abi():
    if platform.machine() not in ("x86_64","aarch64"):return 0
    lib=C.CDLL(None,use_errno=True)
    return max(0,lib.syscall(444,0,0,1))

def no_new_privs():
    lib=C.CDLL(None,use_errno=True)
    if lib.prctl(38,1,0,0,0):raise NavError("ISOLAMENTO_PRIVILEGI_FALLITO")
    return lib

def restrict_files(work,player=False):
    """No personal file access; only system runtime and private temporary directory.
    Player gets explicitly selected display credentials; UNIX desktop IPC remains trusted.
    """
    version=abi()
    if version<3:raise NavError("LANDLOCK_ABI_3_RICHIESTO")
    lib=no_new_privs()
    # ABI 3 adds truncate, ABI 4 handles TCP bind/connect; deny both.
    mask=(1<<15)-1
    rules=Rules(mask,3 if version>=4 else 0)
    fd=lib.syscall(444,C.byref(rules),C.sizeof(rules) if version>=4 else 8,0)
    if fd<0:raise NavError("LANDLOCK_RULESET_FALLITO")
    def add(path,rights):
        path=Path(path)
        if not path.exists():return
        path=path.resolve()
        if not path.is_dir():rights &= EXEC|(1<<1)|(1<<2)|(1<<14)
        pfd=os.open(path,os.O_PATH|os.O_CLOEXEC)
        try:
            r=PathRule(rights,pfd)
            if lib.syscall(445,fd,1,C.byref(r),0)<0:raise NavError("LANDLOCK_REGOLA_FALLITA")
        finally:os.close(pfd)
    try:
        # Never grant /, /home, /tmp, /proc, /run or /etc wholesale.
        for p in ("/usr","/lib","/lib64","/bin","/etc/fonts","/etc/ld.so.cache","/etc/localtime","/etc/mime.types","/var/cache/fontconfig"):
            add(p,READ|EXEC)
        for p in ("/dev/null","/dev/zero","/dev/urandom","/dev/random"):
            add(p,READ|(1<<1))
        if work is not None:add(work,READ|WRITE)
        if player:
            # SDL may use local audio and display sockets. No access to other
            # home files; the Xauthority cookie is intentionally a trust boundary.
            for p in ("/usr/share/alsa","/etc/alsa","/etc/pulse","/etc/machine-id","/dev/snd"):
                add(p,READ|((1<<1) if p=="/dev/snd" else 0))
            auth=os.environ.get("XAUTHORITY") or str(Path.home()/".Xauthority")
            if os.environ.get("DISPLAY"):add(auth,1<<2)
        if lib.syscall(446,fd,0)<0:raise NavError("LANDLOCK_APPLICAZIONE_FALLITA")
    finally:os.close(fd)

def restrict_sockets(unix=False):
    """Default allow for native libraries, deny network creation and dangerous IPC.
    This is not a full syscall allowlist (unlike the JavaScript worker).
    """
    no_new_privs()
    s=C.CDLL("libseccomp.so.2")
    init=function(s,"seccomp_init",C.c_void_p,C.c_uint32)
    resolve=function(s,"seccomp_syscall_resolve_name",C.c_int,C.c_char_p)
    rule=function(s,"seccomp_rule_add",C.c_int,C.c_void_p,C.c_uint32,C.c_int,C.c_uint)
    array=function(s,"seccomp_rule_add_array",C.c_int,C.c_void_p,C.c_uint32,C.c_int,C.c_uint,C.POINTER(ArgCmp))
    load=function(s,"seccomp_load",C.c_int,C.c_void_p)
    release=function(s,"seccomp_release",None,C.c_void_p)
    ctx=init(ALLOW)
    if not ctx:raise NavError("CODEC_SECCOMP_FALLITO")
    try:
        for name in ("socket","socketpair","socketcall","ptrace","process_vm_readv","process_vm_writev","pidfd_getfd","bpf","io_uring_setup","mount","umount2","setns","unshare","keyctl","add_key","request_key","open_by_handle_at","kill","tkill","pidfd_send_signal","rt_sigqueueinfo","rt_tgsigqueueinfo","setpgid","setsid","process_madvise","process_mrelease","perf_event_open","userfaultfd","fanotify_init","execveat"):
            n=resolve(name.encode())
            if n<0:continue
            if unix and name in ("socket","socketpair"):
                # SCMP_CMP_NE = 1; allow AF_UNIX only.
                cmp=ArgCmp(0,1,socket.AF_UNIX,0)
                rc=array(ctx,DENY,n,1,C.byref(cmp))
            else:rc=rule(ctx,DENY,n,0)
            if rc:raise NavError("CODEC_SECCOMP_REGOLA_FALLITA")
        n=resolve(b"tgkill")
        if n>=0:
            cmp=ArgCmp(0,1,os.getpid(),0)
            if array(ctx,DENY,n,1,C.byref(cmp)):raise NavError("CODEC_SECCOMP_REGOLA_FALLITA")
        if load(ctx):raise NavError("CODEC_SECCOMP_FILTRO_FALLITO")
    finally:release(ctx)
    try:sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    except OSError as e:
        if e.errno!=errno.EPERM:raise NavError("CODEC_PROBE_RETE_FALLITA") from e
    else:
        sock.close();raise NavError("CODEC_PROBE_RETE_FALLITA")

def probe_process_filter():
    for call in (lambda:os.kill(os.getpid(),0),lambda:os.setsid()):
        try:call()
        except OSError as e:
            if e.errno!=errno.EPERM:raise NavError("CODEC_PROBE_PROCESSO_FALLITA") from e
        else:raise NavError("CODEC_PROBE_PROCESSO_FALLITA")

def lock_native(work,player=False):
    # Preload libseccomp before Landlock and eagerly set up filter.
    restrict_sockets(unix=player)
    probe_process_filter()
    restrict_files(work,player)

def clean_env(player=False):
    env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","PYTHONNOUSERSITE":"1"}
    if player:
        for key in ("DISPLAY","WAYLAND_DISPLAY","XDG_RUNTIME_DIR","XAUTHORITY","SDL_AUDIODRIVER","SDL_VIDEODRIVER"):
            if key in os.environ:env[key]=os.environ[key]
        # Never forward proxy variables, credentials, LD_PRELOAD or other app env.
        if "DISPLAY" in env and "XAUTHORITY" not in env:env["XAUTHORITY"]=str(Path.home()/".Xauthority")
    return env

def selftest():
    import tempfile,subprocess
    with tempfile.TemporaryDirectory() as root:
        work=Path(root)/"work";work.mkdir();outside=Path(root)/"outside";outside.write_text("fixture")
        r=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--probe",str(work),str(outside)],capture_output=True,timeout=8,env=clean_env())
        if r.returncode or r.stdout.strip()!=b"NATIVE_SANDBOX_OK":raise NavError("SANDBOX_NATIVA_NON_VERIFICATA")
        return True

if __name__=="__main__":
    if len(sys.argv)!=4 or sys.argv[1]!="--probe":sys.exit(2)
    lock_native(sys.argv[2])
    (Path(sys.argv[2])/"allowed").write_text("ok")
    try:Path(sys.argv[3]).read_text()
    except PermissionError:print("NATIVE_SANDBOX_OK")
    else:sys.exit(2)
