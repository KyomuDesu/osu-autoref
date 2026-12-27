"""Individual qualifier replays. Each job fills one missing UID in one original run."""
import re
from referee import norm
from players import invite

class Makeups:
    def init_makeups(self):
        self.allow_makeups=self.q and self.c.get("makeups",True)
        self.s.setdefault("queue",[])
        self.s.setdefault("makeup",None)

    def missing_players(self):
        return [(v.get("display") or self.display.get(str(v["uid"]),n),v["uid"])
                for n,v in self.s["lineup"].items() if n not in self.s["scores"]]

    def enqueue_missing(self,approved=False):
        s=self.s
        missing=self.missing_players()
        if not missing or not self.q or s["makeup"]:
            return False
        if not approved and (not self.allow_makeups or any(str(uid) not in s["incident"] for _,uid in missing)):
            return False
        if not s["scores"].keys()<=s["lineup"].keys():
            return False
        totals,players=self.score_details()
        index=len(s["results"])
        result=dict(key=s["key"],id=self.pool[s["key"]],totals=totals,players=players,
                    pending=[uid for _,uid in missing])
        s["results"].append(result)
        for n,uid in missing:
            job=dict(index=index,uid=uid,name=n,key=s["key"])
            s["queue"].append(job)
            self.record(["queued",job.copy(),"manual" if approved else "disconnect"])
        self.send(f"{s['key']} make-up after the pool: "+", ".join(n for n,_ in missing)[:285]+". Other scores are locked.")
        if index+1<len(self.pool)*self.c["passes"]:
            for _,uid in missing:
                self.send(invite(uid))
        self.advance()
        return True

    def next_makeup(self):
        s=self.s
        order=list(dict.fromkeys(job["uid"] for job in s["queue"]))
        s["queue"].sort(key=lambda job:(order.index(job["uid"]),job["index"]))
        job=s["queue"][0]
        s["makeup"]=job.copy()
        self.record(["makeup_start",job.copy()])
        self.select(job["key"])

    def clear_room(self):
        s=self.s
        job=s["makeup"]
        s["makeup_stage"]="clear"
        seconds=self.c.get("clear_seconds",60)
        player=job["name"]+(f" (#{job['uid']})" if isinstance(job["uid"],int) else "")
        self.send(f"Make-up: {player} on {job['key']}. Everyone else, please leave within {seconds}s.")
        self.arm(seconds)
        self.send(f"!mp timer {seconds}")
        self.poll_at=self.clock()+2

    def check_solo(self,rows):
        s=self.s
        job=s["makeup"]
        uid=job["uid"]
        if any(v["uid"]!=uid for v in rows.values()) or len(rows)>1:
            if s.get("makeup_stage")=="solo":
                self.call_ref("补图时有其他选手入房")
            return False
        if s["makeup_stage"]=="clear":
            s["makeup_stage"]="solo"
            seconds=self.c.get("solo_seconds",120)
            if not rows:
                self.send(invite(uid))
            self.send(f"{job['name']}, please join and ready up for {job['key']} within {seconds}s.")
            self.arm(seconds)
            self.send(f"!mp timer {seconds}")
        return bool(rows and all(v["ready"] for v in rows.values()))

    def finish_makeup(self):
        s=self.s
        job=s["makeup"]
        totals,details=self.score_details()
        if len(details)!=1 or details[0]["uid"]!=job["uid"]:
            self.review("Make-up score missing. Please check the result before retrying.")
            self.call_ref("补图未收到有效成绩")
            return
        target=s["results"][job["index"]]
        if (job!=s["queue"][0] or target["key"]!=job["key"] or s["key"]!=job["key"]
                or job["uid"] not in target["pending"]
                or any(p["uid"]==job["uid"] for p in target["players"])):
            self.review("Make-up mismatch. Original scores preserved.")
            self.call_ref("补图记录不一致")
            return
        v=details[0]
        v["makeup"]=True
        target["players"].append(v)
        target["pending"].remove(job["uid"])
        if not target.get("external"):
            target["totals"]["players"]+=totals["players"]
        self.record(["makeup_done",job,v["value"]])
        self.send(f"Make-up recorded: {job['name']} on {job['key']}.")
        s["queue"].pop(0)
        s.update(makeup=None,makeup_stage=None)
        self.advance()

    def makeup_event(self,msg):
        s=self.s
        p=s["phase"]
        if not self.allow_makeups and not s["makeup"]:
            return False
        if p=="starting" and s["makeup"] and " joined in slot " in msg:
            self.call_ref("补图倒计时期间有人入房")
            return True
        if p in ("playing","settle") or (p=="paused" and s.get("before")=="settle"):
            zero=re.fullmatch(r"(.+) finished playing \(Score: 0, FAILED\)\.",msg)
            if zero:
                n=norm(zero[1])
                if n in s["lineup"] and str(s["lineup"][n]["uid"]) in s["incident"]:
                    self.record(["zero_after_disconnect",s["lineup"][n]["uid"],s["key"]])
                    return True
            m=re.fullmatch(r"(.+) left the game\.?",msg)
            if not m:
                return False
            n=norm(m[1])
            if n in s["lineup"] and n not in s["scores"]:
                uid=s["lineup"][n]["uid"]
                if str(uid) not in s["incident"]:
                    s["incident"].append(str(uid))
                    self.record(["dc",uid,s["key"],p])
                    self.send("Disconnect recorded. Please finish this map. Missing scores will be checked after play.")
            return True
        return False
