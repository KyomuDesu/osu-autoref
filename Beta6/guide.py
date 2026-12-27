import tkinter as tk
from tkinter import ttk
import json,re
from pathlib import Path
from referee import check,load
from connection import room_channel
from schedule import summary
from players import parse_list

BG="#f3f6fa"
INK="#162539"
ACC="#006e62"
MUTED="#50617a"

def build_rooms(groups,extra):
    rooms=[]
    for token in re.split(r"[,，\s]+",groups.strip().upper()):
        if not token:
            continue
        m=re.fullmatch(r"([A-Z]{1,6})[:：=]?([0-9]{1,3})",token)
        check(m and int(m[2])>0,"每组写一个字母前缀和数量，例如 A4 B8 C12")
        rooms.extend(m[1]+str(i) for i in range(1,int(m[2])+1))
    rooms.extend(x for x in re.split(r"[,，\s]+",extra.strip().upper()) if x)
    check(rooms and all(re.fullmatch("[A-Z0-9_-]{1,20}",x) for x in rooms),"请填写至少一个房号，支持字母、数字、短横线和下划线")
    check(len(rooms)==len(set(rooms)),"房号有重复，请检查追加的房间")
    return rooms

def title(name,code):
    return f"!mp make {name.strip()}: (Qualifiers) vs (Lobby {code})"

def textset(w,x):
    w.delete("1.0","end")
    w.insert("1.0",x)

class Guide:
    def __init__(self,d):
        self.d=d
        self.path=d.forms[0].file.parent/"lobbies.json"
        self.db=json.loads(self.path.read_text("utf8")) if self.path.exists() else {}
        self.panel=tk.Frame(d.root,bg=BG)
        top=tk.Frame(self.panel,bg=BG)
        top.pack(fill="x",padx=38,pady=22)
        self.txt(top,"AUTO REF",14,ACC,True).pack(side="left")
        self.cmd(top,"导出日志",d.export_log,quiet=True).pack(side="right")
        self.cmd(top,"高级设置",self.advanced,quiet=True).pack(side="right",padx=8)
        self.cmd(top,"人工接管",self.attach).pack(side="right",padx=8)
        self.inner=tk.Frame(self.panel,bg="white",padx=42,pady=27,highlightthickness=1,highlightbackground="#dde4ed")
        self.inner.place(relx=.5,rely=.53,anchor="center",width=742,relheight=.78)
        self.home()

    def txt(self,master,msg,size=11,color=INK,bold=False):
        return tk.Label(master,text=msg,bg=master["bg"],fg=color,font=("Microsoft YaHei UI",size,"bold" if bold else "normal"),
                        anchor="w",justify="left",wraplength=640)

    def cmd(self,f,label,action,quiet=False):
        return tk.Button(f,text=label,command=lambda:self.run(action),font=("Microsoft YaHei UI",11,"bold"),
                         bg=f["bg"] if quiet else ACC,fg=INK if quiet else "white",bd=0,padx=15,pady=8,
                         activebackground="#d9efea",activeforeground=ACC,cursor="hand2")
    def run(self,fn):
        try:
            fn()
        except (ValueError,OSError) as e:
            self.warn.configure(text=str(e)[:80])
            self.d.diag("向导输入",str(e))

    def clear(self,section,heading,desc):
        for child in self.inner.winfo_children():
            child.destroy()
        self.txt(self.inner,section,10,ACC,True).pack(fill="x")
        self.txt(self.inner,heading,21,INK,True).pack(fill="x",pady=(8,4))
        self.txt(self.inner,desc,11,MUTED).pack(fill="x")
        self.foot=tk.Frame(self.inner,bg="white")
        self.foot.pack(side="bottom",fill="x")
        self.warn=self.txt(self.inner,"",10,"#af364e")
        self.warn.pack(side="bottom",fill="x",pady=3)
        self.body=tk.Frame(self.inner,bg="white")
        self.body.pack(fill="both",expand=True,pady=(14,0))

    def home(self):
        self.panel.place(x=0,y=0,relwidth=1,relheight=1)
        self.panel.lift()
        self.clear("新建比赛","今天要裁哪一种比赛？","选一个赛制，我会带你一步步完成设置。")
        for i,(a,b) in enumerate([("资格赛","按顺序轮图，支持批量设置房号"),("正赛","两队对战，包含禁选和决胜图")]):
            self.choice(a,b,lambda i=i:self.begin(i))
        self.cmd(self.foot,"直接体验一场模拟赛",self.sample,True).pack(side="left")
        if (self.path.parent/"last.json").exists():
            self.cmd(self.foot,"恢复上次比赛",lambda:self.login(True),True).pack(side="right")

    def choice(self,a,b,fn):
        w=tk.Button(self.body,text=f"   {a}       {b}",anchor="w",font=("Microsoft YaHei UI",12,"bold"),
                    bg="#edf5f4",fg="#16534f",bd=0,activebackground="#cee8e4",pady=15,cursor="hand2",command=lambda:self.run(fn))
        w.pack(fill="x",pady=5)

    def advanced(self):
        if getattr(self,"editing",None) is self.body:
            self.cache()
        self.panel.place_forget()
        self.d.fill_login()
        self.d.tabs.select(getattr(self,"idx",0))

    def sample(self):
        self.d.sample=load(Path(__file__).with_name("match.json"))
        self.d.tabs.select(1)
        self.d.start("demo")
        if self.d.ref:
            self.panel.place_forget()
            self.d.play_demo()

    def begin(self,i):
        self.idx=i
        self.f=f=self.d.forms[i]
        self.q=i==0
        self.d.tabs.select(i)
        self.name=tk.StringVar(value=self.db.get("last","LDC S2"))
        self.groups=tk.StringVar()
        self.extra=tk.StringVar()
        self.code=tk.StringVar()
        self.late=tk.StringVar(value=self.d.late)
        self.bans=tk.StringVar(value=str(f.draft.get().count("ban")//2) if i else "0")
        self.pages=(["name","groups","extra","code","schedule","penalty","size","players","num","late","makeup"] if self.q
                    else ["room","schedule","penalty","size","num","bans","order","red","blue","invite"])
        self.pages+=["maps","ready","rules","review"]
        self.loaded=None
        self.show(0)

    def single(self,var):
        t=tk.Entry(self.body,textvariable=var,relief="flat",bg="#f2f5fa",fg=INK,font=("Microsoft YaHei UI",15),
                   highlightthickness=1,highlightcolor=ACC,highlightbackground="#ccd6e2")
        t.pack(fill="x",ipady=10,pady=8)
        t.focus_set()
        t.select_range(0,"end")
        return t

    def attach(self):
        self.clear("人工接管","接管已建房","粘贴 BanchoBot 返回的比赛链接或数字房间 ID。不会创建新房。选择名单，进入后可手动邀请。")
        number=tk.StringVar()
        self.single(number)
        self.kind=tk.IntVar(value=0)
        for i,f in enumerate(self.d.forms):
            tk.Radiobutton(self.body,text=("资格赛  " if i==0 else "正赛  ")+f.room.get()[:50],
                           value=i,variable=self.kind,bg="white",fg=INK,font=("Microsoft YaHei UI",10)).pack(anchor="w",pady=4)
        def go():
            self.d.attach_channel=room_channel(number.get())
            self.idx=self.kind.get()
            self.login("attach")
        self.cmd(self.foot,"返回",self.home,True).pack(side="left")
        self.cmd(self.foot,"下一步",go).pack(side="right")

    def login(self,resume=False):
        self.d.fill_login()
        self.clear("正式连接","使用裁判本人的账号","请使用 osu! 的 IRC 专用密码。不要输入网站密码。登录信息不会写入日志。")
        self.txt(self.body,"osu! 用户名",10).pack(anchor="w")
        self.single(self.d.nick)
        self.txt(self.body,"IRC 专用密码",10).pack(anchor="w")
        self.single(self.d.pw).configure(show="•",exportselection=False)
        line=tk.Frame(self.body,bg="white")
        line.pack(fill="x")
        tk.Checkbutton(line,text="记住此账号（保存到本机 Windows 凭据管理器）",variable=self.d.remember,
                       bg="white",activebackground="white").pack(side="left")
        ttk.Button(line,text="忘记账号",command=self.d.forget_login).pack(side="right")
        self.cmd(self.foot,"返回",lambda:self.back_login(resume),True).pack(side="left")
        mode="attach" if resume=="attach" else ("resume" if resume else "live")
        self.cmd(self.foot,{"attach":"加入已有房间","resume":"恢复连接","live":"确认建房"}[mode],lambda:self.launch(mode)).pack(side="right")
    def back_login(self,resume):
        self.d.pw.set("")
        self.home() if resume else self.show(len(self.pages)-1)

    def launch(self,mode):
        if mode!="resume":
            self.d.tabs.select(self.idx)
        self.d.start(mode)
        if self.d.ref:
            self.panel.place_forget()

    def show(self,i):
        k=self.pages[i]
        f=self.f
        q=self.q
        self.i=i
        self.commit=lambda:None
        def ask(h,desc):
            self.clear(f"{'资格赛' if q else '正赛'}     {i+1} / {len(self.pages)}",h,desc)
            self.cmd(self.foot,"上一步" if i else "返回",self.back,True).pack(side="left")
            if k!="review":
                self.cmd(self.foot,"下一步",self.next).pack(side="right")
        def radio(v,opts):
            for value,label in opts:
                tk.Radiobutton(self.body,text=label,value=value,variable=v,font=("Microsoft YaHei UI",11),
                               bg="white",fg=INK,activebackground="white",selectcolor="#d1eee9",pady=5).pack(anchor="w")
        numeric={
            "size":("这间房同时上场多少人？" if q else "几对几？","填写实际需要到齐的人数。" if q else "填每队上场人数，例如 4 代表 4v4。替补可以稍后一起录入。",f.size,1,16 if q else 8),
            "num":("图池要打几轮？" if q else "正赛打 BO 几？","一轮表示每张图各打一次。" if q else "填奇数，例如 9 表示先拿到 5 分获胜。",f.num,1,99),
            "ready":("每张图留多少秒准备？","全员就绪会提前开图。0 表示不限时。",f.ready,0,3600)}
        if k in numeric:
            h,desc,v,lo,hi=numeric[k]
            ask(h,desc)
            self.single(v)
            def valid():
                check(v.get().isdigit() and lo<=int(v.get())<=hi,f"请填写 {lo} 到 {hi} 之间的整数")
                check(q or k!="num" or int(v.get())%2,"BO 须为奇数")
            self.commit=valid
        elif k=="schedule":
            ask("比赛定在什么时候？","填写所选时区的当地时间，采用 24 小时制。时区为固定 UTC 偏移，不随电脑时区改变。")
            f.plan.time_ui(self.body)
            self.commit=f.plan.read
        elif k=="penalty":
            ask("迟到怎么处理？","从约定开赛时刻算起。到点重新核对房间名单，双方都缺人时不自动判胜。")
            f.plan.penalty_ui(self.body)
            preview=self.txt(self.body,"",10,ACC,True)
            preview.pack(anchor="w",pady=4)
            def redraw():
                if not preview.winfo_exists():
                    return
                try:
                    preview.configure(text=summary(f.plan.read()))
                except ValueError as exc:
                    preview.configure(text=str(exc))
                preview.after(350,redraw)
            redraw()
            self.commit=f.plan.read
        elif k=="name":
            ask("比赛叫什么名字？","只填赛事名称，房号和建房指令会自动生成。")
            self.single(self.name)
            def series():
                n=self.name.get().strip()
                check(n and len(n)<=60,"赛事名请输入 1 至 60 个字符")
                if n!=self.loaded:
                    conf=self.db.get("series",{}).get(n,{})
                    self.groups.set(conf.get("groups","A4 B4 C12"))
                    self.extra.set(conf.get("extra",""))
                    self.code.set(conf.get("code","A1"))
                    self.loaded=n
                    self.current=None
            self.commit=series
        elif k=="groups":
            ask("每组要开多少间房？","例如 A4 B8 C12 会生成 A1 到 A4、B1 到 B8、C1 到 C12。可增加 D、E 等任意组，也可以留空只用自定义房号。")
            self.single(self.groups)
            self.commit=lambda:build_rooms(self.groups.get(),"") if self.groups.get().strip() else None
        elif k=="extra":
            ask("还需要加赛房吗？","按空格或逗号分隔，例如 EX EX1 EX2。下次选择同一赛事可以继续追加。无需加赛就直接下一步。")
            self.single(self.extra)
            self.commit=lambda:build_rooms(self.groups.get(),self.extra.get())
        elif k=="code":
            rooms=build_rooms(self.groups.get(),self.extra.get())
            ask("这次要裁哪一间？",f"共 {len(rooms)} 间可选。每次只创建你选中的一间。")
            if self.code.get() not in rooms:
                self.code.set(rooms[0])
            combo=ttk.Combobox(self.body,textvariable=self.code,values=rooms,height=10,font=("Microsoft YaHei UI",14))
            combo.pack(fill="x",pady=8)
            preview=self.txt(self.body,"",12,ACC,True)
            preview.pack(anchor="w")
            def update(e=None):
                preview.configure(text=title(self.loaded,self.code.get().upper()))
            update()
            combo.bind("<<ComboboxSelected>>",update)
            combo.bind("<KeyRelease>",update)
            def room():
                code=self.code.get().strip().upper()
                check(code in rooms,"请从当前房号列表中选择，或回上一步追加")
                self.code.set(code)
                f.room.set(title(self.loaded,code))
                rec=self.db.setdefault("series",{}).setdefault(self.loaded,{})
                rec.update(groups=self.groups.get(),extra=self.extra.get(),code=code)
                self.db["last"]=self.loaded
                self.persist()
                if self.current!=code:
                    f.plan.load(rec.get("times",{}).get(code))
                    cfg=rec.get("rosters",{}).get(code)
                    if cfg:
                        f.size.set(cfg["size"])
                        textset(f.ids["players"],cfg["ids"])
                    else:
                        textset(f.ids["players"],"")
                    self.current=code
            self.commit=room
        elif k=="room":
            ask("这场对战叫什么？","可直接粘贴完整的 !mp make 指令，也可以只填房名。")
            self.single(f.room)
            def rename():
                n=f.room.get().strip()
                check(n,"请输入房间名称")
                f.room.set(n if n.startswith("!mp ") else "!mp make "+n)
            self.commit=rename
        elif k=="bans":
            ask("每队禁几张图？","双禁使用 ABBA，之后轮流 Pick。更复杂的顺序可在高级设置里修改。")
            radio(self.bans,[(str(j),f"每队 {j} 张") for j in range(3)])
            self.commit=lambda:f.preset(int(self.bans.get()))
        elif k=="order":
            ask("谁决定禁选顺序？","需要 Roll 时，机器人会在两位队长到场后发出提示。")
            v=tk.IntVar(value=f.order.current())
            radio(v,list(enumerate(f.options)))
            self.commit=lambda:f.order.current(v.get())
        elif k=="invite":
            ask("开赛前邀请哪些人？","选择只邀请队长时，其他上场选手由队长安排入房。")
            radio(f.only,[(False,"邀请所有报名选手"),(True,"只邀请两位队长")])
        elif k=="makeup":
            ask("掉线缺分要怎么处理？","自动补图只处理掉线且缺分的选手。原图池结束后逐人补打，其他人的成绩不变。超时呼叫人工裁判，不踢人。")
            radio(f.makeups,[(True,"赛后单人补图（优先于自动中止和全房重赛）"),(False,"使用原有中止和重赛规则")])
            line=tk.Frame(self.body,bg="white")
            line.pack(anchor="w",pady=6)
            for label,v in [("等其他选手退出（秒）",f.clear_seconds),("等补图选手准备（秒）",f.solo_seconds)]:
                self.txt(line,label,10).pack(side="left")
                ttk.Entry(line,textvariable=v,width=6).pack(side="left",padx=8)
            def validate_times():
                for v in (f.clear_seconds,f.solo_seconds):
                    check(v.get().isdigit() and 1<=int(v.get())<=3600,"时限应为 1 到 3600 秒")
            self.commit=validate_times
        elif k=="late":
            ask("每张图准备超时怎么办？","仅适用于开图准备阶段，不改动赛程和迟到处罚。缺人或未全员就绪时不会强开。")
            radio(self.late,[("ask","继续等待，由选手发 !timeout 申请暂停"),("auto","自动延长一次，之后继续等齐"),("ref","冻结流程，提醒人工裁判处理")])
            line=tk.Frame(self.body,bg="white")
            line.pack(anchor="w",pady=8)
            self.txt(line,"每次延长秒数  ").pack(side="left")
            secs=self.d.options.vars["pause_seconds"]
            ttk.Entry(line,textvariable=secs,width=7).pack(side="left")
            self.txt(line,"     每人可申请次数  ").pack(side="left")
            ttk.Entry(line,textvariable=self.d.options.vars["pause_count"],width=6).pack(side="left")
            self.commit=self.d.options.read
        elif k=="review":
            if q:
                self.d.late=self.late.get()
            c=f.read()
            if q:
                self.db["series"][self.loaded].setdefault("times",{})[self.current]=c["schedule"]
                self.persist()
            self.d.options.read()
            ask("核对后，选择怎么开始",c["room"])
            lines=[summary(c["schedule"]),f"{len(c['maps'])} 张图    ·    每图准备 {c['ready_seconds']} 秒",
                   (f"{c['size']} 人    ·    {c['passes']} 轮    ·    到齐后开图" if q else f"{c['size']}v{c['size']}    ·    BO{c['bo']}    ·    "+("邀请全员" if c["invite"]=="all" else "只邀队长")),
                   "选手可用 !ref 呼叫裁判，用 !timeout 申请暂停。"]
            for l in lines:
                self.txt(self.body,l).pack(anchor="w",pady=4)
            self.cmd(self.foot,"离线演练",lambda:self.launch("demo"),True).pack(side="right")
            self.cmd(self.foot,"登录并建房",self.login).pack(side="right")
        else:
            if k=="maps":
                ask("这次用哪些图？","按图组粘贴难度 ID，每行一张。空组可留空。"+("" if q else "TB 填一张。"))
                fields=f.maps
            elif k=="rules":
                ask("要给选手什么提示？","每行一条公告。可以留空，机器人会自动说明 !ref 和 !timeout。")
                fields={"赛前公告":f.rules}
            else:
                ask({"players":"这间房邀请哪些选手？","red":"红队有哪些人？","blue":"蓝队有哪些人？"}[k],
                    "每行一人或用逗号分隔，可混填游戏名和数字 UID。名字里的空格保留，纯数字游戏名前加 @。"+("第一位为队长，可多填替补。" if not q else "名单会按房号保存。"))
                fields={"游戏名或 UID，例如 KYOMU, 123456, Player One":f.ids[k]}
            boxes={}
            for name,src in fields.items():
                cell=tk.Frame(self.body,bg="white")
                cell.pack(side="left",expand=True,fill="both",padx=3)
                self.txt(cell,name,10,ACC,True).pack(anchor="w")
                b=tk.Text(cell,width=7,height=4,font=("Microsoft YaHei UI",11),relief="flat",bg="#eff4fa",padx=6,pady=5,undo=True)
                b.pack(fill="both",expand=True)
                textset(b,src.get("1.0","end-1c"))
                boxes[src]=b
            def store_fields():
                for src,b in boxes.items():
                    textset(src,b.get("1.0","end-1c"))
            self.cache=store_fields
            self.editing=self.body
            def submit():
                store_fields()
                if k in ("red","blue","players"):
                    ids=f.ids[k].get("1.0","end-1c").strip()
                    parts=parse_list(ids)
                    check(len(parts)>=int(f.size.get()),"参赛人数不足，请每行填写一名选手或用逗号分隔。")
                    if q:
                        self.db["series"][self.loaded].setdefault("rosters",{})[self.current]=dict(size=f.size.get(),ids=ids)
                        self.persist()
                if k in ("maps","rules"):
                    f.read()
            self.commit=submit

    def persist(self):
        temp=self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.db,ensure_ascii=False,indent=2),encoding="utf8")
        temp.replace(self.path)

    def back(self):
        if self.pages[self.i] in ("players","red","blue","maps","rules"):
            self.cache()
        if self.i:
            self.show(self.i-2 if self.pages[self.i-1]=="penalty" and not self.f.plan.enabled.get() else self.i-1)
        else:
            self.home()
    def next(self):
        self.commit()
        self.show(self.i+(2 if self.pages[self.i]=="schedule" and not self.f.plan.enabled.get() else 1))
