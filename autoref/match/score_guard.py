"""Cross-check unusual live score receipts without blocking the IRC loop."""
import re, threading
from datetime import datetime
from autoref.match.players import norm

def observe(r,msg):
    s=r.s
    if r.q or not getattr(r,"live",False):return
    if s["phase"] not in ("playing","settle") and not (
            s["phase"]=="paused" and s.get("before")=="settle"):return
    if m:=re.fullmatch(r"(.+) finished playing \(Score: [\d,]+, (?:PASSED|FAILED)\)\.",msg):
        name=norm(m[1])
        if name in s["lineup"]:s.setdefault("score_times",{}).setdefault(name,r.clock())
    elif m:=re.fullmatch(r"(.+) left the game\.?",msg):
        name=norm(m[1])
        if name in s["lineup"] and (s["phase"]=="playing" or name not in s["scores"] or r.clock()-s.get("score_times",{}).get(name,0)<3):
            s.setdefault("score_left",{})[name]=r.clock()

def compare(games,beatmap,started,scores):
    if not games:return "unknown"
    game=games[-1]
    if str(game.get("beatmap_id"))!=str(beatmap) or not game.get("end_time"):return "unknown"
    start=datetime.fromisoformat(game["start_time"].replace("Z","+00:00"))
    if start.tzinfo is None or abs(start.timestamp()-started)>10:return "unknown"
    rows=game.get("scores",[])
    actual={int(row["user_id"]):int(row["score"]) for row in rows}
    return "match" if len(rows)==len(actual) and actual==scores else "conflict"

def fetch_async(r,box):
    from autoref.services import history
    s=r.s
    auth=getattr(r,"match_auth",{})
    channel=s.get("channel","")
    if not (auth.get("client") and auth.get("secret") and re.fullmatch(r"#mp_\d+",channel)):
        box["result"]="unknown"
        return
    expected={v["uid"]:s["scores"][n] for n,v in s["lineup"].items()}
    beatmap,started=r.pool[s["key"]],s["started"]
    def work():
        try:
            _,games=history.fetch(channel[4:],auth)
            box["result"]=compare(games,beatmap,started,expected)
        except Exception:
            box["result"]="unknown"
    threading.Thread(target=work,daemon=True).start()

def needs_audit(s):
    times=s.get("score_times",{})
    return bool(s.get("score_left") or s.get("incident") or
                (times and max(times.values())-min(times.values())>=10))


def hold(r):
    s=r.s
    if r.q or not getattr(r,"live",False) or s["phase"]!="settle":return False
    if not s["lineup"] or s["scores"].keys()!=s["lineup"].keys():return False
    now=r.clock()
    times=s.get("score_times",{})
    # Bancho can send the departure immediately AFTER the finish receipt.
    left=s.get("score_left",{})
    gap=max(times.values())-min(times.values()) if times else 0
    grace=s.setdefault("score_grace",now+1.5)
    if now<grace:
        r.arm(grace-now)
        return True
    if not needs_audit(s):return False
    token=(s["key"],s["started"],s.get("attempt"))
    if getattr(r,"score_query",{}).get("token")!=token:
        r.score_query=dict(token=token,until=now+12)
        fetch_async(r,r.score_query)
    box=r.score_query
    if "result" not in box and now<box["until"]:
        r.arm(.35)
        return True
    result=box.get("result","unknown")
    r.record(["score audit",s["key"],gap,list(left),result])
    if result=="match" and not left and not s.get("incident"):return False
    zh=r.c.get("lang")=="zh"
    parts=[s["key"]]
    if gap>=10:parts.append(f"出分相隔 {gap:.0f} 秒" if zh else f"Scores arrived {gap:.0f}s apart")
    if left:
        names=", ".join(s["lineup"][n].get("display") or n for n in left if n in s["lineup"])
        parts.append(names+(" 离房" if zh else " left"))
    parts.append({"unknown":("未能核实 MP 成绩","MP scores unverified"),"match":("MP 分数一致，需核实掉线","MP scores match, check disconnect"),"conflict":("MP 与 IRC 成绩不符","MP and IRC scores differ")}[result][0 if zh else 1])
    parts.append("本图暂不计分，请核对后校准进度。" if zh else "Point withheld. Review the game and correct progress.")
    r.review(" · ".join(parts))
    return True
