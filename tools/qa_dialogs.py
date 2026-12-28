"""Run with python -m tools.qa_dialogs on Windows. Uses an isolated, offline demo."""
import json,sys,tempfile,time,traceback
from pathlib import Path

import studio,webview

studio.DATA=Path(tempfile.mkdtemp())
studio.vault.read=lambda:None
class Bridge:
    def dispatch(self,op,d):return mgr.dispatch(op,d)
from autoref.desk.rooms import Manager
mgr=Manager(studio.Desk)
page=studio.page().replace("<script>","""<script>
Object.defineProperty(window,'localStorage',{get(){throw Error('Access denied')}})
</script><script>""",1)
w=webview.create_window("QA",html=page,js_api=Bridge(),width=960,height=790,hidden=True)
passed=False
def test():
    global passed
    ev=w.evaluate_js
    def wait_for(expression):
        for _ in range(120):
            if ev('!!('+expression+')'):return
            time.sleep(.05)
        raise RuntimeError(expression)
    try:
        wait_for('document.querySelector("main button")')
        ev("window.errors=[];window.addEventListener('error',e=>errors.push(e.message));zh=true;unlocked=true;go('account')")

        ev("""window.checkBindings=()=>{
         const d=$('dialog')
         if(!d.open)throw Error('Dialog not open')
         const callbacks=()=>Array.from(d.querySelectorAll('*')).flatMap(el=>Array.from(el.attributes).filter(a=>a.name.startsWith('on')).flatMap(a=>Array.from(a.value.matchAll(/handlers\\[(\\d+)\\]/g),m=>handlers[+m[1]])))
         const saved=callbacks()
         draw(true);draw(true)
         if(!d.open||saved.some((fn,i)=>typeof fn!=='function'||fn!==callbacks()[i]))throw Error('Dialog lost callbacks: '+d.innerText)
        }""")
        def cancel(op,selector="dialog footer button"):
            wait_for("!busy&&!$('dialog').open")
            ev(op)
            wait_for("!busy&&$('dialog').open")
            ev("checkBindings()")
            ev(f"$('{selector}').click()")
            wait_for("!busy&&!$('dialog').open")
            print("OK",op[:48],flush=True)

        for confirm in [False,True,False,True]:
            ev("sample();delete p.sample;db.profiles=[copy(p)];changeStage(1);navigate(2)")
            ev("""(()=>{
              const el=Array.from(document.querySelectorAll('main input')).find(e=>e.parentElement.innerText.includes('简称'))
              el.value='GF';el.dispatchEvent(new Event('input',{bubbles:true}))
              if($('.stage-tab.selected button').textContent!=='GF')throw Error('Label lagged')
              el.dispatchEvent(new Event('change',{bubbles:true}))
              $('.stage-tab.selected .delete').click()
            })()""")
            wait_for("!busy&&$('dialog').open")
            time.sleep(.35)
            ev("checkBindings()")
            ev("$('dialog footer button"+(".remove" if confirm else "")+"').click()")
            wait_for("!busy&&!$('dialog').open")
            assert ev("p.stages.some(s=>s.abbr==='GF')")== (not confirm)
            assert ev("db.profiles[0].stages.some(s=>s.abbr==='GF')")== (not confirm)
            ev("db.profiles=[]")
        print("Stage rename + immediate cancel/delete OK",flush=True)
        ev("sample();changeStage(1);navigate(4)")
        for size in (1,4,1,4):
            ev(f"p.size={size};p.ts=8;navigate(4)")
            assert ev("['允许队员代 Pick','允许队员代 Ban','重赛核对原阵容'].every(x=>$('main').innerText.includes(x)===(p.size>1))")
            ev("navigate(5)")
            assert ev("$('main').innerText.includes('允许队员申请暂停')===(p.size>1)")
            ev("zh=false;navigate(1)")
            assert ev("$('main').innerText.includes('Team Size')===(p.size>1)")
            ev("navigate(4)")
            assert ev("$('main').innerText.includes('!roll win condition')")
            assert ev("['team_pick','team_ban','team_timeout','lock_replay'].every(k=>p.common.opt[k])")
            for page in (4,5,6):
                ev(f"navigate({page})")
                assert ev("$('main').scrollWidth<=$('main').clientWidth"), (size,page)
            ev("zh=true")
        ev("p.bank={old:'Player'};p.size=4;newGame();refresh()")
        assert ev("!$('main').innerText.includes('选择名单') && !$('main').innerText.includes('Select roster')")
        ev("sample();changeStage(1);p.size=1;newGame();currentGame().scheduled=true;refresh()")
        assert ev("!$('main').innerText.includes('队长')")
        profile=ev("copy(p)")
        profile["games"]=[m for m in profile["games"] if m["id"]==profile["current"]]
        game=profile["games"][0]
        game.update(red="Alice",blue="Bob",scheduled=False)
        cfg=studio.configure(profile,1,preview=True)
        assert cfg["ts"]==1 and cfg["invite"]=="all" and not any(cfg["options"][k] for k in ("team_pick","team_ban","lock_replay","team_timeout"))
        print("Solo UI and runtime, team preferences OK",flush=True)
        ev("sample();navigate(7);allStages=true;refresh()")
        cancel("$('.scheduleActions button').click()")
        cancel("removeGame(p.games[0],'TEST')")
        cancel("exchangeGame(p.games[0])")
        cancel("exchangeGame()")
        for kind in ["rules","pool"]:
            for out in ["true","false"]:cancel(f"transferPart('{kind}',{out})")
        cancel("repoDialog(p)")
        cancel("repoDialog()")
        ev("prefs.links={[p.id]:{repo:'sample/test'}}")
        cancel("syncOptions(true)")
        cancel("syncOptions(false)")
        ev("prefs.links={};void compatible('old');checkBindings();$('#declineUpdate').click();checkBindings();$('#declineUpdate').click()")
        ev("db.profiles=[{...copy(p),sample:false}];navigate(0)")
        cancel("$('.delete-profile').click()")
        ev("db.profiles=[];sample();changeStage(0);newGame();run(()=>start('demo'))")
        wait_for("!busy&&screen==='live'&&state.q")
        cancel("state.finishAlert=[123,'NM1','Missing score'];update()")
        assert ev("state.finishAlert=[123,'NM1','Missing score'];update();!$('dialog').open")
        ev("delete state.finishAlert")
        for op in ["changeTime()","showRoster()","alignDialog()","absenceDialog()","manualMap()"]:
            cancel(op)
        cancel("absenceDialog();$('dialog .danger').click()")
        ev("run(()=>act('manual',{on:true}))")
        wait_for("!busy&&state.s.manual")
        cancel("state.s.call='QA';notified='';alertQualifier()")
        cancel("state.undo=[{id:1,kind:'roll'}];void requestUndo()")
        cancel("Array.from(document.querySelectorAll('#tools button')).find(el=>el.textContent==='!mp close').click()")
        cancel("state.protectForm={step:0,legal:['NM1','HD1'],tokens:[['red',false],['blue',false]],entries:{}};chooseProtect()","#backProtect")
        cancel("forceCloseKey=state.key;Array.from(document.querySelectorAll('#tools button')).find(el=>el.textContent==='!mp close').click()")
        assert ev("!errors.length&&!document.body.innerText.includes('fn is not a function')")
        passed=True
    except Exception:
        traceback.print_exc()
        print(ev("[errors,document.body.innerText.slice(-350)]"))
    finally:w.destroy()

webview.start(test,gui="edgechromium")
if not passed:sys.exit(1)
