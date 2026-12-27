import queue
import re
import select
import socket
import threading
import time


class Link:
    def __init__(self, nick, password, make, channel):
        self.events = queue.Queue()
        self.out = queue.Queue()
        self.urgent = queue.Queue()
        self.stop = threading.Event()
        self.channel = channel
        self.nick = nick.replace(" ", "_")
        self.make = make
        self.joined = False
        self.valid=lambda msg: True
        threading.Thread(target=self.run, args=(password,), daemon=True).start()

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
                last = time.monotonic()
                welcomed = False
                while not self.stop.is_set():
                    now = time.monotonic()
                    if now-last > 240:
                        raise ConnectionError("服务器无响应")
                    if self.joined and now >= due and (not self.out.empty() or not self.urgent.empty()):
                        msg = (self.urgent if not self.urgent.empty() else self.out).get_nowait()
                        if not self.valid(msg):
                            continue
                        write(f"PRIVMSG {self.channel} :{msg}")
                        self.events.put(("→", msg))
                        due = now + 2.1
                    if not select.select([sock], [], [], .15)[0]:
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
                            self.events.put(("•","登录成功"))
                            if self.channel:
                                write("JOIN " + self.channel)
                            else:
                                write("PRIVMSG BanchoBot :" + self.make)
                        elif cmd in ("403","433","464","471","473","474","475"):
                            raise ConnectionError("登录或入房失败 " + cmd)
                        elif cmd == "PRIVMSG":
                            target, _, text = body.partition(" :")
                            if target == self.channel and self.joined:
                                self.events.put((nick, text))
                            elif nick == "BanchoBot" and target.lower() == self.nick.lower():
                                if not self.channel and (room := re.match(r"Created .*?https://osu\.ppy\.sh/(?:mp|community/matches)/(\d+)", text)):
                                    self.channel = "#mp_" + room[1]
                                    write("JOIN " + self.channel)
                                elif not self.joined:
                                    self.events.put(("•", text))
                        elif self.channel and not self.joined and (
                            (cmd == "JOIN" and nick.lower() == self.nick.lower() and body.lstrip(":") == self.channel)
                            or (cmd in ("332","366") and body.split()[1] == self.channel)):
                            self.joined = True
                            self.events.put(("@joined", self.channel))
                        elif cmd == "PART" and nick.lower() == self.nick.lower() and body.split()[0] == self.channel:
                            raise ConnectionError("已离开比赛房间")
        except Exception as e:
            self.events.put(("@offline", str(e)))
