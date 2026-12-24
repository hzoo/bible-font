import base64,re,struct
from collections import defaultdict
LONGEST=62
def fold(s): return " ".join(re.sub(r"[^a-z ]","",re.sub(r"[-–—\n]"," ",s.lower().replace("’","").replace("'",""))).split())
def keys(verses,least=4):
    found=[]
    for i,v in enumerate(verses):
        parts=v.split("\n");starts={fold(v)}
        if len(parts)>1: starts.add(fold(" ".join(parts[1:])))
        for s in starts:
            if s: found.append((i,s.split()))
    owners=defaultdict(set)
    for i,w in found:
        for n in range(1,min(len(w),14)+1): owners[tuple(w[:n])].add(i)
    out={}
    for i,w in found:
        for n in range(1,min(len(w),14)+1):
            if len(owners[tuple(w[:n])])==1 and (n>=least or n==len(w)): out[tuple(w[:n])]=i;break
    return {w:i for w,i in out.items() if len(" ".join(w))<=LONGEST}

def mark(s):
    h=0x811c9dc5
    for c in s.encode(): h=(h^c)*0x01000193&0xffffffff
    return h
def table(verses):
    rows=sorted((i,mark(" ".join(w))) for w,i in keys(verses).items());assert len({h for _,h in rows})==len(rows)
    return base64.b64encode(struct.pack(f"<{len(rows)}I",*(h for _,h in rows))+bytes(b-a for a,b in zip([0]+[i for i,_ in rows],(i for i,_ in rows)))).decode()
