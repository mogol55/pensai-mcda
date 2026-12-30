"""Read-only local census. Default output is aggregate only; no file content or names."""
import argparse, collections, json, os, re, stat
from pathlib import Path
TEXT={".md",".txt",".json",".html",".csv",".xml",".rst",".yaml",".yml"}
SKIP={".git","node_modules","__pycache__",".venv","venv","target","dist","build","$RECYCLE.BIN","System Volume Information","999-cestino","Cestino","NON TOCCARE"}
def scan(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("use an existing non-symlink directory")
    totals=collections.Counter();files=size=text=skipped=0
    def err(_):
        nonlocal skipped
        skipped+=1
    for parent,dirs,names in os.walk(root,followlinks=False,onerror=err):
        retained=[]
        for d in dirs:
            if d in SKIP or d.startswith(".") or (Path(parent)/d).is_symlink():skipped+=1
            else:retained.append(d)
        dirs[:]=sorted(retained)
        for n in sorted(names):
            p=Path(parent)/n
            try:
                info=p.lstat()
                if not stat.S_ISREG(info.st_mode) or n.startswith("."):skipped+=1;continue
            except OSError:skipped+=1;continue
            ext=p.suffix.lower()
            key=ext if re.fullmatch(r"\.[a-z0-9]{1,14}",ext) else ("none" if not ext else "other")
            totals[key]+=1;files+=1;size+=info.st_size;text+=ext in TEXT
    # Keep unusual extensions in 'other' to avoid leaking filename fragments and bound shape.
    allowed=TEXT|{".pdf",".docx",".epub",".zip",".gz",".tar",".py",".js",".ts",".rs",".php",".css",".png",".jpg",".jpeg",".webp",".svg",".sqlite",".sqlite3",".db",".bin",".exe",".o",".lock",".mp4",".wav","none","other"}
    normalized=collections.Counter()
    for k,v in totals.items():normalized[k if k in allowed else "other"]+=v
    return {"format":"PENSAI_SAPIENS_INVENTORY_1.0","files":files,"bytes":size,"text_candidates":text,"skipped":skipped,"extensions":[{"extension":k,"count":v} for k,v in sorted(normalized.items())]}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);a=p.parse_args()
    print(json.dumps(scan(a.root),indent=2))
