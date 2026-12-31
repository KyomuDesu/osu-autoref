"""Observed Bancho room state, independent of the tournament workflow."""
import re
from autoref.match.players import norm

START_INVALIDATED=re.compile(
    r" joined in slot \d+| left the game[.!]?$| is not ready[.!]?$| changed to (?:team )?(?:red|blue)[.!]?$"
    r"| moved to slot \d+|^(?:Changed|Moved) .+? (?:to|into) (?:slot \d+|(?:team )?(?:red|blue))[.!]?$"
    r"|^(?:Changed (?:match )?(?:mods|settings|size)|Changed beatmap|Beatmap changed)\b",re.I)

CLOSED=re.compile(r"(?:(?:Successfully )?closed (?:the )?(?:tournament )?(?:match|room|lobby)|(?:the )?(?:tournament )?(?:match|room|lobby|channel)(?: has been| was| is(?: now)?)?(?: successfully)? closed)(?: by .+)?[.!]?",re.I)
def room_title(ab,red,blue):
    return f"!mp make {ab}: ({red}) vs ({blue})"

def duration(message):
    return sum(int(n)*(60 if unit.lower().startswith("m") else 1)
               for n,unit in re.findall(r"(\d+)\s*(minutes?|mins?|seconds?|secs?|m|s)\b",message,re.I))

def observe(r,msg):
    s=r.s
    view=s.setdefault("room_view",{})
    slots=s.setdefault("slots",[])
    now=r.clock()
    def player(name):
        return next((v for v in slots if norm(v["name"])==norm(name)),None)
    if CLOSED.fullmatch(msg.strip()):
        view.update(status="closed",until=0)
        return "closed"
    if m:=re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.",msg):
        v=player(m[1])
        if v:v["score"]=int(m[2].replace(",",""))
    if msg.startswith("Room name:"):
        view["name"]=msg[10:].partition(", History:")[0].strip()
        if not r.snapshot:
            r.snapshot=dict(purpose="observe",rows={},mods=set())
        view["mods"]="—"
        view["sync"]=now
    elif msg.startswith(("Beatmap:","Changed beatmap","Beatmap changed")):
        link=re.search(r"/(?:b|beatmaps)/(\d+)",msg)
        if link:
            view["map"]=link[1]
            view["code"]=next((k for k,v in r.pool.items() if str(v)==link[1]),"")
        if not msg.startswith("Beatmap:"):
            view.update(status="waiting",until=0)
            for v in slots:
                v["ready"]=False
                v.pop("score",None)
    elif msg.startswith(("Active mods:","Changed match mods to","Changed mods to")):
        view["mods"]=re.split(r": | to ",msg,maxsplit=1)[-1].rstrip(".")
    elif msg.startswith("Team mode:"):
        view["mode"]=msg[10:].strip()
    elif m:=re.fullmatch(r"(?:Changed match (?:settings|size) to|Changed size to|Changed match to) (.+)",msg,re.I):
        view["mode"]=m[1].rstrip(".")
    elif m:=re.fullmatch(r"(?:Changed match host to|Changed host to|Match host is now) (.+?)\.?",msg,re.I):
        view["host"]=m[1]
    elif msg.rstrip("!.") in ("Cleared match host","Cleared host"):
        view["host"]=""
    elif m:=re.fullmatch(r"Changed match name to (.+)",msg,re.I):
        view["name"]=m[1].strip('"')
    elif m:=re.fullmatch(r"(.+) joined in slot (\d+)(?: for team (Red|Blue))?\.?",msg,re.I):
        slots[:]=[v for v in slots if norm(v["name"])!=norm(m[1]) and v["slot"]!=int(m[2])]
        slots.append(dict(name=m[1],slot=int(m[2]),uid=r.names.get(norm(m[1])),team=m[3].lower() if m[3] else None,ready=False))
    elif m:=re.fullmatch(r"(.+) left the game\.?",msg):
        slots[:]=[v for v in slots if norm(v["name"])!=norm(m[1])]
    elif m:=re.fullmatch(r"(.+) (?:moved|was moved) to slot (\d+)\.?",msg,re.I):
        v=player(m[1])
        if v:v["slot"]=int(m[2])
    elif m:=re.fullmatch(r"(.+) changed to (?:team )?(Red|Blue)\.?",msg,re.I):
        v=player(m[1])
        if v:v["team"]=m[2].lower()
    elif m:=re.fullmatch(r"Moved (.+) (?:into|to) slot (\d+)\.?",msg,re.I):
        v=player(m[1])
        if v:v["slot"]=int(m[2])
    elif m:=re.fullmatch(r"(?:Changed|Moved) (.+?)(?:.s team)? to (?:team )?(red|blue)\.?",msg,re.I):
        v=player(m[1])
        if v:v["team"]=m[2].lower()
    elif m:=re.fullmatch(r"(.+) is (not )?ready[.!]?",msg,re.I):
        v=player(m[1])
        if v:
            v["ready"]=not m[2]
            v.pop("missing",None)
    elif msg.rstrip("!.")=="All players are ready":
        for v in slots:v["ready"]=True
        view["status"]="ready"
    elif msg.startswith(("Countdown ends in","Countdown started","Match starts in","The match starts in","Match will start in","The match will start in","Queued the match to start in","Match starting in","Match will begin in")):
        secs=duration(msg)
        start=not msg.startswith("Countdown")
        if secs:
            kind="start" if start else "timer"
            deadline=now+secs
            if view.get("clock")==kind and abs(view.get("until",0)-deadline)<1.25:
                deadline=view["until"]
            view.update(until=deadline,clock=kind)
            if start:view["status"]="starting"
            elif s["phase"] in ("ready","draft","lobby") and not s.get("manual") and not s.get("call"):
                r.arm(max(.01,deadline-now))
    elif msg.rstrip(".!") in ("Countdown finished","Aborted the countdown","Countdown aborted","Aborted the match start timer","Aborted the timer","Match start timer aborted"):
        # A delayed finish for the previous countdown must not erase the new one.
        if msg.rstrip(".!")=="Countdown finished" and view.get("until",0)>now+2 and (
                s.get("break_pending") or s.get("extra_active") or view.get("clock")=="start"):
            return
        view["until"]=0
        if view.get("status")=="starting":view["status"]="waiting"
        if "abort" in msg.lower() and s["phase"] in ("draft","ready","lobby"):
            # The cancelled timer predates any replacement still waiting to be sent.
            if not (s.get("break_pending") and not s.get("break_sent")):r.arm(0)
    elif msg.rstrip(".!")=="The match has started":
        view.update(status="playing",until=0,started=now)
        for v in slots:v.pop("score",None)
        if s["phase"] not in ("starting","playing","aborting"):
            if not r.q and s.get("manual") and hasattr(r,"follow_start") and r.follow_start():
                view["unverified"]=False
                return
            # External start: never bind unverified scores to a scheduled pick.
            view["unverified"]=True
            r.snapshot=None
            r.arm(0)
            view["from_phase"]=s["phase"]
            s.update(previous=s["phase"],phase="review",reason="请核对外部开局成绩" if r.c.get("lang")=="zh" else "External start · verify result",left=0)
            r.record(["external start",view.get("map")])
            return "external"
    elif msg.rstrip(".!") in ("Aborted the match","The match was aborted","Match aborted"):
        if view.get("unverified") and view.get("from_phase")=="paused":
            s.update(phase="paused",reason="")
        view.update(status="aborted",until=0,unverified=False)
    elif msg.rstrip(".!")=="The match has finished":
        view.update(status="finished",until=0,unverified=False)
    elif re.match(r"(?i)(?:invalid |you (?:are not|do not)|not allowed|no match|failed to|cannot |could not |the match is already)",msg):
        view["failure"]=msg
        s.pop("closing",None)
    return None


class RoomQuery:
    """Keep a referee's settings reply separate from start/finish snapshots."""
    def __init__(self,r):
        self.clock=r.clock
        self.until=r.clock()+8
        self.pool=r.pool
        self.s={}
        self.snapshot=None
        self.stale=False

    def receive(self,r,msg):
        from autoref.match.referee import Ref
        if self.clock()>=self.until:return False
        if msg.startswith("Room name:"):
            if self.snapshot:return False
            observe(self,msg)
        elif not self.snapshot or not msg.startswith(("Beatmap:","Team mode:","Active mods:","Players:","Slot ")):
            if START_INVALIDATED.search(msg) or re.search(r"is ready|All players are ready|match has (?:started|finished)|finished playing",msg,re.I):
                self.stale=True
            return False
        else:
            observe(self,msg)
        Ref.settings(self,msg)
        if self.snapshot is None:
            self.until=0
            if not self.stale and not r.s.get("closed"):
                r.s.setdefault("room_view",{}).update(self.s["room_view"])
                if r.s["phase"] not in ("starting","playing","settle","aborting"):
                    r.s["slots"]=self.s["slots"]
        return True

    def verify(self,a):
        self.s["slots"]=[dict(uid=v["uid"],name=v["display"],slot=v["slot"],team=v["team"],
                              ready=v["ready"],missing=v["missing"]) for v in a["rows"].values()]
