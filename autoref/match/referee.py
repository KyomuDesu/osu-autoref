import json
import time
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from autoref.match.players import norm,invite,resolve,parse_one,unique,factor_key,multiplier_map,label

MODS = dict(NM="", HD="HD", HR="HR", DT="DT", FM="Freemod", TB="Freemod")
LONG = dict(nofail="NF", hidden="HD", hardrock="HR", doubletime="DT", freemod="Freemod")
OTHER = {"red": "blue", "blue": "red"}


def side(t):
    return {"red":"Red","blue":"Blue","players":"players","extension":"system","tech":"referee","ref":"referee","TB":"both teams"}.get(t,str(t))


def verb(action):
    return action


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    path = Path(path)
    c = json.loads(path.read_text(encoding="utf-8-sig"))
    return validate(c, path.with_name(c["pool"]).read_text(encoding="utf-8-sig"))


def validate(c, pool_text):
    pool = {}
    group = ""
    for raw in pool_text.splitlines():
        line = raw.partition("#")[0].strip().upper()
        if not line:
            continue
        if re.fullmatch(r"\[(NM|HD|HR|DT|FM|TB)\]", line):
            group = line[1:-1]
            continue
        check(group and re.fullmatch("[1-9][0-9]*", line) and line not in pool.values(),
              "图池分组、ID 或重复项错误 " + line)
        key = group + (str(1 + sum(k.startswith(group) for k in pool)) if group != "TB" else "")
        check(key not in pool, "TB 只能有一张")
        pool[key] = line
    check(pool and re.fullmatch(r"!mp make(?:private)? .+", c["room"]), "检查房名或图池")
    for line in [c["room"], *c["rules"]]:
        check(not re.search(r"[\r\n\x00]", line) and len(line.encode()) <= 350, "公告或房名过长或含换行")
    check(all(not x.lstrip().startswith(("!", "/")) and x.strip() for x in c["rules"]), "rules 仅填文字")
    teams = c["teams"]
    size = c["size"]
    check(type(size) is int and 1 <= size <= 16, "size 应为 1 至 16")
    ids = sum(teams.values(), [])
    unique(ids)
    check(all(parse_one(label(i))==i for i in ids)
          and ((set(teams)=={"players"} and (bool(ids) or c.get("walkins"))) or all(len(t) >= size for t in teams.values())), "参赛名单无效或人数不足")
    if set(teams) == {"players"}:
        check(not any(k=="TB" or k.startswith("FM") and not c.get("qual_fm") for k in pool)
              and type(c["passes"]) is int and c["passes"] >= 1, "资格赛分组或轮数错误")
    else:
        check(set(teams) == set(OTHER) and size <= 8 and c["invite"] in ("all", "captains"), "检查队伍和邀请设置")
        check(c["order"] in ("choice", "high", "fixed"), "order 无效")
        bo = c["bo"]
        draft = c["draft"].split()
        check(type(bo) is int and bo > 0 and bo % 2 == 1 and "TB" in pool, "需要奇数 BO 和 TB")
        check(all(re.fullmatch("(ban|pick|protect)[AB]", x) for x in draft)
              and sum(x.startswith("pick") for x in draft) == bo-1
              and len(pool) > sum(not x.startswith("protect") for x in draft), "需要 BO-1 次 pick，另备足 ban 和 TB")
    for key in ("draft_seconds", "ready_seconds"):
        check(type(c.get(key, 0)) is int and 0 <= c.get(key, 0) <= 3600, "计时应为 0 至 3600 秒")
    c["multipliers"]=multiplier_map(c["multipliers"],ids)
    for m in [*c["multipliers"].values(), c["ez"]]:
        check(re.fullmatch(r"\d{1,4}(\.\d{1,6})?", str(m)) and Decimal(str(m)) > 0, "倍率应为正数")
    c["maps"] = pool
    return c


class Ref:
    def __init__(self, config, send, state=None):
        self.c, self.send = config, send
        self.q = "players" in config["teams"]
        self.pool = config["maps"]
        self.teams = config["teams"]
        self.s = state or dict(phase="lobby", step=0, used=[], results=[], wins={"red":0,"blue":0},
                               rolls={}, first={}, log=[], channel=None, key=None)
        self.names = {}
        self.bound=self.s.setdefault("bindings",{})
        self.display=self.s.setdefault("display_names",{})
        self.teams=resolve(self.c["teams"],self.bound)
        self.pending = set()
        # Bancho echoes a value, but not the requested upper bound.
        self.roll_wait = {}
        self.clock = time.monotonic
        self.snapshot = None

    def setup(self):
        self.send(f"!mp set {self.c.get('team_mode',0 if self.q else 2)} {self.c.get('score',3)} 16")
        for team in self.teams.values():
            for uid in (team[:1] if self.c.get("invite") == "captains" else team):
                self.send(invite(uid))

    def timer(self, key):
        if self.c[key]:
            self.send(f"!mp timer {self.c[key]}")

    def begin(self):
        if self.s["phase"] != "lobby":
            return
        if self.q:
            self.advance()
        elif self.c["order"] == "fixed":
            self.s["first"] = {"ban":self.c.get("ban_first","red"), "pick":self.c.get("pick_first","red")}
            self.advance()
        else:
            self.s["phase"] = "roll"
            self.send("Captains, use !roll once each (default 100).")

    def captain(self, nick):
        uid = self.names.get(norm(nick))
        return next((t for t, ids in self.teams.items() if uid == ids[0]), None)

    def player(self, nick, msg):
        t = self.captain(nick)
        if not t and not self.q and self.s["phase"]=="draft" and self.s.get("action") in ("pick","ban") and getattr(self,"opt",{}).get("team_"+self.s["action"]):
            t=next((side for side,ids in self.teams.items() if self.names.get(norm(nick)) in ids),None)
        if not t or self.q:
            return
        s = self.s
        msg = msg.lower()
        if s["phase"] == "roll" and re.match(r"!roll\b",msg) and t not in s["rolls"]:
            now=self.clock()
            valid=bool(re.fullmatch(r"!roll(?:\s+100)?",msg.strip()))
            count,until,was_valid=self.roll_wait.get(t,(0,0,False))
            if now>=until:count=0
            # A single result cannot identify which of two different ranges produced it.
            valid=valid and (not count or was_valid)
            self.roll_wait[t]=(count+1,now+10,valid)
            if valid:
                self.pending.add(t)
            else:
                self.pending.discard(t)
                if hasattr(self,"hint") and (not count or was_valid):
                    from autoref.match.messages import invalid_roll
                    self.hint(invalid_roll(self.label(t),self.c.get("lang")))
        elif s["phase"] == "choice":
            m = re.fullmatch("(pick|ban) (first|second)", msg)
            if m and s["deciders"][m[1]] == t and m[1] not in s["first"]:
                s["first"][m[1]] = t if m[2] == "first" else OTHER[t]
                if len(s["first"]) == 2:
                    self.advance()
        elif s["phase"] == "draft" and t == s["turn"]:
            m = re.fullmatch(r"(ban|pick) ((?:nm|hd|hr|dt|fm)[1-9][0-9]*)", msg)
            if not m or m[1] != s["action"]:
                return
            k = m[2].upper()
            if k not in self.pool or k in s["used"]:
                from autoref.match.messages import draft_rejection
                self.send(draft_rejection(self,k,[key for key in self.pool if key!="TB" and key not in s["used"]]))
                return
            self.commit_draft(k)

    def commit_draft(self, code, *, random_timeout=False):
        s = self.s
        team, action = s["turn"], s["action"]
        s["log"].append([team, action, code])
        s["protected" if action == "protect" else "used"].append(code)
        s["step"] += 1
        if random_timeout:
            from autoref.match.messages import random_draft
            self.send(random_draft(self, team, action, code))
        elif action == "protect":
            self.send(self.label(team)+" · Protect · "+code)
        elif action == "pick":
            self.send(f"{self.c.get('labels',{}).get(team,team)} · Pick · {code}")
        if action == "pick":
            self.select(code)
        else:
            self.advance()

    def cancel_rolls(self):
        self.pending.clear()
        # Drain late echoes without accepting them after a pause or undo.
        for team,(count,until,_) in self.roll_wait.items():
            self.roll_wait[team]=(count,until,False)

    def rolled(self, name, number):
        t=self.captain(name)
        if not t or self.s["phase"]!="roll":return
        count,until,valid=self.roll_wait.pop(t,(0,0,True))
        if count>1:
            self.roll_wait[t]=(count-1,until,False)
        accepted=t in self.pending and valid and (not count or self.clock()<until)
        self.pending.discard(t)
        if not accepted or not 1<=number<=100:return
        self.commit_roll(t,number)

    def commit_roll(self,t,number):
        s=self.s
        if s["phase"]!="roll" or t in s["rolls"]:return
        rolls = s["rolls"]
        rolls[t] = number
        if len(rolls) < 2:
            return
        if rolls["red"] == rolls["blue"]:
            rolls.clear()
            self.cancel_rolls()
            self.send("Tie. Both captains !roll again.")
            return
        high = max(rolls, key=rolls.get)
        policy=self.c.get("roll_policy","split")
        if policy=="paired" and any(k.startswith("ban") for k in self.c["draft"].split()):
            s.update(phase="choice",paired_order=high,deciders={})
            self.prompt_choice()
            return
        if policy=="ref":
            s.update(phase="choice",deciders={},ref_order=True)
            return
        if policy=="choose" and self.c["order"]=="choice" and any(k.startswith("ban") for k in self.c["draft"].split()):
            s.update(phase="choice",choose_right=high,deciders={})
            self.prompt_choice()
            return
        if self.c.get("reverse_roll"): high=OTHER[high]
        s["deciders"] = {"pick":high, "ban":OTHER[high]}
        if policy=="both": s["deciders"]["ban"]=high
        if self.c["order"] == "high":
            s["first"] = s["deciders"].copy()
            self.advance()
        else:
            s["phase"] = "choice"
            from autoref.match.messages import order_prompt
            self.send(order_prompt(self.label(high) if hasattr(self,"label") else side(high),"pick",self.c.get("lang")))

    def prompt_choice(self):
        from autoref.match.messages import order_prompt
        s=self.s
        if high:=s.get("paired_order"):
            self.send(self.label(high)+(" | 选择先 Pick 或先 Ban" if self.c.get("lang")=="zh" else " | Pick first or Ban first")+" | pick first / ban first")
        elif high:=s.get("choose_right"):
            who=self.label(high) if hasattr(self,"label") else side(high)
            self.send(who+(" | 选择决定 Pick 顺序或 Ban 顺序" if self.c.get("lang")=="zh" else " | Pick order / Ban order")+" | pick / ban")
        elif not s.get("ref_order"):
            for action,team in s.get("deciders",{}).items():
                if action not in s["first"]:
                    self.send(order_prompt(self.label(team),action,self.c.get("lang")))
                    break

    def advance(self):
        s = self.s
        if self.q:
            i = len(s["results"])
            if i == len(self.pool)*self.c["passes"]:
                s["phase"] = "done"
                self.send("Qualifiers complete. Thank you!")
            else:
                self.select(list(self.pool)[i % len(self.pool)])
            return
        if max(s["wins"].values()) > self.c["bo"]//2:
            s["phase"] = "done"
            self.victory(max(s["wins"], key=s["wins"].get)) if hasattr(self,"victory") else self.send("GG!")
            return
        draft = self.c["draft"].split()
        if s["step"] == len(draft):
            self.select("TB")
            return
        token = draft[s["step"]]
        action = token[:-1]
        first = s["first"][action]
        turn = first if token[-1] == "A" else OTHER[first]
        s.update(phase="draft", turn=turn, action=action)
        if hasattr(self,"prompt"):
            self.prompt()
            return
        self.send(f"{turn} captain: {action} <code> | " + " ".join(k for k in self.pool if k != "TB" and k not in s["used"]))
        self.timer("draft_seconds")

    def is_tb_show(self,key):
        return not self.q and key=="TB" and bool(self.s.get("tb_show"))

    def mods(self,key=None):
        key=key or self.s["key"]
        if self.is_tb_show(key):return ["Freemod"]
        mod = MODS[key[:2]]
        return (["NF"] if self.c["no_fail"] else []) + ([mod] if mod else [])

    def select(self, k):
        self.s.update(phase="ready", key=k, scores={}, lineup={}, reason="")
        self.snapshot = None
        self.send(f"!mp map {self.pool[k]} {self.c.get('mode',0)}")
        self.send("!mp mods " + (" ".join(self.mods()) or "None"))
        if not self.s.get("makeup"):
            self.send(k + " | Ready up!")
        self.timer("ready_seconds")

    def inspect(self, purpose):
        self.snapshot = dict(purpose=purpose, rows={}, mods=set())
        self.send("!mp settings")

    def settings(self, msg):
        a = self.snapshot
        if not a:
            return
        if msg.startswith("Room name:"):
            a.update(open=True)
        if not a.get("open"):
            return
        if msg.startswith("Beatmap:"):
            m = re.search(r"/(?:b|beatmaps)/(\d+)", msg)
            a["id"] = m[1] if m else ""
        elif msg.startswith("Team mode:"):
            a["mode"] = msg.replace(" ", "").lower()
        elif msg.startswith("Active mods:"):
            a["mods"] = {LONG.get(x, x) for x in re.findall("[a-z]+", msg[12:].lower()) if x != "none"}
        elif msg.startswith("Players: ") and msg[9:].isdigit():
            a["count"] = int(msg[9:])
        elif m := re.fullmatch(r"Slot +\d+ +(Not Ready|Ready|No Map|Playing|Finished|Complete) +https://osu\.ppy\.sh/(?:u|users)/(\d+) +(.+)", msg):
            name, meta = m[3].strip(), ""
            tag = re.search(r" +\[(?=Team |Host|Easy|NoFail|Hidden|HardRock|Hard Rock|DoubleTime|HalfTime|Nightcore|Flashlight|SuddenDeath|Perfect|SpunOut|Relax|RX|Autopilot|AP|EZ|HD|HR|DT|FL|HT|NF|NC|SD|SO|PF)(.+)\]$", name, re.I)
            if tag:
                name, meta = name[:tag.start()], re.sub(r"Hard Rock","HardRock",tag[1],flags=re.I)
            team = re.search(r"Team (Red|Blue)", meta)
            a["rows"][norm(name)] = dict(status=m[1],slot=int(msg.split()[1]), uid=int(m[2]), display=name.strip(), ready=m[1]=="Ready", missing=m[1]=="No Map",
                                         team=team[1].lower() if team else None,
                                         ez=bool(re.search(r"\b(Easy|EZ|EZHD|HDEZ)\b", meta, re.I)), metadata=meta)
        if len(a["rows"]) == a.get("count"):
            self.snapshot = None
            if a["purpose"]=="finish_watch":self.finish_watch.receive(self,a)
            else:self.verify(a)

    def differences(self,a,key=None):
        key=key or self.s["key"]
        zh=self.c.get("lang")=="zh"
        mode="headtohead" if self.q or self.c.get("team_mode")==0 else "teamvs"
        score=["score","accuracy","combo","scorev2"][self.c.get("score",3)]
        rule=f"teammode:{mode},wincondition:{score}"
        mod=MODS[key[:2]]
        expected=set(self.mods(key))
        actual=set(a.get("mods",()))
        errors=[]
        unknown="未确认" if zh else "unknown"
        def detail(label,want,got):
            errors.append(f"{label} · {want} / "+("实际 " if zh else "actual ")+str(got or unknown))
        if a.get("id")!=self.pool[key]:detail(key,self.pool[key],a.get("id"))
        if rule!=a.get("mode"):detail("Mode",rule,a.get("mode"))
        if self.is_tb_show(key):
            if "Freemod" not in actual:detail("Mods","Freemod"," ".join(sorted(actual)))
            return errors
        if mod=="Freemod" and "NF" in expected and "NF" not in actual and "Freemod" in actual:
            rows=a["rows"]
            if not rows:detail("NF","NoFail",None)
            for name,row in rows.items():
                meta=row.get("metadata","")
                if not re.search(r"\b(?:nofail|nf)\b",meta,re.I):
                    detail(row.get("display",name),"NF",meta)
            expected.discard("NF")
        if actual!=expected:detail("Mods"," ".join(sorted(expected)) or "None"," ".join(sorted(actual)) or "None")
        return errors

    def verify(self, a):
        rows = a["rows"]
        self.names = {n:r["uid"] for n,r in rows.items()}
        if a["purpose"] == "begin":
            if not self.q and self.c["order"] != "fixed" and any(t[0] not in self.names.values() for t in self.teams.values()):
                self.send("Both captains must join before the roll.")
                return
            self.begin()
            return
        if a["purpose"] != "start" or self.s["phase"] != "ready":
            return
        errors=self.differences(a)
        if errors:
            self.s["check_error"]=" · ".join(errors)
            return
        expected=1 if self.q and self.s.get("makeup") else self.c["size"]
        if self.q and hasattr(self,"eligible"):
            if not self.eligible(rows,a.get("short_start")):return
            expected=len(rows)
        elif self.q and not self.s.get("makeup"):
            minimum=self.s.get("qual_min",expected)
            if 1<=len(rows)<=16 and (a.get("short_start") or minimum<=len(rows)):
                expected=len(rows)
        for t, ids in self.teams.items():
            valid = {r["uid"] for r in rows.values() if r["uid"] in ids and (self.q or r["team"] == t)}
            if len(valid) != expected:
                self.send(f"Check lineup and colour: {t}")
                return
        if len(rows) != len(self.teams)*expected or not all(r["ready"] for r in rows.values()):
            self.send("Waiting for the correct lineup to ready up.")
            return
        if self.q and not self.s.get("makeup") and a.get("short_start"):
            self.s["qual_min"]=len(rows)
        self.s.update(phase="starting", lineup=rows)
        self.send("!mp start 5")

    def review(self, reason):
        self.s.update(phase="review", reason=reason)
        if self.q:self.send("Referee review: " + (reason if reason.isascii() else "Please check the referee console."))

    def system(self, msg):
        s = self.s
        p = s["phase"]
        self.settings(msg)
        if m := re.fullmatch(r"(.+) rolls (\d+) point\(s\)\.?", msg):
            self.rolled(m[1], int(m[2]))
        elif msg.rstrip("!.") == "All players are ready" and p == "ready":
            self.inspect("start")
        elif msg == "The match has started!" and p == "starting":
            s["phase"] = "playing"
        elif msg in ("Aborted the match", "Aborted the match start timer") and p in ("starting","playing"):
            self.review("Aborted")
        elif p == "playing" and (m := re.fullmatch(r"(.+) finished playing \(Score: ([\d,]+), (?:PASSED|FAILED)\)\.", msg)):
            n = norm(m[1])
            if n not in s["lineup"] or n in s["scores"]:
                self.review("Unexpected or duplicate player")
            else:
                s["scores"][n] = int(m[2].replace(",", ""))
        elif p == "playing" and msg == "The match has finished!":
            self.finish()
        elif msg.rstrip(".!") == "Countdown finished" and p in ("draft","ready"):
            self.send("Time expired. Referee, please check.")
        elif p in ("starting","playing") and re.search(r"left the game\.?$|changed to (Red|Blue)$|^Changed beatmap|^Changed match mods", msg):
            self.review("Room changed during round")

    def score_details(self):
        s = self.s
        totals = dict.fromkeys(self.teams, 0)
        details = []
        for n, row in s["lineup"].items():
            if n not in s["scores"]:
                continue
            uid = row["uid"]
            team = next(t for t, ids in self.teams.items() if uid in ids)
            original=self.c["teams"][team][self.teams[team].index(uid)]
            factor = Decimal(str(self.c["multipliers"].get(factor_key(original), 1)))
            if row["ez"] and (s["key"].startswith("FM") or s["key"]=="TB" and self.c.get("tb_weight")):
                if self.c.get("ezhd") and re.search(r"\b(?:hidden|hd|ezhd|hdez)\b",row.get("metadata",""),re.I):
                    factor *= Decimal(str(self.c.get("map_ezhd",{}).get(self.pool[s["key"]]) or self.c["ezhd"]))
                else:factor *= Decimal(str(self.c.get("map_ez",{}).get(self.pool[s["key"]]) or self.c.get("options",{}).get(s["key"][:2].lower()+"_ez") or self.c["ez"]))
            raw = s["scores"][n]
            value = int((raw*factor).to_integral_value(rounding=ROUND_HALF_UP))
            totals[team] += value
            details.append(dict(name=row.get("display") or self.display.get(str(uid),n), team=team, uid=uid, ez=row["ez"], raw=raw, factor=str(factor), value=value))
        return totals,details

    def finish(self):
        s=self.s
        if not s["lineup"] or s["lineup"].keys() != s["scores"].keys():
            self.review("Missing scores")
            return
        totals,details=self.score_details()
        if s.get("tb_show"):
            self.end_show(totals,details)
            return
        if not self.q:
            if hasattr(self,"announce_scores") and not s.get("manual") and not s.get("call"):
                self.announce_scores(totals,details)
            if totals["red"] == totals["blue"]:
                if hasattr(self,"replay"):
                    self.replay("Tie")
                    return
                self.review("Tie")
                return
            s["wins"][max(totals, key=totals.get)] += 1

        s["results"].append(dict(key=s["key"], id=self.pool[s["key"]], totals=totals, players=details))
        self.advance()
