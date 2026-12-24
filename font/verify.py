# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools[woff]==4.69.1", "uharfbuzz==0.57.0"]
# ///
import base64,gc,json,re,struct,sys
from itertools import accumulate
from concurrent.futures import as_completed,ProcessPoolExecutor
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
import cff2
from books import aliases,NAMES
from build import about
from draw import ARABIC,BOOKS,EDITIONS,FACES,FLAGSHIP
from keys import keys,mark
from languages import LANGUAGES,translation
from sources import king,OUT,ROOT,source,text
def file(edition): return OUT/f"{about(edition)[0]}.otf"
def opened(edition,**axes): f=hb.Font(hb.Face(file(edition).read_bytes()));f.set_variations(axes);return f
OPEN,SHUT=40,35
ROWS={"latin":((.42,.46,2,7),(.333,.38,3,14),(.265,.29,4,18)),"greek":((.39,.46,2,7),(.31,.39,3,14),(.25,.29,4,14)),"hebrew":((.4,.56,2,14),(.3,.41,3,14)),
    "cyrillic":((.42,.46,2,7),(.333,.38,3,14),(.265,.29,4,18)),"chinese":((.38,.46,2,7),(.31,.39,3,14),(.25,.3,4,14)),"arabic":((.36,.56,2,8),(.3,.49,2,8),(.27,.38,3,14),(.22,.35,3,14),(.18,.27,4,16))}
PAGES={"latin":(.333,.44),"greek":(.31,.45),"hebrew":(.3,.48),"cyrillic":(.333,.44),"chinese":(.31,.47),"arabic":(.3,.54)}
SHAPE,MIDDLE=1.7,.33
NOTE={"latin":.8,"greek":.8,"hebrew":2/3,"cyrillic":.8,"chinese":.7,"arabic":.8}
RTL={"hebrew","arabic"}
FOOT,RULE=(.265,.29,3,14),(1200,25,270)
GAP,ROOM,HUG=.2,.14,105
DASHES="-–—"
MARKS=(",",".”",").”","—")
LOOSE={"latin":45,"greek":25,"hebrew":12,"cyrillic":65,"chinese":12,"arabic":25}
NEVER_FIRST=set("，。．；：！？、」』）〕")
MOVES={21,22,4}

def travel(op,a):
    if op in(5,8,24,25): return sum(a[::2]),sum(a[1::2])
    if op in(6,7): p,q=sum(a[::2]),sum(a[1::2]);return (p,q) if op==6 else (q,p)
    if op in(26,27):
        side=a.pop(0) if len(a)%4 else 0;along=sum(v for i,v in enumerate(a) if i%4!=(2 if op==27 else 1));side+=sum(a[(2 if op==27 else 1)::4])
        return (along,side) if op==27 else (side,along)
    assert op in(30,31),op
    extra=a.pop() if len(a)%4 else 0;flat=op==31;x=y=0
    for i in range(0,len(a),4):
        p,q,r,s=a[i:i+4]
        if flat: x+=p+q;y+=r+s
        else: y+=p+r;x+=q+s
        flat=not flat
    return (x,y+extra) if flat else (x+extra,y)

class Reader:
    def __init__(self,shared): self.shared=shared;self.done={};self.shapes={}
    def read(self,code,local,level=0):
        key=(id(code),id(local) if local is not self.shared else 0)
        if key not in self.done:
            assert level<=10
            marks=[];x=y=i=0;stack=[];start=None;deep=0
            def close(end):
                nonlocal start
                if start is not None: marks.append((*start[:2],self.shapes.setdefault(code[start[2]:end],len(self.shapes))));start=None
            begin=0
            while i<len(code):
                b=code[i]
                if b==28: stack.append(int.from_bytes(code[i+1:i+3],"big",signed=True));i+=3
                elif b>=251: stack.append(-(b-251)*256-code[i+1]-108);i+=2
                elif b>=247: stack.append((b-247)*256+code[i+1]+108);i+=2
                elif b>=32: stack.append(b-139);i+=1
                elif b in(10,29):
                    [n]=stack;close(begin);bank=local if b==10 else self.shared
                    more,dx,dy,d=self.read(bank[n+cff2.bias(len(bank))],local,level+1)
                    marks+=[(x+p,y+q,s) for p,q,s in more];x+=dx;y+=dy;deep=max(deep,d+1);stack=[];i+=1;begin=i
                elif b in MOVES:
                    close(begin);dx,dy=stack if b==21 else (stack[0],0) if b==22 else (0,stack[0]);x+=dx;y+=dy;stack=[];i+=1;begin=i
                    start=(x,y,i) if i<len(code) and self.draws(code,i) else None
                else:
                    if start is None: start=(x,y,begin)
                    dx,dy=travel(b,stack);x+=dx;y+=dy;stack=[];i+=1;begin=i
            assert not stack;close(i);self.done[key]=marks,x,y,deep
        return self.done[key]
    def draws(self,code,i):
        while i<len(code):
            b=code[i]
            if b==28: i+=3
            elif b>=247: i+=2
            elif b>=32: i+=1
            else: return b not in MOVES and b not in(10,29)
        return False

class Faces(dict):
    def __missing__(self,k): self[k]=FACES[k]();return self[k]

def pieces(k,verse):
    for p,part in enumerate(verse.split("\n")):
        for q,token in enumerate(part.split()):
            for j,piece in enumerate(token if k=="chinese" else re.findall("[^\u05be]+\u05be?|\u05be",token)): yield p>0 and q==j==0,j>0,piece

class Source:
    def __init__(self,reader): self.reader=reader;self.faces=Faces();self.glyphs={};self.words={};self.tall={}
    def glyph(self,k,name,scale):
        if (k,name,scale) not in self.glyphs:
            f=self.faces[k];code=cff2.outline(f.glyphs,name,f.scale*scale)[0];self.glyphs[k,name,scale]=code,self.reader.read(code,None)[0] if code else []
        return self.glyphs[k,name,scale][1]
    def word(self,k,text,scale=1):
        if (k,text,scale) not in self.words:
            x=0;out=[]
            for name,ox,oy,adv,_ in self.faces[k].shape(text): out+=[(s,(x+ox)*scale+p,oy*scale+q) for p,q,s in self.glyph(k,name,scale)];x+=adv
            self.words[k,text,scale]=sorted(out),x*scale
        return self.words[k,text,scale]
    def address(self,voice,book,number,scale):
        if voice!="arabic": return self.word(voice,f"{book} {number}",scale)
        name,w=self.word("arabic",book,scale);digits,n=self.word("digits",number.translate(ARABIC),scale);gap=self.faces[voice].shape(" ")[0][3]*scale
        return sorted(digits+[(s,x+n+gap,y) for s,x,y in name]),w+gap+n
    def height(self,k,text,scale):
        f=self.faces[k];lo=hi=0
        for name,_,oy,_,_ in f.shape(text):
            if (k,name) not in self.tall: p=BoundsPen(f.glyphs);f.glyphs[name].draw(p);self.tall[k,name]=[p.bounds[i]*f.scale for i in (1,3)] if p.bounds else [0,0]
            a,b=self.tall[k,name];lo=min(lo,(a+oy)*scale);hi=max(hi,(b+oy)*scale)
        return lo,hi

def place(got,want,loose):
    got=sorted((s,x,y) for x,y,s in got);assert [g[0] for g in got]==[w[0] for w in want],"wrong letters"
    dx=min(g[1] for g in got)-min(w[1] for w in want);dy=min(g[2] for g in got)-min(w[2] for w in want)
    if any(abs(g[1]-w[1]-dx)>loose or abs(g[2]-w[2]-dy)>2 for g,w in zip(got,want)):
        by=lambda r:sorted((round(b/40),a,x) for a,x,b in r)
        assert all(a[1]==b[1] and abs(a[2]-b[2]-dx)<=loose for a,b in zip(by(got),by([(s,x,y+dy) for s,x,y in want]))),"letters out of place"
    return dx,dy

def shaped(font,s):
    b=hb.Buffer();b.add_str(s);b.guess_segment_properties();hb.shape(font,b);return [(i.codepoint,p.x_advance) for i,p in zip(b.glyph_infos,b.glyph_positions)]

def footnotes():
    books=json.loads(source("english.json").read_text())["books"];found={}
    for b,book in enumerate(books):
        for ch in book["chapters"]:
            c=ch["chapter"]["number"]
            for note in ch["chapter"]["footnotes"]:
                head,_,tail=note["text"].partition(" include")
                if tail and head.split()[-1] in ("BYZ","TR"):
                    v=note["reference"]["verse"]+1;assert note["reference"]["chapter"]==c
                    if str(v) in tail.split() and not text()["english"][b][c-1][v-1]: assert (b,c,v) not in found,("two notes",b,c,v);found[b,c,v]=note["text"]
    empty={(b,c,v) for b,book in enumerate(text()["english"]) for c,ch in enumerate(book,1) for v,line in enumerate(ch,1) if not line}
    assert set(found)==empty and len(empty)==16,(set(found)^empty);return found

def check(edition,tag,cut):
    gc.disable();second=(tag,cut) in EDITIONS[edition][1];axis=about(edition)[3][0]
    font=TTFont(file(edition));top=font["CFF2"].cff.topDictIndex[0];codes=top.CharStrings.charStringsIndex;pick=top.FDSelect
    shared=[s.bytecode for s in font["CFF2"].cff.GlobalSubrs];banks=[[s.bytecode for s in d.Private.Subrs] for d in top.FDArray];reader=Reader(shared);source=Source(reader)
    live=opened(edition,opsz=OPEN,**{axis:int(second)});local=LANGUAGES.get(tag);names=local.names if local else NAMES;script=local.face if local else "greek" if tag=="greek" else "latin";voice=script if local else "latin"
    room=[font["hmtx"][g][0] for g in font.getGlyphOrder()];n=deep=0;hold=[];met=set();em=font["head"].unitsPerEm;hhea=font["hhea"];head=font["head"];used={};assert em==1000,"Mac PDF export rounds every step to 1/1000 em, so other units drift"
    def fetch(g):
        c=codes[g].bytecode;hold.append(c);return reader.read(c,banks[pick[g]])
    def read(verse,address,marks,adv,k,size,lead,most,limit):
        page=cut=="page";assert page or adv<=limit*em,"wider than its setting"
        adv-=ROOM*em;note=NOTE[k]*size*em/1000;size*=em/1000;lead=round(lead*em);at=0;line=0;end=right=top=None;rtl=k in RTL;space=0 if k=="chinese" else source.faces[k].shape(" ")[0][3]*size;loose=LOOSE[k];slack=LOOSE[voice];low,high=[],[]
        for fresh,joined,part in pieces(k,verse):
            want,wide=source.word(k,part,size);dx,dy=place(marks[at:at+len(want)],want,loose);at+=len(want)
            near,far=(dx+wide,dx) if rtl else (dx,dx+wide)
            if right is None: right=adv if rtl else 0;top=dy;assert abs(near-right)<=loose,"first word"
            if end is not None and abs(dy-top+line*lead)<=2:
                assert not fresh,"title runs into the verse"
                gap=(end-near if rtl else near-end)-space*(not joined);assert abs(gap)<=loose,("word spacing",gap,part)
            else:
                line+=end is not None;assert abs(dy-top+line*lead)<=2 and abs(near-right)<=loose,("line start",part,near,right,dy)
                assert k!="chinese" or part not in NEVER_FIRST,"line opens with closing punctuation"
            a,b=source.height(k,part,size);low.append(dy+a);high.append(dy+b)
            end=far;assert -loose<=min(near,far) and max(near,far)<=adv+loose,"wider than its room"
        want,wide=source.address(voice,*address,note);dx,dy=place(marks[at:],want,slack);near,far=(dx+wide,dx) if rtl else (dx,dx+wide)
        if top is None: top=dy;right=adv if rtl else 0
        if end is not None and abs(dy-top+line*lead)<=2:
            assert not page,"reference shares a row"
            gap=(end-near if rtl else near-end)-GAP*em;both=loose+slack;assert abs(gap)<=both if rtl else gap>=-both and abs(far-adv)<=both,"reference spacing"
        else: line+=end is not None;assert abs(dy-top+line*lead)<=2 and abs(near-right)<=loose+slack,"reference line"
        for text in address: a,b=source.height("digits" if voice=="arabic" and text==address[1] else voice,text.translate(ARABIC) if voice=="arabic" else text,note);low.append(dy+a);high.append(dy+b)
        assert -slack<=min(near,far) and max(near,far)<=adv+slack,"outside its room"
        assert line or abs(top)<=2,"one row off the baseline"
        if page:
            tall=(line+1)*lead;assert tall*SHAPE<=adv+2,"taller than its shape";centre=top+.35*size*1000-line*lead/2;assert not line or abs(centre-MIDDLE*em)<=2,("off centre",centre)
            assert head.yMin<=min(low) and max(high)<=head.yMax,"outside the font box"
        else: assert line<most and hhea.descent<=min(low) and max(high)<=hhea.ascent,("leaves its line",min(low),max(high))
        edge[0]=min(edge[0],min(low)/em);edge[1]=max(edge[1],max(high)/em);return top
    edge=[0,0];notes=footnotes() if tag=="english" else {};ranges=0
    def spans(name,last):
        nonlocal ranges
        for a,z in {(1,2),(1,last),(last,last+1),(last,1),(max(1,last-1),last)}:
            for dash in DASHES:
                ref=f"{name}:{a}{dash}{z}";assert [g for g,_ in shaped(live,ref)]==[live.get_nominal_glyph(ord(x)) for x in ref],(ref,"range not left as typed");ranges+=1
    data=translation(tag if local or tag=="english" else "original")
    for b in BOOKS[tag]:
        for c,chapter in enumerate(data[b],1):
            assert not any(g[0] in met for g in shaped(live,f"{NAMES[b]} {c}:{len(chapter)+1}"))
            for v,(verse,at,tail) in enumerate(chapter,1):
                ref=f"{NAMES[b]} {c}:{v}";note=notes.get((b,c,v));address=names[b],f"{at}:{tail}"
                try:
                    run=shaped(live,ref);gid,adv=run[0][0],room[run[0][0]];rest=run[1:];assert gid not in met and sum(a for _,a in run)==adv,"reference takes room";met.add(gid)
                    assert v>1 or all(sum(a for _,a in shaped(live,ref+m))==adv-HUG+sum(room[live.get_nominal_glyph(ord(x))] for x in m) for m in MARKS),"punctuation out of place"
                    assert not any(fetch(g)[0] for g,_ in rest),"reference still shows"
                    marks,_,_,d=fetch(gid);deep=max(deep,d);k=script
                    if tag=="hebrew" and verse: k=tag
                    rows=((*PAGES[k],None,None),) if cut=="page" else (FOOT,) if note else ROWS[k]
                    if note:
                        x,y,shape=marks[0];long,thick,high=(round(z*rows[0][0]/FOOT[0]) for z in RULE);code=cff2.number(long)+b"\x06"+cff2.number(thick)+b"\x07"+cff2.number(-long)+b"\x06"
                        assert x==0 and reader.shapes.get(code)==shape,"no rule over the note";assert abs(y-high-read(note,address,marks[1:],adv,k,*rows[0]))<=2,"rule out of place";n+=1;continue
                    for i,setting in enumerate(rows):
                        try: read(verse,address,marks,adv,k,*setting);used[setting[0]]=used.get(setting[0],0)+1;break
                        except AssertionError as e:
                            if i==len(rows)-1 or str(e) not in ("wrong letters","wider than its setting"): raise
                except AssertionError as e: raise AssertionError(f"{edition} {tag} {cut} {ref}: {e}") from None
                n+=1
            spans(f"{NAMES[b]} {c}",len(chapter))
    return f"{edition}, {tag} {cut}: {n} references open their verse, {len(notes)} as footnotes, {ranges} ranges stay as typed, drawn as the source text shapes, sizes used {used}, ink from {edge[0]:.2f} to {edge[1]:.2f} em, calls nest {deep} deep"

def words():
    data=text();old=[v for b in data["original"] for ch in b for v in ch];new=[v for b in data["english"] for ch in b for v in ch]
    assert len(old)==len(new)==31102
    for v in old: assert not re.search("[¦‿]|׃׆? ?[ספ]$|(^| )[ספ]( |$)",v),v
    for v in new: assert not re.search("The (Bride|Friends|Bridegroom) [A-Z]|— | —|  ",v),v
    assert sum("\n" in v for v in new)==116 and data["english"][18][22][0]=="A Psalm of David.\nThe LORD is my shepherd; I shall not want."
    for name in LANGUAGES:
        verses=[v for b in translation(name) for ch in b for v in ch];assert len(verses)==31102
        for v,_,_ in verses: assert not re.search(r"[<>{}*_#|\\]|  |\d+:\d+|^\s|\s$",v) and (name=="french" or "[" not in v and "]" not in v) and v.count("[")==v.count("]"),(name,v)
        if name!="chinese":
            for v,_,_ in verses: assert not re.search(r"\d[^\W\d]|[^\W\d]\d|[a-zà-ÿа-яё][A-ZÀ-ÞА-ЯЁ]|[,;:!?.؟][^\W\d]|([^\W\d])\1\1",v),(name,v)
    return "source text holds no headings or editing marks"

def typing():
    live=opened(FLAGSHIP,opsz=OPEN);seen=set()
    def loose(s):
        b=hb.Buffer();b.add_str(s);b.guess_segment_properties();hb.shape(live,b);return {i.cluster for i in b.glyph_infos if not i.flags&hb.GlyphFlags.UNSAFE_TO_BREAK}-{0}
    for s in [a+end for n in NAMES for a in aliases(n) for end in (" 1:1","1:1",". 1:199",". 1:1-12",".1:1–2:3",". 1:1—2")]:
        for n in range(2,len(s)+1):
            if s[:n] not in seen: seen.add(s[:n]);assert not loose(s[:n]),("may not open while typing",s[:n],loose(s[:n]))
    prose="In the beginning God created the heavens and the earth";starts={i+1 for i,c in enumerate(prose) if c==" "}
    assert loose(prose)==starts,(loose(prose),starts)
    return f"{len(seen)} half-typed references stay joined, so editors redraw them whole"

def cases(edition):
    live,quiet,forced=opened(edition,opsz=OPEN),opened(edition,opsz=SHUT),opened(edition,opsz=12,wdth=200)
    total=sum(len(ch) for b in text()["english"] for ch in b);first=live.face.glyph_count-2*total
    names=[f"{NAMES[b]} {c}:{v}" for b,bk in enumerate(text()["english"]) for c,ch in enumerate(bk,1) for v in range(1,len(ch)+1)]
    font=TTFont(file(edition));colr=set(map(font.getGlyphID,font["COLR"].ColorLayers))
    lines=(ROOT/"references.txt").read_text().splitlines()
    for s in ("John 3:99","John 3:200","Ps 119:199","John 3:1999","Phil4:200"):
        edge=[g for g,_ in shaped(live,s)]
        assert edge[-1] in colr and edge[0] in colr,("underline stops short",s)
    for l in lines:
        s,want=l.split(" => ");got=[names[g-first] if g>=first else "wrong" for g,_ in shaped(live,s) if g>=first or g in colr]
        got=[g for i,g in enumerate(got) if g!="wrong" or got[i-1:i]!=["wrong"]]
        assert (", ".join(got) or "plain")==want,(s,want,got)
        assert not any(g>=first or g in colr for g,_ in shaped(quiet,s)),("opens when small",s);assert shaped(forced,s)==shaped(live,s),s
    return f"{edition}: {len(lines)} written references read as listed"

def openings(edition):
    live,small=opened(edition,opsz=OPEN),opened(edition,opsz=SHUT);verses=[v for b in text()["english"] for ch in b for v in ch];first=live.face.glyph_count-2*len(verses)
    bare=lambda s:" ".join(re.findall("[a-z]+",re.sub("[’']","",s.lower())));starts={}
    for i,v in enumerate(verses):
        for m in [0]+[m.end() for m in re.finditer(r"\n|\. ",v)]:
            t=bare(v[m:]).split()
            for n in range(1,min(14,len(t))+1): starts.setdefault(" ".join(t[:n]),set()).add((i,m==0))
    def got(font,s): return [g-first for g,_ in shaped(font,s) if g>=first]
    data=base64.b64decode((OUT/"words.js").read_text().split('"')[1]);size=len(data)//5;known=dict(zip(struct.unpack(f"<{size}I",data[:4*size]),accumulate(data[4*size:])));n=0;reached=set()
    for p,i in ((" ".join(w),i) for w,i in keys(verses).items()):
        assert p in starts and {(i,True),(i,False)}&starts[p],("no verse has these words",p,i);assert {j for j,whole in starts[p] if whole}<={i},("two verses begin so",p)
        for s in (p+"…",p.capitalize()+"...",p.upper()+", and so on…"): assert got(live,s)==[i],(edition,s,got(live,s),i)
        assert known.get(mark(p))==i,p;reached.add(i);n+=1
        if n%9==0:
            for s in (p,p+".",p+" and more. ",p[:-1]+"q…"): assert not got(live,s),("opened uncalled",s)
            assert not got(small,p+"…"),("opens when small",p)
    others=[f" {bare(v)} " for v in verses],[f" {bare(v)} " for v in king()];inner=set()
    for p in (ROOT/"phrases.txt").read_text().splitlines():
        [i]={i for b in others for i,v in enumerate(b) if f" {p} " in v}
        for q in {a+p for a in ("","the ","a ") if any(f" {a}{p} " in b[i] for b in others)}:
            for s in (q+"…",q.capitalize()+"...",q.upper()+"…",f"He wrote: “{q}…”"): assert got(live,s)==[i],(edition,s,got(live,s),i)
            for s in (q,q+".",q+" and so on…",q+"s…",q[:-1]+"…","x"+q+"…","I know "+q+"…"): assert not got(live,s),("opened uncalled",s)
            assert not got(small,q+"…"),("opens when small",q);assert known.get(mark(q+"."))==i,q;inner.add(q)
    assert len(known)==n+len(inner)
    for s,want in (("For God so…",0),("For God so lov…",0),("I know that for God so loved…",0),("He wrote: “For God so loved…”",1),("The LORD is my shepherd, I shall not want…",1),("Jesus wept…",1),("The quick brown fox…",0)): assert len(got(live,s))==want,(s,got(live,s))
    return f"{edition}: {n} openings and {len(inner)} phrases bring up their verse"

def places():
    books=json.loads((OUT/"books.js").read_text().removeprefix("const BOOKS="));got=[f"{n} {c}:{v}" for n,_,ch in books for c,k in enumerate(ch,1) for v in range(1,k+1)]
    want=[f"{NAMES[b]} {c}:{v}" for b,bk in enumerate(text()["english"]) for c,ch in enumerate(bk,1) for v in range(1,len(ch)+1)]
    assert got==want,("reference list misses verses",len(got),len(want))
    return f"reference list holds {len(got)} references in order"

if __name__=="__main__":
    text()
    editions=list(EDITIONS) if sys.argv[1:]==["all"] else sys.argv[1:] or [FLAGSHIP]
    with ProcessPoolExecutor(6) as pool:
        jobs=[pool.submit(f) for f in (words,typing,places)]+[pool.submit(cases,e) for e in editions]+[pool.submit(openings,e) for e in editions if e in (FLAGSHIP,"english")]+[pool.submit(check,e,*side) for e in editions for half in EDITIONS[e] for side in half]
        for job in as_completed(jobs): print(job.exception() or job.result(),flush=True)
    sys.exit(any(job.exception() for job in jobs))
