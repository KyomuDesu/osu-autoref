from collections import deque
from dataclasses import dataclass
from typing import Callable
import queue
from autoref.desk.room_state import CLOSED
import re
import select
import socket
import threading
import time

def room_channel(value):
    m=re.fullmatch(r"(?:(?:https?://osu\.ppy\.sh/(?:mp|community/matches)/)|#?mp_)?([1-9]\d{0,16})/?",value.strip(),re.I)
    if not m:
        raise ValueError("请填已有的数字房间 ID、#mp_房间号或 osu! 比赛链接")
    return "#mp_"+m[1]


@dataclass(frozen=True)
class Notice:
    target: str | None
    text: str
    valid: Callable[[], bool]
    manual: bool = False

    def outbound(self,hold):
        if (hold and not self.manual) or not self.valid():return None
        return (self.target,self.text,"manual") if self.manual else (self.target,self.text)


class Link:
    def __init__(self, nick, password, make, channel, *, start=True):
        self.events = queue.Queue()
        self.out = queue.Queue()
        self.urgent = queue.Queue()
        self.manual = queue.Queue()
        self.chat = queue.Queue()
        self.gate=threading.Lock()
        self.hold=False
        self.start_sent=self.abort_sent=False
        self.stop = threading.Event()
        self.channel = channel
        self.nick = nick.replace(" ", "_")
        self.make = make
        self.joined = False
        self.valid=lambda msg: True
        if start:threading.Thread(target=self.run, args=(password,), daemon=True).start()

    def discard_pending(self):
        # Same lock as dequeue + write. No pre-takeover command can leak on resume.
        discarded=[]
        with self.gate:
            for q in (self.out,self.urgent,self.manual):
                while True:
                    try: discarded.append(q.get_nowait())
                    except queue.Empty: break
        return discarded

    def run(self, password):
        try:
            with socket.create_connection(("irc.ppy.sh", 6667), 15) as sock:
                def write(line):
                    if "\n" in line or "\r" in line or len(line.encode()) > 510:
                        raise ValueError("IRC 消息格式错误")
                    sock.sendall((line+"\r\n").encode())
                write("PASS " + password)
                write("NICK " + self.nick)
                write(f"USER {self.nick} 0 * :{self.nick}")
                password = None
                buf = b""
                due = 0
                sent=deque()
                echoes=deque(maxlen=32)
                last = time.monotonic()
                welcomed = False
                requested=last
                seen=set()
                probed=set()
                def joined(channel):
                    seen.add(channel)
                    if self.channel==channel and not self.joined:
                        self.joined=True
                        self.events.put(("@joined",channel))

                def enter(channel):
                    self.channel=channel
                    if channel in seen:
                        joined(channel)
                    else:
                        write("JOIN "+channel)
                        self.events.put(("•","正在进入 "+channel))

                while not self.stop.is_set():
                    now = time.monotonic()
                    if not self.joined and now-requested>35:
                        if self.channel:
                            raise ConnectionError("未能确认入房 "+self.channel+"，请核对裁判权限，再用「接管已建房」")
                        raise ConnectionError("未收到房号。若房间已创建，请用「接管已建房」，不要重复建房。")
                    if welcomed and not self.hold and not self.joined and now>=due and now-requested>=4:
                        for ch in ([self.channel] if self.channel else sorted(seen)):
                            if ch not in probed:
                                probed.add(ch)
                                write(f"PRIVMSG {ch} :!mp settings")
                                self.events.put(("•","正在核实房间 "+ch))
                                due=now+0.45
                                break
                    if now-last > 240:
                        raise ConnectionError("服务器无响应")
                    target_queue=next((q for q in (self.urgent,self.manual,self.chat,self.out) if not q.empty()),None)
                    while sent and now-sent[0]>=5.1: sent.popleft()
                    if self.joined and len(sent)<8 and now >= due and target_queue is not None:
                        with self.gate:
                            try:
                                msg = target_queue.get_nowait()
                            except queue.Empty:
                                continue
                            if target_queue in (self.out,self.urgent) and (self.hold or not self.valid(msg)):
                                continue
                            if isinstance(msg,Notice):
                                msg=msg.outbound(self.hold)
                                if msg is None:continue
                            if self.stop.is_set():continue
                            target=self.channel
                            origin="→"
                            if isinstance(msg,tuple):
                                if len(msg)==3:origin="@manual"
                                to,msg=msg[:2]
                                if to:
                                    if not re.fullmatch(r"[a-zA-Z0-9_\[\]-]{1,16}",to):continue
                                    target=to
                            write(f"PRIVMSG {target} :{msg}")
                            if msg=="!mp abort": self.abort_sent=True
                            if re.fullmatch(r"!mp start(?: \d+)?",msg,re.I):self.start_sent=True
                            if target==self.channel:
                                echoes.append((now,msg))
                                self.events.put((origin,msg))
                            else:
                                self.events.put(("@private","PM → "+target+"  "+msg))
                            sent.append(now)
                            due = now + (0.30 if msg.startswith("!mp ") else 0.35)
                    if not select.select([sock], [], [], .05)[0]:
                        continue
                    data = sock.recv(8192)
                    if not data:
                        raise ConnectionError("连接已关闭")
                    last = now
                    buf += data
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        line = raw.rstrip(b"\r").decode(errors="replace")
                        if line.startswith("PING "):
                            write("PONG " + line[5:])
                            continue
                        m = re.match(r":([^! ]+)\S* (\S+) (.*)", line)
                        if not m:
                            continue
                        nick, cmd, body = m.groups()
                        if cmd == "001" and not welcomed:
                            welcomed = True
                            requested=time.monotonic()
                            self.nick=body.split()[0]
                            self.events.put(("•","登录成功"))
                            if self.channel:
                                enter(self.channel)
                            else:
                                write("PRIVMSG BanchoBot :" + self.make)
                                self.events.put(("•","已发建房指令，等待 BanchoBot 返回房号"))
                        elif cmd=="403" and self.joined and self.channel in body.lower().split():
                            self.events.put(("@gone",self.channel))
                            return
                        elif self.joined and cmd in ("401","404") and len(body.split())>=2 and not body.split()[1].startswith("#"):
                            self.events.put(("@pmfail",body.split()[1]))
                        elif cmd in ("403","404","433","464","471","473","474","475"):
                            raise ConnectionError("登录或入房失败 " + cmd)
                        elif cmd in ("PRIVMSG","NOTICE"):
                            target, _, text = body.partition(" :")
                            target=target.lower()
                            bot=nick.lower()=="banchobot"
                            if bot and not self.joined and target in probed:
                                if text.startswith("Room name: "+self.make.split(" ",2)[2]+", History: "):
                                    self.channel=target
                                    joined(target)
                            if target==self.channel and bot:
                                joined(target)
                            if target==self.channel and self.joined:
                                if nick.lower()==self.nick.lower():
                                    while echoes and now-echoes[0][0]>10:echoes.popleft()
                                    echo=next((item for item in echoes if item[1]==text),None)
                                    if echo:
                                        echoes.remove(echo)
                                        continue
                                self.events.put(("BanchoBot" if bot else nick,text))
                            elif bot and target==self.nick.lower():
                                room=re.search(r"(?:https?://osu\.ppy\.sh/(?:mp|community/matches)/|#mp_)(\d+)",text,re.I)
                                if self.joined and CLOSED.fullmatch(text.strip()) and (not room or self.channel=="#mp_"+room[1]):
                                    self.events.put(("BanchoBot",text))
                                elif not self.channel and room and re.search(r"\bcreated\b",text,re.I):
                                    self.events.put(("•","建房成功 #mp_"+room[1]))
                                    enter("#mp_"+room[1])
                                elif self.joined and (not room or self.channel=="#mp_"+room[1]) and re.match(r"^(?:(?:the )?(?:match )?referees?\b|(?:added|removed) .+referee)",text,re.I):
                                    self.events.put(("@refs",text))
                                elif not self.joined or re.search(r"invite|not found|offline|permission|blocked",text,re.I):
                                    self.events.put(("•",text))
                        elif welcomed and not self.joined and (
                            (cmd=="JOIN" and nick.lower()==self.nick.lower()) or cmd in ("332","353","366")):
                            channel=re.search(r"(?:^|[ :])(#mp_\d+)(?:\s|$)",body,re.I)
                            if channel:
                                joined(channel[1].lower())
                        elif self.joined and cmd in ("PART","KICK") and body.split()[0].lower()==self.channel:
                            who=nick if cmd=="PART" else body.split()[1]
                            if who.lower() in (self.nick.lower(),"banchobot"):
                                reason=body.partition(" :")[2]
                                self.events.put(("@depart",reason))
                                return
        except Exception as e:
            self.events.put(("@offline", str(e)))



def authenticate(nick,password):
    """Validate the referee login without joining or creating a room."""
    nick=nick.strip().replace(" ","_")
    if not re.fullmatch(r"[A-Za-z0-9_\[\]-]{1,16}",nick) or not password or re.search(r"[\x00\r\n]",password):
        raise ValueError("请填写 osu! 用户名和 IRC 密码 / Enter your username and IRC password")
    with socket.create_connection(("irc.ppy.sh",6667),10) as sock:
        sock.sendall(f"PASS {password}\r\nNICK {nick}\r\nUSER {nick} 0 * :{nick}\r\n".encode())
        with sock.makefile("rb") as stream:
            deadline=time.monotonic()+12
            while time.monotonic()<deadline:
                line=stream.readline(1024)
                if not line: break
                if line.startswith(b"PING "):
                    sock.sendall(b"PONG "+line[5:])
                    continue
                parts=line.split()
                if len(parts)<2: continue
                if parts[1]==b"001":
                    sock.sendall(b"QUIT :Account verified\r\n")
                    return
                if parts[1] in (b"433",b"464",b"465"):
                    raise ValueError("请核对 IRC 密码或检查账号是否已连接 / Check password or existing session")
    raise ConnectionError("Bancho 未确认登录 / Login not confirmed")
