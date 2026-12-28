import json
import urllib.parse
import urllib.request
import urllib.error
from autoref.match.players import norm,label

def verify(client,secret,config,progress):
    data=urllib.parse.urlencode(dict(client_id=int(client),client_secret=secret,
                                   grant_type="client_credentials",scope="public")).encode()
    def fetch(path,body=None,headers=None):
        req=urllib.request.Request("https://osu.ppy.sh/"+path,data=body,
             headers={"Accept":"application/json","User-Agent":"AutoRef/1.0",**(headers or {})})
        with urllib.request.urlopen(req,timeout=14) as response:
            return json.load(response)
    token=fetch("oauth/token",data)["access_token"]
    def lookup(endpoint,ids):
        result={}
        for start in range(0,len(ids),50):
            query=urllib.parse.urlencode({"ids[]":ids[start:start+50]},doseq=True)
            values=fetch("api/v2/"+endpoint+"?"+query,headers={"Authorization":"Bearer "+token})[endpoint]
            result.update({str(x["id"]):x for x in values})
        return result
    players=lookup("users",[v for v in sum(config["teams"].values(),[]) if isinstance(v,int)])
    maps=lookup("beatmaps",list(config["maps"].values()))
    errors=[]
    lengths={}
    seen=set()
    for team,ids in config["teams"].items():
        for uid in ids:
            if isinstance(uid,str):
                path="api/v2/users/@"+urllib.parse.quote(uid,safe="")+"/osu"
                try:
                    user=fetch(path,headers={"Authorization":"Bearer "+token})
                except urllib.error.HTTPError as err:
                    if err.code!=404:
                        raise
                    user={}
            else:
                user=players.get(str(uid),{})
            name=user.get("username")
            number=user.get("id")
            problem=""
            if not name or not number:
                problem="未找到用户"
            elif number in seen:
                problem="和其他名单项是同一玩家"
            elif isinstance(uid,str) and norm(name)!=norm(uid):
                problem="请使用当前游戏名"
            progress(f"{team:8}  {label(uid)}    {name or ''}   {number or ''}   {problem}")
            if problem:
                errors.append(label(uid)+" "+problem)
            elif number:
                seen.add(number)
                config.setdefault("resolved",{})[str(uid)]=name
    for k,i in config["maps"].items():
        m=maps.get(i,{})
        if m.get("mode")!=["osu","taiko","fruits","mania"][config.get("mode",0)]:
            errors.append(k)
            progress(f"{k}    {i}    未找到或模式不匹配")
        else:
            lengths[k]=m.get("hit_length") or 0
            if m.get("total_length"):config.setdefault("total_length",{})[k]=m["total_length"]
            progress(f"{k:6}  {i}    {m.get('difficulty_rating')}★    {m.get('beatmapset',{}).get('title','')} [{m['version']}]")
    if errors:
        raise ValueError("请检查 "+", ".join(errors))
    return lengths
