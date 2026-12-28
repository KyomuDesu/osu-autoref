"""Each pending job belongs to one result index and one participant."""
from autoref.match.referee import check
from autoref.match.players import invite

class Groups:
    def group(self):
        s=self.s
        if not s.get("makeup"):return []
        return [j for j in s["queue"] if j["index"]==s["makeup"]["index"] and not j.get("later")]

    def targets(self):
        return [j["uid"] for j in self.group()] if self.s["makeup"] else self.active_players()

    def add_jobs(self,idx,people):
        s=self.s
        result=s["results"][idx]
        seen=set(result.setdefault("pending",[]))|{p["uid"] for p in result["players"]}
        for uid,name in people:
            if uid in seen or uid not in self.active_players():continue
            seen.add(uid)
            result["pending"].append(uid)
            s["queue"].append(dict(index=idx,key=result["key"],uid=uid,name=name))
            self.record(["pending",idx,uid])

    def queue_arrivals(self):
        s=self.s
        if s["makeup"] or not self.allow_makeups:return
        arrivals=s.pop("arrivals",{})
        for i,result in enumerate(s["results"]):
            if not result.get("external"):
                self.add_jobs(i,[(int(uid),name) for uid,name in arrivals.items()])

    def next_makeup(self):
        s=self.s
        q=s["queue"]
        q.sort(key=lambda j:(bool(j.get("later")),j["index"]))
        first=q[0]
        for j in q:
            if j["index"]==first["index"]:j.pop("later",None)
        s["makeup"]=first.copy()
        if any(j.get("exhausted") for j in self.group()):
            s.update(phase="ready",key=first["key"],makeup_stage="clear",lineup={},scores={})
            self.call_ref("补图再次超时，请决定延时或弃补 / Make-up retry expired")
            return
        self.select(first["key"])

    def clear_room(self):
        s=self.s
        s["makeup_stage"]="clear"
        self.poll_at=self.clock()+1
        self.arm(self.c.get("clear_seconds",60))
        self.send("!mp timer "+str(self.c.get("clear_seconds",60)))
        names=", ".join(j["name"] for j in self.group())
        if not s.get("summary_sent"):
            groups={}
            for j in s["queue"]:
                code=self.run_code(j["index"])
                groups.setdefault(j["name"],[]).append(code)
            for n,codes in groups.items():
                if n.isdigit() and n not in self.display.values():continue
                self.whisper(n,"待补谱面："+", ".join(codes)+"。请按邀请顺序入场。","Make-up maps: "+", ".join(codes)+". Please wait for an invite before joining.","list")
            s["summary_sent"]=True
        extra=[v for v in s.get("slots",[]) if v.get("uid") not in self.targets()]
        if extra:
            self.say(f"请 {names} 留在房间，其余选手请暂时退出。",f"Make-up round: {names}. If you're not listed, please leave the lobby for now.","clear")
        for j in self.group():
            if isinstance(j["uid"],int) and j["name"]==str(j["uid"]):continue
            self.whisper(j["name"],f"本局补打 {self.run_code(j['index'])}，请入场准备。",f"{self.run_code(j['index'])} | Ready up","current")

    def run_code(self,i):
        n=len(self.pool)
        return (f"R{i//n+1} " if self.c["passes"]>1 else "")+list(self.pool)[i%n]

    def defer_jobs(self,jobs):
        if any(j.get("retry") for j in jobs):
            self.call_ref("补图再次超时，请决定延时或弃补 / Make-up retry expired")
            return False
        for j in jobs:j.update(later=True,retry=1)
        return True

    def check_solo(self,rows):
        s=self.s
        ids={v["uid"] for v in rows.values()}
        required=set(self.targets())
        overdue=s.pop("group_due",False)
        outsiders=ids-required
        if outsiders:
            if not overdue:return False
            # Hold first, so cancelling old commands cannot erase the new PMs.
            self.call_ref("补图清场超时 / Players still in room")
            for n,v in rows.items():
                if v["uid"] not in outsiders:continue
                if any(j["uid"]==v["uid"] for j in s["queue"]):
                    self.whisper(n,"请暂时退出房间，轮到补图时会再次邀请。","Please leave the lobby for now. You'll receive a new invite when it's your turn.","leave")
                else:
                    self.whisper(n,"本局为补图，请退出房间。","This round is for make-ups only. Please leave the lobby.","leave")
            return False
        if s["makeup_stage"]=="clear":
            s["makeup_stage"]="group"
            sec=self.c.get("solo_seconds",120)
            self.arm(sec)
            self.send(f"!mp timer {sec}")
            overdue=False
        if not all(v["ready"] and not v.get("missing") for v in rows.values()):
            if overdue:
                self.call_ref("有补图选手尚未准备 / Player not ready")
                for n,v in rows.items():
                    if not v["ready"]:self.whisper(n,"已通知裁判。如暂时无法准备，请先退出房间。","The referee has been notified. If you need more time, please leave the lobby for now.","wait")
            return False
        if ids!=required:
            if not overdue:return False
            outstanding=[j for j in self.group() if j["uid"] not in ids]
            if any(j.get("retry") for j in outstanding) and ids:
                for j in outstanding:j.update(later=True,exhausted=True)
            elif not self.defer_jobs(outstanding):return False
            if not ids:
                self.next_makeup()
                return False
            s["makeup"]=self.group()[0].copy()
        return bool(ids)

    def commit_group(self,details):
        s=self.s
        idx=s["makeup"]["index"]
        result=s["results"][idx]
        jobs={j["uid"]:j for j in self.group()}
        check(result["key"]==s["key"],"补图图号不匹配")
        for v in details:
            uid=v["uid"]
            check(uid in jobs and uid in result["pending"] and not any(p["uid"]==uid for p in result["players"]),"补图成绩冲突")
        for v in details:
            v["makeup"]=True
            result["players"].append(v)
            if result["totals"]["players"] is not None:result["totals"]["players"]+=v["value"]
            result["pending"].remove(v["uid"])
            s["queue"].remove(jobs.pop(v["uid"]))
            self.record(["makeup_done",idx,v["uid"]])
        if jobs and not self.defer_jobs(list(jobs.values())):
            s.update(phase="ready",lineup={},scores={},makeup=next(iter(jobs.values())).copy())
            return
        s.update(makeup=None,makeup_stage=None)
        self.advance()

    def waive(self):
        s=self.s
        check(s.get("call") and s["makeup"] and s["phase"]=="ready","仅可处理等待中的补图")
        ids={v.get("uid") for v in s.get("slots",[]) if v.get("ready")}
        jobs=[j for j in self.group() if j["uid"] not in ids]
        check(jobs,"没有缺席者 / No absent player")
        for j in jobs:
            result=s["results"][j["index"]]
            result["pending"].remove(j["uid"])
            result.setdefault("waived",[]).append(j["uid"])
            s["queue"].remove(j)
            self.record(["waive",j])
        s.pop("call",None)
        s.update(makeup=None,makeup_stage=None)
        self.advance()
