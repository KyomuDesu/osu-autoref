import re
ZH={
"Check lineup and colour: players":"上场人数与名单不符，请裁判核对。",
"Paused by referee.":"裁判已暂停比赛。",
"Paused by both teams.":"经双方同意，比赛暂停。",

"Use !ref for referee help.":"如需裁判协助，请输入 !ref。",
"Need a break? Type !timeout. Use !ref for referee help.":"申请暂停请输入 !timeout，呼叫裁判请输入 !ref。",
"Referee called. Automation on hold. Finish any active play.":"已通知裁判。本局如已开始，请继续比赛。",
"Resumed.":"比赛继续。",
"Timeout unavailable.":"暂停次数用尽。",
"Timeouts do not extend check-in. Use !ref for assistance.":"暂停不延长签到时间。如需裁判协助，请输入 !ref。",
"Other captain: !timeout to agree":"请另一方队长发送 !timeout 确认。",
"Captains, use !roll once each (default 100).":"请双方队长输入 !roll 决定顺序。",
"Tie. Both captains !roll again.":"双方点数相同，请两位队长重新输入 !roll。",
"Wait for pick order first.":"请先确定选图顺序。",
"Qualifiers complete. Thank you!":"资格赛结束，辛苦大家了！",
"Waiting for full roster and Ready. Use !timeout for a break or !ref for help.":"请尚未入场的选手尽快入场并准备。",
"Time. Please ready up.":"准备时间已到，请各位选手准备。",
"Time. Checking roster.":"准备时间已到，正在核对上场名单。",
"Waiting for the correct lineup to ready up.":"请各位上场选手就位并准备。",
"Check beatmap, mods and ScoreV2. Ref: reload settings.":"请裁判核对谱面、Mod 和计分方式。",
"Disconnect recorded. Please finish this map. Missing scores will be checked after play.":"有选手掉线，请其余选手继续比赛。赛后将核对成绩。",
"Disconnect recorded. Keep score evidence.":"有选手掉线，请保留本局成绩截图。",
"Make-up time expired. Waiting for the referee. Nobody will be kicked.":"补图准备时间已到，请等待裁判处理。",
"EZ not allowed. Please change mods.":"本场禁用 EZ，请更换 Mod。",
"An absent player is in the room. Please contact the referee.":"房间内有未列入本场名单的选手，请裁判核对。",
}
def translate(m,r):
    if m.startswith("red:") or m.startswith("blue:"):
        for t in ("red","blue"): m=m.replace(t+":",r.label(t)+":")
    if r.c["lang"]!="zh": return m
    if m in ZH: return ZH[m]
    for pat,rep in [
      (r"(.+) \| Ready up!",r"\1｜请各位选手准备。"),
      (r"(.+): pick first / pick second\. (.+): ban first / ban second\.",r"\1 先决定选图顺序，\2 再决定禁图顺序。请输入 first 或 second。"),
      (r"(.+): ban first / ban second",r"\1 请选择禁图顺序，请输入 first 或 second。"),
      (r"Paused by referee for (\d+)s\.",r"裁判已暂停比赛，暂停时间为 \1 秒。"),
      (r"Paused by (.+?) for (\d+)s\.",r"\1 已申请暂停，暂停时间为 \2 秒。"),
      (r"Paused by (.+)\.",r"\1 已暂停比赛。"),
      (r"Time! (\d+)s grace\.",r"时间到，另有 \1 秒宽限。"),
      (r"DC: !rematch within (\d+)s",r"掉线方可在 \1 秒内发 !rematch 申请重赛。"),
      (r"Referee review: .*",r"需要裁判核实，请稍候。"),
      (r"(.+) make-up after the pool: (.+)\. Other scores are locked\.",r"\2 将在常规图结束后补打 \1，其他成绩已锁定。"),
      (r"Make-up: (.+) on (.+)\. Everyone else, please leave within (\d+)s\.",r"\1 补打 \2，请其余选手在 \3 秒内退出房间。"),
      (r"(.+), please join and ready up for (.+) within (\d+)s\.",r"\1 请在 \3 秒内进入房间，准备补打 \2。"),
      (r"Make-up recorded: (.+) on (.+)\.",r"\1 的 \2 补图成绩已记录。"),
      (r"(.+): (\d+) minutes late. Please join now\.",r"\1 已迟到 \2 分钟，请尽快入房。"),
      (r"Scheduled start reached. Still waiting for: (.*)",r"已到开赛时间，请以下选手或队伍尽快入场：\1。"),
      (r"(.+) loses one ban for being (\d+) minutes late\.",r"\1 迟到 \2 分钟，扣一次禁图。"),
      (r"(.+) skips this ban due to late arrival\.",r"\1 迟到，本次禁图跳过。"),
      (r"Check lineup and colour: (.+)",r"请核对 \1 的上场名单和队色。"),
      (r".* \| Replay (.+)",r"本局将重新进行，谱面为 \1。")]:
        if re.fullmatch(pat,m): return re.sub(pat,rep,m)
    if m.startswith("Start: "):
        for a,b in zip(["Start: ","warning","loss of one ban","forfeit","mark absent","referee review"],["开赛 ","提醒","扣一次禁图","判负","记缺席","呼叫裁判"]): m=m.replace(a,b)
    return m.replace(" · Protect · "," · 保图 · ").replace(" · Ban · "," · 禁图 · ").replace(" · Pick · "," · 选图 · ")



def public_text(m,r):
    zh=r.c.get("lang")=="zh"
    if zh:
        m={
            "Timeout unavailable.":ZH["Timeout unavailable."],
            "TB | Timeouts disabled.":"TB | 不允许暂停。",
            "Resumed.":"比赛继续。",
            "Both captains must join before the roll.":"请双方队长入场后再掷点。",
            "Qualifiers complete. Thank you!":"资格赛已结束，感谢参与！",
            "Waiting for full roster and Ready. Use !timeout for a break or !ref for help.":"请等待选手到齐并准备。输入 !timeout 申请暂停，输入 !ref 呼叫裁判。",
            "Make-up time expired. Waiting for the referee. Nobody will be kicked.":"补图等待时间已到，请等待裁判处理。",
            "An absent player is in the room. Please contact the referee.":"标记为缺席的选手已入场，请联系裁判。",
        }.get(m,m)
    if m.startswith("[AutoRef] "):return m
    if m.startswith("Referee review:"):m="请裁判核对比赛情况。" if zh else "Referee review requested."
    elif " | Replay " in m:m=("重新打 " if zh else "Replay: ")+m.split(" | Replay ")[-1]
    elif m=="Use !ref for referee help.":m="输入 !ref 呼叫裁判。" if r.c.get("lang")=="zh" else m
    elif m=="Paused by system.":m="比赛暂停。" if zh else "Match paused."
    elif m=="Time expired. Referee, please check.":m="倒计时结束。" if zh else "Time expired."
    elif m=="Disconnect recorded. Keep score evidence.":m="有选手掉线，请保留本局成绩截图。" if r.c["lang"]=="zh" else "A player disconnected. Please take a screenshot of your score."
    elif m=="Check beatmap, mods and ScoreV2. Ref: reload settings.":m="请裁判核对谱面、Mod 和计分方式。" if r.c["lang"]=="zh" else "Referee, please check the map, mods and scoring mode."
    elif not zh and " · Skip " in m:m=m.rsplit(" · Skip ",1)[0]+" | "+m.rsplit(" · Skip ",1)[1].title()+" skipped."
    elif m=="Referee called. Automation on hold. Finish any active play.":
        m="已请求裁判协助。如本局已开始，请继续比赛。" if r.c["lang"]=="zh" else "A referee has been notified. If the map has started, please finish it."
    elif m=="Need a break? Type !timeout. Use !ref for referee help.":m="输入 !timeout 申请暂停，申请人或裁判可用 !unpause 提前结束。输入 !ref 呼叫裁判。" if r.c.get("lang")=="zh" else "Use !timeout for a break. The requester or a referee can end it with !unpause. Use !ref for help."
    elif m=="Captains, use !roll once each (default 100).":
        solo=r.c.get("size")==1
        m=("请双方输入 !roll。" if solo else "请双方队长输入 !roll。") if zh else ("Please use !roll." if solo else "Captains, please use !roll.")
    elif m=="Tie. Both captains !roll again.":m="双方点数相同，请重新输入 !roll。" if zh else "It's a tie. Please use !roll again."
    elif m=="Waiting for the correct lineup to ready up.":return ""
    elif m.startswith("Check lineup and colour: "):m=r.label(m.split(": ")[1])+(" | 请查看队列和队伍颜色。" if zh else " | Please check your lineup and team colours.")
    elif m in ("Paused by referee.","Paused by tech."):m="裁判实施技术暂停。" if zh else "Referee pause."
    elif zh and m.startswith("Paused by system for "):m="比赛暂停 "+m.split()[-1][:-2]+" 秒。"
    elif zh and m.startswith("Paused by "):m=translate(m,r)
    elif zh and m.startswith("DC: !rematch within"):m="选手掉线，请在 "+m.split()[-1][:-1]+" 秒内输入 !rematch 申请重赛。"
    elif zh and m.startswith("Auto Roll · "):m=m.replace("Auto Roll · ","自动掷点 · ",1)
    elif zh and " · Skip " in m:
        name,action=m.rsplit(" · Skip ",1)
        m=f"{name} | 跳过 {action.title()}"
    elif m.startswith("Start: "):
        if r.c["lang"]=="zh":
            for a,b in [("Start: ","开赛时间："),("loss of one ban and one protect","各扣一次 Ban 和 Protect"),("loss of one protect","扣一次 Protect"),("loss of one ban","扣一次 Ban"),("warning","警告"),("mark absent","标注为缺席"),("forfeit","判负"),("referee review","裁判介入")]:m=m.replace(a,b)
    elif m.startswith(("Scheduled start reached.", "Timeouts do not", "Referee called.","Check beatmap,", "Disconnect recorded.","Time expired.")) or "minutes late. Please join" in m:
        m=translate(m,r)
    elif " · Pick · " in m:return ""
    elif m.endswith(" | Ready up!"):m=ready_text(m.split(" | ")[0],r)
    return "[AutoRef] "+m

def corrected_action(r,action,team,code):
    skip="跳过" if r.c.get("lang")=="zh" else "Skip"
    return f"{action.title()} | {r.label(team)}: {code or skip}"

def corrected_winner(r,key,team):
    winner=r.label(team)
    result=f"本图 {winner} 获胜" if r.c.get("lang")=="zh" else f"Map Won by {winner}"
    return f"{key} | {result}"

def invalid_roll(name,lang):
    return name+(" | 请输入 !roll 或 !roll 100" if lang=="zh" else " | Please use !roll or !roll 100.")

_MOD_NAMES={
    alias.lower():name
    for name,aliases in (
        ("Easy","EZ"),("Flashlight","FL"),("Relax","RX RL"),("Sudden Death","SD"),
        ("Perfect","PF"),("Double Time","DT"),("Half Time","HT"),("Nightcore","NC"),
        ("Autopilot","AP"),("Spun Out","SO"),("Auto","AT Autoplay"),("Cinema","CN CM"),
        ("ScoreV2","V2 SV2"),("Touch Device","TD"),("Mirror","MR"),("Random","RD"),
        ("Fade In","FI"),("Target Practice","TP"),("No Fail","NF"),("Hard Rock","HR"),
        ("Hidden","HD")
    )
    for alias in [name.replace(" ",""),*aliases.split()]
}

def mod_warning(who,reason,lang):
    names=[_MOD_NAMES.get(key,key.title()) for key in reason.lower().split("/")]
    if lang=="zh":
        return f"{who} | 不允许开启 {', '.join(names)}，请更换 Mod。"
    mods=", ".join(names[:-1])+" and "+names[-1] if len(names)>1 else names[0]
    verb="are" if len(names)>1 else "is"
    return f"{who} | {mods} {verb} not allowed. Please change mods."

def ready_text(key,r):
    return key+(" | 请各位选手准备。" if r.c.get("lang")=="zh" else " | Ready up")

def order_prompt(name,action,lang="en"):
    title=action.title()
    instruction=f"请选择 {title} 顺序" if lang=="zh" else f"{title} order"
    return f"{name} | {instruction} | first / second"

def available_maps(r,options):
    action=r.s["action"].title()
    prefix=f"可 {action} 的图: " if r.c.get("lang")=="zh" else "Available maps: "
    codes=[]
    length=len(prefix.encode())
    for code in options:
        if codes and length+len(code)>315:
            yield prefix+",".join(codes)
            codes=[]
            length=len(prefix.encode())
        length+=len(code)+1
        codes.append(code.lower())
    if codes:yield prefix+",".join(codes)

def bp_intro(r):
    """Describe the same action sequence and rights that the engine executes."""
    c=r.c
    zh=c.get("lang")=="zh"
    draft=c["draft"].split()
    actions={token[:-1] for token in draft}
    ban="ban" in actions
    policy=c.get("roll_policy","split")
    high,low=("高点","低点") if zh else ("The higher roll","The lower roll")
    if c.get("reverse_roll"):high,low=low,high
    if c["order"]=="fixed":
        pick=r.label(c.get("pick_first","red"))
        other=r.label(c.get("ban_first","red"))
        rule=(f"{pick} 先 Pick" if zh else f"{pick} picks first")
        if ban:rule+=f"，{other} 先 Ban" if zh else f", and {other} bans first"
    elif c["order"]=="high":
        other=high if policy=="both" else low
        rule=f"{high}先 Pick" if zh else f"{high} picks first"
        if ban:rule+=f"，{other}先 Ban" if zh else f", and {other.lower()} bans first"
    elif policy=="paired" and ban:
        rule="高点选择先 Pick 后 Ban，或先 Ban 后 Pick" if zh else "Roll winner chooses first Pick or first Ban. The other team goes first in the remaining action."
    elif policy=="ref":
        rule="Roll 后由裁判录入先手" if zh else "The referee will confirm the order after both rolls."
    elif not ban:
        rule=f"{high}决定 Pick 顺序" if zh else f"{high} sets the Pick order"
    elif policy=="choose":
        rule="高点先选 Pick 顺序或 Ban 顺序，另一方决定剩下的一项" if zh else "The roll winner chooses which order to set, Pick or Ban. The other team sets the remaining order."
    elif policy=="both":
        rule=f"{high}先决定 Pick 顺序，再决定 Ban 顺序" if zh else f"{high} sets the Pick order, then the Ban order."
    else:
        rule=f"{high}先决定 Pick 顺序，{low}再决定 Ban 顺序" if zh else f"{high} sets the Pick order first. {low} then sets the Ban order."
    if "protect" in actions:
        src=c.get("protect_first","pick")
        if src=="private":rule+="。Protect 请私发裁判" if zh else " | Please send protects privately to the referee."
        elif src=="ban" and not ban:
            src=other if c["order"] in ("fixed","high") else high if policy=="both" else low
            rule+=f"。{src}先 Protect" if zh else f" | {src} protects first"
        elif src in ("pick","ban"):
            rule+=f"。Protect 由先 {src.title()} 的一方开始" if zh else f" | The team that {src}s first also protects first"
        else:
            rule+=f"。{r.label(src)} 先 Protect" if zh else f" | {r.label(src)} protects first"
    yield ("BP 规则 | " if zh else "BP Rules | ")+rule
    sequences={}
    for token in draft:
        action=token[:-1]
        if action=="protect" and c.get("protect_first")=="private":continue
        if action in ("protect","ban"):
            sequences[action]=sequences.get(action,"")+token[-1]
    if sequences:
        yield " · ".join(f"{action.title()} {seq}" for action,seq in sequences.items())
    limits=[]
    for action,key,nmkey in (("ban","ban_limit","nm_ban"),("pick","pick_limit","nm_limit")):
        limit,nm=r.opt[key],r.opt[nmkey]
        if action not in actions or not (limit or nm):continue
        verb=("累计" if action=="ban" else "连续") if zh else ("total" if action=="ban" else "in a row")
        count=str(limit) if limit else ("不限" if zh else "unlimited")
        text=f"{action.title()} {verb} {count}" if zh else f"{action.title()} {count} {verb}"
        if nm!=limit:
            text+=" (NM "+(str(nm) if nm else ("不限" if zh else "exempt"))+")"
        limits.append(text)
    if limits:yield ("每队同 Mod 上限 | " if zh else "Per team and mod | ")+" · ".join(limits)

def draft_conflict(r,code):
    action=r.s["action"]
    command=f"{action} {code.lower()}"
    if r.c.get("lang")=="zh":
        return f"当前轮到 {action.title()}。如需 {action.title()} {code}，请发送 {command}。"
    return f"It's your turn to {action}. To {action} {code}, please type {command}."

def draft_rejection(r,code,options):
    action=r.s["action"]
    if r.c.get("lang")=="zh":
        text=f"当前无法 {action.title()} {code}。"
    else:
        text=f"You can't {action} {code} right now."
    return text+" | "+next(available_maps(r,options)) if options else text

def random_draft(r,team,action,code):
    name=r.label(team)
    if r.c.get("lang")=="zh":
        return f"{name} 的 {action.title()} 时间已到，系统随机选择了 {code}。"
    return f"{name} ran out of time. Random {action.title()}: {code}."

def draft_transfer(r,previous):
    action=r.s["action"].title()
    before,after=r.label(previous),r.label(r.s["turn"])
    if r.c.get("lang")=="zh":
        return f"由于 {before} 超时，本次 {action} 改由 {after} 完成。"
    return f"{before} ran out of time. It's now {after}'s turn to {action}."

def fm_notice(r,key):
    if not key.startswith("FM"):return []
    c,o=r.c,r.opt
    zh=c.get("lang")=="zh"
    beat=r.pool[key]
    ez=c.get("map_ez",{}).get(beat) or o.get("fm_ez") or c["ez"]
    hd=(c.get("map_ezhd",{}).get(beat) or c.get("ezhd")) if c.get("ezhd") else ez
    easy=o.get("allow_ez",True)
    allowed=("允许的 Mod：HD, HR, HDHR" if zh else "Allowed: HD, HR, HDHR")
    if easy:allowed+=f", EZ ({ez}×), EZHD ({hd}×)"
    if r.q:rule="资格赛不限制队伍 Mod 位。" if zh else "No team mod quota in qualifiers."
    elif c["size"]==1:rule="至少选择一种允许的 Mod。" if zh else "Choose at least one allowed mod."
    else:
        hr="HR/HDHR" if o.get("combo_as_hr",True) else "HR"
        hidden="HD"
        if easy and o.get("ez_as_hd"):hidden+="/EZ" if o.get("ezhd_two") else "/EZ/EZHD"
        n=o.get("fm_min",2)
        rule=(f"每队至少 {n} 个 Mod，须有 1 个 {hr} 和 1 个 {hidden}。" if zh else f"At least {n} mods per team, including 1 {hr} and 1 {hidden}.")
        if not o.get("combo_as_hr",True):rule+="HDHR 不计 HR。" if zh else " HDHR does not fill HR."
        if easy and o.get("ezhd_two"):rule+="EZHD 计两个 Mod，不计 HD。" if zh else " EZHD counts twice, not as HD."
    if easy and float(ez)==float(hd):rule+="EZ 与 EZHD 倍率相同。" if zh else " EZ and EZHD use the same multiplier."
    return ["[AutoRef] "+m for m in ("FM Mod 规则:" if zh else "FM Mod Rule:",allowed,rule)]
