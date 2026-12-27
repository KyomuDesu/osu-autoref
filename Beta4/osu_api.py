import json
import urllib.parse
import urllib.request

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
    players=lookup("users",sum(config["teams"].values(),[]))
    maps=lookup("beatmaps",list(config["maps"].values()))
    errors=[]
    lengths={}
    for team,ids in config["teams"].items():
        for uid in ids:
            name=players.get(str(uid),{}).get("username")
            progress(f"{team:8}  {uid}    {name or '未找到用户'}")
            if not name:
                errors.append(str(uid))
    for k,i in config["maps"].items():
        m=maps.get(i,{})
        if m.get("mode")!="osu":
            errors.append(k)
            progress(f"{k}    {i}    未找到或模式不是 osu!standard")
        else:
            lengths[k]=m.get("hit_length") or 0
            progress(f"{k:6}  {i}    {m.get('difficulty_rating')}★    {m.get('beatmapset',{}).get('title','')} [{m['version']}]")
    if errors:
        raise ValueError("请检查 "+", ".join(errors))
    return lengths
