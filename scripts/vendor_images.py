#!/usr/bin/env python3
"""Vendor externally hosted page photos into the repository before Pages deployment."""
import hashlib, mimetypes, os, re, subprocess, urllib.parse, urllib.request
from pathlib import Path

ROOT=Path(".")
PAGES=[ROOT/city/"index.html" for city in ("beijing","busan","hongkong","kobe","nagasaki","tokyo")]
ASSETS=ROOT/"assets"/"images"
ASSETS.mkdir(parents=True,exist_ok=True)
IMAGE_EXTS={".jpg",".jpeg",".png",".webp",".gif",".avif"}
URL_RE=re.compile(r'https?://[^\s\\"\'<>)}]+',re.I)
total=0
mapping={}
for page in PAGES:
    if not page.exists(): continue
    text=page.read_text(encoding="utf-8")
    urls=set(URL_RE.findall(text))
    for raw in sorted(urls):
        url=raw.rstrip(".,;")
        parsed=urllib.parse.urlsplit(url)
        if parsed.hostname is None or parsed.hostname.endswith(("openstreetmap.org","cartocdn.com")): continue
        if "{s}" in url or "{z}" in url or "{x}" in url or "{y}" in url: continue
        ext=Path(urllib.parse.unquote(parsed.path)).suffix.lower()
        if ext not in IMAGE_EXTS: continue
        if url in mapping: continue
        digest=hashlib.sha256(url.encode()).hexdigest()[:12]
        name=Path(urllib.parse.unquote(parsed.path)).name or "photo"+ext
        name=re.sub(r'[^A-Za-z0-9._-]+','-',name)
        if Path(name).suffix.lower() not in IMAGE_EXTS: name += ext
        target=ASSETS/page.parent.name/(digest+"-"+name)
        target.parent.mkdir(parents=True,exist_ok=True)
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; FamilyGuideImageArchiver/1.0)"})
            with urllib.request.urlopen(req,timeout=30) as response:
                data=response.read(8*1024*1024+1)
                if len(data)>8*1024*1024: raise ValueError("image exceeds 8 MiB")
                ctype=response.headers.get("Content-Type","").split(";")[0].lower()
                if not ctype.startswith("image/"): raise ValueError("not an image: "+ctype)
            target.write_bytes(data)
            rel="../assets/images/"+page.parent.name+"/"+target.name
            mapping[url]=rel
            total+=1
            print("Saved",url,"->",rel,len(data))
        except Exception as exc:
            print("WARN: could not archive",url,repr(exc))
    for original,local in mapping.items():
        text=text.replace(original,local)
    page.write_text(text,encoding="utf-8")
print("Archived",total,"unique images")
# Keep the source pages and vendored assets in Git, so future builds do not depend on hotlinked photo hosts.
subprocess.run(["git","config","user.name","github-actions[bot]"],check=True)
subprocess.run(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"],check=True)
subprocess.run(["git","add","assets/images",*[str(p) for p in PAGES if p.exists()]],check=True)
changed=subprocess.run(["git","diff","--cached","--quiet"])
if changed.returncode==1:
    subprocess.run(["git","commit","-m","Vendor city guide photos into repository"],check=True)
    subprocess.run(["git","push"],check=True)
else:
    print("No image or page changes to commit")
