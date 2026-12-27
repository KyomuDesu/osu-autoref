import re
ZH={
"Use !ref for referee help.":"遇到问题请发 !ref 呼叫裁判。",
"Need a break? Type !timeout. Use !ref for referee help.":"需要暂停请发 !timeout，有问题请发 !ref 找裁判。",
"Referee called. Automation on hold. Finish any active play.":"已呼叫裁判，自动流程暂停。正在打的图请继续打完。",
"Resumed.":"继续比赛。",
"Timeout unavailable.":"当前无法再申请暂停。",
"Timeouts do not extend check-in. Use !ref for assistance.":"签到时间不能用暂停延长，有问题请发 !ref。",
"Other captain: !timeout to agree":"请另一方队长发送 !timeout 确认。",
"Captains, use !roll once each (default 100).":"请双方队长各发一次 !roll，不用加数字。",
"Tie. Both captains !roll again.":"平点，请双方队长重新 !roll。",
"Wait for pick order first.":"请先确定选图顺序。",
"Qualifiers complete. Thank you!":"资格赛结束，辛苦大家了！",
"Waiting for full roster and Ready. Use !timeout for a break or !ref for help.":"请等人齐后准备。暂停发 !timeout，找裁判发 !ref。",
"Time. Please ready up.":"时间到，请准备。",
"Time. Checking roster.":"时间到，正在核对名单。",
"Waiting for the correct lineup to ready up.":"请上场选手到齐后点准备。",
"Check beatmap, mods and ScoreV2. Ref: reload settings.":"请裁判核对谱面、Mod 和计分方式。",
"Disconnect recorded. Please finish this map. Missing scores will be checked after play.":"已记录掉线，请继续打完这张图，结算后会核对缺分。",
"Disconnect recorded. Keep score evidence.":"已记录掉线，请保留成绩截图。",
"Make-up time expired. Waiting for the referee. Nobody will be kicked.":"补图等待超时，已请裁判处理。不会自动踢人。",
"EZ not allowed. Please change mods.":"本场禁用 EZ，请更换 Mod。",
"Turn transferred.":"本手交给对方。",
"An absent player is in the room. Please contact the referee.":"房间内有已记缺席的选手，请联系裁判。",
}
def translate(m,r):
    if m.startswith("red:") or m.startswith("blue:"):
        for t in ("red","blue"): m=m.replace(t+":",r.label(t)+":")
    if r.c["lang"]!="zh": return m
    if m in ZH: return ZH[m]
    for pat,rep in [
      (r"(.+) \| Ready up!",r"\1  请点准备。"),
      (r"(.+): pick first / pick second\. (.+): ban first / ban second\.",r"\1 先决定选图顺序，\2 再决定禁图顺序。发 first 或 second。"),
      (r"(.+): ban first / ban second",r"\1 请选择禁图顺序，发 first 或 second。"),
      (r"Paused by (.+?) for (\d+)s\.",r"\1 申请暂停 \2 秒。"),
      (r"Paused by (.+)\.",r"\1 已暂停比赛。"),
      (r"Time! (\d+)s grace\.",r"时间到，另有 \1 秒宽限。"),
      (r"DC: !rematch within (\d+)s",r"掉线方可在 \1 秒内发 !rematch 申请重赛。"),
      (r"Referee review: .*",r"需要裁判核实，请稍候。"),
      (r"Unavailable by draft rules. Legal: (.*)",r"本手不能选这张，可用图号为 \1"),
      (r"(.+) make-up after the pool: (.+)\. Other scores are locked\.",r"\2 将在常规图结束后补打 \1，其他成绩已锁定。"),
      (r"Make-up: (.+) on (.+)\. Everyone else, please leave within (\d+)s\.",r"\1 补打 \2，请其他人在 \3 秒内退出房间。"),
      (r"(.+), please join and ready up for (.+) within (\d+)s\.",r"\1 请在 \3 秒内入房，准备补打 \2。"),
      (r"Make-up recorded: (.+) on (.+)\.",r"\1 的 \2 补图成绩已记录。"),
      (r"(.+): (\d+) minutes late. Please join now\.",r"\1 已迟到 \2 分钟，请尽快入房。"),
      (r"Scheduled start reached. Still waiting for: (.*)",r"已到开赛时间，仍在等 \1。"),
      (r"(.+) loses one ban for being (\d+) minutes late\.",r"\1 迟到 \2 分钟，扣一次禁图。"),
      (r"(.+) skips this ban due to late arrival\.",r"\1 迟到，本次禁图跳过。"),
      (r"Check lineup and colour: (.+)",r"请核对 \1 的上场名单和队色。"),
      (r".* \| Replay (.+)",r"重打 \1。")]:
        if re.fullmatch(pat,m): return re.sub(pat,rep,m)
    if m.startswith("Start: "):
        for a,b in zip(["Start: ","warning","loss of one ban","forfeit","mark absent","referee review"],["开赛 ","提醒","扣一次禁图","判负","记缺席","呼叫裁判"]): m=m.replace(a,b)
    return m.replace(" · Protect · "," · 保图 · ").replace(" · Ban · "," · 禁图 · ").replace(" · Pick · "," · 选图 · ")

