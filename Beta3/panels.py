import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
import threading
import queue
import json
import re
from engine import DEFAULT
from osu_api import verify

class Options:
    def __init__(self,d):
        self.d=d
        self.vars={}
        self.maps={}
        self.jobs=queue.Queue()
        self.file=d.forms[0].file.parent/"options.json"
        self.saved=json.loads(self.file.read_text("utf8")) if self.file.exists() else {}
        self.choices={"pick_expire":{"随机合法图":"random","移交对手":"transfer","转人工":"review"},
                      "ban_expire":{"放弃":"skip","随机合法图":"random","转人工":"review"}}
        def pane(title):
            w=ttk.Frame(d.tabs,padding=18)
            d.tabs.add(w,text=title)
            return w
        def group(w,title,col):
            f=ttk.LabelFrame(w,text="  "+title+"  ",padding=15)
            f.grid(column=col,row=0,sticky="nsew",padx=6)
            w.columnconfigure(col,weight=1)
            return f
        def field(f,k,title):
            val=self.saved.get(k,DEFAULT[k])
            if type(val)==bool:
                v=tk.BooleanVar(value=val)
                ttk.Checkbutton(f,text=title,variable=v).pack(anchor="w",pady=6)
            else:
                line=ttk.Frame(f)
                line.pack(fill="x",pady=6)
                ttk.Label(line,text=title).pack(side="left")
                if k in self.choices:
                    opts=self.choices[k]
                    v=tk.StringVar(value=next(n for n,x in opts.items() if x==val))
                    ttk.Combobox(line,values=list(opts),state="readonly",textvariable=v,width=11).pack(side="right")
                else:
                    v=tk.StringVar(value=str(val))
                    ttk.Entry(line,textvariable=v,width=8,justify="right").pack(side="right")
            self.vars[k]=v
        w=pane("禁选与计分")
        a=group(w,"选图与禁图",0)
        b=group(w,"超时策略",1)
        c=group(w,"Mods 与倍率",2)
        for k,t in zip(("pick_limit","nm_limit","ban_limit","nm_ban","global_pick","protect_group"),
                       ("连续同组 Pick 上限","NM 连选上限","每队同组 Ban 上限","每队 NM 禁用上限","按全场顺序计算连选","禁止 Ban 空一个图组")):
            field(a,k,t)
        ttk.Label(a,text="0 表示无限。设为 1 禁止双选。\\n默认只看本队的选图历史。".replace("\\n","\n"),foreground="#526480").pack(anchor="w",pady=14)
        for k,t in zip(("ban_seconds","ban_expire","pick_expire","grace","tb_seconds","force"),
                       ("Ban 秒数","Ban 超时","Pick 超时","每次宽限秒数","TB 准备秒数","超时允许未 Ready 开图")):
            field(b,k,t)
        for k,t in zip(("fm_ez","tb_ez","allow_ez","fm_quota"),("FM 的 EZ 倍率","TB 的 EZ 倍率","自由图允许 EZ","FM 每队须含 HD 和 HR / HDHR")):
            field(c,k,t)
        ttk.Label(c,text="留空沿用赛制页的 EZ 倍率。\n个人倍率与 EZ 倍率相乘，\n逐人四舍五入后求和。",foreground="#526480").pack(anchor="w",pady=14)
        bar=ttk.Frame(w)
        bar.grid(row=1,column=0,columnspan=3,pady=15,sticky="w")
        ttk.Label(bar,text="快速设置    ").pack(side="left")
        for name in ("通用","ZKC 1v1","OWC 4v4"):
            ttk.Button(bar,text=name,command=lambda x=name:self.preset(x)).pack(side="left",padx=4)
        self.feedback=ttk.Label(w,text="规则对下一场生效。回到赛制页保存设置或开始演练。",foreground="#33675c")
        self.feedback.grid(row=2,column=0,columnspan=3,sticky="w")
        w=pane("自动化")
        a=group(w,"战术与技术暂停",0)
        b=group(w,"断线与重赛",1)
        c=group(w,"比赛流程",2)
        for k,t in zip(("pause_count","pause_seconds","tech_seconds","tb_pause"),("每方次数","每次秒数","技术暂停秒数","TB 双方同意可额外暂停一次")):
            field(a,k,t)
        for k,t in zip(("abort_seconds","percentage","abort_count","auto_abort","rematch_count","settle_seconds"),
                       ("中止窗口秒数","掉血时间百分比","每方中止次数","窗口内选手离房自动中止","每方重赛次数","结算等待秒数")):
            field(b,k,t)
        field(c,"auto_begin","满足入场条件后自动开始")
        for parent,txt in [(a,"!timeout  申请暂停\n!resume  双方同意提前恢复\n每局每方限一次。技术暂停\n由裁判发起，单独计时。"),
                           (b,"百分比 0 表示只用秒数。\n启用比例时须先查询 API，\n取两个窗口中较短者。\n断线后可在结算期 !rematch。"),
                           (c,"正赛等两位队长入场，\n资格赛等上场人数到齐。\n\n!roll  决定顺序\nban skip  放弃禁图\npick NM1  完整匹配选图\n\n全员就绪并核验后 start 5。\n请先离线演练。")]:
            ttk.Label(parent,text=txt,foreground="#526480",justify="left").pack(anchor="w",pady=15)
        w=pane("osu! API")
        ttk.Label(w,text="核对名单与图池",font=("Microsoft YaHei UI",16,"bold")).pack(anchor="w")
        ttk.Label(w,text="使用 osu! OAuth 应用的 Client ID 和 Client Secret 查询公开资料。密钥仅在本次查询时使用，不写入配置。").pack(anchor="w",pady=10)
        f=ttk.Frame(w)
        f.pack(fill="x",pady=10)
        self.id=tk.StringVar()
        self.secret=tk.StringVar()
        for title,v,show,width in [("Client ID",self.id,"",10),("Client Secret",self.secret,"•",25)]:
            ttk.Label(f,text=title).pack(side="left")
            ttk.Entry(f,textvariable=v,show=show,width=width).pack(side="left",padx=9)
        self.btns=[]
        for i,t in enumerate(["查询资格赛","查询正赛"]):
            btn=ttk.Button(f,text=t,command=lambda i=i:self.lookup(i))
            btn.pack(side="left",padx=3)
            self.btns.append(btn)
        ttk.Label(w,text="裁判身份请在下方填本人的 osu! 用户名与 IRC 专用密码。请勿输入网站密码。").pack(anchor="w",pady=6)
        self.output=ScrolledText(w,height=10,font=("Microsoft YaHei UI",10),relief="flat",padx=12,pady=12)
        self.output.pack(fill="both",expand=True)
        self.d.root.after(250,self.poll)

    def preset(self,name):
        from tkinter import messagebox
        if not messagebox.askyesno("应用部分赛规",f"使用 {name} 的禁选、倍率与自动化参数？将覆盖相关设置及正赛人数、计时和个人倍率。名单、图池、BO 和禁选顺序保留。"):
            return
        values=DEFAULT.copy()
        f=self.d.forms[1]
        f.mult.set("")
        f.ez.set("1")
        f.timer.set("120")
        f.ready.set("120")
        f.size.set("4")
        f.nf.set(True)
        if name=="ZKC 1v1":
            f.size.set("1")
            f.timer.set("90")
            values.update(ban_limit=1,pause_count=2,tb_ez="1.9",grace=0,pick_expire="transfer")
        elif name=="OWC 4v4":
            values.update(ban_seconds=120,ban_expire="review",tb_seconds=120,percentage=25,
                          fm_quota=True,allow_ez=False,tb_pause=True)
        for k,x in values.items():
            if k in self.choices:
                x=next(n for n,v in self.choices[k].items() if v==x)
            self.vars[k].set(x)
        self.feedback.configure(text=name+" 参数已载入。请核对正赛名单和禁选顺序。开图仍为 5 秒，自动中止和强开默认关闭。")

    def read(self):
        out={}
        for k,v in self.vars.items():
            x=v.get()
            if k in self.choices:
                x=self.choices[k][x]
            elif type(DEFAULT[k])==int:
                if not re.fullmatch("[0-9]{1,4}",x) or (k=="percentage" and int(x)>100):
                    raise ValueError("请检查数字设置 "+k)
                x=int(x)
                if k in ("pause_seconds","tech_seconds") and x==0:
                    raise ValueError("暂停时间必须大于零")
            elif type(DEFAULT[k])==str and x and not (re.fullmatch(r"\d{1,4}(\.\d{1,6})?",x) and float(x)>0):
                raise ValueError("EZ 倍率须为正数")
            out[k]=x
        return out

    def lookup(self,i):
        try:
            c=self.d.forms[i].read()
            client=self.id.get().strip()
            secret=self.secret.get().strip()
            if not client.isdigit() or not secret:
                raise ValueError("请输入 Client ID 和 Client Secret")
        except Exception as e:
            self.d.diag("API 输入错误",str(e))
            self.output.insert("end",str(e)+"\n")
            return
        self.secret.set("")
        self.output.delete("1.0","end")
        self.output.insert("end","正在请求 OAuth 令牌并核对数据…\n")
        for b in self.btns:
            b.configure(state="disabled")
        def work():
            try:
                lengths=verify(client,secret,c,self.jobs.put)
                self.jobs.put((c["maps"],lengths))
                self.jobs.put("核对完成。谱面时长已载入本次会话。")
            except Exception as e:
                code=getattr(e,"code",None)
                reason={401:"登录凭据无效",403:"访问被拒绝",429:"请求过于频繁"}.get(code,"请检查网络、OAuth 凭据和 ID")
                self.jobs.put("核对失败  "+reason+"  "+(str(e) if isinstance(e,ValueError) and str(e).startswith("请检查") else f"{type(e).__name__} {code or ''}"))
            finally:
                self.jobs.put(None)
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        while not self.jobs.empty():
            m=self.jobs.get_nowait()
            if m is None:
                for b in self.btns:
                    b.configure(state="normal")
            elif isinstance(m,tuple):
                self.maps.update({v:m[1][k] for k,v in m[0].items()})
            else:
                if m.startswith("核对失败"):
                    self.d.diag("API",m)
                self.output.insert("end",m+"\n")
                self.output.see("end")
        self.d.root.after(250,self.poll)
