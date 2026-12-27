"""Per-room qualifier roster. Keep original IDs for scoring maps already underway."""
from players import norm,parse_one,resolve,roster_key,invite
from referee import check

class Qualifier:
    def active_players(self):
        removed=set(self.s.get("removed",[]))
        return [uid for original,uid in zip(self.c["teams"]["players"],self.teams["players"])
                if roster_key(original) not in removed and uid not in self.s.get("absent",[])]

    def roster_view(self):
        if not self.q:return []
        present=self.s.get("slots",[])
        active=self.active_players()
        return [dict(key=roster_key(original),name=self.display.get(str(uid),str(original)),
                     uid=uid,here=any(v.get("uid")==uid or norm(v["name"])==norm(str(original)) for v in present))
                for original,uid in zip(self.c["teams"]["players"],self.teams["players"]) if uid in active]

    def edit_roster(self,op,value):
        s=self.s
        check(self.q and not s.get("closed") and s["phase"]!="done","资格赛已结束或不可用 / Qualifier unavailable")
        original=self.c["teams"]["players"]
        removed=s.setdefault("removed",[])
        if op=="remove":
            i=next((i for i,x in enumerate(original) if roster_key(x)==value),None)
            check(i is not None and value not in removed,"选手已移除 / Already removed")
            uid=self.teams["players"][i]
            check(not s.get("makeup") or s["makeup"]["uid"]!=uid,"该选手正在补图 / Make-up in progress")
            removed.append(value)
            s.get("arrivals",{}).pop(str(uid),None)
            # Never erase a submitted score. Only unplayed make-ups are cancelled.
            for job in s["queue"][:]:
                if job["uid"]==uid:
                    s["queue"].remove(job)
                    pending=s["results"][job["index"]]["pending"]
                    if uid in pending:pending.remove(uid)
            expected=s.get("qual_min",self.c["size"])
            s["qual_min"]=max(1,min(expected,len(self.active_players())))
            self.record(["removed",uid,s["phase"]])
        else:
            person=parse_one(value)
            uid=self.bound.get(norm(person),person) if isinstance(person,str) else person
            if isinstance(person,str):
                uid=s["aliases"].get(norm(person),uid)
            i=next((i for i,x in enumerate(original) if roster_key(x)==roster_key(person) or self.teams["players"][i]==uid),None)
            if i is not None:
                uid=self.teams["players"][i]
                key=roster_key(original[i])
                if key in removed:removed.remove(key)
                if uid in s.get("absent",[]):s["absent"].remove(uid)
                person=original[i]
            else:
                updated={"players":original+[person]}
                self.teams=resolve(updated,self.bound)
                self.c["teams"]=updated
            self.record(["invite",person,s["phase"]])
        if self.force_until:
            self.cancel_short()
        self.poll_at=self.schedule_poll=self.clock()+0.5
        if not s.get("manual") and not s.get("call") and s["phase"] in ("lobby","ready"):
            self.snapshot=self.deferred=None
        return invite(person) if op=="add" else None


    def register_arrivals(self,rows):
        """Only a settings snapshot can associate a new arrival with a UID."""
        s=self.s
        if not self.q or s["makeup"] or not self.allow_makeups:return
        if s["phase"] not in ("ready","playing","settle","starting"):return
        active=set(self.active_players())
        for name,v in rows.items():
            if v["uid"] in active:
                s.setdefault("arrivals",{})[str(v["uid"])]=v.get("display") or name

    def queue_arrivals(self):
        s=self.s
        if not self.q or not self.allow_makeups or s["makeup"]:return
        active=set(self.active_players())
        for value,name in s.pop("arrivals",{}).items():
            uid=int(value)
            if uid not in active:continue
            added=[]
            for index,result in enumerate(s["results"]):
                if result.get("external"):continue
                if any(v["uid"]==uid for v in result["players"]) or uid in result.get("pending",[]):continue
                job=dict(index=index,uid=uid,name=name,key=result["key"])
                result.setdefault("pending",[]).append(uid)
                s["queue"].append(job)
                added.append(result["key"])
                self.record(["queued",job.copy(),"late"])
            if added:
                codes=", ".join(added)[:240]
                self.send(f"{name} 将在常规图全部结束后单独补打 {codes}。" if self.c.get("lang")=="zh" else f"{name} will play {codes} individually after all regular maps.")

    def align_progress(self,count,missed):
        s=self.s
        check(self.q and s.get("manual") and not s["makeup"] and not s.get("closed"),"请先接管资格赛 / Take over the qualifier first")
        check(s.get("room_view",{}).get("status") not in ("playing","starting"),"请等待本局结束 / Wait for this map to finish")
        keys=list(self.pool)
        n=len(s["results"])
        check(type(count)==int and n<=count<=len(keys)*self.c["passes"],"请检查进度 / Invalid progress")
        check(isinstance(missed,list) and len(missed)==count-n,"请核对缺席记录 / Check absences")
        roster={v["key"]:v for v in self.roster_view()}
        check(all(isinstance(row,list) and all(k in roster for k in row) for row in missed),"名单已变化 / Roster changed")
        self.cancel_short()
        for i in range(n,count):
            key=keys[i%len(keys)]
            people=[roster[k] for k in dict.fromkeys(missed[i-n])]
            s["results"].append(dict(key=key,id=self.pool[key],external=True,totals={"players":None},
                players=[],pending=[v["uid"] for v in people]))
            for v in people:
                s["queue"].append(dict(index=i,uid=v["uid"],name=v["name"],key=key))
        self.record(["align",n,count,missed])
        s.pop("arrivals",None)
        s.update(phase="paused",before="lobby",left=0,paused_by="ref",deadline=0,ready_check=False,
                 reason="",scores={},lineup={},incident=[],key=None,aligned=True)
        s.pop("call",None)
        s.pop("reload_map",None)
        self.snapshot=self.deferred=None
