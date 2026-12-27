import json
import re
import sys
import time
import traceback
import vault
from schedule import Fields,summary,show_time
import datetime
from tkinter import filedialog
from guide import Guide
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from pathlib import Path
from connection import Link
from engine import Engine
from players import parse_list,parse_one,invite,label as player_label,norm
from panels import Options
from tkinter import simpledialog
from referee import Ref, load, validate, check, MODS, LONG, OTHER

BASE = Path(__file__).resolve().parent
HOME = Path(sys.executable).parent if getattr(sys, "frozen", False) else BASE
DATA = HOME / "RefData"
COLORS = ("#192440", "#da4272", "#20796a")
PHASE = dict(lobby="等待入场", roll="等待双方 !roll", choice="队长选择顺序", draft="禁选",
             ready="等待 Ready", starting="开图倒计时", playing="进行中", review="待复核", done="已完赛")


def save(file, obj):
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(file)


def button(parent, title, action, color=COLORS[0]):
    b = tk.Button(parent, text=title, command=action, bg=color, fg="white", relief="flat",
                  activebackground="#435475", activeforeground="white", padx=12, pady=6, cursor="hand2")
    b.pack(side="left", padx=(0,7))
    return b


def row(parent):
    f = ttk.Frame(parent)
    f.pack(fill="x", pady=5)
    return f


def label(parent, text):
    ttk.Label(parent, text=text).pack(side="left", padx=(0,6))


def entry(parent, title, width=7, **kw):
    label(parent,title)
    v = tk.StringVar()
    ttk.Entry(parent, textvariable=v, width=width, **kw).pack(side="left", padx=(0,12), expand=width>40, fill="x")
    return v


def box(parent, title, height=4, width=20):
    f = ttk.Frame(parent)
    f.pack(side="left", fill="both", expand=True, padx=(0,8))
    ttk.Label(f,text=title).pack(anchor="w")
    t = tk.Text(f, height=height, width=width, relief="flat", bd=0, font=("Consolas",11), padx=9,pady=5,undo=True,
                foreground="#192440",highlightthickness=1,highlightbackground="#c9d2e2",highlightcolor="#308b85")
    t.pack(fill="both", expand=True)
    return t


def put(widget, text):
    widget.delete("1.0","end")
    widget.insert("1.0",text)


def get(widget):
    return widget.get("1.0","end-1c").strip()


PHASE.update(settle="等待结算",paused="暂停",aborting="正在中止")

class Form(ttk.Frame):
    def __init__(self, parent, q):
        super().__init__(parent, padding=15)
        self.q = q
        self.file = DATA / ("qual.json" if q else "match.json")
        c = json.loads(self.file.read_text("utf-8")) if self.file.exists() else load(BASE/self.file.name)
        self.plan=Fields(q,c.get("schedule"))
        defaults=load(BASE/self.file.name)["rules"]
        old={"资格赛按图池顺序进行，请上场选手下载好谱面后点准备。","房名左侧为红队，右侧为蓝队。仅队长可禁选，请按格式输入 pick NM1 或 ban HD1。"}
        self.makeups=tk.BooleanVar(value=c.get("makeups",True))
        self.clear_seconds=tk.StringVar(value=str(c.get("clear_seconds",60)))
        self.solo_seconds=tk.StringVar(value=str(c.get("solo_seconds",120)))
        c["rules"]=[defaults[0] if x in old else x for x in c["rules"]]
        self.room = entry(row(self),"建房指令",65)
        self.room.set(c["room"])
        f = row(self)
        self.size = entry(f,"每队上场" if not q else "上场总人数",4)
        self.size.set(c["size"])
        self.ready = entry(f,"每图准备秒数",5)
        self.ready.set(c["ready_seconds"])
        self.num = entry(f,"轮数" if q else "BO",4)
        self.num.set(c["passes" if q else "bo"])
        self.nf = tk.BooleanVar(value=c["no_fail"])
        ttk.Checkbutton(f,text="No Fail",variable=self.nf).pack(side="left",padx=4)
        self.only = tk.BooleanVar(value=c.get("invite")=="captains")
        if not q:
            ttk.Checkbutton(f,text="只邀队长",variable=self.only).pack(side="left")
            self.timer = entry(f,"Pick 秒数",5)
            self.timer.set(c["draft_seconds"])
        f = row(self)
        self.ids = {}
        for t in (["players"] if q else ["red","blue"]):
            b = box(f,dict(players="游戏名或 UID · 逗号或换行分隔", red="红队游戏名或 UID · 队长在首位",blue="蓝队游戏名或 UID · 队长在首位")[t],2)
            put(b,", ".join(map(player_label,c["teams"][t])))
            self.ids[t] = b
        self.rules = box(f,"赛前公告 · 每行一条",2,32)
        put(self.rules,"\n".join(c["rules"]))
        label(row(self),"图池    每行填一个难度 ID，按从左到右、从上到下的顺序编号。空组可留白。")
        f = row(self)
        self.maps = {}
        for group in list(MODS)[:4 if q else 6]:
            b = box(f,group,6 if q else 4,10)
            put(b,"\n".join(v for k,v in c["maps"].items() if k.startswith(group)))
            self.maps[group] = b
        if not q:
            f = row(self)
            self.options = ["高点选 Pick 顺序，低点选 Ban 顺序","高点先选，低点先禁","免 Roll，红队为 A"]
            self.order = ttk.Combobox(f,state="readonly",values=self.options,width=35)
            self.order.current(["choice","high","fixed"].index(c["order"]))
            self.order.pack(side="left",padx=(0,12))
            for n in (1,2,0):
                button(f,f"各禁 {n} 图",lambda n=n:self.preset(n))
            self.draft = entry(row(self),"禁选顺序",70)
            self.draft.set(c["draft"])
            label(row(self),"A、B 分别代表该动作的先手、后手。改 BO 后点上方按钮生成，也可直接编辑顺序。决胜局自动用 TB。")
        f = row(self)
        self.mult = entry(f,"个人倍率（游戏名或 UID=倍率，名中空格用 _）",26)
        self.mult.set(" ".join(k+"="+str(v) for k,v in c["multipliers"].items()))
        self.ez = entry(f,"EZ 倍率",6)
        self.ez.set(c["ez"])
        if q:
            label(row(self),"资格赛按整组记录每图总分。多人轮换时，房内只留本图上场的选手。")

    def preset(self,n):
        if self.num.get().isdigit() and 1 <= int(self.num.get()) <= 99:
            bans = ["","banA banB","banA banB banB banA"][n]
            self.draft.set((bans+" "+"pickA pickB "*(int(self.num.get())//2)).strip())

    def read(self):
        teams = {k:parse_list(get(v)) for k,v in self.ids.items()}
        pool = "\n".join("["+k+"]\n"+get(v) for k,v in self.maps.items())
        c = dict(teams=teams, room=self.room.get().strip(), size=int(self.size.get()),
                 ready_seconds=int(self.ready.get()), no_fail=self.nf.get(), ez=self.ez.get(),
                 rules=get(self.rules).splitlines(),multipliers=dict(x.split("=") for x in self.mult.get().split()))
        if self.q:
            for value in (self.clear_seconds.get(),self.solo_seconds.get()):
                check(value.isdigit() and 1<=int(value)<=3600,"清场与补图等待时限应为 1 到 3600 秒")
            c.update(passes=int(self.num.get()),makeups=self.makeups.get(),
                     clear_seconds=int(self.clear_seconds.get()),solo_seconds=int(self.solo_seconds.get()))
        else:
            c.update(bo=int(self.num.get()), invite="captains" if self.only.get() else "all",
                     order=["choice","high","fixed"][self.order.current()], draft=self.draft.get(),
                     draft_seconds=int(self.timer.get()))
        c["schedule"]=self.plan.read()
        validate(c,pool)
        save(self.file,c)
        return c


class Desk:
    def __init__(self,root):
        self.root = root
        self.link = self.ref = None
        self.online = False
        self.session = None
        self.paused = False
        self.late="ask"
        self.remember=tk.BooleanVar(value=True)
        self.pending_login=None
        self.sample=None
        self.logfile=DATA/datetime.datetime.now().strftime("AutoRef-%Y%m%d-%H%M%S-%f.log")
        self.fallback=[]
        self.diag("启动","AutoRef Beta 6")
        self.finished_window=None
        root.report_callback_exception=self.callback_failure
        root.title("AutoRef Beta 6    /    osu! 赛事裁判台")
        root.geometry(f"{min(1140,root.winfo_screenwidth()-40)}x{min(800,root.winfo_screenheight()-85)}")
        root.minsize(900,650)
        root.option_add("*Font",("Microsoft YaHei UI",10))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TEntry",padding=3,bordercolor="#c9d2e2",lightcolor="white",darkcolor="white")
        style.configure("TLabelframe",bordercolor="#d5dce7")
        style.configure("TLabelframe.Label",font=("Microsoft YaHei UI",11,"bold"))
        style.configure(".",font=("Microsoft YaHei UI",10),background="#f1f4fa",foreground=COLORS[0])
        style.configure("TNotebook.Tab",padding=(20,7))
        style.layout("Live.TNotebook.Tab",[])
        style.map("TNotebook.Tab",background=[("selected","white")],foreground=[("selected",COLORS[1])])
        header=tk.Frame(root,bg=COLORS[0],height=58)
        header.pack(fill="x")
        header.pack_propagate(False)
        self.banner=tk.Label(header,text="  AUTO REF    /    比赛设置",anchor="w",bg=COLORS[0],
                             fg="white",font=("Microsoft YaHei UI",12,"bold"),width=1)
        button(header,"导出日志",self.export_log,"#405779").pack(side="right")
        self.homebtn=button(header,"设置向导",self.go_home,"#405779")
        self.take=button(header,"人工接管",self.take_over,"#c23857")
        bottom = ttk.Frame(root,padding=(15,8))
        self.bottom=bottom
        bottom.pack(side="bottom",fill="x")
        self.nick = entry(bottom,"osu! 用户名",16)
        self.pw = entry(bottom,"IRC 密码",15,show="•")
        ttk.Checkbutton(bottom,text="记住账号",variable=self.remember).pack(side="left",padx=(0,6))
        button(bottom,"保存",lambda:self.start("save"))
        button(bottom,"离线演练",lambda:self.start("demo"),COLORS[2])
        button(bottom,"正式建房",lambda:self.start("live"),COLORS[1])
        button(bottom,"恢复上场",lambda:self.start("resume"))
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both",expand=True,padx=12,pady=8)
        self.forms = [Form(self.tabs,True),Form(self.tabs,False)]
        self.live = ttk.Frame(self.tabs,padding=14)
        for f,title in zip([*self.forms,self.live],["资格赛","正赛","裁判台"]):
            self.tabs.add(f,text=title)
        self.options=Options(self)
        opts=self.options.saved
        self.late=opts.get("qual_late","ask")
        self.schedule_btn=button(header,"赛程",self.edit_schedule,"#405779")
        self.banner.pack(side="left",fill="both",expand=True,padx=(0,10))
        self.auto=False
        self.clock=ttk.Label(self.live,font=("Microsoft YaHei UI",11,"bold"),foreground=COLORS[2])
        self.clock.pack(anchor="w")
        self.delivery=ttk.Label(self.live,text="",foreground="#385676")
        self.delivery.pack(anchor="w")
        self.status = ttk.Label(self.live,font=("Microsoft YaHei UI",17,"bold"),text="尚未开始")
        self.status.pack(anchor="w")
        self.poolbar=ttk.Label(self.live,foreground="#3b5a76",wraplength=850)
        self.poolbar.pack(anchor="w",pady=3)
        f = row(self.live)
        self.main_actions=f
        self.finish_btn=button(f,"完赛处理",self.show_finish,COLORS[1])
        self.finish_btn.pack_forget()
        self.queue_btn=button(f,"安排补图",self.assign_makeup,COLORS[2])
        self.queue_btn.pack_forget()
        self.drop_btn=button(f,"模拟掉线",self.mock_drop,"#435475")
        self.drop_btn.pack_forget()
        self.hand=row(self.live)
        self.hand.pack_forget()
        button(self.hand,"补邀全员",self.invite_all,COLORS[2])
        self.custom_uid=entry(self.hand," 游戏名 / UID",16)
        button(self.hand,"单独邀请",self.invite_one,COLORS[2])
        button(self.hand,"查房间",lambda:self.direct("!mp settings"))
        button(self.hand,"套用房间设置",self.apply_room)
        button(self.hand,"取消倒计时",lambda:self.direct("!mp aborttimer"))
        for title,act in [("开始流程","begin"),("检查开图","check"),("结束连接","end")]:
            button(f,title,lambda a=act:self.action(a))
        self.next = button(f,"演练下一步",self.demo,COLORS[2])
        self.play=button(f,"自动演练",self.play_demo,COLORS[2])
        f=row(self.live)
        self.more_actions=f
        for title,act in [("刷新名单","sync"),("重打本图","replay"),("跳过复赛图","skip")]:
            button(f,title,lambda a=act:self.action(a),"#435475")
        for title,key in [("暂停 / 恢复","pause"),("技术暂停","tech"),("处理争议","review"),("补分","score"),("导出成绩","csv")]:
            button(f,title,lambda k=key:self.control(k),"#435475")
        self.draft_label=ttk.Label(self.main_actions,text="",foreground="#53637e")
        self.draft_label.pack(side="left")
        self.hint = ttk.Label(self.live,text="离线演练不会连接服务器。")
        self.hint.pack(anchor="w",pady=5)
        self.log = ScrolledText(self.live,height=8,font=("Microsoft YaHei UI",10),bg="#17223b",fg="#f2f6fc",state="disabled",padx=12,pady=9,wrap="word")
        self.log.pack(fill="both", expand=True)
        f = row(self.live)
        self.chat_row=f
        self.manual = entry(f,"裁判消息 / !mp 指令",55)
        button(f,"发送",self.manual_send)
        self.guide=Guide(self)
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(150,self.tick)

    def show_finish(self):
        r=self.ref
        if not r or r.s["phase"]!="done" or r.s.get("queue") or r.s.get("closed"):
            return
        if self.finished_window and self.finished_window.winfo_exists():
            self.finished_window.lift()
            return
        if r.s.get("closing"):
            return
        s=r.s
        w=tk.Toplevel(self.root)
        self.finished_window=w
        w.title("比赛已结束")
        w.transient(self.root)
        w.configure(bg="white",padx=26,pady=22)
        if "--self-test" in sys.argv:
            w.withdraw()
        else:
            self.root.deiconify()
        def line(text,size=11):
            tk.Label(w,text=text,bg="white",fg=COLORS[0],font=("Microsoft YaHei UI",size),wraplength=460,
                     justify="left").pack(anchor="w",pady=4)
        line("演练已结束" if r.preview else "比赛已结束",18)
        line((s["channel"] or "离线演练")+"    "+r.c["room"].split(" ",2)[-1])
        count=sum(v.get("makeup",False) for result in s["results"] for v in result["players"])
        line(f"资格赛已结束，完成 {len(s['results'])} 张，补图 {count} 人次。" if r.q else "红队 {red}  比  {blue} 蓝队".format(**s["wins"]))
        line("此操作只模拟关房，不连接服务器。" if r.preview else "成绩已保存。确认关闭后将向当前房间发送 !mp close。")
        bar=tk.Frame(w,bg="white")
        bar.pack(fill="x",pady=(16,0))
        button(bar,"暂时保留",w.destroy,"#435475")
        button(bar,"导出成绩",lambda:self.control("csv"),COLORS[2])
        button(bar,"模拟关闭房间" if r.preview else "关闭房间",lambda:self.finish_close(r),COLORS[1])
        w.update_idletasks()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w.winfo_reqwidth())//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-w.winfo_reqheight())//2
        w.geometry(f"+{max(x,0)}+{max(y,0)}")
        w.lift()
        if "--self-test" not in sys.argv:
            self.root.bell()

    def finish_close(self,r):
        if self.ref is not r or not self.online or r.s["phase"]!="done" or r.s.get("queue") or r.s.get("closed") or r.s.get("closing"):
            return
        if self.finished_window and self.finished_window.winfo_exists():
            self.finished_window.destroy()
        r.s["closing"]=True
        self.finish_btn.configure(state="disabled")
        self.hint.configure(text="已请求关房，等待 BanchoBot 确认。")
        if r.s.get("manual"):
            self.direct("!mp close")
        else:
            self.send("!mp close")
        if r.preview:
            self.room_closed()

    def close_timeout(self,r):
        if self.ref is r and r.s.get("closing") and not r.s.get("closed"):
            r.s["closing"]=False
            self.finish_btn.configure(state="normal")
            self.hint.configure(text="尚未收到关房确认，请核实房间状态后再试。")
            self.note("•","未收到关房确认，未自动重发。")

    def room_closed(self):
        self.ref.s.update(closing=False,closed=True)
        self.finish_btn.pack_forget()
        self.online=False
        if self.link:
            self.link.stop.set()
            self.link=None
        self.note("•","房间已关闭。")
        self.hint.configure(text="房间已关闭。可导出成绩，或点结束连接返回首页。")
        self.clock.configure(text="已关闭")

    def mock_drop(self):
        if self.ref and self.ref.preview and self.ref.q and not self.ref.s["makeup"]:
            self.ref.mock_dc=True
            self.note("•","本图将模拟一名选手掉线，跑完图池后补打。")

    def assign_makeup(self):
        r=self.ref
        if not r or not r.q or r.s["phase"]!="review" or r.s.get("manual") or r.s["makeup"]:
            return
        names=", ".join(name for name,_ in r.missing_players())
        if names and messagebox.askyesno("补图确认",f"将 {names} 缺失的成绩加入赛后补图队列？其他人的成绩将保留。") and self.ref is r and r.s["phase"]=="review":
            r.s.pop("call",None)
            r.enqueue_missing(True)
            self.refresh()

    def edit_schedule(self):
        if self.ref:
            messagebox.showinfo("当前比赛",summary(self.ref.plan))
            return
        i=self.tabs.index("current")
        if i>1:
            messagebox.showinfo("赛程","请先切换到资格赛或正赛。")
            return
        f=self.forms[i]
        w=tk.Toplevel(self.root)
        w.title("比赛时间与迟到处理")
        w.configure(bg="white",padx=22,pady=15)
        w.transient(self.root)
        w.grab_set()
        plan=Fields(f.q,f.plan.read())
        plan.time_ui(w)
        plan.penalty_ui(w)
        def apply():
            try:
                val=plan.read()
                f.plan.load(val)
                w.destroy()
                messagebox.showinfo("赛程已应用",summary(val))
            except ValueError as e:
                messagebox.showerror("检查时间",str(e),parent=w)
        ttk.Button(w,text="应用",command=apply).pack(pady=8)

    def fill_login(self):
        if not self.remember.get() or self.pw.get():
            return
        try:
            pair=vault.read()
            if pair and (not self.nick.get() or self.nick.get()==pair[0]):
                self.nick.set(pair[0])
                self.pw.set(pair[1])
        except (OSError,UnicodeError):
            self.diag("凭据","无法读取 Windows 凭据，请手动登录")

    def forget_login(self):
        try:
            vault.forget()
        except OSError as exc:
            messagebox.showerror("未能移除凭据",str(exc))
            return
        self.remember.set(False)
        self.pending_login=None
        self.pw.set("")
        self.nick.set("")
        messagebox.showinfo("已移除","此 Windows 用户保存的 AutoRef 登录信息已移除。")

    def login_ok(self):
        pair,self.pending_login=self.pending_login,None
        if not pair:
            return
        try:
            if self.remember.get():
                vault.save(*pair)
                self.note("•","登录成功，账号已记住。")
            else:
                vault.forget()
        except OSError as exc:
            self.note("•","Windows 未能更新登录凭据，请检查凭据管理器。错误码 "+str(exc.winerror))

    def take_over(self):
        if self.ref and self.ref.s.get("closed"):
            return
        if not self.ref:
            self.guide.panel.place(x=0,y=0,relwidth=1,relheight=1)
            self.guide.panel.lift()
            self.guide.attach()
            return
        self.tabs.select(2)
        r=self.ref
        on=not r.s.get("manual")
        if not on and self.link and not self.link.manual.empty():
            self.note("•","请等待人工指令发送完毕后再恢复自动。")
            return
        if not on and not self.online:
            self.note("•","尚未入房。请等待连接完成。")
            return
        if on and self.link:
            self.link.hold=True
            self.link.discard_pending()
            self.requested=self.sent_invites
            self.delivery.configure(text=f"接管前已发送 {self.sent_invites} 条邀请指令，未发出的自动指令已清空。")
        self.auto=False
        r.manual(on)
        if self.link:
            self.link.hold=on
        if on and not self.more_actions.winfo_manager():
            self.toggle_tools()
        self.note("•","人工已接管，未发送的自动操作已撤销。" if on else "已恢复自动流程，请核实房间设置。")
        self.refresh()

    def direct(self,msg):
        if not self.online or not self.ref:
            self.note("•","还没有进入比赛频道，无法发送指令。")
            return
        if self.link:
            self.track_invite(msg)
            self.link.manual.put(msg)
        else:
            self.note("模拟 →",msg)

    def track_invite(self,msg):
        if msg.lower().startswith("!mp invite "):
            self.requested+=1
            self.delivery.configure(text=f"邀请指令已发出 {self.sent_invites} / {self.requested}   ·   等待 BanchoBot 回执")

    def invite_one(self):
        try:
            uid=parse_one(self.custom_uid.get())
        except ValueError as exc:
            self.note("•",str(exc))
            return
        self.direct(invite(uid))

    def invite_all(self):
        if not self.online:
            self.note("•","请等待入房成功。")
            return
        ids=sum(self.ref.teams.values(),[])
        if self.link and messagebox.askyesno("确认补邀",f"房间 {self.link.channel}，将邀请名单中全部 {len(ids)} 位选手（含替补）。\n"+", ".join(map(str,ids))) is False:
            return
        for uid in ids:
            self.direct(invite(uid))
        self.note("•",f"{len(ids)} 条邀请已排队，每隔约 2 秒发一条。请查看 BanchoBot 回执。")

    def apply_room(self):
        r=self.ref
        cmd=f"!mp set {0 if r.q else 2} 3 {r.c['size']*(1 if r.q else 2)}"
        if self.online and messagebox.askyesno("房间设置","确认设置人数和 ScoreV2？\n"+cmd):
            self.direct(cmd)

    def go_home(self):
        if self.ref:
            self.tabs.select(2)
            self.toggle_tools()
        else:
            self.guide.home()

    def toggle_tools(self):
        if self.more_actions.winfo_manager():
            self.more_actions.pack_forget()
            self.chat_row.pack_forget()
            self.homebtn.configure(text="裁判工具")
        else:
            self.more_actions.pack(fill="x",pady=5,before=self.hint)
            self.chat_row.pack(fill="x",pady=5)
            self.homebtn.configure(text="收起工具")

    def diag(self,tag,detail):
        state=self.ref.s if self.ref else {}
        line=f"{datetime.datetime.now().isoformat(timespec='milliseconds')}  {state.get('channel') or self.session or 'setup'}  {state.get('phase','-')}  {state.get('key') or '-'}  {tag}  {detail}\n"
        line=re.sub(r"(?i)(?:!mp password|client[_ ]?secret|access_token|password|authorization|bearer|\bPASS\b)[^\n]*","[已隐藏凭据]",line)
        for v in [getattr(self,"pw",None),getattr(getattr(self,"options",None),"secret",None)]:
            if v and v.get():
                line=line.replace(v.get(),"[已隐藏]")
        try:
            with self.logfile.open("a",encoding="utf8") as stream:
                stream.write(line)
        except OSError:
            self.fallback.append(line)

    def callback_failure(self,kind,err,tb):
        self.diag("界面异常","".join(traceback.format_exception(kind,err,tb)))
        messagebox.showerror("操作失败",str(err)+"\n请点击右上角「导出日志」查看详情。")

    def export_log(self):
        path=filedialog.asksaveasfilename(title="导出本次运行日志",defaultextension=".log",initialfile=self.logfile.name,filetypes=[("运行日志","*.log")])
        if path:
            content=(self.logfile.read_text("utf8") if self.logfile.exists() else "")+"".join(self.fallback)
            if Path(path).resolve()!=self.logfile.resolve():
                Path(path).write_text(content,encoding="utf-8-sig")
            messagebox.showinfo("已导出","包含运行事件、房间号和错误详情。分享前请检查选手信息。\n"+path)

    def alert_ref(self,who):
        self.auto=False
        self.diag("呼叫裁判",who)
        self.root.deiconify()
        self.root.lift()
        self.root.bell()
        self.tabs.select(2)
        if not self.more_actions.winfo_manager():
            self.toggle_tools()

    def play_demo(self):
        if self.session!="demo" or not self.ref or self.ref.s.get("manual"):
            return
        self.auto=not self.auto
        self.play.configure(text="停止演练" if self.auto else "自动演练")
        if self.auto:
            self.cycle(self.ref)

    def cycle(self,ref):
        if not self.auto or ref is not self.ref:
            return
        if ref.s["phase"] in ("done","review","paused"):
            self.auto=False
            self.play.configure(text="自动演练")
            return
        self.demo()
        self.root.after(800,lambda:self.cycle(ref))

    def control(self,k):
        if not self.ref or (not self.online and k!="csv"):
            return
        r=self.ref
        s=r.s
        p=s["phase"]
        if s.get("manual") and k!="csv":
            self.note("•","人工接管中，可直接输入 !mp 指令。自动流程按钮暂时停用。")
            return
        if k=="csv":
            import csv
            path=DATA/((s["channel"] or "demo").strip("#")+"_scores.csv")
            try:
                with path.open("w",encoding="utf-8-sig",newline="") as f:
                    out=csv.writer(f)
                    out.writerow(["Round","Map","ID","Team","UID","Name","EZ","Raw","Multiplier","Score","Status"])
                    for i,x in enumerate(s["results"],1):
                        for v in x["players"]:
                            shown=v["name"]
                            if shown.startswith(("=","+","-","@")) or shown.isdigit():
                                shown="'"+shown
                            out.writerow([i,x["key"],x["id"],v["team"],v["uid"],shown,v["ez"],v["raw"],v["factor"],v["value"],"补图" if v.get("makeup") else "正常"])
                        for uid in x.get("pending",[]):
                            out.writerow([i,x["key"],x["id"],"players",uid,"'"+r.display.get(str(uid),""),"","","","","待补图"])
                self.note("已导出",str(path))
            except OSError as e:
                self.note("导出失败",str(e))
        elif s.get("call") and k!="pause":
            self.note("提示","请先解除人工裁判呼叫。")
        elif k=="pause":
            if s.get("call"):
                r.release()
            elif p=="paused":
                r.resume()
            else:
                r.pause("ref",0)
        elif k=="tech":
            r.pause("tech",r.opt["tech_seconds"])
        elif k=="review" and p=="review" and s.get("previous")=="draft":
            s.update(phase="draft",warned=False)
            r.prompt()
        elif k=="score" and p=="review" and s.get("lineup"):
            for name in s["lineup"]:
                val=simpledialog.askinteger("核实原始分",s["lineup"][name].get("display",name),initialvalue=s["scores"].get(name),minvalue=0,maxvalue=99999999)
                if val is None or s["phase"]!="review":
                    return
                r.record(["score",name,s["scores"].get(name),val])
                s["scores"][name]=val
            if messagebox.askyesno("补分","确认本图已经结束，按录入的原分结算？"):
                r.finish()
        else:
            self.note("提示","禁选争议可重新计时。成绩争议可补分或重打。")
        self.refresh()

    def note(self,name,text):
        if name in ("→","•","@offline","@joined","错误","BanchoBot","成绩","模拟 →","导出失败") or text.lower() in ("!ref","!timeout","!resume"):
            self.diag(name,text)
        self.log.configure(state="normal")
        self.log.insert("end",f"{time.strftime('%H:%M:%S')}  {name}  {text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def send(self,msg):
        if self.link:
            if self.ref.s.get("manual") and (not self.online or msg!="!mp aborttimer"):
                return
            if msg.startswith("!mp timer "):
                self.last_timer=(msg,self.ref.s["phase"],self.ref.s["step"],self.ref.s.get("attempt"))
            self.track_invite(msg)
            (self.link.urgent if msg=="!mp aborttimer" else self.link.out).put(msg)
        else:
            self.note("模拟 →",msg)

    def start(self,mode):
        try:
            check(not self.ref,"请先在裁判台结束当前连接")
            resume = mode=="resume"
            attach = mode=="attach"
            if mode=="demo" and self.sample:
                c,s=self.sample,None
                self.sample=None
            elif resume:
                data = json.loads((DATA/"last.json").read_text("utf-8"))
                c,s = data["config"],data["state"]
                check(s["channel"] and s["phase"]!="done" and not s.get("closed"),"没有可恢复的房间")
            else:
                i = self.tabs.index("current")
                check(i<2,"请先选资格赛或正赛")
                c,s = self.forms[i].read(),None
                c["options"]=self.options.read()
                c.update(late=self.late)
                c["options"].update(qual_late=self.late)
                save(self.options.file,c["options"])
                c["duration"]={k:self.options.maps.get(v,0) for k,v in c["maps"].items()}
                if mode=="live" and c["options"]["auto_abort"] and c["options"]["percentage"]:
                    check(all(c["duration"].values()),"请先在 osu! API 核对谱面时长")
            if mode=="save":
                messagebox.showinfo("已保存","下次启动会自动加载。")
                return
            if mode!="demo":
                check(not (c.get("teams",{}).get("red")==list(range(101,109)) or c["teams"].get("blue")==list(range(201,209)) or c["teams"].get("players")==[101,102,103,104]) or resume or attach,
                      "当前为示例名单。请先换成实际参赛者游戏名或 UID。")
                nick,pw = self.nick.get().strip(),self.pw.get()
                check(re.fullmatch(r"[\w \[\]-]+",nick) and pw and not re.search(r"\s",pw),"请填写用户名和专用 IRC 密码")
                check(attach or not set(c["maps"].values()).intersection(str(i) for i in range(100001,100017)) or
                      messagebox.askyesno("示例检查","检测到和示例相同的地图 ID。确认都已核实？"),"已取消")
                title = "重新加入 "+s["channel"] if resume else c["room"]+"\n将向配置中的选手发送邀请，并更新最近场次存档。"
                if attach:
                    title="人工接管 "+self.attach_channel+"，只加入频道。请先查房间，确认无误后补邀。"
                if c.get("schedule"):
                    plan=c["schedule"]
                    title+="\n"+summary(plan)
                    if time.time()>=plan["start"]:
                        title+="\n注意：开赛时间已过。按原赛程核验，仍缺席时可能立即触发处罚。"
                if not messagebox.askyesno("正式连接",title+"\n请确认名单和地图已核实。IRC 使用明文传输，继续吗？"):
                    return
                self.link = Link(nick,pw,c["room"],s["channel"] if resume else self.attach_channel if attach else None)
                self.pending_login=(nick,pw)
                self.pw.set("")
            self.ref = Engine(c,self.send,s)
            self.sent_invites=self.requested=0
            self.delivery.configure(text="")
            self.ref.alert=self.alert_ref
            if self.link:
                def valid(msg,r=self.ref):
                    state=r.s
                    if msg=="!mp start 5":
                        return state["phase"]=="starting"
                    if msg=="!mp abort":
                        return state["phase"]=="aborting"
                    if msg=="!mp aborttimer":
                        return bool(state.get("call") or state.get("manual"))
                    if msg.startswith("!mp timer "):
                        return (msg,state["phase"],state["step"],state.get("attempt"))==getattr(self,"last_timer",None)
                    return True
                self.link.valid=valid
            self.ref.preview=mode=="demo"
            self.play.configure(text="自动演练",state="normal" if mode=="demo" else "disabled")
            self.online = mode=="demo"
            self.session = mode
            self.tabs.select(2)
            self.tabs.configure(style="Live.TNotebook")
            if self.more_actions.winfo_manager():
                self.toggle_tools()
            self.homebtn.configure(text="裁判工具")
            self.bottom.pack_forget()
            self.guide.panel.place_forget()
            self.next.configure(state="normal" if self.online else "disabled")
            self.note("•","离线演练  "+c["room"] if self.online else "正在连接 Bancho…")
            if attach:
                self.take_over()
            if self.online:
                self.ref.setup()
            self.refresh()
        except Exception as e:
            self.diag("启动比赛失败",traceback.format_exc())
            messagebox.showerror("请检查设置",str(e))

    def refresh(self):
        r = self.ref
        if not r:
            return
        s = r.s
        p = s["phase"]
        if self.session!="demo" and s["channel"] and not (self.session=="attach" and s.get("manual")):
            data=dict(config=r.c,state=s)
            signature=json.dumps(data,ensure_ascii=False)
            if signature!=getattr(r,"saved",None):
                save(DATA/(s["channel"][1:]+".json"),data)
                save(DATA/"last.json",data)
                r.saved=signature
        if s.get("closed"):
            return
        view=(p,s.get("channel"),s.get("manual"),s.get("call"),s.get("reason"),s.get("key"),s.get("step"),
              s.get("turn"),s.get("attempt"),len(s["results"]),len(s["queue"]),s.get("makeup_stage"))
        if view==getattr(r,"view",None):
            return
        r.view=view
        for widget,visible in [(self.finish_btn,p=="done" and not s["queue"]),
                              (self.drop_btn,r.preview and r.q and r.allow_makeups and p in ("ready","starting") and not s["makeup"]),
                              (self.queue_btn,r.q and p=="review" and s.get("reason")=="Missing scores" and not s["makeup"])]:
            if visible:
                widget.pack(side="right",padx=4)
            else:
                widget.pack_forget()
        available=r.legal() if p=="draft" else [k for k in r.pool if k not in s["used"]]
        self.poolbar.configure(text=("可选    " if p=="draft" else "图池    ")+"   ".join(available)[:128])
        self.draft_label.configure(text="  ".join((("红" if t=="red" else "蓝")+" "+("禁" if a=="ban" else "选")+(k or "跳过")) for t,a,k in s["log"][-4:]))
        source = "离线演练" if self.session=="demo" else (s["channel"] or "连接中")
        banner="  AUTO REF       /       "+source+"     "+PHASE[p]
        color=COLORS[0]
        desc = f"完成 {len(s['results'])} / {len(r.pool)*r.c['passes']}" if r.q else "红队  {red}  –  {blue}  蓝队".format(**s["wins"])
        current = (("红队" if s["turn"]=="red" else "蓝队")+("禁图" if s["action"]=="ban" else "选图")) if p=="draft" else (s["key"] or "")
        self.status.configure(text=f"{source}     {desc}      {current}   {PHASE[p]}")
        h = dict(lobby="等选手入场后点「开始流程」。",ready="全员 Ready 后自动核对 UID、队色、图和 Mods。也可以点「检查开图」。",
                 draft="只接受当前队长完整输入，例如 pick NM1 或 ban HD2。",review="请核对房间记录，待本图停止后重打。"+s.get("reason",""),
                 done="比赛已结束。正式成绩已保存在 RefData，房间由裁判手动关闭。").get(p,"")
        if p=="done" and self.session=="demo":
            h="演练结束，可导出成绩。点结束连接后可开始新场次。"
        if p=="lobby" and r.opt["auto_begin"]:
            h="入场条件满足后自动开始"
        if p=="lobby" and r.plan:
            h=summary(r.plan)+("（演练跳过等待）" if r.preview else "")
        if s.get("forfeit"):
            h=("红队" if s["forfeit"]=="red" else "蓝队")+"迟到判负，本场已结束。"
        if s.get("absent"):
            h="已记缺席："+", ".join(map(str,s["absent"]))
        if self.session=="demo" and p not in ("done","review"):
            h="点击「自动演练」模拟整场，或单步查看。"
        if s["queue"]:
            job=s["queue"][0]
            self.poolbar.configure(text=f"待补图 {len(s['queue'])} 人次     "+"    ".join(f"{x['name']} · {x['key']}" for x in s["queue"][:4]))
            if s["makeup"] and p=="ready":
                h=("等待其他选手退出，只保留 " if s["makeup_stage"]=="clear" else "等待补图选手准备：")+job["name"]+"。超时将呼叫人工裁判。"
        if s.get("call"):
            color,banner="#a63345","  人工裁判请求     "+s["call"]
            h="已暂停自动推进。请先核实情况，再点「暂停 / 恢复」解除呼叫。"
        if s.get("manual"):
            self.take.configure(text="恢复自动",bg=COLORS[2])
            color,banner="#90344d","  人工接管     "+source
            h="先查房间，核实后可补邀或输入 !mp 指令。恢复自动前请确认房间与当前阶段一致。" if self.online else "人工接管已启用，等待入房。"
            if not self.hand.winfo_manager():
                self.hand.pack(fill="x",before=self.hint,pady=4)
        else:
            self.take.configure(text="人工接管",bg="#c23857")
            self.hand.pack_forget()
        if (banner,color)!=(self.banner.cget("text"),self.banner.cget("bg")):
            self.banner.configure(text=banner,bg=color)
        self.hint.configure(text=h)
        marker=(p,s.get("reason"),s.get("call"),s.get("key"),s.get("step"))
        if marker!=getattr(r,"marker",None):
            self.diag("状态",marker)
            r.marker=marker
        if p=="done" and not getattr(r,"notified",False) and not s["queue"]:
            r.notified=True
            self.show_finish()
        if s["results"] and len(s["results"])!=getattr(r,"shown",0):
            r.shown=len(s["results"])
            result=s["results"][-1]
            self.note("成绩",result["key"]+"  "+str(result["totals"]))

    def tick(self):
        try:
            dirty=False
            while self.link and not self.link.events.empty():
                nick,msg = self.link.events.get_nowait()
                dirty=True
                if nick=="•" and msg=="登录成功":
                    self.login_ok()
                self.note(nick,msg)
                if nick=="→" and msg.lower().startswith("!mp invite "):
                    self.sent_invites+=1
                    self.delivery.configure(text=f"邀请指令已发出 {self.sent_invites} / {self.requested}   ·   以 BanchoBot 回执为准")
                elif nick in ("BanchoBot","•") and re.search(r"invite|not found|offline|blocked|permission|not a referee|not online",msg,re.I):
                    self.delivery.configure(text="服务器回执    "+msg[:84])
                r = self.ref
                if nick=="→" and msg=="!mp close":
                    self.root.after(15000,lambda ref=r:self.close_timeout(ref))
                if nick=="BanchoBot" and msg.rstrip(".!")=="Closed the match":
                    self.room_closed()
                    break
                if nick=="@offline":
                    self.refresh()
                    self.reset()
                    self.banner.configure(text="  已断线    "+msg+"   ·   输入 IRC 密码后可恢复上场")
                    break
                if nick=="@joined":
                    self.online=True
                    r.s["channel"]=msg
                    if r.s.get("manual"):
                        self.link.hold=True
                        self.direct("!mp settings")
                        self.note("•","已入房，人工模式不会自动邀请。核对房间后点「补邀全员」。")
                    elif self.session=="live":
                        r.setup()
                        self.note("•","已安排房间设置与邀请。请留意逐条发送记录和服务器回执。")
                    else:
                        if r.s["phase"] in ("starting","playing","aborting"):
                            r.review("重新连接，请核实上一局结果")
                        elif r.s["phase"] in ("draft","ready","settle"):
                            r.pause("ref",0)
                        r.inspect("sync")
                elif nick=="BanchoBot":
                    r.system(msg)
                elif nick not in ("→","•"):
                    r.player(nick,msg)
            if dirty:
                self.refresh()
            if self.ref and self.online:
                r=self.ref
                if self.link:
                    r.waiting=not self.link.out.empty()
                    if r.waiting and r.s["phase"] in ("draft","ready","lobby"):
                        if r.s.get("deadline"):
                            r.s["deadline"]+=time.monotonic()-getattr(self,"last_tick",time.monotonic())
                    if r.tick():
                        self.refresh()
                self.last_tick=time.monotonic()
                text=("模拟时钟" if r.preview else ("剩余 %d 秒"%int(r.remaining()+.99) if r.s.get("deadline") else "已连接"))+"     "+r.c["room"].split(" ",2)[-1][:60]
                if r.scheduled():
                    delta=int(r.plan["start"]-time.time())
                    minutes,seconds=divmod(abs(delta),60)
                    text=f"{r.plan['tz']}   {show_time(r.plan)} 开赛     {'距开赛' if delta>0 else '已过'} {minutes:02d}:{seconds:02d}"
                if text!=self.clock.cget("text"):
                    self.clock.configure(text=text)
        except Exception as e:
            self.diag("比赛异常",traceback.format_exc())
            self.note("错误",str(e))
            self.reset()
        finally:
            self.root.after(150,self.tick)

    def reset(self):
        if self.finished_window and self.finished_window.winfo_exists():
            self.finished_window.destroy()
        self.finished_window=None
        self.finish_btn.configure(state="normal")
        for w in (self.finish_btn,self.queue_btn,self.drop_btn):
            w.pack_forget()
        self.pending_login=None
        self.delivery.configure(text="")
        self.hand.pack_forget()
        self.take.configure(text="人工接管",bg="#c23857")
        self.tabs.configure(style="TNotebook")
        self.homebtn.configure(text="设置向导")
        self.bottom.pack(side="bottom",fill="x",before=self.tabs)
        self.banner.configure(bg=COLORS[0])
        self.auto=False
        self.clock.configure(text="")
        self.draft_label.configure(text="")
        if self.link:
            self.link.stop.set()
        self.link=self.ref=None
        self.online=False
        self.status.configure(text="已停止")
        self.banner.configure(text="  AUTO REF       /       未连接")
        self.hint.configure(text="回到赛制标签页开始新场次，或恢复最近一次正式比赛。")

    def close(self):
        if not self.link or messagebox.askyesno("退出","关闭后将停止自动裁判。要继续挂着请最小化。确认退出？"):
            self.reset()
            self.root.destroy()

    def manual_send(self):
        if self.online:
            msg=self.manual.get().strip()
            if not msg or len(msg.encode())>350 or re.search(r"[\r\n]",msg):
                return
            if not self.ref.s.get("manual") and re.match(r"!mp\s+(start|timer)\b",msg,re.I):
                self.note("•","请通过裁判台控制开图和计时")
                return
            if msg.startswith("!") and not messagebox.askyesno("执行指令",msg):
                return
            if self.ref.s.get("manual"):
                self.direct(msg)
            else:
                self.send(msg)
            self.manual.set("")

    def action(self,a):
        if not self.ref:
            return
        if a=="end":
            if not self.link or messagebox.askyesno("断开","停止自动裁判并清空未发送消息？房间不会自动关闭。"):
                self.reset()
                self.guide.home()
            return
        if not self.online:
            return
        r,s=self.ref,self.ref.s
        if s.get("manual"):
            self.note("•","人工模式请使用补邀、查房间或底部指令框。")
            return
        if s.get("call"):
            self.note("提示","请先解除裁判呼叫")
            return
        p=s["phase"]
        if self.session=="demo" and a in ("begin","check","sync"):
            self.demo()
            return
        if a=="begin" and p=="lobby":
            r.inspect("begin")
        elif a=="check" and p=="ready":
            r.inspect("start")
        elif a=="sync":
            r.inspect("sync")
        elif a=="replay" and p in ("review","ready","starting","playing") and s["key"] and s.get("previous")!="draft" and messagebox.askyesno("重打","确认服务器已停赛？将清空本图未结算分数。"):
            r.replay("裁判决定重赛")
        elif a=="skip" and r.q and not s["makeup"] and p=="ready" and len(s["results"])>=len(r.pool):
            if messagebox.askyesno("跳图","确认跳过本轮这张图？"):
                s["results"].append(dict(key=s["key"],id=r.pool[s["key"]],totals={},players=[],skipped=True))
                r.advance()
        else:
            self.note("•","当前阶段无需此操作")
        self.refresh()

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
                    rows[norm(name)]=dict(uid=uid,display=name)
            r.verify(dict(purpose="begin",rows=rows))
        elif p=="roll":
            for t,n in zip(OTHER,[83,44]):
                captain=r.display[str(r.teams[t][0])]
                chat(captain,"!roll")
                bot(f"{captain} rolls {n} point(s)")
        elif p=="choice":
            for act,t in s["deciders"].items():
                chat(r.display[str(r.teams[t][0])],act+" first")
        elif p=="draft":
            k=r.legal()[0]
            chat(r.display[str(r.teams[s["turn"]][0])],s["action"]+" "+k)
        elif p=="ready":
            bot("All players are ready")
            bot("Room name: Demo")
            bot("Beatmap: https://osu.ppy.sh/b/"+r.pool[s["key"]]+" Demo")
            bot("Team mode: "+("HeadToHead" if r.q else "TeamVs")+", Win condition: ScoreV2")
            bot("Active mods: "+", ".join(k for k,v in LONG.items() if v in r.mods()))
            solo=s["makeup"]
            bot("Players: "+str(1 if solo else r.c["size"]*len(r.teams)))
            i=0
            for t,ids in r.teams.items():
                for j,uid in enumerate([solo["uid"]] if solo else ids[:r.c["size"]]):
                    i+=1
                    extra=""
                    if "Freemod" in r.mods():
                        if s["key"].startswith("FM") and r.opt["fm_quota"]:
                            extra=" / Hidden" if j==0 else " / HardRock"
                        elif j==min(1,r.c["size"]-1) and r.opt["allow_ez"]:
                            extra=" / Easy"
                    meta="" if r.q else " [Team "+t.title()+extra+"]"
                    name=solo["name"] if solo else r.display[str(uid)]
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
        self.refresh()


if __name__=="__main__":
    root=tk.Tk()
    if "--self-test" in sys.argv:
        import tempfile,traceback
        root.withdraw()
        DATA=Path(tempfile.mkdtemp(prefix="AutoRefTest-"))
        report=[]
        messagebox.showerror=lambda *args: report.append(str(args))
        try:
            d=Desk(root)
            g=d.guide
            for idx in [0,1]:
                g.begin(idx)
                while g.pages[g.i]!="review":
                    key=g.pages[g.i]
                    if key=="schedule":
                        g.f.plan.enabled.set(True)
                    if key=="extra":
                        g.extra.set("EX EX1")
                    if key=="code":
                        g.code.set("EX")
                    if key=="players":
                        g.body.winfo_children()[0].winfo_children()[1].insert("1.0","KYOMU, 102, Player One, 104")
                    if key=="red":
                        textset=g.body.winfo_children()[0].winfo_children()[1]
                        put(textset,"Red Captain, 102, New Sub, 104")
                    g.next()
                    root.update_idletasks()
                if not idx and not g.f.room.get().endswith("(Lobby EX)"):
                    raise ValueError("EX setup")
                report.append("guide "+str(idx)+" OK")
                g.home()
            d.pw.set("never-log-this")
            d.diag("check","never-log-this")
            d.pw.set("")
            if "never-log-this" in d.logfile.read_text("utf8"):
                raise ValueError("redaction")
            for i,bo,limit in [(0,0,0),(1,9,0),(1,5,1),(1,3,2)]:
                d.tabs.select(i)
                root.update_idletasks()
                if bo:
                    d.forms[i].num.set(bo)
                    d.forms[i].preset(1 if bo<9 else 2)
                    d.options.vars["pick_limit"].set(str(limit))
                    d.options.vars["nm_limit"].set(str(limit))
                d.start("demo")
                if not bo:
                    d.demo()
                    d.mock_drop()
                for j in range(100):
                    if d.ref.s["phase"]=="done":
                        break
                    d.demo()
                state=d.ref.s
                report.append([bo,state["phase"],len(state["results"]),state["wins"]])
                if state["phase"]!="done" or len(state["results"])!=(bo or 5):
                    raise ValueError("simulation failed")
                if not d.finished_window or not d.finished_window.winfo_exists() or state["queue"]:
                    raise ValueError("finish popup failed")
                if not bo and not any(v.get("makeup") for v in state["results"][0]["players"]):
                    raise ValueError("make-up failed")
                if not bo:
                    d.control("csv")
                    csv_text=(DATA/"demo_scores.csv").read_text(encoding="utf-8-sig")
                    if ",KYOMU," not in csv_text or ",Player One," not in csv_text:
                        raise ValueError("display name export failed")
                    report.append("mixed roster / make-up / CSV passed")
                d.finish_close(d.ref)
                if not state.get("closed"):
                    raise ValueError("simulated close failed")
                d.reset()
            report.append("PASS")
        except Exception:
            report.append(traceback.format_exc())
        save(HOME/"selftest.json",report)
        root.destroy()
        sys.exit(0 if report[-1]=="PASS" else 1)
    try:
        DATA.mkdir(exist_ok=True)
        desk=Desk(root)
    except Exception as exc:
        import tempfile
        target=Path(tempfile.gettempdir())/datetime.datetime.now().strftime("AutoRef-error-%Y%m%d-%H%M%S.log")
        target.write_text(traceback.format_exc(),encoding="utf8")
        messagebox.showerror("启动失败",str(exc)+"\n错误日志已保存至 "+str(target))
        root.destroy()
    else:
        root.mainloop()
