"""Match timeouts. Keep the queue head until Bancho confirms its timer."""
import re
from room_state import duration

def due(r):
    s=r.s
    if r.q or s.get("manual") or s.get("call") or s["phase"] not in ("ready","draft"):return False
    if s.get("break_issue") or s.get("break_pending"):return True
    if not s.get("extra_time"):return False
    s.pop("break_finished",None)
    entry=s["extra_time"][0]
    team,sec=entry[:2]
    if getattr(r,"live",False):
        s["break_pending"]=[team,sec,r.clock()]
        s.pop("break_sent",None)
    else:
        s["extra_active"]=team
        s["break_owner"]=entry[2] if len(entry)>2 else None
        s["extra_time"].pop(0)
    r.arm(sec)
    r.send(f"!mp timer {sec}")
    if not getattr(r,"live",False):announce(r,team,sec)
    return True

def announce(r,team,secs):
    if r.s.get("manual") or r.s.get("call"):return
    r.send("暂停已生效。" if r.c.get("lang")=="zh" else f"{r.label(team)} | Timeout started · {secs}s")

def fail(r):
    s=r.s
    s.pop("break_pending",None)
    s.pop("break_sent",None)
    s["break_issue"]="暂停计时未确认，请核对房间 / Timeout timer unconfirmed"
    r.arm(0)

def finish_stop(r):
    r.stop_requested=None
    s=r.s
    if s.get("manual") or s.get("call") or s.get("closed"):return
    if r.q and s["phase"]=="paused" and str(s.get("break_owner"))==s.get("paused_by"):
        r.arm(0)
        r.resume()
    elif not r.q and s.get("extra_active") and s["phase"] in ("ready","draft") and not s.get("break_issue"):
        r.expire()

def observe_break(r,msg):
    s=r.s
    if r.stop_requested is not None and (msg.rstrip(".!") in ("Aborted the countdown","Countdown aborted","Aborted the timer") or
            (msg.rstrip(".!")=="Countdown finished" and r.remaining()<=2)):
        finish_stop(r)
        return True
    if r.q:return
    pending=s.get("break_pending")
    active=s.get("extra_active")
    queued=s.get("extra_time")
    if not (pending or active or queued):return
    now=r.clock()
    if msg.startswith(("Invalid timer","Failed to start the timer","The timer could not","Invalid syntax")) and pending:
        fail(r)
    elif msg.startswith(("Countdown ends in","Countdown started")):
        secs=duration(msg)
        if not secs:return
        if pending and s.get("break_sent") and abs(secs-pending[1])<=2 and queued and queued[0][:2]==pending[:2]:
            entry=queued.pop(0)
            team,sec=entry[:2]
            s["break_owner"]=entry[2] if len(entry)>2 else None
            s.update(extra_active=team,break_end=now+secs)
            for k in ("break_sent","break_pending","break_issue"):s.pop(k,None)
            announce(r,team,sec)
        elif active:
            if secs>max(0,s.get("break_end",now+secs)-now)+3:
                s["break_issue"]="暂停被其他计时覆盖 / Timer replaced"
            else:s["break_end"]=now+secs
        elif not pending and queued and (s.get("manual") or s.get("call")) and s.get("break_finished"):
            s["break_issue"]="请确认是否已手动执行队首暂停 / Confirm manual timeout"
    elif msg.rstrip(".!")=="Countdown finished":
        if pending or (not active and r.remaining()>2):return
        if active and s.get("break_end",now)>now+2:return
        if not active and not s.get("deadline") and not (s.get("manual") or s.get("call")):return
        if s.get("break_issue"):return
        s.pop("break_owner",None)
        s.pop("extra_active",None)
        s.pop("break_end",None)
        s["break_finished"]=True
        if s.get("manual") or s.get("call"):
            s["left"]=0
            return
        if queued:due(r)
        elif active:
            r.arm(0)
            r.poll_at=now
            # A Bancho receipt and local expiry must run the same final ready check.
            if s["phase"] in ("draft","ready"):r.expire()
    elif active and msg.rstrip(".!") in ("Aborted the countdown","Countdown aborted","Aborted the timer"):
        s["break_issue"]="暂停已中断 / Timeout interrupted"

def restore(r):
    s=r.s
    if r.q or s.get("manual") or s.get("call") or s["phase"] not in ("ready","draft"):return
    if s.get("break_issue") or s.get("break_pending"):return
    if not (s.get("extra_active") or s.get("extra_time")):return
    remaining=max(0,s.get("room_view",{}).get("until",0)-r.clock())
    if remaining:
        r.arm(remaining)
        return
    if s.get("break_finished") and not s.get("extra_active"):
        s.pop("break_finished",None)
        due(r)
    elif s.get("extra_active") and s.get("break_end",0)<=r.clock():
        s.pop("break_owner",None)
        s.pop("extra_active",None)
        if not due(r):r.arm(.1)
    elif not s.get("deadline"):due(r)
