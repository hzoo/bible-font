import gzip,hashlib,json,re,urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from books import NAMES
BOOKS="GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV".split()
ROOT=Path(__file__).resolve().parent;OUT=ROOT.parent/"dist"
GOOGLE="https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/"
HELLOAO="https://bible.helloao.org/api/"
UNION="https://raw.githubusercontent.com/New-York-Chinese-Seventh-day-Adventist/sda-church-app/2b8bd990ebbfe76b7e463bcad1421671d9754c05/assets/bible/cuv1919/hans/{}.biblejson"
ARCHIVE="https://web.archive.org/web/"
PINS={
    "latin.ttf":(GOOGLE+"gelasio/Gelasio%5Bwght%5D.ttf","4daecea457258c9ebeb8bc99ed3fd24353618bfad3ea4b93fa0b5d0468fc04e4"),
    "greek.ttf":(GOOGLE+"gentiumplus/GentiumPlus-Regular.ttf","845e06bb4673a908a5f3b3b4ac9f38841750a07faa9aa45bfcb5796893346f0b"),
    "hebrew.ttf":(GOOGLE+"notoserifhebrew/NotoSerifHebrew%5Bwdth,wght%5D.ttf","93caef921360788dc3b0e32136bb26f16bc57717ec482d48fc7fd43820617165"),
    "english.json":(ARCHIVE+"20261027220202id_/https://bible.helloao.org/api/BSB/complete.json","d02b81e78441f5ae5dadec0688ad8596cde6793c28f52ab711d901a855698b6a"),
    "king.json":(HELLOAO+"eng_kjv/complete.json","7dc43da7a0e93c66889ae78d3c5771d7e5731534c2bfe37c74c2c485136af262"),
    "original.tsv":("https://bereanbible.com/bsb_tables.tsv","aa2a9a0f004d015738cd1839c7c56c3be2549e0d4f4537090c2017268c223c60"),
    "spanish.json":(HELLOAO+"spa_r09/complete.json","6955ad66ea7da9753a49505e3bd622698a36a1a87db97fdaf378c6109517027c"),
    "french.json":(HELLOAO+"fra_lsg/complete.json","639e9f9944840593f739cb3a266e2bbe786634f79960f0d9101640d18412555a"),
    "german.json":(HELLOAO+"deu_l12/complete.json","b9ed0eee9d6c7863413fb8dc2b69e9c08d9a677322381cfcaa16db3fe9ab8839"),
    "russian.json":(HELLOAO+"rus_syn/complete.json","b7448a0d82f10b39958661ba40042807c59e7c489cda6539fdcdc6666cb3c30d"),
    "chinese.json":(UNION,"00d758c86a636cc298039d1b5fe18f34cee6f9a58786d669b823b1a0e008e573"),
    "arabic.json":(HELLOAO+"arb_vdv/complete.json","2fefb03d773f11f40daa0ce086519a5d83c65918187378c244e32526f99eb954"),
    "cyrillic.ttf":(GOOGLE+"ptserif/PT_Serif-Web-Regular.ttf","a4951fade06ff8f09b7673aa81ffb65a8cd409e24d3289a6dc670bc4dda2557a"),
    "chinese.ttf":(GOOGLE+"notoserifsc/NotoSerifSC%5Bwght%5D.ttf","050080d9255a86808f2945bffac582b31ef32bc36411ce29563b4961670c66f9"),
    "arabic.ttf":(GOOGLE+"amiri/Amiri-Regular.ttf","ab391c4147d054c48976e98322ad0eefe1427aa0e0502a12a4c75d80a70cfcd7"),
}
COPIES="https://github.com/hzoo/bible-font/releases/download/sources-1/"
MIRRORS={"original.tsv":ARCHIVE+"20261128124107id_/https://bereanbible.com/bsb_tables.tsv",**{f"{l}.json":f"{COPIES}{l}.json" for l in ("english","spanish","french","german","russian","chinese","arabic")}}
SPEAKERS={"The Bride","The Bridegroom","The Friends"}
SONG,ZECHARIAH=21,37
STRIPPED=77
MARKED,SPELLED={"2 Samuel 20:14","1 Chronicles 27:28"},{"4363","7515"}

def get(url):
    with urllib.request.urlopen(url,timeout=300) as r: return r.read()

def checked(data,pin,name):
    if hashlib.sha256(data).hexdigest()!=pin: raise ValueError(f"{name} is not the pinned file")
    return data

def fetch(url,pin):
    if "{}" in url:
        with ThreadPoolExecutor(8) as pool: data=b"["+b",".join(pool.map(get,[url.format(b.lower()) for b in BOOKS]))+b"]"
    else: data=get(url)
    if data[:2]==b"\x1f\x8b": data=gzip.decompress(data)
    return checked(data,pin,url)

def source(name):
    url,pin=PINS[name];path=OUT/"sources"/name
    if not path.exists():
        print(f"downloading {name}",flush=True);path.parent.mkdir(parents=True,exist_ok=True)
        try: data=fetch(url,pin)
        except (OSError,HTTPException,ValueError):
            if name not in MIRRORS: raise
            print(f"{url} failed or changed, using the copy",flush=True);data=fetch(MIRRORS[name],pin)
        part=path.with_name(name+".part");part.write_bytes(data);part.replace(path)
    return path

def collect(names):
    with ThreadPoolExecutor(len(names)) as pool: paths=list(pool.map(source,names))
    for name,path in zip(names,paths): checked(path.read_bytes(),PINS[name][1],path)

def english():
    out=[]
    for b,book in enumerate(json.loads(source("english.json").read_text())["books"]):
        chapters=[]
        for ch in book["chapters"]:
            verses={};title=""
            for it in ch["chapter"]["content"]:
                if it["type"]=="hebrew_subtitle": title=" ".join(x for x in it["content"] if isinstance(x,str))+"\n"
                if it["type"]!="verse": continue
                burden=(b,ch["chapter"]["number"],it["number"])==(ZECHARIAH,12,1)
                parts=[x if isinstance(x,str) else x["text"] for x in it["content"] if isinstance(x,str) or "text" in x and (burden or not x.get("descriptive"))]
                if b==SONG: parts=[p for p in parts if p not in SPEAKERS]
                line=" ".join(" ".join(parts).split())
                verses[it["number"]]=title+re.sub(" ?— ?","—",re.sub(r" +(?=[”’\)\],.;:!?])","",line));title=""
            chapters.append([verses.get(i,"") for i in range(1,max(verses)+1)])
        out.append(chapters)
    return out

def king():
    out=[]
    for book in json.loads(source("king.json").read_text())["books"]:
        for ch in book["chapters"]:
            for it in ch["chapter"]["content"]:
                if it["type"]=="verse": out.append(" ".join(x if isinstance(x,str) else x.get("text","") for x in it["content"]))
    return out

def omitted(chapters):
    books=json.loads(source("english.json").read_text())["books"];out=[]
    for b,book in enumerate(chapters):
        for c,ch in enumerate(book,1):
            for v,line in enumerate(ch,1):
                if line: continue
                [note]=[n["text"] for n in books[b]["chapters"][c-1]["chapter"]["footnotes"] if n["reference"]=={"chapter":c,"verse":v-1} and re.search(rf"\bincludes? (.* )?{v} ",n["text"])]
                out.append((b,c,v,note))
    return out

def original(chapters):
    rows={};ref=None
    with source("original.tsv").open(encoding="utf-8-sig") as f:
        next(f)
        for l in f:
            c=l.rstrip("\r\n").split("\t")
            if len(c)<20: continue
            ref=c[12].strip() or ref;w=c[5].replace("\u200d","").strip()
            if w: rows.setdefault(ref,[]).append((float((c[0] if c[4]!="Greek" else c[1]).split(":")[0]),w,c[10],c[4]!="Greek"))
    seen,with_samekh=Counter(),Counter()
    for words in rows.values():
        for _,w,strong,hebrew in words:
            if hebrew: seen[strong]+=1;with_samekh[strong]+="ס" in w.split("׃")[0]
    stripped=[]
    def clean(ref,w,strong,hebrew):
        if not hebrew: return w.replace("Ἁρ¦μ","Ἁρμ").replace("¦"," ").replace("‿","")
        w=re.sub(r"(?<=׃)(׆?)\s*[ספ]$",r"\1",w);w=re.sub(r"\s+פ$","",w)
        if w.endswith("ס") and "׃" not in w and strong not in SPELLED and (with_samekh[strong]*2<seen[strong] or ref in MARKED): w=w[:-1];stripped.append(ref)
        return w
    def verse(ref):
        words=sorted(rows.pop(ref,[]),key=lambda r:r[0])
        return " ".join(" ".join(clean(ref,*w) for _,*w in words).split()).replace("\u05be ","\u05be")
    out=[[[verse(f"{NAMES[b]} {c}:{v}") for v in range(1,len(ch)+1)] for c,ch in enumerate(book,1)] for b,book in enumerate(chapters)]
    assert not rows,list(rows)[:5]
    assert len(stripped)==STRIPPED,len(stripped)
    return out

def text():
    path=OUT/"sources"/f"text-{hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]}.json"
    if not path.exists():
        e=english();part=path.with_suffix(".part");part.parent.mkdir(parents=True,exist_ok=True);part.write_text(json.dumps({"english":e,"original":original(e),"notes":omitted(e)},ensure_ascii=False));part.replace(path)
    return json.loads(path.read_text())
