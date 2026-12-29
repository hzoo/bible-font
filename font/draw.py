import gc,hashlib,io,pickle,re,time
from collections import Counter,defaultdict
from itertools import count
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import cff2
from books import NAMES
from grammar import compress
from fontTools.subset import Options,Subsetter
from languages import LANGUAGES,translation
from sources import collect,OUT,ROOT,source,text
UNITS,TOP,BOTTOM=1000,.98,-.32
SETTINGS={"latin":((.42,.46,2,7),(.333,.38,3,14),(.265,.29,4,18)),"greek":((.39,.46,2,7),(.31,.39,3,14),(.25,.29,4,14)),"hebrew":((.4,.56,2,14),(.3,.41,3,14)),
    "cyrillic":((.42,.46,2,7),(.333,.38,3,14),(.265,.29,4,18)),"chinese":((.38,.46,2,7),(.31,.39,3,14),(.25,.3,4,14)),"japanese":((.38,.46,2,7),(.31,.39,3,14),(.25,.3,4,14)),"arabic":((.36,.56,2,8),(.3,.49,2,8),(.27,.38,3,14),(.22,.35,3,14),(.18,.27,4,16))}
LIT="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz -–—,;'’"
PAGE,SHAPE={"latin":(.333,.44),"greek":(.31,.45),"hebrew":(.3,.48),"cyrillic":(.333,.44),"chinese":(.31,.47),"japanese":(.31,.47),"arabic":(.3,.54)},1.7
FOOTNOTE,RULE=(.265,.29,3,14),(1.2,.025,.27)
CAPTION={"latin":.8,"greek":.8,"hebrew":2/3,"cyrillic":.8,"chinese":.7,"japanese":.7,"arabic":.8}
MIDDLE,NARROW,GAP,ROOM=.33,4,.2,.14
FULL=UNITS/1000
DEPTH_WORD,DEPTH_PHRASE=6,9
BOOKS={"english":range(66),"hebrew":range(39),"greek":range(39,66),**{l:range(66) for l in LANGUAGES}}
FLAGSHIP="flagship"
EDITIONS={FLAGSHIP:([("english","line")],[("hebrew","line"),("greek","line")]),"original":([("hebrew","line"),("greek","line")],[("hebrew","page"),("greek","page")]),**{l:([(l,"line")],[(l,"page")]) for l in ("english",*LANGUAGES)}}
RTL={"hebrew","arabic"}
SHARED="gl"
LOCAL,TWO,THREE=65535,215,2263

class Face:
    def __init__(self,path,keep=None,**axes):
        f=TTFont(path)
        if keep: o=Options();o.layout_features=[];o.notdef_outline=True;s=Subsetter(o);s.populate(text=keep);s.subset(f)
        if axes: f=instantiateVariableFont(f,axes)
        self.scale=1000/f["head"].unitsPerEm;self.cmap=f.getBestCmap();self.glyphs=f.getGlyphSet();self.names=f.getGlyphOrder();self.ids={n:i for i,n in enumerate(self.names)};self.advance={n:f['hmtx'][n][0] for n in self.names}
        self.spans={};b=io.BytesIO();f.save(b);self.hb=hb.Font(hb.Face(b.getvalue()))
    def shape(self,text):
        b=hb.Buffer();b.add_str(text);b.guess_segment_properties();b.direction="ltr" if text[0] in "٠١٢٣٤٥٦٧٨٩" else b.direction;hb.shape(self.hb,b,{"liga":False,"clig":False})
        assert all(i.codepoint for i in b.glyph_infos),("missing glyph",text)
        r=round if self.scale==1 else lambda v:round(v*self.scale)
        return [(self.names[i.codepoint],r(p.x_offset),r(p.y_offset),r(p.x_advance),i.cluster) for i,p in zip(b.glyph_infos,b.glyph_positions)]
    def span(self,text):
        if text not in self.spans:
            low=high=0
            for name,_,y,_,_ in self.shape(text): e=self.hb.get_glyph_extents(self.ids[name]);low=min(low,y+(e.y_bearing+e.height)*self.scale);high=max(high,y+e.y_bearing*self.scale)
            self.spans[text]=low/1000,high/1000
        return self.spans[text]

def written(name): return "".join(sorted({c for bk in translation(name) for ch in bk for v in ch for c in v[0]}))+"".join(LANGUAGES[name].names)+"0123456789:– "
FACES={"latin":lambda:Face(source("latin.ttf"),wght=400),"greek":lambda:Face(source("greek.ttf")),"hebrew":lambda:Face(source("hebrew.ttf"),wght=400,wdth=100),
    "cyrillic":lambda:Face(source("cyrillic.ttf")),"chinese":lambda:Face(source("chinese.ttf"),written("chinese"),wght=400),"japanese":lambda:Face(source("japanese.ttf"),written("japanese")),
    "arabic":lambda:Face(source("arabic.ttf")),"digits":lambda:Face(source("arabic.ttf"))}
ARABIC=str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩")
HEBREW=re.compile("[\u0590-\u05ff]")
IDEOGRAPHS=re.compile("[「『（〔]*[^「『（〔](?:[^\\w「『（〔]|[ー々ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ])*|.")
def rise(size,lead,n): return MIDDLE-.35*size+(n-1)/2*lead if n>1 else 0
def chunks(k,token):
    if k in RTL: return [[c] for c in re.findall("[^\u05be]+\u05be?|\u05be",token)]
    return [list(c) for c in IDEOGRAPHS.findall(token)] if k in ("chinese","japanese") else [re.findall(r"[\w’᾽'-]+|[^\w\s]",token)]

class Script:
    def __init__(self,tag):
        self.tag=tag;self.faces={};self.inks={};self.letters={};self.words={};self.widths={};self.spaces={}
    def face(self,k):
        if k not in self.faces: self.faces[k]=FACES[k]()
        return self.faces[k]
    def ink(self,k,name,scale=1):
        s=("g",k,name,scale)
        if s not in self.inks: f=self.face(k);self.inks[s]=cff2.outline(f.glyphs,name,f.scale*scale)
        return s
    def letter(self,k,parts,scale=1):
        s=("l",k,parts,scale)
        if s not in self.letters:
            rtl=k in RTL;body=[];x=y=0;origin=0;width=sum(p[3] for p in parts)
            if rtl: origin=-width
            for name,ox,oy,adv in parts:
                i=self.ink(k,name,scale);code,ex,ey=self.inks[i]
                if code: body+=[cff2.move(origin+ox-x,oy-y),i];x,y=origin+ox+ex,oy+ey
                origin+=adv
            body.append(cff2.move((-width if rtl else width)-x,-y));self.letters[s]=[q for q in body if q]
        return s
    def spell(self,k,text,scale=1):
        glyphs=self.face(k).shape(text);out=[];width=0;at=0;groups=[]
        for name,ox,oy,adv,cluster in glyphs:
            p=(name,)+tuple(round(v*scale) for v in (ox,oy,adv));width+=p[3]
            if groups and groups[-1][0]==cluster: groups[-1][1].append(p)
            else: groups.append((cluster,[p]))
        for _,parts in reversed(groups) if k in RTL else groups:
            kern=0
            if len(parts)==1 and k not in RTL:
                n,ox,oy,adv=parts[0];own=round(self.face(k).advance[n]*self.face(k).scale*scale);kern=adv-own;parts=[(n,ox,oy,own)]
            out.append(self.letter(k,tuple(parts),scale))
            if kern: out.append(cff2.move(kern,0))
        return out,width
    def word(self,k,size,text,space):
        w=("w",k,size,text,space)
        if w not in self.words:
            out,width=self.spell(k,text,size*FULL);gap=self.space(k,size) if space else 0
            self.words[w]=([cff2.move(-gap if k in RTL else gap,0)] if gap else [])+out;self.widths[w]=width+gap
        return w
    def space(self,k,size):
        if (k,size) not in self.spaces: self.spaces[k,size]=0 if k=="chinese" else round(self.face(k).shape(" ")[0][3]*size*FULL)
        return self.spaces[k,size]
    def lines(self,verse,note,footnote,cut):
        k=LANGUAGES[self.tag].face if self.tag in LANGUAGES else "hebrew" if HEBREW.search(verse) else "greek" if self.tag=="greek" else "latin"
        if cut=="page": setting=(*PAGE[k],None,None);rows,own,_=self.fit(k,setting,verse,note);return k,setting,rows,own
        for setting in (FOOTNOTE,) if footnote else SETTINGS[k]:
            rows,own,wide=self.fit(k,setting,verse,note)
            if wide+round(ROOM*UNITS)<=setting[3]*UNITS and self.inside(k,setting,rows,own): return k,setting,rows,own
        raise AssertionError(("too long",verse))
    def inside(self,k,setting,rows,own):
        size,lead,*_=setting;top=rise(size,lead,len(rows)+own)
        for i,(row,_) in enumerate(rows):
            for _,_,_,text,_ in row:
                low,high=self.face(k).span(text)
                if top-i*lead+low*size<BOTTOM or top-i*lead+high*size>TOP: return False
        return True
    def fit(self,k,setting,verse,note):
        size,lead,most,_=setting;note=note(k,size);units=[]
        for p,part in enumerate(verse.split("\n")):
            for q,token in enumerate(part.split()):
                for j,c in enumerate(chunks(k,token)):
                    inside,first=([self.word(k,size,x,lead and i==0 and k!="chinese") for i,x in enumerate(c)] for lead in (j==0,True))
                    units.append((p>0 and q==j==0,inside,sum(self.widths[w] for w in inside),first,sum(self.widths[w] for w in first)))
        space=self.space(k,size);gap=round(GAP*UNITS)
        def fill(full):
            rows=[];x=0
            for fresh,inside,w,first,f in units:
                if fresh or not rows or x+w>full+space: rows.append([]);x=0;inside,w=first,f
                rows[-1].append((inside,w));x+=w
            own=not rows or not most or x-space+gap+note>full
            return rows,own,len(rows)+own
        low=max([round(NARROW*UNITS),note]+[u[4]-space for u in units]);high=max(low,sum(u[4] for u in units)+gap+note,round(3*lead*SHAPE*UNITS))
        good=lambda full:fill(full)[2]<=most if most else fill(full)[2]*lead*SHAPE*UNITS<=full
        while low<high:
            mid=(low+high)//2
            if good(mid): high=mid
            else: low=mid+1
        rows,own,_=fill(low);assert good(low),verse
        return [([w for u,_ in row for w in u],sum(w for _,w in row)) for row in rows],own,low

def inline(bodies,seqs):
    use=Counter(x for s in seqs for x in s if not isinstance(x,bytes))
    for b in bodies.values(): use.update(x for x in b if not isinstance(x,bytes))
    order=[];seen=set()
    def visit(s):
        if s in seen: return
        seen.add(s)
        for x in bodies[s]:
            if not isinstance(x,bytes): visit(x)
        order.append(s)
    for s in list(bodies): visit(s)
    keep={}
    for s in order:
        body=[y for x in bodies[s] for y in ([x] if isinstance(x,bytes) or x in keep else bodies[x])];bodies[s]=body
        size=sum(len(x) if isinstance(x,bytes) else 3 for x in body)
        if use[s]*3+size+3<use[s]*size: keep[s]=body
        else:
            for x in bodies[s]:
                if not isinstance(x,bytes): use[x]+=use[s]-1
    flat=lambda q:[y for x in q for y in ([x] if isinstance(x,bytes) or x in keep else bodies[x])]
    return {s:flat(b) for s,b in keep.items()},[flat(s) for s in seqs]

def prepare(tag,cuts):
    gc.disable();t=time.time();script=Script(tag);chapters=translation(tag if tag=="english" or tag in LANGUAGES else "original");names=LANGUAGES[tag].names if tag in LANGUAGES else NAMES
    notes={(b,c,v):n for b,c,v,n in text()["notes"]} if tag=="english" else {}
    streams=[];shape=[];bodies={};captions={};numbers={};wide={}
    def caption(b,c,v,k,size):
        z=CAPTION[k]*size*FULL
        if k=="arabic":
            if ("cap",b,c,v,z) not in captions:
                (name,w),(number,n)=script.spell(k,names[b],z),script.spell("digits",f"{c}:{v}".translate(ARABIC),z);gap=round(script.face(k).shape(" ")[0][3]*z)
                captions["book",b,z]=name;captions["cap",b,c,v,z]=[cff2.move(w+gap+n,0),("book",b,z),cff2.move(-gap-n,0),*number];wide[b,c,v,z]=w+gap+n
            return [("cap",b,c,v,z)],wide[b,c,v,z]
        voice=k if tag in LANGUAGES else "latin"
        if (v,z) not in numbers: captions["num",v,z],numbers[v,z]=script.spell(voice,v,z)
        if ("book",b,z) not in captions: captions["book",b,z]=script.spell(voice,f"{names[b]} 1:",z)[0][:-2]
        if (b,c,z) not in wide:
            name=captions["book",b,z];out,wide[b,c,z]=script.spell(voice,f"{names[b]} {c}:",z);captions["cap",b,c,z]=[("book",b,z)]+out[len(name):] if out[:len(name)]==name else out
        return [("cap",b,c,z),("num",v,z)],wide[b,c,z]+numbers[v,z]
    for cut in cuts:
        for b in BOOKS[tag]:
            for c,chapter in enumerate(chapters[b],1):
                for i,(verse,at,v) in enumerate(chapter,1):
                    note=notes.get((b,c,i));k,setting,rows,own=script.lines(note or verse,lambda k,size:caption(b,at,v,k,size)[1],note is not None,cut);streams+=[row for row,_ in rows];shape.append((b,at,v,k,setting,[x for _,x in rows],own,note is not None,cut))
    depth=defaultdict(int)
    for l in script.inks: depth[l]=1
    for l in script.letters: depth[l]=2
    spellings=list(dict.fromkeys(w for row in streams for w in row));spelled,pieces=compress("word",[script.words[w] for w in spellings],depth,40000,3,DEPTH_WORD-1)
    for w,s in zip(spellings,spelled): depth[w]=1+max((depth[x] for x in s),default=0)
    phrased,phrases=compress("phrase",streams,depth,70000,3,DEPTH_PHRASE)
    bodies.update({l:[c] for l,(c,_,_) in script.inks.items()});bodies.update(script.letters);bodies.update(zip(spellings,spelled))
    bodies.update({r:list(p) for r,p in {**pieces,**phrases}.items()});bodies.update(captions)
    verses=[];at=iter(phrased);advances=[]
    def turn(n,lead):
        s=("break",n,lead);bodies[s]=[cff2.number(n)+b"\x16"+cff2.move(0,-round(lead*UNITS))];return s
    for b,c,v,k,(size,lead,*_),widths,own,footnote,cut in shape:
        side=-1 if k in RTL else 1;sp=script.space(k,size);label,note=caption(b,c,v,k,size);gap=0 if own else round(GAP*UNITS)
        reach=[w-sp for w in widths]+[0]*own;reach[-1]+=gap+note;width=max(reach) if cut=="line" else max(*reach,round(len(reach)*lead*SHAPE*UNITS))
        top=round(rise(size,lead,len(reach))*UNITS)
        start=(width if side<0 else 0)-side*sp*bool(widths);out=[cff2.move(start,top)]
        if footnote: long,thick,high=(round(x*size/FOOTNOTE[0]*UNITS) for x in RULE);high+=top;out=[cff2.encode([0,high,"rmoveto",long,"hlineto",thick,"vlineto",-long,"hlineto"]),cff2.move(start,top-high-thick)]
        for i in range(len(widths)):
            if i: out.append(turn(-side*widths[i-1],lead))
            out+=next(at)
        if own and widths: out.append(turn(-side*(widths[-1]-sp),lead))
        verses.append([x for x in out if x]+[x for x in [cff2.move(-gap-note if side<0 else 0 if own else width-note-widths[-1]+sp,0)] if x]+label);advances.append(width+round(ROOM*UNITS))
    kept,verses=inline(bodies,verses)
    tagged=lambda x:x if isinstance(x,bytes) or x[0] in SHARED else (tag,x)
    print(f"{tag}: {len(spellings)} words, {len(phrases)} phrases, widest {max(advances)/UNITS:.1f} em, {time.time()-t:.0f}s",flush=True)
    n=len(shape)//len(cuts);verses=[[tagged(x) for x in s] for s in verses]
    return {tagged(s):[tagged(x) for x in b] for s,b in kept.items()},{cut:(verses[i*n:i*n+n],advances[i*n:i*n+n]) for i,cut in enumerate(cuts)}

def links(body): return [x for x in body if not isinstance(x,bytes)]
def share(bodies,programs,fonts):
    home={}
    def visit(s,f):
        was=home.get(s)
        if was==f or was==-1: return
        if was is not None: f=-1
        home[s]=f
        for x in links(bodies[s]): visit(x,f)
    for p,f in zip(programs,fonts):
        for x in links(p): visit(x,f)
    use=Counter(x for b in [*programs,*(bodies[s] for s in home)] for x in links(b));count=max(fonts)+1
    size=Counter(home.values());free=THREE-size[-1];pools=[[] for _ in range(count+1)]
    for s in sorted(home,key=lambda s:-use[s]):
        f=home[s];mine,common=len(pools[f]),len(pools[-1])
        if f!=-1:
            better=mine>=THREE>common or mine>=TWO>common
            if mine>=LOCAL or better and free>0: free-=1;f=-1
        pools[f].append(s)
    return pools,use
def price(pools): return {s:2 if i<TWO else 3 if i<THREE else 4 for pool in pools for i,s in enumerate(pool)}

def pack(bodies,programs,fonts):
    ids={s:i for i,s in enumerate(bodies)};number=lambda b:tuple(x if isinstance(x,bytes) else ids[x] for x in b)
    bodies={ids[s]:number(b) for s,b in bodies.items()};programs=[number(p) for p in programs]
    for turn in count():
        pools,use=share(bodies,programs,fonts);cost=price(pools)
        size=lambda s:sum(len(x) if isinstance(x,bytes) else cost[x] for x in bodies[s])
        gone={s for s in bodies if s not in cost or use[s]*(size(s)-cost[s])<=size(s)+3}
        over=len(pools[-1])-LOCAL
        if over>0: gone.update(sorted((s for s in pools[-1] if s not in gone),key=lambda s:(use[s]*(size(s)-cost[s])-size(s),s))[:over])
        elif not gone or turn>=4: break
        done={}
        def unfold(b): return tuple(z for x in b for z in (opened(x) if x in gone else (x,)))
        def opened(s):
            if s not in done: done[s]=unfold(bodies[s])
            return done[s]
        programs=[unfold(p) for p in programs];bodies={s:unfold(b) for s,b in bodies.items() if s not in gone}
    pools,use=share(bodies,programs,fonts);cost=price(pools);code={};banks=[]
    home={s:i for i,pool in enumerate(pools) for s in pool}
    alike=lambda s:(sum(len(x) if isinstance(x,bytes) else cost[x] for x in bodies[s]),tuple((0,x) if isinstance(x,bytes) else (1,home[x],use[x],x) for x in bodies[s]))
    for i,pool in enumerate(pools):
        bias=cff2.bias(len(pool));spots=sorted(range(len(pool)),key=lambda j:(len(cff2.number(j-bias)),cff2.number(j-bias)))
        for a,z in ((0,TWO),(TWO,THREE),(THREE,None)): pool[a:z]=sorted(pool[a:z],key=alike)
        bank=[None]*len(pool);banks.append(bank)
        for s,j in zip(pool,spots): code[s]=cff2.number(j-bias)+(cff2.CALL_GLOBAL if i==len(pools)-1 else cff2.CALL_LOCAL);bank[j]=s
    write=lambda b:b"".join(x if isinstance(x,bytes) else code[x] for x in b)
    return [write(p) for p in programs],[[write(bodies[s]) for s in bank] for bank in banks]

def needs(edition):
    cuts={t for side in EDITIONS[edition] for t,_ in side}
    return {"latin.ttf","english.json","original.tsv",*(k+".ttf" for t in cuts for k in ([LANGUAGES[t].face] if t in LANGUAGES else ["latin","hebrew","greek"])),*(t+".json" for t in cuts if t in LANGUAGES)}

def draw(edition):
    sides=EDITIONS[edition];cuts=defaultdict(list)
    for tag,cut in (x for side in sides for x in side): cuts[tag].append(cut)
    collect(sorted(needs(edition)));text()
    with ProcessPoolExecutor(3) as pool: parts=dict(zip(cuts,pool.map(prepare,cuts,cuts.values())))
    t=time.time();s=Script("latin");face=s.face("latin");bodies={};order=[];programs=[];advance=[];cmap={};layers={};done=set()
    for b,_ in parts.values(): bodies.update(b)
    def atom(x):
        if not isinstance(x,bytes) and x not in bodies: bodies[x]=[s.inks[x][0]] if x[0]=="g" else [atom(y) for y in s.letters[x]]
        return x
    def add(name,body,adv): order.append(name);programs.append(body);advance.append(max(0,round(adv)))
    def drawn(t): out,w=s.spell("latin",t,FULL);return [atom(x) for x in out],w
    add(".notdef",[],UNITS//2)
    typed={u:n for u,n in face.cmap.items() if 32<=u<=0x17f and u!=0x7f or 0x2010<=u<=0x2044 or u in (0x20ac,0x2122)};typed[0xa0]=typed[0x202f]=typed[0x20]
    for u,n in sorted(typed.items()):
        if n not in done: done.add(n);adv=round(face.shape(chr(u))[0][3]*FULL);add(n,[atom(s.letter("latin",((n,0,0,adv),),FULL))],adv)
        cmap[u]=n
    add("hidden",[],0);add("gone",[],0);add("blank",*drawn(" "))
    for i in range(10): add(f"digit{i}",*drawn(str(i)))
    for n,c in (("space.r"," "),("dot.r","."),("colon.m",":"),("colon.r",":")): add(n,*drawn(c))
    wrong=[("colon.r",":")]+[(f"book{b:02d}",n+" ") for b,n in enumerate(NAMES,1)]+[(f"n{n:03d}",str(n)) for n in range(1,177)]+[(f"red{i}",str(i)) for i in range(10)]
    for n,c in wrong[1:]: add(n,*drawn(c))
    for n,c in wrong:
        body,w=drawn(c);add(n+".t",body,w);add(n+".u",[cff2.encode([-4,round(-190*FULL),"rmoveto",w+8,"hlineto",round(-70*FULL),"vlineto",-w-8,"hlineto"])],w);layers[n]=[(n+".t",0xFFFF),(n+".u",0)]
    for i in range(1,151): add(f"c{i:03d}",*drawn(str(i)));layers[f"c{i:03d}"]=layers[f"n{i:03d}"]
    for u in map(ord,LIT if any(tag=="english" for side in sides for tag,_ in side) else ""): add("lit."+typed[u],[],advance[order.index(typed[u])])
    fonts=[0]*len(order);n=0
    for prefix,side in zip("vw",sides):
        at=0
        for tag,cut in side:
            verses,widths=parts[tag][1][cut];fonts+=[n]*len(verses);n+=1
            for body,w in zip(verses,widths): at+=1;add(f"{prefix}{at:05d}",body,w)
        assert at==sum(len(ch) for bk in text()["english"] for ch in bk),(edition,at)
    assert len(order)==len(fonts)<=65535,len(order)
    strings,banks=pack(bodies,programs,fonts)
    tall=max(TOP-MIDDLE,*(w/UNITS/SHAPE/2+.1 for side in sides for tag,cut in side if cut=="page" for w in parts[tag][1][cut][1]),0);reach=round((MIDDLE-tall)*UNITS) if tall>TOP-MIDDLE else round(BOTTOM*UNITS),round((MIDDLE+tall)*UNITS)
    ranges=[(i,f) for i,f in enumerate(fonts) if not i or fonts[i-1]!=f]
    print(f"packed {len(order)} glyphs, {[len(b) for b in banks]} routines, {time.time()-t:.0f}s",flush=True)
    return dict(reach=reach,order=order,advance=advance,cmap=cmap,layers=layers,cff2=cff2.table(strings,banks[-1],banks[:-1],ranges),chapters=[(b,c,len(ch)) for b,book in enumerate(text()["english"],1) for c,ch in enumerate(book,1)])

def drawing(edition):
    recipe=b"".join((ROOT/p).read_bytes() for p in ("draw.py","cff2.py","grammar.py","books.py","sources.py","languages.py"))+"".join(map(version,("fonttools","uharfbuzz"))).encode()
    path=OUT/f"{edition}-{hashlib.sha256(recipe).hexdigest()[:16]}.pickle"
    if not path.exists():
        OUT.mkdir(exist_ok=True);part=path.with_suffix(".part");part.write_bytes(pickle.dumps(draw(edition)));part.replace(path)
        for old in OUT.glob(f"{edition}-*.pickle"):
            if old!=path: old.unlink()
    return pickle.loads(path.read_bytes())
