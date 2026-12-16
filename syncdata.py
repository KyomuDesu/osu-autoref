"""Profile exchange via GitHub CLI. Never enumerate local RefData files."""
import base64, hashlib, json, re, subprocess, shutil, os

def api(path, body=None, optional=False):
    exe=shutil.which("gh.exe" if os.name=="nt" else "gh")
    if not exe:raise ValueError("请安装 GitHub CLI 并登录 / Install GitHub CLI and run gh auth login")
    args=[exe,"api","--hostname","github.com",path]
    if body:args+=["-X","PUT","--input","-"]
    r=subprocess.run(args,input=json.dumps(body).encode() if body else None,capture_output=True,
                     timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if r.returncode:
        if optional and b"HTTP 404" in r.stderr:return None
        raise ValueError("GitHub 请求失败，请检查登录、权限和版本冲突 / Check gh auth, permissions and conflicts")
    return json.loads(r.stdout)

def clean(v):
    if isinstance(v,list):return [clean(i) for i in v]
    if not isinstance(v,dict):return v
    out={}
    for k,x in v.items():
        if k.lower() in ("__proto__","constructor","prototype","token","secret","password","pw","auth","oauth","client","client_secret","apikey","api_key","logs","results","scores","history","resetarchive","channel","played","chat","current"):continue
        if k=="score" and type(x)!=int:continue
        out[k]=clean(x)
    return out

def encode(p):
    return json.dumps(p,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()

def digest(p):return hashlib.sha256(encode(clean(p))).hexdigest()

def exchange(repo,profiles,base,upload=None,profile=None):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*",repo):raise ValueError("GitHub: owner/repo")
    path="repos/"+repo
    if api(path)["private"] is not True:raise ValueError("仅支持私有仓库 / Private repositories only")
    endpoint=path+"/contents/autoref.json"
    file=api(endpoint,optional=bool(upload))
    remote={}
    if file:
        if file["size"]>950000:raise ValueError("autoref.json too large")
        data=json.loads(base64.b64decode(file["content"]))
        if data.get("format")!="AutoRef/1":raise ValueError("Invalid autoref.json")
        for p in data["profiles"]:
            if not isinstance(p["id"],str) or not p["id"] or p["id"] in remote or not p["stages"] or not isinstance(p["name"],str):raise ValueError("Invalid profile")
            remote[p["id"]]=clean(p)
    target=profile or upload
    if len(remote)>1 or (target and remote and target not in remote):
        raise ValueError("仓库属于其他赛事，请使用独立仓库 / Repository belongs to another tournament")
    if not upload and not remote:raise ValueError("仓库内没有赛事 / No tournament found")
    local={p["id"]:p for p in profiles}
    revisions=dict(base)
    if upload:
        item=local[upload]
        if upload in remote and digest(remote[upload]) not in (base.get(upload),digest(item)):
            raise ValueError("远端有新版本，请先更新 / Pull changes first")
        remote[upload]=clean(item)
        payload=encode(dict(format="AutoRef/1",profiles=list(remote.values())))
        if len(payload)>950000:raise ValueError("autoref.json too large")
        body=dict(message="Update AutoRef profile",content=base64.b64encode(payload).decode())
        if file:body["sha"]=file["sha"]
        api(endpoint,body)
        revisions[upload]=digest(item)
    else:
        for key,item in remote.items():
            new=digest(item)
            if key in local and digest(local[key])!=new:
                if base.get(key)==new:continue
                if base.get(key)!=digest(local[key]):raise ValueError("本地和远端均有修改，已停止同步 / Conflict: "+item["name"])
            if key not in local or digest(local[key])!=new:
                # Room links, fixture scores and archived stages belong to this PC.
                prev=local.get(key,{})
                for name,ident in (("games","id"),("stages","sid")):
                    prior={v.get(ident):v for v in prev.get(name,[])}
                    for row in item.get(name,[]):
                        old=prior.get(row.get(ident),{})
                        if name=="games":row["channel"]=old.get("channel","")
                        if "resetArchive" in old:row["resetArchive"]=old["resetArchive"]
                        scores={v["id"]:v["score"] for v in old.get("fixtures",[]) if "score" in v}
                        for v in row.get("fixtures",[]):
                            if v["id"] in scores:v["score"]=scores[v["id"]]
                local[key]=item
            revisions[key]=new
    return list(local.values()),revisions

