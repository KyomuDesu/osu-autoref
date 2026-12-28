"""Room-scoped chat badges. Keep unstructured badge guesses separate from confirmed refs."""
import re,time
from urllib.parse import urlsplit
from autoref.match.players import norm

def http_url(raw):
    if not isinstance(raw,str) or len(raw)>4096 or re.search(r'[\x00-\x20\\<>"\x7f]',raw):
        raise ValueError("Invalid link")
    u=urlsplit(raw)
    if u.scheme not in ("https","http") or not u.hostname or u.username is not None or u.password is not None:
        raise ValueError("Only HTTP(S) links are supported")
    return raw

def names(line):
    found=[]
    for part in re.split(r"\s*,\s*|\s+and\s+",line.strip().rstrip(".!")):
        part=part.strip()
        if re.fullmatch(r"[a-zA-Z0-9_\[\] -]{1,16}",part) and norm(part) not in ("none","banchobot"):
            found.append(norm(part))
    return found

class Badges:
    def __init__(self,nick,clock=time.monotonic):
        self.nick=nick
        self.host=norm(nick)
        self.clock=clock
        self.refs={self.host}
        self.confirmed={self.host}
        self.until=0
        self.requested=float("-inf")

    def is_referee(self,nick):
        return norm(nick) in self.confirmed

    def signal(self,sender,line):
        if sender=="→" and line.strip().lower()=="!mp listrefs":
            self.requested=self.clock()+8
            return
        if sender.lower()!="banchobot":return
        msg=line.strip()
        m=re.fullmatch(r"(?:The )?(?:match )?referees?(?: for (?:this|the) match)?(?: are)?\s*:\s*(.*)",msg,re.I)
        if m:
            self.refs={self.host,*names(m[1])}
            self.confirmed=self.refs.copy()
            self.until=0 if m[1] else self.clock()+3
            return
        m=re.fullmatch(r"(Added|Removed) (.+?) (?:to|from|as) (?:(?:the|this|a) )?(?:match )?referees?(?: list)?[.!]?",msg,re.I)
        if not m:m=re.fullmatch(r"(Added|Removed) (?:match )?referees?:? (.+?)[.!]?",msg,re.I)
        if not m:
            passive=re.fullmatch(r"(.+?) (?:has been|was) (added|removed) (?:as|to|from) (?:(?:the|a) )?(?:match )?referees?[.!]?",msg,re.I)
            if passive:m=(None,passive[2],passive[1])
        if m:
            if m[1].lower()=="added":self.refs.update(names(m[2]))
            else:self.refs.difference_update(names(m[2]))
            self.refs.add(self.host)
            if m[1].lower()=="added":self.confirmed.update(names(m[2]))
            else:self.confirmed.difference_update(names(m[2]))
            self.confirmed.add(self.host)
            return
        if self.clock()<self.until and re.fullmatch(r"[\w\[\] -]{1,16}(?:,\s*[\w\[\] -]{1,16})*",msg) and not re.search(r"ready|countdown|aborted|started",msg,re.I):
            self.refs.update(names(msg))
        else:self.until=0
