"""Duktape ECMAScript worker with a fail-closed Linux seccomp syscall allowlist."""
import ctypes as C
import ctypes.util
import errno
import json
import os
import resource
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from engine import NavError

MAX_JS=512*1024
MAX_RESULT=256*1024
ALLOW=0x7fff0000
DENY=0x00050000 | errno.EPERM
MASKED_EQ=7

class ArgCmp(C.Structure):
    _fields_=[("arg",C.c_uint),("op",C.c_int),("datum_a",C.c_uint64),("datum_b",C.c_uint64)]

def function(lib,name,restype,*args):
    f=getattr(lib,name);f.restype=restype;f.argtypes=list(args);return f

def prepare():
    # Resolve all native functions before the filesystem is denied. No
    # dynamically supplied library names, no browser/Node bridge or callbacks.
    d=C.CDLL("libduktape.so.207")
    s=C.CDLL("libseccomp.so.2")
    libc=C.CDLL(None,use_errno=True)
    D={
        "create":function(d,"duk_create_heap",C.c_void_p,*([C.c_void_p]*5)),
        "destroy":function(d,"duk_destroy_heap",None,C.c_void_p),
        "get":function(d,"duk_get_global_string",C.c_int,C.c_void_p,C.c_char_p),
        "push":function(d,"duk_push_lstring",C.c_void_p,C.c_void_p,C.c_char_p,C.c_size_t),
        "call":function(d,"duk_pcall",C.c_int,C.c_void_p,C.c_int),
        "string":function(d,"duk_safe_to_lstring",C.c_void_p,C.c_void_p,C.c_int,C.POINTER(C.c_size_t)),
    }
    S={
        "init":function(s,"seccomp_init",C.c_void_p,C.c_uint32),
        "resolve":function(s,"seccomp_syscall_resolve_name",C.c_int,C.c_char_p),
        "rule":function(s,"seccomp_rule_add",C.c_int,C.c_void_p,C.c_uint32,C.c_int,C.c_uint),
        "array":function(s,"seccomp_rule_add_array",C.c_int,C.c_void_p,C.c_uint32,C.c_int,C.c_uint,C.POINTER(ArgCmp)),
        "load":function(s,"seccomp_load",C.c_int,C.c_void_p),
        "release":function(s,"seccomp_release",None,C.c_void_p)}
    prctl=function(libc,"prctl",C.c_int,C.c_int,C.c_ulong,C.c_ulong,C.c_ulong,C.c_ulong)
    return D,S,prctl

def install_filter(S,prctl):
    # No executable memory via mmap/mprotect; Duktape is an interpreter.
    # No open/openat, socket, connect, execve, fork, clone, ptrace, ioctl,
    # filesystem mutation, IPC, or new descriptors are allowed.
    if prctl(38,1,0,0,0)!=0:raise NavError("NO_NEW_PRIVS_FALLITO")
    ctx=S["init"](DENY)
    if not ctx:raise NavError("SECCOMP_NON_DISPONIBILE")
    names=("read","write","close","exit","exit_group","brk","munmap","mremap",
           "rt_sigaction","rt_sigprocmask","rt_sigreturn","sigaltstack",
           "clock_gettime","clock_gettime64","gettimeofday","time","futex",
           "futex_time64","getrandom","getpid","gettid","sched_yield","nanosleep",
           "clock_nanosleep","clock_nanosleep_time64","restart_syscall","madvise","fstat")
    try:
        for name in names:
            num=S["resolve"](name.encode())
            if num>=0 and S["rule"](ctx,ALLOW,num,0)!=0:raise NavError("SECCOMP_REGOLA_FALLITA")
        for name in ("mmap","mmap2","mprotect"):
            num=S["resolve"](name.encode())
            if num>=0:
                cmp=ArgCmp(2,MASKED_EQ,4,0)
                if S["array"](ctx,ALLOW,num,1,C.byref(cmp))!=0:raise NavError("SECCOMP_REGOLA_MEMORIA_FALLITA")
        if S["load"](ctx)!=0:raise NavError("SECCOMP_CARICAMENTO_FALLITO")
    finally:S["release"](ctx)

def probe_filter():
    blocked={}
    for label,action in [
        ("open",lambda:os.open("/dev/null",os.O_RDONLY)),
        ("socket",lambda:socket.socket(socket.AF_INET,socket.SOCK_STREAM)),
        ("exec",lambda:os.execve("/usr/bin/true",["true"],{}))]:
        try:
            v=action()
            if isinstance(v,int):os.close(v)
            elif hasattr(v,"close"):v.close()
            blocked[label]=False
        except OSError as e:blocked[label]=e.errno==errno.EPERM
    if not all(blocked.values()):raise NavError("SECCOMP_PROBE_FALLITA")
    return blocked

def evaluate(D,source):
    encoded=source.encode("utf-8")
    if len(encoded)>MAX_JS:raise NavError("SCRIPT_TROPPO_GRANDE")
    ctx=D["create"](None,None,None,None,None)
    if not ctx:raise NavError("JS_HEAP_FALLITO")
    try:
        if not D["get"](ctx,b"eval"):raise NavError("JS_EVAL_NON_DISPONIBILE")
        D["push"](ctx,encoded,len(encoded))
        status=D["call"](ctx,1)
        n=C.c_size_t();ptr=D["string"](ctx,-1,C.byref(n))
        if status:raise NavError("JS_ESECUZIONE_FALLITA")
        if not ptr or n.value>MAX_RESULT:raise NavError("JS_OUTPUT_TROPPO_GRANDE")
        return C.string_at(ptr,n.value).decode("utf-8","replace")
    finally:D["destroy"](ctx)

def run(source,timeout=5):
    if not isinstance(source,str) or len(source.encode("utf-8"))>MAX_JS:raise NavError("SCRIPT_TROPPO_GRANDE")
    # No secrets/environment inherited, no open handles besides the three pipes.
    try:
        with tempfile.TemporaryDirectory(prefix="pensai-js-") as cwd:
            p=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],
               input=json.dumps({"source":source},ensure_ascii=False).encode(),capture_output=True,timeout=timeout,
               cwd=cwd,env={"LANG":"C.UTF-8","PATH":"/usr/bin:/bin"},close_fds=True,check=False)
        if p.returncode!=0 or len(p.stdout)>MAX_RESULT*6+4096:raise NavError("JS_WORKER_INTERROTTO")
        data=json.loads(p.stdout)
        if "error" in data:raise NavError(data["error"])
        if data.get("sandbox")!="SECCOMP_ALLOWLIST" or data.get("probe")!={"open":True,"socket":True,"exec":True}:raise NavError("JS_SANDBOX_NON_VERIFICATA")
        return data["result"]
    except subprocess.TimeoutExpired as e:raise NavError("JS_TEMPO_SCADUTO") from e
    except NavError:raise
    except (OSError,ValueError,TypeError,KeyError) as e:raise NavError("JS_WORKER_FALLITO") from e

def write_result(obj):
    raw=json.dumps(obj,ensure_ascii=True,separators=(",",":")).encode()
    while raw:
        n=os.write(1,raw)
        raw=raw[n:]

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("WORKER_NON_VALIDO")
        data=json.loads(sys.stdin.buffer.read(MAX_JS*6+100))
        source=data["source"]
        if not isinstance(source,str) or len(source.encode("utf-8"))>MAX_JS:raise NavError("SCRIPT_TROPPO_GRANDE")
        D,S,prctl=prepare()
        resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(2,2))
        resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        os.closerange(3,1024)
        resource.setrlimit(resource.RLIMIT_NOFILE,(3,3))
        install_filter(S,prctl)
        probes=probe_filter()
        value=evaluate(D,source)
        result={"sandbox":"SECCOMP_ALLOWLIST","probe":probes,"result":value}
    except NavError as e:result={"error":e.code}
    except Exception:result={"error":"JS_SANDBOX_O_INTERPRETE_NON_DISPONIBILI"}
    try:write_result(result)
    finally:os._exit(0)
