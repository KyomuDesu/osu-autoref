"""Keep Bancho display names distinct from comparison keys and numeric IDs."""
import re

def norm(name):
    return name.strip().replace(" ","_").lower()

def roster_key(v):
    return str(v) if type(v) is int else "@"+norm(v)

def label(v):
    return "@"+v if type(v) is str and v.isdigit() else str(v)

def invite(v):
    return "!mp invite "+(f"#{v}" if type(v) is int else v.replace(" ","_"))

def parse_one(token):
    v=token.strip()
    if re.fullmatch(r"#?[0-9]+",v):
        number=int(v.lstrip("#"))
        if not 0<number<10**11:
            raise ValueError("UID 应为正整数。纯数字游戏名请加 @ 前缀。")
        return number
    name=v.removeprefix("@")
    if not re.fullmatch(r"[a-zA-Z0-9_\[\] -]{1,16}",name) or name.strip()!=name:
        raise ValueError("请检查游戏名或 UID："+v[:40]+"。每行一人，或用逗号分隔。")
    return name

def parse_list(text, *, explicit=False):
    out=[]
    for part in re.split(r"[,，\n\r]+",text):
        part=part.strip()
        if not part:
            continue
        if explicit and re.fullmatch(r"[@#]?[0-9]+(?:\s+[@#]?[0-9]+)*",part):
            for token in part.split():
                if token.isdigit():
                    raise ValueError(f"请区分游戏名 @{token} 和 UID #{token} / Specify @{token} (name) or #{token} (UID)")
        if re.fullmatch(r"[@#]?\d+(?:\s+[@#]?\d+)+",part):
            out.extend(parse_one(v) for v in part.split())
        else:
            out.append(parse_one(part))
    unique(out)
    return out

def unique(values):
    keys=[roster_key(v) for v in values]
    if len(keys)!=len(set(keys)):
        raise ValueError("名单中有重复选手。大小写、空格与下划线不区分。")

def resolve(teams,bound):
    out={team:[v if isinstance(v,int) else bound.get(norm(v),v) for v in ids] for team,ids in teams.items()}
    unique(sum(out.values(),[]))
    return out

def factor_key(v):
    return label(v).replace(" ","_")

def multiplier_map(entries,roster):
    names={roster_key(v):factor_key(v) for v in roster}
    result={}
    for key,value in entries.items():
        dest=names.get(roster_key(parse_one(key)))
        if not dest:
            raise ValueError("个人倍率中的玩家不在名单："+key)
        if dest in result:
            raise ValueError("个人倍率重复："+key)
        result[dest]=value
    return result
