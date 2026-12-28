"""Read-only MP audit. A proposal cannot mutate a running match."""
import json,urllib.request,urllib.parse
from decimal import Decimal,ROUND_HALF_UP
from autoref.match.players import norm,resolve,factor_key
from autoref.match.referee import check
from copy import deepcopy

def fetch(room,auth):
    check(auth.get("client") and auth.get("secret"),"请在设置中填写 osu! OAuth，或手动校准 / OAuth required")
    def request(path,post=None,token=None):
        headers={"Accept":"application/json","User-Agent":"AutoRef/17"}
        if token:headers["Authorization"]="Bearer "+token
        req=urllib.request.Request("https://osu.ppy.sh/"+path,data=post,headers=headers)
        with urllib.request.urlopen(req,timeout=10) as response:return json.load(response)
    body=urllib.parse.urlencode(dict(client_id=int(auth["client"]),client_secret=auth["secret"],grant_type="client_credentials",scope="public")).encode()
    token=request("oauth/token",body)["access_token"]
    return pages(room,lambda cursor:request("api/v2/matches/"+str(room)+"?limit=100"+("&before="+str(cursor) if cursor else ""),token=token))

def pages(room,get):
    users,events={},{}
    cursor=None
    for _ in range(50):
        page=get(cursor)
        check(str(page["match"]["id"])==str(room),"MP 房号不符")
        batch=page["events"]
        check(batch and (cursor or max(v["id"] for v in batch)==page["latest_event_id"]),"MP 记录不完整")
        for u in page["users"]:users[u["id"]]=u["username"]
        for e in batch:
            check(e["id"] not in events or events[e["id"]]==e,"MP 记录变化，请重查")
            events[e["id"]]=e
        if min(events)==page["first_event_id"]:break
        check(not cursor or min(events)<cursor,"MP 分页不完整")
        cursor=min(events)
    else:raise ValueError("MP 记录过长，请人工核实")
    games={}
    for e in sorted(events.values(),key=lambda v:v["id"]):
        g=e.get("game")
        if not g:continue
        check(g["id"] not in games or games[g["id"]]==g,"MP 局记录冲突")
        games[g["id"]]=g
    return users,list(games.values())

def proposal(r,data):
    users,games=data
    s=r.s
    ids={norm(v):k for k,v in users.items()}
    bound=dict(r.bound)
    for n,uid in ids.items():
        check(n not in bound or bound[n]==uid,"选手身份变化，请核实 UID")
        bound[n]=uid
    team=deepcopy(r.c["teams"])
    roster=resolve(team,bound)["players"]
    order=list(r.pool)*r.c["passes"]
    results=[]
    for g in games:
        if g.get("aborted"):continue
        check(g.get("end_time") and g.get("scores"),"存在进行中或无成绩的局，请核实 MP")
        beat=str(g.get("beatmap_id") or (g.get("beatmap") or {}).get("id"))
        code=next((k for k,v in r.pool.items() if v==beat),None)
        check(code,"MP 中有图池外谱面，请人工校准")
        mods={v if isinstance(v,str) else v["acronym"] for v in g.get("mods",[])}-{"NF","NM"}
        check((not mods or mods=={"FM"}) if code.startswith("FM") else mods==({code[:2]}-{"NM"}),"MP Mod 与图池不符")
        rows=[]
        for item in g["scores"]:
            uid=item["user_id"]
            check(type(uid)==int and uid not in {v["uid"] for v in rows},"MP 选手记录重复")
            if uid not in roster:
                check(s.get("walkins"),"MP 含名单外选手，请核实名单")
                roster.append(uid)
                team["players"].append(uid)
            raw=item["score"]
            check(type(raw)==int and raw>=0,"MP 分数缺失")
            original=team["players"][roster.index(uid)]
            factor=str(r.c["multipliers"].get(factor_key(original),1))
            easy=False
            if code.startswith("FM"):
                check("mods" in item,"FM Mod 记录缺失，请裁判核对")
                active={m if isinstance(m,str) else m["acronym"] for m in item["mods"]}-{"NF","NM"}
                check(active<={"HD","EZ","HR"} and not {"HR","EZ"}<=active and ("EZ" not in active or r.opt["allow_ez"]),"FM Mod 冲突，请裁判核对")
                easy="EZ" in active
                if easy:
                    kind="ezhd" if "HD" in active and r.c.get("ezhd") else "ez"
                    factor=str(Decimal(factor)*Decimal(str(r.c.get("map_"+kind,{}).get(beat) or r.c[kind])))
            value=int((Decimal(raw)*Decimal(factor)).to_integral_value(rounding=ROUND_HALF_UP))
            rows.append(dict(name=users.get(uid,str(uid)),uid=uid,raw=raw,factor=factor,value=value,team="players",ez=easy,game_id=g["id"]))
        if len(results)<len(order):
            check(code==order[len(results)],"MP 图序不符，可能有重赛，请校准")
            results.append(dict(key=code,id=beat,players=rows,game_id=g["id"],pending=[],totals={"players":sum(v["value"] for v in rows)}))
        else:
            for v in rows:
                possible=[a for a in results if a["key"]==code and not any(p["uid"]==v["uid"] for p in a["players"])]
                check(len(possible)==1,"补图归属不明确，请核实 Run")
                v["makeup"]=True
                possible[0]["players"].append(v)
                possible[0]["totals"]["players"]+=v["value"]
    check(len(results)>=len(s["results"]),"MP 记录落后于本地，已保留本地进度")
    for old,new in zip(s["results"],results):
        check(old["key"]==new["key"] and all(any(p["uid"]==v["uid"] and p["raw"]==v["raw"] for p in new["players"]) for v in old["players"]),"本地与 MP 成绩冲突，已保留原记录")
        new["waived"]=old.get("waived",[])
    people={v["uid"] for v in results for v in v["players"]}|{v.get("uid") for v in s.get("slots",[])}
    people.update(j["uid"] for j in s["queue"])
    queue=[]
    from autoref.match.players import roster_key
    for i,result in enumerate(results):
        for uid,original in zip(roster,team["players"]):
            if uid not in people or uid in result.get("waived",[]) or uid in s.get("absent",[]) or roster_key(original) in s.get("removed",[]):continue
            if not any(p["uid"]==uid for p in result["players"]):
                result["pending"].append(uid)
                queue.append(dict(index=i,key=result["key"],uid=uid,name=users.get(uid,str(uid))))
    return dict(results=results,queue=queue,bound=bound,team=team,users=users)

def apply(r,plan):
    s=r.s
    check(s.get("manual") and s.get("room_view",{}).get("status") not in ("playing","starting"),"比赛进行中，暂不可覆盖进度")
    r.invalidate()
    r.bound.update(plan["bound"])
    r.c["teams"]=plan["team"]
    r.teams=resolve(r.c["teams"],r.bound)
    r.display.update({str(k):v for k,v in plan["users"].items()})
    same=not s.get("needs_sync") and s.get("before")=="ready" and s.get("key") and len(s["results"])==len(plan["results"])
    previous=(s.get("key"),s.get("left",0))
    s.update(results=plan["results"],queue=plan["queue"],phase="paused",before="lobby",aligned=bool(plan["results"]),
             key=None,makeup=None,makeup_stage=None,lineup={},scores={},arrivals={},incident=[],left=0,deadline=0,reason="",close_ok=False)
    if same:s.update(key=previous[0],left=previous[1],aligned=False,before="ready")
    for k in ("call","finish_wait","reload_map","conflict","lineup_change","aborted","summary_sent","requests"):s.pop(k,None)
    for result in s["results"]:r.remember_visits(result["players"])
    r.record(["history accepted",len(s["results"]),len(s["queue"])])
