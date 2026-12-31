"""Read-only Ubuntu advisory evaluation using official Canonical OVAL and OpenSCAP."""
import argparse,bz2,datetime,hashlib,json,re,shutil,subprocess,tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
NS="{http://oval.mitre.org/XMLSchema/oval-results-5}"
PACKAGES=("python3","python3-tk","python3-pil","poppler-utils","ffmpeg","libduktape207","libseccomp2","openssl")
MAX=256*1024*1024
def report_results(path):
    if Path(path).stat().st_size>MAX:raise ValueError("OVAL_RESULT_TOO_LARGE")
    counts={};hits=[];seen=set()
    for _,node in ET.iterparse(path,events=("end",)):
        if node.tag==NS+"definition" and "definition_id" in node.attrib:
            ident=node.get("definition_id");result=node.get("result","unknown")
            if not re.fullmatch(r"oval:[A-Za-z0-9_.-]+:def:\d+",ident or ""):raise ValueError("OVAL_INVALID_ID")
            key=(ident,result)
            if key not in seen:
                seen.add(key);counts[result]=counts.get(result,0)+1
                if result=="true":hits.append(ident)
        node.clear()
    if not counts:raise ValueError("OVAL_EMPTY_RESULTS")
    unresolved=sum(v for k,v in counts.items() if k not in ("true","false","not applicable"))
    return {"counts":counts,"advisory_definitions_true":hits[:500],"true_count":counts.get("true",0),"unresolved_count":unresolved,
            "status":"FINDINGS_PRESENT" if counts.get("true",0) else "INCOMPLETE" if unresolved else "NO_MATCHES_IN_FEED"}
def scan():
    data={}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            k,v=line.split("=",1);data[k]=v.strip('"')
    code=data.get("VERSION_CODENAME","")
    if data.get("ID")!="ubuntu" or code not in {"noble","jammy"}:raise ValueError("UBUNTU_RELEASE_NOT_SUPPORTED")
    p=subprocess.run(["dpkg-query","-W","-f=${binary:Package}\t${Version}\n",*PACKAGES],capture_output=True,text=True,timeout=10)
    if p.returncode!=0:raise ValueError("RUNTIME_PACKAGE_INVENTORY_INCOMPLETE")
    inventory=p.stdout.splitlines()
    for tool in ("curl","oscap"):
        if not shutil.which(tool):raise ValueError("MISSING_TOOL_"+tool)
    url=f"https://security-metadata.canonical.com/oval/com.ubuntu.{code}.usn.oval.xml.bz2"
    with tempfile.TemporaryDirectory(prefix="pensai-oval-") as td:
        compressed=Path(td)/"feed.xml.bz2";feed=Path(td)/"feed.xml";results=Path(td)/"results.xml"
        subprocess.run(["curl","--fail","--silent","--show-error","--proto","=https","--max-filesize",str(64*1024*1024),"--max-time","90","-o",str(compressed),url],check=True,timeout=100)
        sha=hashlib.sha256();n=0
        with bz2.open(compressed,"rb") as src,feed.open("wb") as dst:
            while chunk:=src.read(1024*1024):
                n+=len(chunk)
                if n>MAX:raise ValueError("OVAL_FEED_TOO_LARGE")
                sha.update(chunk);dst.write(chunk)
        p=subprocess.run(["oscap","oval","eval","--results",str(results),str(feed)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=300)
        if p.returncode not in (0,2) or not results.is_file():raise ValueError("OVAL_EVALUATION_FAILED")
        result=report_results(results)
    return {"checked_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"ubuntu_codename":code,"source":url,"feed_sha256":sha.hexdigest(),"runtime_packages":inventory,"scope":"whole evaluated Ubuntu host; not a complete CVE or code audit",**result}
if __name__=="__main__":
    try:
        p=argparse.ArgumentParser();p.add_argument("--require-clean",action="store_true");args=p.parse_args()
        result=scan();print(json.dumps(result,indent=2))
        if args.require_clean and result["status"]!="NO_MATCHES_IN_FEED":raise SystemExit(2)
    except (OSError,ValueError,ET.ParseError,subprocess.SubprocessError) as e:
        print(json.dumps({"status":"NOT_VERIFIED","reason":type(e).__name__+": "+str(e)[:250]}));raise SystemExit(3)
