import json,sys,tempfile,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import studio,webview
from autoref.desk.rooms import Manager
studio.DATA=Path(tempfile.mkdtemp())
studio.vault.read=lambda *args:None
mgr=Manager(studio.Desk)
class Bridge:
    def dispatch(self,op,d):
        if op not in ("boot","preferences","api_credentials"):return dict(ok=False,error="Preview only")
        return mgr.dispatch(op,d)
demo="--test" in sys.argv
width,height=(940,660) if "--small" in sys.argv else (1220,860)
title="界面总览"
mode="dialogs" if "--dialogs" in sys.argv else "all"
w=webview.create_window("AutoRef   /   界面总览   ·   离线预览",html=studio.page().replace("setInterval(pollRooms,400)","void 0"),js_api=Bridge(),width=width,height=height,hidden=True)
passed=False
def show():
    global passed
    ev=w.evaluate_js
    def wait(exp):
        for i in range(120):
            if ev("!!("+exp+")"):return
            time.sleep(.05)
        raise RuntimeError((exp,ev("[document.body.innerText.slice(-350),window.err]")))
    try:
        wait('document.querySelector("main button")')
        ev("window.err=[];window.addEventListener('error',e=>err.push(e.message));zh=true;unlocked=true;go('account');sample();p.size=4;p.ts=8;p.sample=false;db.profiles=[copy(p)];p.common.opt.auto_abort=true;p.common.opt.abort_seconds=30;p.common.opt.percentage=0;navigate(0)")
        ev('window.demoNotes='+json.dumps((ROOT/'docs'/'RELEASE.md').read_text('utf8')))
        ev('window.demoEnglishNotes='+json.dumps((ROOT/'docs'/'RELEASE.en.md').read_text('utf8')))
        ev((ROOT/'tools'/'qa_views.js').read_text('utf8'))
        ev("setupViews("+json.dumps(mode)+")")
        if "--login" in sys.argv:
            ev("""window.loginResult=''
            ;(async()=>{
              const base=api
              let fail=true,checks=0
              const check=(v,msg)=>{if(!v)throw Error(msg);checks++}
              const d=$('dialog')
              d.close();state={};editing=false;db.startup=true;db.existingData=false
              db.account='';db.nick='saved';prefs={};unlocked=false;go('login')
              api=async(op,data)=>{
                if(op==='login'){if(fail)throw Error('test login failed');return 'TestRef'}
                if(op==='boot')return db
                if(op==='api_credentials')return {}
                return base(op,data)
              }
              startupDialogs()
              check(!d.open,'before login')
              $('.access .plain').click()
              await new Promise(r=>setTimeout(r,50))
              check(screen==='home'&&!d.open,'skip')
              go('login')
              try{await signIn()}catch(e){if(e.message!=='test login failed')throw e}
              check(!d.open&&!db.account,'failed login')
              fail=false
              await signIn()
              check(d.open&&d.querySelector('input:checked')&&screen==='home','manual login')
              d.querySelector('input').checked=false
              d.querySelector('button').click()
              await new Promise(r=>setTimeout(r,100))
              check(!d.open&&prefs.autoUpdate===false,'opt out')
              for(const setting of [true,false,undefined]){
                db.account='';db.nick='saved';db.state={}
                prefs={autoLogin:true,notesSeen:appVersion}
                if(setting!==undefined)prefs.autoUpdate=setting
                window.autoTried=false;window.checkedRepos=true;unlocked=false
                await boot();startupDialogs()
                check(db.account==='TestRef'&&d.open===(setting===undefined),'auto login '+setting)
              }
              window.loginResult='passed '+checks
            })().catch(e=>window.loginResult=String(e));void 0""")
            wait('window.loginResult')
            print(ev('loginResult'),flush=True)
            passed=ev("loginResult==='passed 8'&&!err.length")
            w.destroy()
        elif "--exits" in sys.argv or "--races" in sys.argv:
            w.show()
            ev((ROOT/'tools'/('qa_races.js' if '--races' in sys.argv else 'qa_exits.js')).read_text('utf8'))
            for _ in range(100):
                if ev('window.exitReport'):break
                time.sleep(.2)
            print(ev('exitReport'),flush=True)
            passed=ev('exitReport.count>0&&!exitReport.errors.length')
            w.destroy()
        elif "--scrollbars" in sys.argv:
            w.show()
            for case,selector in [('time','dialog select'),('review','.reviewRow [data-col="0"]')]:
                ev(f"displayView(cases.findIndex(c=>c[2]==='{case}'))")
                time.sleep(.35)
                print(ev("""(()=>{const sel=window.testSelect=$('"""+selector+"""')
                 const old=[sel.value,sel.options.length]
                 sel.focus()
                 try{sel.showPicker()}catch(e){return e.message}
                 return [old,sel.value,sel.options.length]
                })()"""),flush=True)
                time.sleep(.32)
                print(ev("""(()=>{const sel=testSelect,group=sel.querySelector('.optionScroll')
                 return [sel.matches(':open'),group?.offsetWidth,group?.clientWidth,group?.clientHeight,group?.scrollHeight,group?.scrollTop]
                })()"""),flush=True)
                assert ev("""(()=>{const g=testSelect.querySelector('.optionScroll')
                 return testSelect.matches(':open')&&g.offsetWidth-g.clientWidth===6&&g.scrollHeight>g.clientHeight&&
                  getComputedStyle(g,'::-webkit-scrollbar-button').display==='none'
                })()""")
            assert ev("""['main','.reviewRows','.logs','#roomTabs'].every(s=>{
             const n=$(s),bar=getComputedStyle(n,'::-webkit-scrollbar')
             return bar.width==='6px'&&bar.height==='6px'&&getComputedStyle(n,'::-webkit-scrollbar-button').display==='none'
            })""")
            passed=True
            w.destroy()
        elif "--trace-picker" in sys.argv:
            w.show()
            ev((ROOT/'tools'/'qa_picker_frames.js').read_text('utf8'))
            wait("window.pickerReport")
            print(ev('pickerReport'),flush=True)
            passed=ev("pickerReport.every(r=>r.frames>2&&r.maxDelta<.1)")
            w.destroy()
        elif "--motion" in sys.argv:
            if "--english" in sys.argv:ev("zh=false")
            w.show()
            ev((ROOT/'tools'/'qa_motion.js').read_text('utf8'))
            for _ in range(240):
                time.sleep(.55)
                if ev('window.auditDone'):break
            print(ev('[auditDone,auditCount,buttonChecks,frameCount,auditJumps.length,auditJumps.slice(0,6),err.slice(-3)]'),flush=True)
            passed=ev('auditDone&&!auditJumps.length&&!err.length')
            w.destroy()
            if not passed:raise AssertionError("Motion audit failed")
        elif "--pickers" in sys.argv:
            if ev("!!localBonk"):
                ev("window.audioQA=null;playBonk(0,alertRequest).then(()=>window.audioQA=alertSource.buffer.duration).catch(e=>window.audioQA=String(e))")
                wait("window.audioQA!==null")
                print("Muted bonk duration",ev("window.audioQA"),flush=True)
                assert ev("window.audioQA>0")
            print(ev("navigator.userAgent"),flush=True)
            for lang in ("true","false"):
                for theme in ("light","dark"):
                    ev(f"zh={lang};prefs.appearance='{theme}';applyAppearance();displayView(cases.findIndex(c=>c[2]==='time'))")
                    time.sleep(.32)
                    assert ev("getComputedStyle($('dialog select')).appearance==='base-select'"),ev("getComputedStyle($('dialog select')).appearance")
                    for which in ('date','time'):
                        ev(f"window.testInput=$('dialog input[type={which}]');testInput.click()")
                        wait("document.querySelector('.arPicker:popover-open')")
                        time.sleep(.23)
                        assert ev("""(()=>{const p=$('.arPicker:popover-open'),r=p.getBoundingClientRect()
                         return r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth&&p.scrollWidth===p.clientWidth
                        })()""")
                        if which=='date':
                            assert ev("""(()=>{
                             const days=$('.pickDays'),labels=zh?[...'日一二三四五六']:['Su','Mo','Tu','We','Th','Fr','Sa']
                             const start=new Date(days.querySelector('button').dataset.date+'T12:00').getDay()
                             return (systemWeekStart===null||start===systemWeekStart)&&
                              [...days.querySelectorAll('span')].every((el,i)=>el.textContent===labels[(start+i)%7])&&
                              [...days.querySelectorAll('button')].every((el,i)=>new Date(el.dataset.date+'T12:00').getDay()===(start+i)%7)
                            })()""")
                            ev("$('.pickMonth button:last-child').click();window.targetDay=$('.pickDays button:not(.outside)').dataset.date;$('.pickDays button:not(.outside)').click()")
                            assert ev("testInput.value===targetDay")
                        else:
                            ev("$('.timeLists [role=listbox]').children[23].click();$('.timeLists > div:last-child [role=listbox]').children[59].click();$('.arPicker:popover-open .primary').click()")
                            assert ev("testInput.value==='23:59'"),ev("testInput.value")
                        wait("!document.querySelector('.arPicker')")
                        ev("testInput.click();$('.arPicker:popover-open .pickFoot button:not(.primary):last-child, .timePicker .pickFoot button:first-child').click()")
                        wait("!document.querySelector('.arPicker')")
                        assert ev("$('dialog').open&&!err.length"),ev("err")
                    print(lang,theme,'pickers OK',flush=True)
            passed=True
            w.destroy()
        elif demo:
            assert ev(r"""(()=>{
             for(const lang of [true,false]){
              zh=lang
              const quota=lang?'A/B | 至少需要 2 个 Mod 位，其中须有 HD/EZ 和 HR/HDHR，请更换 Mod。':'A/B needs 2 Mod · HD/EZ + HR/HDHR. Please change mods.'
              const msg=deskText(quota)
              if(!msg.startsWith('A/B')||!msg.includes('HD / EZ')||!msg.includes('HR / HDHR'))return false
              const dc=deskText('A/B · Kyomu · HD1 · 20s · 掉血时长的前 25%自动 abort 次数已用尽（1/1）。未自动 abort，请裁判决定是否中止本局。')
              if(!dc.includes('1 / 1')||dc.includes('%自动'))return false
             }
             return true
            })()""")
            # Keep the room language independent from the desktop language.
            ev("zh=false")
            import ast,re
            messages=set()
            for source in [ROOT/"studio.py", *(ROOT/"autoref").rglob("*.py")]:
                if source.stem.startswith(("qa_","test","messages")):continue
                for node in ast.walk(ast.parse(source.read_text("utf-8-sig"))):
                    if isinstance(node,ast.Constant) and isinstance(node.value,str):
                        if " | pick / ban" not in node.value and re.search("[一-龥].* / [A-Za-z]",node.value):messages.add(node.value) # Exclude the bilingual room command.
            ev("window.backendSamples="+json.dumps(sorted(messages)))
            leftovers=ev(r"""backendSamples.map(deskText).filter(v=>/\p{Script=Han}/u.test(v))""")
            print("Backend samples",len(messages),leftovers,flush=True)
            assert not leftovers
            assert ev(r"""(()=>{
             const prefix='Northern Lights · murorachi · HD1 · 35.2s · '
             const reasons=['已超过前 30 秒。','掉血时长的前 25%自动 abort 次数已用尽（1/1）。','已超过前 30 秒 或 掉血时长的前 25%（取较早者）。','无法核实掉线时间。','']
             return reasons.every(reason=>{
              const en=deskText(prefix+reason+'未自动 abort，请裁判决定是否中止本局。')
              return en.startsWith(prefix)&&en.endsWith('Please decide whether to abort.')&&!/\p{Script=Han}/u.test(en)
             })
            })()""")
            ev("zh=true")
        if demo and mode=="all":
            ev("displayView(0)")
            assert ev("document.querySelectorAll('.tournament:not([hidden])').length===5")
            ev("$('.profilePager button:last-child').click()")
            assert ev("document.querySelectorAll('.tournament:not([hidden])').length===2")
            ev("""$('.profilePager button').click()
            const list=$('.profileList'),grip=$('.grip')
            window.savedFrame=window.requestAnimationFrame
            window.requestAnimationFrame=fn=>{window.moveFrame=fn;return 0}
            list.setPointerCapture=()=>{}
            list.onpointerdown({target:grip,isPrimary:true,button:0,pointerId:88,clientY:grip.getBoundingClientRect().top})
            list.onpointermove({clientY:list.getBoundingClientRect().bottom+5})
            window.moveFrame()
            void 0""")
            time.sleep(.6)
            ev("window.moveFrame();window.requestAnimationFrame=window.savedFrame;void 0")
            wait("profilePage===1")
            ev("$('.profileList').onpointerup()")
            wait("db.profiles.slice(5).some(x=>x.name==='Orbit Cup')")
            ev("displayView(2)")
            assert ev("$('dialog input').checked")
            ev("$('dialog input').checked=false;$('dialog button').click()")
            wait("!$('dialog').open && prefs.autoUpdate===false && prefs.notesSeen===appVersion")
            ev("displayView(3)")
            wait("!$('dialog .primary').disabled")
            assert ev("""Array.from(document.querySelectorAll('dialog .changeLog li'),li=>'- '+li.textContent).join('\\n')===demoNotes.split(/\\r?\\n/).filter(line=>line.startsWith('- ')).join('\\n')""")
            assert ev("""(()=>{const list=$('.changeLog')
             return list.clientHeight<=list.lastElementChild.getBoundingClientRect().bottom-list.getBoundingClientRect().top+2
             &&document.activeElement===$('dialog .primary')})()""")
            assert ev("""(()=>{const old=p,stageBefore=g
              try{
               p=fresh();setupProfile();g=p.stages[0]
               if(!p.common.tbWeight||p.common.opt.qual_reminder!==2||['ban','pick','protect'].some(k=>p.common.opt[k+'_expire']!=='ref'))return false
               if(orders())return false
               g.actions.push('ban')
               if(!orders().includes('Ban')||orders().includes('Protect'))return false
               g.actions.pop()
               g.actions.unshift('protect')
               if(orders())return false
               g.actions.unshift('protect')
               if(!orders().includes('Protect')||orders().includes('Ban'))return false
               g.actions.shift()
               return !orders().includes('Protect')
              }finally{p=old;g=stageBefore}
            })()""")
            ev("displayView(0);openP(fresh(),1)")
            for n in (3,8,5,2,4,6,7,1):
                ev(f"document.querySelectorAll('.segments button')[{n-1}].click()")
                wait("!busy")
                assert ev("p.size")==n
                if n==1:
                    assert ev("!$('.teamCapacity')")
                else:
                    assert ev("(()=>{const el=$('.teamCapacity');return [el.type,+el.min,+el.max]})()")==['number',n,16]
                    assert ev("(()=>{const el=$('.teamCapacity');el.stepDown(20);el.dispatchEvent(new Event('input',{bubbles:true}));return el.dataset.limit==='min'&&+el.value===p.size&&p.ts===p.size})()")
                    assert ev("p.ts>=p.size&&+$('.teamCapacity').value===p.ts")
            ev("openP({...fixture,size:4,ts:1},0,1)")
            assert ev("p.ts===4&&$('.teamCapacity').value==='4'")
            assert ev("""(()=>{const el=$('.teamCapacity'),old=prefs.appearance
             try{
              for(const mode of ['dark','light']){
               prefs.appearance=mode;applyAppearance()
               const cue=()=>['--step-up','--step-down'].map(k=>getComputedStyle(el).getPropertyValue(k).includes("0.34")).join()
               const move=n=>{el.stepUp(n);el.dispatchEvent(new Event('input',{bubbles:true}))}
               if(cue()!=='false,true')return false
               move(1);if(cue()!=='false,false')return false
               move(20);if(cue()!=='true,false')return false
               move(-20);if(cue()!=='false,true')return false
              }
              return true
             }finally{prefs.appearance=old;applyAppearance()}
            })()""")
            ev("p.common.opt.fm_min=4;$('.teamCapacity').closest('.ruleBlock').querySelectorAll('.segments button')[2].click()")
            wait("!busy")
            assert ev("p.size===3&&p.ts===4&&p.common.opt.fm_min===2&&$('.teamCapacity').min==='3'")
            assert ev("""(()=>{const el=$('.teamCapacity')
             const type=v=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}
             type('2');if(p.ts!==3||el.value!=='3')return false
             type('18');if(p.ts!==16||el.value!=='16')return false
             type('1');el.dispatchEvent(new Event('blur'));if(el.value!=='3'||p.ts!==3)return false
             type('1');type('12');el.dispatchEvent(new Event('change'));return p.ts===12})()""")
            wait("db.profiles[0].ts===12&&notices.has('saved')")
            ev("openP(db.profiles[0],0,1)")
            assert ev("p.ts===12&&p.size===3&&$('.teamCapacity').value==='12'&&!$('dialog').open")
            ev("displayView(23);$('.mapWeightButton').click()")
            wait("step===10&&j===1")
            ev("$('article footer button').click()")
            wait("step===3&&j===0")
            ev("displayView(5)")
            print(ev("['alignment',...Array.from(document.querySelectorAll('.preferenceGroup:first-child .setting:first-child strong,.preferenceGroup:first-child .setting:first-child small')).map(x=>x.getBoundingClientRect().left)]"),flush=True)
            ev("displayView(14);$('.segments button:not(.picked)').click()")
            wait("!!$('.segments .sliding')")
            ev("displayView(17);$('.rulesNav button:nth-child(2)').click()")
            wait("!!$('.rulesNav .sliding')")
            print(ev("['timer', $('.time-line select').offsetWidth, $('article').offsetWidth]"),flush=True)
            for lang in ('true','false'):
                ev("zh="+lang+";displayView(17)")
                positions=[ev("navigate("+str(i)+");Array.from(document.querySelectorAll('.rulesNav button,.ruleFiles'),b=>[b.offsetLeft,b.offsetTop,b.offsetWidth])") for i in (4,5,6,5,4)]
                assert positions[0] and all(v==positions[0] for v in positions),positions
                wait("!$('.rulesNav .sliding')")
            ev("zh=true;displayView(30)")
            wait("$('#delete-name')")
            ev("displayView(33)")
            wait("$('dialog').open && !$('#toast').innerText.trim()")
            assert ev("""(()=>{
             displayView(cases.findIndex(c=>c[0]==='资格赛 · 准备'))
             const strip=$('.qstrip')
             state.clockNow+=31
             update()
             if(strip!==$('.qstrip')||$('.qhead .clock').textContent!=='0:59')return false
             state.order=Array.from({length:48},(_,i)=>'NM'+(i+1)).concat(['HD1','HR1','NM49','TB'])
             state.passes=2
             state.s.results=Array(54).fill({})
             state.s.room_view.code='NM3'
             update()
             return $('.qstrip').scrollWidth<=$('.qstrip').clientWidth+1 &&
              $('.qstrip .now').textContent==='NM3' && document.querySelectorAll('.qstrip .played').length===2 &&
              $('.qstrip .map:last-child') && !$('.qmeta') && document.querySelectorAll('.qstrip .mapSet').length===5
            })()""")
            assert ev("""(()=>{
             displayView(cases.findIndex(c=>c[2]==='protect'))
             for(const ready of [false,true]){
              state.protectForm.ready=ready
              update()
              if($('dialog').open||!$('.protectPanel'))return false
              if(!ready){
               $('[data-inline-map="NM1"]').click()
               $('[data-inline-map="HD1"]').click()
              }
              if($('#inlineProtectSubmit').disabled||$('[data-inline-map="NM1"]').dataset.owner!=='red'||$('[data-inline-map="HD1"]').dataset.owner!=='blue')return false
             }
             displayView(cases.findIndex(c=>c[2]==='pick'))
             const s=state.s,b=$('header .danger')
             state.online=false
             s.readonly=true
             s.manual=false
             update()
             if(b.disabled||b.hidden||!b.onclick)return false
             state.online=true
             s.manual=true
             update()
             if(!b.disabled||b.hidden)return false
             s.readonly=false
             update()
             return !b.disabled&&!b.hidden
            })()""")
            count=ev("cases.length")
            for lang in [True,False]:
                ev("zh="+str(lang).lower())
                errors={}
                for i in range(count):
                    try:
                        ev("displayView("+str(i)+")")
                        time.sleep(.036)
                        if ev("!!document.querySelector('dialog[open] .reviewRows')"):
                            assert ev("""[...document.querySelectorAll('.reviewGroup')].every(group=>{
                             const heads=[...group.querySelector('.reviewHead').children]
                             const base=document.querySelector('.reviewHead').children
                             return heads.slice(0,3).every((h,i)=>Math.abs(h.getBoundingClientRect().width-base[i].getBoundingClientRect().width)<1)
                              &&heads[2].getBoundingClientRect().width<=90&&heads.length===(group.classList.contains('scored')?4:3)&&
                              [...group.querySelectorAll('.reviewRow:not([hidden])')].every(row=>
                               row.children.length===heads.length&&heads.every((h,i)=>Math.abs(h.getBoundingClientRect().left-row.children[i].getBoundingClientRect().left)<1))
                            })""")
                        result=ev("measureDesk()") or (not lang and ev("untranslated()"))
                        if result:errors[ev("cases[currentIndex][0]")]=result
                    except Exception as e:
                        errors[i]=str(e)[:160]
                print(mode,width,lang,ev("innerWidth"),count,"views",errors,ev("err.slice(-3)"),flush=True)
                assert not errors and not ev('err.length')
            passed=True
            w.destroy()
        elif demo:
            for lang in ("true","false"):
                ev("zh="+lang)
                for i in range(ev("cases.length")):
                    ev("displayView("+str(i)+")")
                    wait("$('dialog').open")
                    if ev("cases[currentIndex][1]==='review'"):
                        assert ev("($('dialog').innerText.match(/HD1/g)||[]).length===1")
                        assert ev("Array.from($('dialog').querySelectorAll('p')).some(p=>p.innerText.includes('12')&&p.innerText.includes(String.fromCharCode(10)))")
                    time.sleep(.055)
                    assert not ev("measureDesk()"),(i,ev("measureDesk()"))
                    if lang=="false":assert not ev("untranslated()"),(i,ev("untranslated()"))
                    assert not ev("err.length"),(i,ev("err"))
                print(lang,ev("cases.length"),"dialogs OK",flush=True)
            passed=True
            w.destroy()
        else:
            if "--english" in sys.argv:ev("zh=false")
            ev("displayView(viewMode==='dialogs'?cases.findIndex(c=>c[2]==='"+("dc" if "--english" in sys.argv else "time")+"'):0)")
            if "--calendar" in sys.argv or "--schedule" in sys.argv or "--clock" in sys.argv or "--zone" in sys.argv:
                ev("prefs.appearance='dark';applyAppearance();displayView(cases.findIndex(c=>c[2]==='time'))")
            if "--review" in sys.argv:
                ev("prefs.appearance='dark';applyAppearance();displayView(cases.findIndex(c=>c[2]==='review'))")
            if "--conflict" in sys.argv:ev("displayView(cases.findIndex(c=>c[2]==='conflict'))")
            if "--oauth" in sys.argv:
                ev("zh=true;prefs.appearance='light';applyAppearance();auth.client=auth.secret='';displayView(cases.findIndex(c=>c[0]==='资格赛 · 人工接管'))")
                print(ev("""(()=>{const rect=s=>document.querySelector('#stats '+s).getBoundingClientRect()
                const note=rect('.note')
                return [note.top-rect('.qstrip').bottom,rect('.qroster').top-note.bottom]})()"""),flush=True)
            if "--qualifiers" in sys.argv:ev("displayView(cases.findIndex(c=>c[0]==='资格赛 · 准备'))")
            if "--rules" in sys.argv:ev("displayView(17)")
            if "--protect" in sys.argv:ev("displayView(cases.findIndex(c=>c[2]==='protect'))")
            if "--desk" in sys.argv:ev("displayView(cases.findIndex(c=>c[2]==='pick'))")
            if "--mixed" in sys.argv:ev("displayView(cases.findIndex(c=>c[2]==='mixed'))")
            time.sleep(.3)
            if "--zone" in sys.argv:
                w.show()
                time.sleep(.25)
                ev("$('dialog select').showPicker()")
            if "--calendar" in sys.argv:
                ev("$('dialog input[type=date]').click()")
                print(ev("[systemWeekStart,$('.pickDays span').textContent]"),flush=True)
            if "--clock" in sys.argv:ev("$('dialog input[type=time]').click()")
            print(ev("[cases.length,cases[currentIndex][0],measureDesk(),err]"),flush=True)
            w.show()
    except Exception:
        traceback.print_exc()
        w.destroy()
webview.start(show,gui="edgechromium")

if (demo or "--login" in sys.argv or "--races" in sys.argv or "--exits" in sys.argv or "--scrollbars" in sys.argv or "--trace-picker" in sys.argv or "--motion" in sys.argv or "--pickers" in sys.argv) and not passed:sys.exit(1)
