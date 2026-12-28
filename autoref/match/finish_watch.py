"""Bounded room checks for missing Bancho finish receipts. Never fabricate a result."""
from autoref.match.referee import Ref

class FinishWatch:
    def __init__(self):
        self.game=None
        self.alert=None

    def clear(self,r):
        if r.snapshot and r.snapshot.get("purpose")=="finish_watch":
            r.snapshot=None
        self.game=self.alert=None

    def tick(self,r):
        s=r.s
        if s["phase"]!="playing" or any(s.get(k) for k in ("manual","call","closed","readonly","closing")):
            self.clear(r)
            return
        if not s.get("lineup") or s.get("started") is None:return
        now=r.clock()
        key=s["key"]
        game=(key,s["started"],s.get("attempt"))
        if game!=self.game:
            self.clear(r)
            self.game=game
            length=r.c.get("total_length",{}).get(key)
            self.due=s["started"]+(length/(1.5 if key.startswith("DT") else 1)+20 if length else 900)
            self.known=bool(length)
            self.blocked=None
            self.count=0
            self.previous=None
            self.last_scores=0
        if self.alert:return
        n=len(s["scores"])
        if n>self.last_scores:
            self.last_scores=n
            if n==len(s["lineup"]):self.due=min(self.due,now+15)
            elif not self.known:self.due=min(self.due,now+45)
        if now<self.due:return
        if r.snapshot and r.snapshot.get("purpose")=="finish_watch":r.snapshot=None
        if self.count>=2 or (self.blocked is not None and now-self.blocked>=30):
            self.report(r,None)
            return
        if r.waiting or r.snapshot or (r.last_query and now-r.last_query<6):
            if self.blocked is None:self.blocked=now
            return
        self.blocked=None
        self.count+=1
        self.due=now+12
        r.last_query=now
        if r.q:r.query_until=0
        Ref.inspect(r,"finish_watch")
        r.record(["finish check",key,self.count])

    def receive(self,r,a):
        s=r.s
        if not self.game or s["phase"]!="playing" or s.get("manual") or s.get("call"):return
        if a.get("stale") or (r.q and getattr(r,"dirty",False)):
            if r.q:r.dirty=False
            return
        if a.get("id")!=r.pool[s["key"]]:
            self.report(r,"map")
            return
        status={row["uid"]:row["status"] for row in a["rows"].values()}
        if len(status)!=len(a["rows"]):return
        if self.count==1:
            self.previous=status
            self.due=r.clock()+15
        else:self.report(r,status)

    def report(self,r,status):
        s=r.s
        zh=r.c.get("lang")=="zh"
        def t(a,b):return a if zh else b
        if status is None:
            text=t("未收到完整房间信息，请检查 IRC 连接和 MP 记录。","Room check incomplete. Check IRC and MP history.")
        elif status=="map":
            text=t("房间谱面与本局不符，请核对 MP 记录。","Map mismatch. Check MP history.")
        else:
            groups={}
            for name,row in s["lineup"].items():
                if name in s["scores"]:continue
                uid=row["uid"]
                if uid not in status:
                    label=t("两次核对均未在房，可能掉线","Absent twice, possible DC") if self.previous is not None and uid not in self.previous else t("不在房间","Not in room")
                elif status[uid]=="Playing":label=t("仍显示 Playing，请确认客户端状态","Still playing. Check client status")
                else:label=t("未收到成绩","Missing score")
                groups.setdefault(label,[]).append(row.get("display") or name)
            text=" · ".join(k+" — "+", ".join(v) for k,v in groups.items()) or t("成绩已收齐，可能漏收结束回执。","All scores received. Finish receipt may be missing.")
            text+=t(" 请核对 MP 记录。"," Check MP history.")
        self.alert=[s["started"],s["key"],text]
        r.record(["missing finish",*self.alert])
        r.alert(text)
