import re
from referee import check


def build_rooms(groups,extra):
    rooms=[]
    for token in re.split(r"[,，\s]+",groups.strip().upper()):
        if not token:
            continue
        m=re.fullmatch(r"([A-Z]{1,6})[:：=]?([0-9]{1,3})",token)
        check(m and int(m[2])>0,"每组写一个字母前缀和数量，例如 A4 B8 C12")
        rooms.extend(m[1]+str(i) for i in range(1,int(m[2])+1))
    for token in re.split(r"[,，\s]+",extra.strip().upper()):
        if not token: continue
        m=re.fullmatch(r"([A-Z]{1,6})[:：=]?([0-9]{1,3})",token)
        if m:
            check(int(m[2])>0,"房间数量必须大于 0")
            rooms.extend(m[1]+str(i) for i in range(1,int(m[2])+1))
        else:
            rooms.append(token)
    check(rooms and all(re.fullmatch("[A-Z0-9_-]{1,20}",x) for x in rooms),"请填写至少一个房号，支持字母、数字、短横线和下划线")
    check(len(rooms)==len(set(rooms)),"房号有重复，请检查追加的房间")
    return rooms

def title(name,code):
    return f"!mp make {name.strip()}: (Qualifiers) vs (Lobby {code})"

