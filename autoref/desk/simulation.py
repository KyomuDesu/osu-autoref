from autoref.match.referee import norm, LONG, OTHER
class Simulation:
    def demo(self):
        if not self.ref or self.session!="demo" or self.ref.s.get("manual") or not self.online:
            return
        r=self.ref
        s=r.s
        p=s["phase"]
        def chat(name,msg):
            self.note(name,msg)
            if name=="BanchoBot":
                r.system(msg)
            else:
                r.player(name,msg)
        def bot(msg):
            chat("BanchoBot",msg)
        if p=="lobby":
            rows={}
            used=set(sum(r.teams.values(),[]))
            number=900000000
            for t,ids in r.teams.items():
                for j,entry_id in enumerate(ids[:r.c["size"]]):
                    if isinstance(entry_id,str):
                        while number in used:
                            number+=1
                        uid,name=number,entry_id
                        used.add(uid)
                    else:
                        uid,name=entry_id,t+str(j or "")
                        while norm(name) in rows or any(isinstance(x,str) and norm(x)==norm(name) for x in used):
                            name+="_"
                    rows[norm(name)]=dict(uid=uid,display=name,slot=len(rows)+1,team=t if not r.q and r.c.get('team_mode',2)==2 else None)
            r.verify(dict(purpose="begin",rows=rows))
        elif p=="roll":
            for t,n in zip(OTHER,[83,44]):
                captain=r.display[str(r.teams[t][0])]
                chat(captain,"!roll")
                bot(f"{captain} rolls {n} point(s)")
        elif p=="choice":
            if s.get("paired_order"):
                chat(r.display[str(r.teams[s["paired_order"]][0])],"pick first")
                return
            if s.get("choose_right"): chat(r.display[str(r.teams[s["choose_right"]][0])],"pick")
            for act,t in s["deciders"].items():
                chat(r.display[str(r.teams[t][0])],act+" first")
        elif p=="draft":
            k=r.legal()[0]
            chat(r.display[str(r.teams[s["turn"]][0])],k)
        elif p=="ready":
            bot("All players are ready")
            bot("Room name: Demo")
            bot("Beatmap: https://osu.ppy.sh/b/"+r.pool[s["key"]]+" Demo")
            bot("Team mode: "+("HeadToHead" if r.q or r.c.get("team_mode")==0 else "TeamVs")+", Win condition: "+["Score","Accuracy","Combo","ScoreV2"][r.c.get("score",3)])
            bot("Active mods: "+", ".join(k for k,v in LONG.items() if v in r.mods()))
            solo=s["makeup"]
            bot("Players: "+str(len(r.targets()) if r.q and hasattr(r,"targets") else 1 if solo else r.c["size"]*len(r.teams)))
            i=0
            for t,ids in r.teams.items():
                for j,uid in enumerate(r.targets() if r.q and hasattr(r,"targets") else [solo["uid"]] if solo else ids[:r.c["size"]]):
                    i+=1
                    extra=""
                    if "Freemod" in r.mods():
                        if s["key"].startswith("FM") and r.opt["fm_quota"]:
                            extra=" / Hidden" if j==0 else " / HardRock"
                        elif j==min(1,r.c["size"]-1) and r.opt["allow_ez"]:
                            extra=" / Easy"
                    meta="" if r.q else " [Team "+t.title()+extra+"]"
                    name=r.display[str(uid)]
                    bot(f"Slot {i} Ready https://osu.ppy.sh/u/{uid} {name}{meta}")
        elif p=="starting":
            bot("The match has started!")
            win="blue" if len(s["results"])%2 else "red"
            for n in s["lineup"]:
                member=s["lineup"][n]
                shown=member.get("display",n)
                if getattr(r,"mock_dc",False):
                    r.mock_dc=False
                    bot(f"{shown} left the game.")
                    continue
                score=900000 if member.get("team")==win else 620000
                bot(f"{shown} finished playing (Score: {score}, PASSED).")
            bot("The match has finished!")
        elif p=="settle":
            r.expire()
