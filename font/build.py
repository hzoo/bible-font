# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools[woff]==4.69.1", "uharfbuzz==0.57.0"]
# ///
import gc,json,os,sys,time
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.DefaultTable import DefaultTable
from books import NAMES,WORDS,aliases
from keys import keys,phrases,table
from draw import LIT,drawing,needs,EDITIONS,FLAGSHIP,UNITS,TOP,BOTTOM,ROOM
from languages import LANGUAGES
from sources import collect,king,OUT,ROOT,text
OPEN_AT,SMALL,LARGE=36,12,144
SHUT,WIDE=100,200
EPOCH="1798000000"
DASHES="-–—"
CLOSING=".,;:!?)]}'\"’”»…"+DASHES
PHRASE="light phrase swallow dim".split()
MAIN="typing colon chapter space dot book join glue chapnum colon2 versenum over opening verse back".split()

def rules(font_chars,chapters,wide):
    space=wide["space.r"];lit=LIT if "lit.a" in wide else "";main=PHRASE*bool(lit)+MAIN
    first=firsts(chapters)
    span=lambda p,a,b:' '.join(f'{p}{i:05d}' for i in range(a,b+1))
    def g(ch): return font_chars[ord(ch)]
    letters=[c for c in map(chr,range(33,127)) if c.isalpha()]
    D=" ".join(g(str(i)) for i in range(10));M=" ".join(f"digit{i}" for i in range(10))
    S="lookupflag IgnoreLigatures;"
    f=[f"table GDEF {{ GlyphClassDef ,[hidden blank {' '.join('lit.'+g(c) for c in lit[-4:])}],,; }} GDEF;","languagesystem DFLT dflt; languagesystem latn dflt;",f"@d=[{D}];@m=[{M}];@num=[n001-n176];@chap=[c001-c150];@book=[book01-book66];@verse=[{span('v',1,31102)}];@original=[{span('w',1,31102)}];",
       f"@any=[{' '.join(g(c) for c in letters)} {D} {g('.')} @m dot.r @book @num colon.r];@letter=[{' '.join(g(c) for c in letters+list('123'))}];@tail=[@m space.r dot.r];",
       f"@first=[{' '.join(first)}];@dash=[{' '.join(map(g,DASHES))}];",f"@plain=[{' '.join(map(g,lit))}];@lit=[{' '.join('lit.'+g(c) for c in lit)}];",f"lookup hide {{ sub [@any @first @lit {g('…')}] by hidden; sub {g(' ')} by blank; }} hide;",f"lookup mark {{ sub @d by @m; sub {g(' ')} by space.r; sub {g('.')} by dot.r; sub {g(':')} by colon.m; }} mark;"]
    for b in range(1,67): f.append(f"lookup b{b} {{ sub [@letter @lit] by book{b:02d}; }} b{b};")
    for size in (1,2,3):
        f.append(f"lookup num{size} {{ "+" ".join(f"sub {' '.join(f'[{g(d)} digit{d}]' for d in str(n))} by n{n:03d};" for n in range(1,177) if len(str(n))==size)+f" }} num{size};")
    c=g(":");dots=g(".")
    if lit: f+=[f"lookup light {{ rsub @plain' [@lit {g('…')}] by @lit; rsub @plain' {dots} {dots} {dots} by @lit; }} light;",f"lookup phrase {{ {S} sub book01 n001 colon.r n001' lookup hide; }} phrase;",f"lookup swallow {{ sub [@verse hidden] [@lit {g('…')} {dots}]' lookup hide; }} swallow;","lookup dim { sub @lit by @plain; } dim;"]
    f+=[f"lookup typing {{ sub @d' lookup mark {c}; }} typing;",f"lookup colon {{ {' '.join(f'ignore sub @d {c}{chr(39)} {chr(32).join([chr(64)+chr(100)]*n)} @dash @d;' for n in (1,2,3))} sub @d {c}' lookup mark @d; }} colon;",
        "lookup chapter { sub @d' lookup mark colon.m; sub @d' lookup mark @d colon.m; sub @d' lookup mark @d @d colon.m; } chapter;",
        f"lookup space {{ sub {g(' ')}' lookup mark @m; }} space;",f"lookup dot {{ sub {g('.')}' lookup mark [space.r @m]; }} dot;","lookup book { sub book01 n001 colon.r n001' lookup hide; } book;","lookup apart { "+" ".join(f"sub book{b:02d} by book{b:02d} hidden;" for b in range(1,67))+" } apart; lookup join { sub @book' lookup apart blank; } join;",f"lookup glue {{ {S} sub @book dot.r' lookup hide; }} glue;"]
    f+=[f"lookup chapnum {{ {S}"+" sub @book @m' lookup num3 @m' @m' colon.m; sub @book space.r @m' lookup num3 @m' @m' colon.m; sub @book @m' lookup num2 @m' colon.m; sub @book space.r @m' lookup num2 @m' colon.m; sub @book @m' lookup num1 colon.m; sub @book space.r @m' lookup num1 colon.m; } chapnum;",
        "lookup red { sub colon.m by colon.r; } red;",f"lookup colon2 {{ {S}"+" sub @book @num colon.m' lookup red; sub @book space.r @num colon.m' lookup red; } colon2;",
        f"lookup versenum {{ {S}"+" ignore sub @book @num colon.r @d' @d @d @d; ignore sub @book space.r @num colon.r @d' @d @d @d; sub @book @num colon.r @d' lookup num3 @d' @d'; sub @book space.r @num colon.r @d' lookup num3 @d' @d'; ignore sub @book @num colon.r @d' @d @d; ignore sub @book space.r @num colon.r @d' @d @d; sub @book @num colon.r @d' lookup num2 @d'; sub @book space.r @num colon.r @d' lookup num2 @d'; sub @book @num colon.r @d' lookup num1; sub @book space.r @num colon.r @d' lookup num1; } versenum;"]
    f+=[f"@over=[{' '.join(f'red{i}' for i in range(10))}];lookup redden {{ sub [{D}] by @over; }} redden;",f"lookup over {{ sub [colon.r @over] [{D}]' lookup redden; }} over;"]
    f+=[f"lookup {l} {{ {S} sub book01 n001 colon.r n001' lookup hide; }} {l};" for l in ("opening","verse")]
    f+=["lookup shut { "+" ".join(f"sub {v} by book{b:02d};" for v,(b,_,_) in zip(first,chapters))+" } shut;",f"lookup back {{ {S} sub @first' lookup shut @chap; sub @first' lookup shut space.r @chap; }} back;","lookup tongue { sub @verse by @original; } tongue;"]
    hug=round(.75*ROOM*UNITS);widths=defaultdict(list)
    for ch in CLOSING: widths[-(-wide[g(ch)]//300)].append(g(ch))
    held=lambda t:" ".join(f"[{' '.join(widths[w])}]'{' lookup release'*w}{' lookup shift'*sum(t[i+1:])}" for i,w in enumerate(t))
    hold=[f"pos [@verse @original]'{' lookup later'*sum(t)} {gap} gone' gone' gone' {held(t)};" for n in (3,2,1) for t in product(widths,repeat=n) for gap in ("space.r'","")]
    close=" ".join(f"pos [@verse @original]' {n*space} hidden' -{n*space} {blanks} hidden' -{n*space};" for n,blanks in ((2,"blank' blank'"),(1,"blank'")))
    f.append("feature ccmp { "+" ".join(f"lookup {l};" for l in main)+" } ccmp; feature zz01 { "+" ".join(f"lookup {l};" for l in main+["tongue"])+" } zz01;");f.append(f"@closing=[{' '.join(map(g,CLOSING))}]; lookup close {{ {close} pos hidden' -{2*space} blank blank; pos hidden' -{space} blank; pos hidden' -{space} space.r [gone @num @chap]; pos gone' -{hug} @closing; }} close; lookup later {{ pos [@verse @original] 300; }} later; lookup shift {{ pos @closing <-300 0 0 0>; }} shift; lookup release {{ pos @closing <-300 0 -300 0>; }} release; lookup hold {{ {S} {' '.join(hold)} }} hold; feature kern {{ lookup close; lookup hold; }} kern;")
    return "\n".join(f)

def inside(): return phrases((ROOT/"phrases.txt").read_text().splitlines(),keys(plain()),plain(),king())
def plain(): return [v for bk in text()["english"] for ch in bk for v in ch]

def firsts(chapters):
    at=1;out=[]
    for _,_,n in chapters: out.append(f"v{at:05d}");at+=n
    return out

def chain(ids,starts,sets,back={},ahead={},inner={}):
    t=ot.ChainContextSubst();t.Format=2;t.LookupType=6;t.Coverage=ot.Coverage();t.Coverage.glyphs=sorted((g for g,c in starts.items() if sets.get(c)),key=ids)
    for name,defs in (("BacktrackClassDef",back),("InputClassDef",{**inner,**starts}),("LookAheadClassDef",ahead)):
        d=getattr(ot,name)();d.classDefs=defs;setattr(t,name,d)
    t.ChainSubClassSet=[None]*(max(sets)+1);t.ChainSubClassSetCount=max(sets)+1
    for c,rows in sets.items():
        group=ot.ChainSubClassSet();group.ChainSubClassRule=[];group.ChainSubClassRuleCount=len(rows);t.ChainSubClassSet[c]=group
        for before,rest,after,calls in rows:
            r=ot.ChainSubClassRule();r.Backtrack=before;r.BacktrackGlyphCount=len(before);r.Input=rest;r.InputGlyphCount=1+len(rest);r.LookAhead=after;r.LookAheadGlyphCount=len(after);r.SubstLookupRecord=[]
            for i,l in calls: q=ot.SubstLookupRecord();q.SequenceIndex=i;q.LookupListIndex=l;r.SubstLookupRecord.append(q)
            r.SubstCount=len(calls);group.ChainSubClassRule.append(r)
    return t

def add_tables(font,chars,chapters):
    gsub=font["GSUB"].table;lookups=gsub.LookupList.Lookup
    [on]={tuple(sorted(r.Feature.LookupListIndex)) for r in gsub.FeatureList.FeatureRecord if r.FeatureTag=="ccmp"}
    HIDE,BOOK=0,1;speaks="lit.a" in font.getGlyphOrder();main=PHRASE*speaks+MAIN
    def put(name,*t): l=lookups[on[main.index(name)]];l.LookupType=6;l.SubTable=list(t);l.SubTableCount=len(t)
    def single(m):
        t=ot.SingleSubst();t.LookupType=1;t.mapping=m;l=ot.Lookup();l.LookupType=1;l.LookupFlag=0;l.SubTable=[t];l.SubTableCount=1;lookups.append(l);return len(lookups)-1
    names=sorted(((a,b) for b,n in enumerate(NAMES,1) for a in aliases(n)),key=lambda p:-len(p[0]));assert len({a for a,_ in names})==len(names)
    kind={ch:i for i,ch in enumerate(sorted({ch for a,_ in names for ch in a}),1)};inner={chars[ord(x)]:i for ch,i in kind.items() for x in {ch,ch.upper()}}
    TOUCHING,AFTER_COLON,DOT=1,2,max(kind.values())+1
    sets=defaultdict(list)
    for a,b in names:
        c=kind[a[0]]
        if not sets[c]: sets[c]+=[([TOUCHING],[],[],[])]+[([AFTER_COLON],[],[],[])]*a[0].isdigit()
        word=a in WORDS;sets[c].append(([],[kind[x] for x in a[1:]]+[DOT]*word,[1]*(not word),[(0,BOOK+b)]+[(i,HIDE) for i in range(1,len(a))]))
    solid={n:TOUCHING for u,n in chars.items() if chr(u).isalnum()}
    put("book",chain(font.getGlyphID,{g:c for g,c in inner.items() if c in sets},sets,{**solid,"colon.m":AFTER_COLON},{n:1 for n in [*(f"digit{i}" for i in range(10)),"space.r","dot.r"]},{**inner,"dot.r":DOT}))
    WORD,DIGIT,GAP=1,2,3
    near={n:GAP if u==32 else DIGIT if u<128 and chr(u).isdigit() else WORD for u,n in chars.items() if chr(u).isalnum() or chr(u) in " .:"}
    begun=defaultdict(list)
    for a in sorted({a[:i+2] for a,_ in names for i,x in enumerate(a) if x==" "},key=lambda a:(-len(a),a)): begun[kind[a[0]]].append(([],[],[kind[x] for x in a[1:]],[]))
    pair=lambda after:([],[],[after],[])
    put("typing",chain(font.getGlyphID,{g:c for g,c in inner.items() if c in begun},begun,{},inner),chain(font.getGlyphID,{n:2 if c==GAP else 1 for n,c in near.items()},{1:[pair(WORD),pair(DIGIT),pair(GAP)],2:[pair(DIGIT)]},{},near))
    nums=[f"n{i:03d}" for i in range(1,177)];first=firsts(chapters);CHAPTER,COLON,SPACE,START=200,201,202,300
    number={n:i for i,n in enumerate(nums,1)};marks={"colon.r":COLON,"space.r":SPACE,**{f"c{i:03d}":CHAPTER for i in range(1,151)}}
    book={f"book{b:02d}":n for b,n in Counter(b for b,_,_ in chapters).items()}
    chosen=single({n:"c"+n[1:] for n in nums[:150]});gone=single({n:"gone" for n in [*nums,*marks] if n!="space.r"})
    leap=[single({f"book{b:02d}":v for v,(b,c,_) in zip(first,chapters) if c==i}) for i in range(1,151)]
    step=[single({v:f"v{int(v[1:])+k:05d}" for v,(_,_,n) in zip(first,chapters) if n>k}) for k in range(176)]
    gaps=([],[SPACE])
    put("opening",chain(font.getGlyphID,{g:START+n for g,n in book.items()},{START+n:[([],[*gap,c],[1],[(0,leap[c-1]),(1+len(gap),chosen)]) for c in range(1,n+1) for gap in gaps] for n in set(book.values())},{},{"colon.r":1},{**marks,**number}))
    put("verse",chain(font.getGlyphID,{v:START+n for v,(_,_,n) in zip(first,chapters)},{START+n:[([],[*gap,CHAPTER,COLON,k],[],[(0,step[k-1])]+[(1+len(gap)+i,gone) for i in range(3)]) for k in range(1,n+1) for gap in gaps] for n in {n for _,_,n in chapters}},{},{},{**marks,**number}))
    if speaks: speak(font,chars,chapters,put,BOOK,leap,step)
    gsub.LookupList.LookupCount=len(lookups)

def speak(font,chars,chapters,put,BOOK,leap,step):
    where=[(b,c,v) for b,c,n in chapters for v in range(n)]
    lit={c:i for i,c in enumerate("abcdefghijklmnopqrstuvwxyz ",1)};shape={"lit."+chars[ord(c)]:lit.get(c.lower(),27) for c in LIT[:-4]}
    letters={g:c for g,c in shape.items() if c<27};guard={**{g:1 for g in letters},"lit."+chars[32]:2,"lit."+chars[ord("-")]:2,"lit."+chars[0x2013]:2,"lit."+chars[0x2014]:2,**{f"v{i:05d}":1 for i in range(1,len(where)+1)}}
    end={**{g:1 for g,c in shape.items() if c==27},chars[ord(".")]:1,chars[ord("…")]:1}
    tables=[];sets=defaultdict(list);size=0;stop={chars[ord(".")]:1,chars[ord("…")]:1}
    for c in range(1,27): sets[c]+=[([1],[],[],[]),([2,1],[],[],[]),([2,2],[],[],[])]
    def flush(end):
        nonlocal sets,size
        tables.append(chain(font.getGlyphID,{g:c for g,c in letters.items() if c in sets},dict(sets),guard,end,shape));sets=defaultdict(list);size=0
    for rows,end in ((keys(plain()),end),(inside(),stop)):
      for w,i in sorted(rows.items()):
        p=" ".join(w);b,c,k=where[i];sets[lit[p[0]]].append(([],[lit[x] for x in p[1:]],[1],[(0,BOOK+b),(0,leap[c-1]),(0,step[k])]));size+=24+2*len(p)
        if size>40000: flush(end)
      flush(end)
    put("phrase",*tables)

def vary(font):
    gsub=font["GSUB"].table;records=gsub.FeatureList.FeatureRecord
    at={r.FeatureTag:i for i,r in enumerate(records)};plain,tongue=(sorted(records[at[t]].Feature.LookupListIndex) for t in ("ccmp","zz01"))
    def feature(l): f=ot.Feature();f.FeatureParams=None;f.LookupListIndex=l;f.LookupCount=len(l);return f
    targets=[i for i,r in enumerate(records) if r.FeatureTag=="ccmp"]
    for r in records:
        if r.FeatureTag=="ccmp": r.Feature=feature([])
    drop=[i for i,r in enumerate(records) if r.FeatureTag=="zz01"]
    keep=[i for i in range(len(records)) if i not in drop];renumber={o:n for n,o in enumerate(keep)}
    for s in gsub.ScriptList.ScriptRecord:
        for ls in [s.Script.DefaultLangSys]+[l.LangSys for l in s.Script.LangSysRecord]:
            ls.FeatureIndex=[renumber[i] for i in ls.FeatureIndex if i in renumber];ls.FeatureCount=len(ls.FeatureIndex)
    gsub.FeatureList.FeatureRecord=[records[i] for i in keep];gsub.FeatureList.FeatureCount=len(keep)
    def condition(axis,low):
        c=ot.ConditionTable();c.Format=1;c.AxisIndex=axis;c.FilterRangeMinValue=low;c.FilterRangeMaxValue=1.0;return c
    def record(conditions,lookups):
        r=ot.FeatureVariationRecord();r.ConditionSet=ot.ConditionSet();r.ConditionSet.ConditionTable=conditions;r.ConditionSet.ConditionCount=len(conditions)
        s=r.FeatureTableSubstitution=ot.FeatureTableSubstitution();s.Version=0x10000;s.SubstitutionRecord=[]
        for i in targets:
            q=ot.FeatureTableSubstitutionRecord();q.FeatureIndex=renumber[i];q.Feature=feature(lookups);s.SubstitutionRecord.append(q)
        s.SubstitutionCount=len(s.SubstitutionRecord);return r
    size=condition(0,(OPEN_AT-SMALL)/(LARGE-SMALL))
    v=ot.FeatureVariations();v.Version=0x10000;v.FeatureVariationRecord=[record([a,condition(1,.5)],tongue) for a in (size,condition(2,.5))]+[record([a],plain) for a in (size,condition(2,.5))];v.FeatureVariationCount=4
    gsub.FeatureVariations=v;gsub.Version=0x10001

LETTERS={"latin":"Gelasio","greek":"GentiumPlus","hebrew":"NotoSerifHebrew","cyrillic":"PTSerif","chinese":"NotoSerifSC","arabic":"Amiri"}
TEXTS={"spanish":"Reina-Valera 1909","french":"Louis Segond 1910","german":"Luther 1912","russian":"Synodal Bible","chinese":"Chinese Union Version 1919","arabic":"Van Dyck Bible"}
def licence(edition):
    faces=dict.fromkeys(["latin",*(LANGUAGES[t].face if t in LANGUAGES else "latin" if t=="english" else t for side in EDITIONS[edition] for t,_ in side)])
    files=[(ROOT/"licenses"/f"{LETTERS[f]}-OFL.txt").read_text() for f in faces];start="This Font Software is licensed"
    return "\n".join(" ".join(f[:f.index(start)].split()) for f in files),files[0][files[0].index(start):]
def about(edition):
    berean="Text: Berean Standard Bible, public domain.";tables="Hebrew, Aramaic and Greek text: Berean Bible translation tables, public domain."
    if edition==FLAGSHIP: return "BibleFont","Bible Font",f"{berean} {tables}",("LANG","Original",("English","Hebrew and Greek"),"Hebrew and Greek")
    axis=("PAGE","Page",("Line","Page"),"Page");title=edition.capitalize()
    return f"BibleFont{title}",f"Bible Font {title}",berean if edition=="english" else tables if edition=="original" else f"Text: {TEXTS[edition]}, public domain.",axis

def main(edition):
    gc.disable();start=time.time();os.environ.setdefault("SOURCE_DATE_EPOCH",EPOCH)
    d=drawing(edition);file,family,credit,(axis,side,sides,style)=about(edition);notice,terms=licence(edition);order,advance,chapters=d["order"],d["advance"],d["chapters"];typed=d["cmap"]
    fb=ascent,descent=round(TOP*UNITS),round(BOTTOM*UNITS);fb=FontBuilder(UNITS,isTTF=False);fb.setupGlyphOrder(order);fb.setupCharacterMap(typed)
    fb.setupHorizontalMetrics({n:(a,0) for n,a in zip(order,advance)});fb.setupHorizontalHeader(ascent=ascent,descent=descent,lineGap=0)
    fb.setupNameTable({"familyName":family,"styleName":"Regular","uniqueFontIdentifier":file+"-0.1","fullName":family,"psName":file+"-Regular","version":"Version 0.100","description":credit,"licenseDescription":terms,"licenseInfoURL":"https://openfontlicense.org","copyright":notice})
    fb.setupOS2(version=4,sTypoAscender=ascent,sTypoDescender=descent,usWinAscent=ascent,usWinDescent=-descent,fsSelection=0x40|0x80,achVendID="NONE",fsType=0);fb.setupPost(keepGlyphNames=False)
    fb.setupFvar([("opsz",SMALL,SMALL,LARGE,"Size"),(axis,0,0,1,side),("wdth",SHUT,SHUT,WIDE,"Open")],[
        {"location":{"opsz":SMALL,axis:0,"wdth":SHUT},"stylename":"Regular"},{"location":{"opsz":SMALL,axis:0,"wdth":WIDE},"stylename":"Open"},{"location":{"opsz":SMALL,axis:1,"wdth":WIDE},"stylename":style}])
    fb.setupStat([dict(tag="opsz",name="Size",values=[dict(value=SMALL,name="Regular",flags=2)]),dict(tag=axis,name=side,values=[dict(value=0,name=sides[0],flags=2),dict(value=1,name=sides[1])]),dict(tag="wdth",name="Open",values=[dict(value=SHUT,name="By size",flags=2),dict(value=WIDE,name="Open")])])
    fb.setupCOLR({n:l for n,l in d["layers"].items()},version=0);fb.setupCPAL([[(.78,.12,.12,1)]])
    font=fb.font;font.recalcBBoxes=False
    head=font["head"];low,high=d["reach"];head.xMin,head.yMin,head.xMax,head.yMax=-300,low,max(advance)+300,high
    hhea=font["hhea"];hhea.advanceWidthMax=max(advance);hhea.xMaxExtent=max(advance)+300;hhea.numberOfHMetrics=len(order)
    addOpenTypeFeaturesFromString(font,rules(typed,chapters,dict(zip(order,advance))),tables=["GDEF","GSUB","GPOS"]);add_tables(font,typed,chapters);vary(font);font["OS/2"].usMaxContext=maxCtxFont(font);head.fontRevision=.1
    raw=DefaultTable("CFF2");raw.data=d["cff2"];font["CFF2"]=raw;font.sfntVersion="OTTO"
    path=OUT/f"{file}.otf";font.save(path)
    if edition!=FLAGSHIP: font.flavor="woff2";font.save(path.with_suffix(".woff2"))
    if edition==FLAGSHIP: books=[[n,aliases(n),[v for b,_,v in chapters if b==i]] for i,n in enumerate(NAMES,1)];(OUT/"books.js").write_text(f"const BOOKS={json.dumps(books,separators=(',',':'))}\n");(OUT/"words.js").write_text(f'const WORDS="{table(keys(plain()),inside())}"\n')
    size={t:r.length for t,r in TTFont(path).reader.tables.items() if r.length>5000}
    print(f"{edition}: {len(order)} glyphs, {path.stat().st_size:,} bytes, {time.time()-start:.0f}s {size}")
if __name__=="__main__":
    editions=list(EDITIONS) if sys.argv[1:]==["all"] else sys.argv[1:] or [FLAGSHIP];collect(sorted(set().union(*map(needs,editions))));text()
    with ProcessPoolExecutor(4) as pool: list(pool.map(main,editions))
