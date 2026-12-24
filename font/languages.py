import hashlib,json,re
from pathlib import Path
from sources import BOOKS,OUT,source,text
PSALMS,GREEK=BOOKS.index("PSA"),{**{p:p for p in (*range(1,9),*range(148,151))},**{p:p-1 for p in range(11,147)}}
ABOVE="见上节"
LATIN=str.maketrans("aceokBCëE","асеокВСёЭ")

class Language:
    def __init__(self,face,names,moves="",repairs={},left="",splits={},titled=False,greek=False,joined=False,clean=lambda s:s):
        self.face,self.moves,self.repairs,self.left,self.splits,self.titled,self.greek,self.joined,self.clean=face,moves,repairs,left,splits,titled,greek,joined,clean
        self.names=names.split(",");assert len(self.names)==66,(self.names[0],len(self.names))

def german(s):
    s=re.sub(r"\[(\d+:\d+|1b)\]","",s);s=re.sub(r"\b(Lob|Tannen)-\s*(?=und)",r"\1- ",s);s=re.sub(r"(?<!\w)-|-(?!\w)(?! und )"," — ",s)
    return re.sub(r" (?=,)",""," ".join(s.split()))
def french(s): return re.sub(r"(?<=[^\W\d])([;:,.!?…]+)(?=[^\W\d])",r"\1 ",s)
def russian(s):
    s=re.sub(r"[A-Za-zë]+",lambda m:m[0].translate(LATIN),s)
    return re.sub(r"^— ","",re.sub(r"(?<=[,;:.!?”])\s*-\s*|\s+-\s*|(?<=\w)-\s+"," — "," ".join(s.split()))).strip()
def arabic(s): return re.sub(r"([!.؟])(?=[^\W\d])",r"\1 ",s)
def chinese(s): return "" if s==ABOVE else "".join(s.split())

LANGUAGES={
"spanish":Language("latin","Génesis,Éxodo,Levítico,Números,Deuteronomio,Josué,Jueces,Rut,1 Samuel,2 Samuel,1 Reyes,2 Reyes,1 Crónicas,2 Crónicas,Esdras,Nehemías,Ester,Job,Salmo,Proverbios,Eclesiastés,Cantares,Isaías,Jeremías,Lamentaciones,Ezequiel,Daniel,Oseas,Joel,Amós,Abdías,Jonás,Miqueas,Nahum,Habacuc,Sofonías,Hageo,Zacarías,Malaquías,Mateo,Marcos,Lucas,Juan,Hechos,Romanos,1 Corintios,2 Corintios,Gálatas,Efesios,Filipenses,Colosenses,1 Tesalonicenses,2 Tesalonicenses,1 Timoteo,2 Timoteo,Tito,Filemón,Hebreos,Santiago,1 Pedro,2 Pedro,1 Juan,2 Juan,3 Juan,Judas,Apocalipsis",
    moves="""NUM 12:16=13:1 13:1-31=13:2 13:32+33=13:33 29:40=30:1 30:1-14=30:2 30:15+16=30:16 JDG 14:18=14:18+19 14:19+20=14:20 1SA 23:29=24:1 24:1-20=24:2 24:21+22=24:22 2SA 20:25+26=20:25
        1KI 22:43=22:43+44 22:44-51=22:45 22:52+53=22:53 1CH 1:30+31=1:30 1:32=1:31+32 21:15=21:15+16 21:16-28=21:17 21:29+30=21:30 2CH 33:10+11=33:10 33:12-25=33:11 JOB 35:15+16=35:15 38:39-41=39:1 39:1-30=39:4 40:1-5=39:34 40:6-24=40:1
        HOS 11:12=12:1 12:1-12=12:2 12:13+14=12:14 JON 1:17=2:1 2:1-8=2:2 2:9+10=2:10 ACT 19:40+41=19:40 2CO 13:12+13=13:12 13:14=13:13""",
    splits={"JOB 39:30":["Ella habita","Desde allí","Sus pollos","A más de eso","¿Es sabiduría","Y respondió Job","He aquí que yo","Una vez hablé"]}),
"french":Language("latin","Genèse,Exode,Lévitique,Nombres,Deutéronome,Josué,Juges,Ruth,1 Samuel,2 Samuel,1 Rois,2 Rois,1 Chroniques,2 Chroniques,Esdras,Néhémie,Esther,Job,Psaume,Proverbes,Ecclésiaste,Cantique,Ésaïe,Jérémie,Lamentations,Ézéchiel,Daniel,Osée,Joël,Amos,Abdias,Jonas,Michée,Nahum,Habacuc,Sophonie,Aggée,Zacharie,Malachie,Matthieu,Marc,Luc,Jean,Actes,Romains,1 Corinthiens,2 Corinthiens,Galates,Éphésiens,Philippiens,Colossiens,1 Thessaloniciens,2 Thessaloniciens,1 Timothée,2 Timothée,Tite,Philémon,Hébreux,Jacques,1 Pierre,2 Pierre,1 Jean,2 Jean,3 Jean,Jude,Apocalypse",
    moves="""EXO 8:1-4=7:26 8:5-32=8:1 LEV 6:1-7=5:20 6:8-30=6:1 NUM 29:40=30:1 30:1-16=30:2 1SA 20:42=20:42+43 23:29=24:1 24:1-22=24:2 1KI 22:43=22:43+44 22:44-53=22:45 2CH 14:1=13:23 14:2-15=14:1
        JOB 34:36+37=34:36 38:39-41=39:1 39:1-30=39:4 40:1-5=39:34 40:6-24=40:1 41:1-9=40:20 41:10-34=41:1 PSA 13:1=13:1+2 13:2-4=13:3 13:5+6=13:6 ECC 5:1=4:17 5:2-20=5:1 11:9-10=12:1 12:1-14=12:3 SNG 6:13=7:1 7:1-13=7:2
        ISA 9:1=8:23 9:2-21=9:1 63:19+64:1=63:19 64:2-12=64:1 EZK 20:45-49=21:1 21:1-32=21:6 HOS 1:10-11=2:1 2:1-23=2:3 11:12=12:1 12:1-14=12:2 JON 1:17=2:1 2:1-10=2:2 MIC 5:1=4:14 5:2-15=5:1 NAM 1:15=2:1 2:1-13=2:2
        MRK 9:43=9:43+44 9:44= 9:50=9:50+51 10:52=10:52+53 ACT 19:40+41=19:40 2CO 13:12+13=13:12 13:14=13:13 3JN 1:14=1:14+15 REV 12:17=12:17+18""",
    repairs={"GEN 29:14":("Léa et Rachel V. 15-30: cf. Os 12:13. Jg 14:10-13. ",""),"1SA 1:19":("Naissance de Samuel V. 20-28: cf. (Ge 25:21. Ps 116:1, 2, 12-14.) 1 S 2:18-21. ",""),"2KI 5:19":("Guéhazi, serviteur d’Élisée, frappé de la lèpre V. 19-27: cf. 1 Ti 6:9-10. Ac 5:1-11. ",""),"1CH 1:4":("Les fils de Noé et leurs descendants V. 5-16: cf. Ge 10:1-20. ",""),
        "NEH 7:73":("Lecture solennelle de la loi V. 1-8: cf. De 31:9-13. 2 Ti 2:2. ",""),"ISA 57:13":("Promesse de consolation aux fidèles V. 14-21: cf. (És 66:1, 2; 65:8-12.) (Os 14:1-4. Ac 10:36.) ",""),"ISA 59:15":("V. 16-21: cf. (De 32:35-43. És 63:1-6.) Ro 11:25-27. ",""),"ISA 63:19":("V. 1-6: cf. (Ps 68:2, 3, 8, 9. És 51:9, 10.) (Ps 31:20. 1 Co 2:7-10.) Esd 9:6, 7. ",""),
        "MAT 12:15":("V. 16-21: cf. Mc 3:7-12. (És 42:1-4.) ",""),"MRK 6:6":("Mission des douze apôtres V. 7-13: cf. (Mt 10; 11:1. Lu 9:1-6.) Lu 10:1-20. ",""),"LUK 9:43":("Jésus annonce sa mort et sa résurrection V. 44-45: cf. (Mt 17:22, 23. Mc 9:30-32.) ",""),"JHN 12:36":("Incrédulité des Juifs V. 37-50: cf. És 6:1-12. De 18:18, 19. Lu 9:26. ",""),
        "ACT 8:1":("Persécution à Jérusalem. Dispersion des disciples dans les contrées voisines. Le diacre Philippe prêche le Christ dans une ville de Samarie. Simon le magicien V. 1-13: cf. (Ac 11:19-21. Ph 1:12-14.) (Jn 4:35-42; 6:70.) ",""),
        "PHP 3:1":("Se tenir en garde contre les faux docteurs, et tendre à la perfection en s’attachant à Jésus-Christ. Suivre l’exemple de Paul V. 1-14: cf. Ga 5:1-6. (Ga 1:13-16; 2:15, 16, 20; 6:12-14. Mt 13:44-46.) Ro 6:3-13. (1 Co 9:24-27. 2 Pi 1:5-11.) ",""),
        "MAT 16:4":("deJonas","de Jonas"),"MAT 24:15":("prophèteDaniel","prophète Daniel"),"MRK 2:25":("fitDavid","fit David"),"LUK 6:3":("fitDavid","fit David"),"REV 2:14":("deBalaam","de Balaam"),"REV 2:20":("femmeJézabel","femme Jézabel")},titled=True,clean=french),
"german":Language("latin","1. Mose,2. Mose,3. Mose,4. Mose,5. Mose,Josua,Richter,Ruth,1. Samuel,2. Samuel,1. Könige,2. Könige,1. Chronik,2. Chronik,Esra,Nehemia,Esther,Hiob,Psalm,Sprüche,Prediger,Hohelied,Jesaja,Jeremia,Klagelieder,Hesekiel,Daniel,Hosea,Joel,Amos,Obadja,Jona,Micha,Nahum,Habakuk,Zephanja,Haggai,Sacharja,Maleachi,Matthäus,Markus,Lukas,Johannes,Apostelgeschichte,Römer,1. Korinther,2. Korinther,Galater,Epheser,Philipper,Kolosser,1. Thessalonicher,2. Thessalonicher,1. Timotheus,2. Timotheus,Titus,Philemon,Hebräer,Jakobus,1. Petrus,2. Petrus,1. Johannes,2. Johannes,3. Johannes,Judas,Offenbarung",
    repairs={"1KI 22:42":(" Und er wandelte in allem Wege seines Vaters Asa und wich nicht davon; und er tat was dem HERRN wohl gefiel.",""),"1KI 22:43":("Doch tat","Und er wandelte in allem Wege seines Vaters Asa und wich nicht davon; und er tat was dem HERRN wohl gefiel. Doch tat"),"JDG 11:25":("gerechtet 518heeft oder","gerechtet oder"),"2SA 5:13":("gekommmen","gekommen"),"2CH 9:6":("gekommmen","gekommen")},clean=german),
"russian":Language("cyrillic","Бытие,Исход,Левит,Числа,Второзаконие,Иисус Навин,Судей,Руфь,1 Царств,2 Царств,3 Царств,4 Царств,1 Паралипоменон,2 Паралипоменон,Ездра,Неемия,Есфирь,Иов,Псалом,Притчи,Екклесиаст,Песнь Песней,Исаия,Иеремия,Плач Иеремии,Иезекииль,Даниил,Осия,Иоиль,Амос,Авдий,Иона,Михей,Наум,Аввакум,Софония,Аггей,Захария,Малахия,Матфей,Марк,Лука,Иоанн,Деяния,Римлянам,1 Коринфянам,2 Коринфянам,Галатам,Ефесянам,Филиппийцам,Колоссянам,1 Фессалоникийцам,2 Фессалоникийцам,1 Тимофею,2 Тимофею,Титу,Филимону,Евреям,Иаков,1 Петра,2 Петра,1 Иоанна,2 Иоанна,3 Иоанна,Иуда,Откровение",
    moves="""LEV 14:55+56=14:55 14:57=14:56 NUM 12:16=13:1 13:1-33=13:2 29:40=30:1 30:1-16=30:2 JOS 6:1=5:16 6:2-27=6:1 1SA 20:42=20:42+43 23:29=24:1 24:1-22=24:2 JOB 40:1-5=39:31 40:6-24=40:1 41:1-8=40:20 41:9-34=41:1
        PSA 9:1=9:1+2 9:2-20=9:3 10:1-18=9:22 13:1=12:1+2 13:2-4=12:3 13:5+6=12:6 87:1+2=86:1+2 87:3-7=86:3 90:1=89:1+2 90:2-4=89:3 90:5+6=89:6 90:7-17=89:7 114:1-8=113:1 115:1-18=113:9 116:1-9=114:1 116:10-19=115:1 147:1-11=146:1 147:12-20=147:1
        PRO 13:14-25=13:15 ECC 5:1=4:17 5:2-20=5:1 SNG 1:1+2=1:1 1:3-17=1:2 6:13=7:1 7:1-13=7:2 ISA 3:19+20=3:19 3:21-26=3:20 DAN 4:1-3=3:31 4:4-37=4:1 HOS 13:16=14:1 14:1-9=14:2 JON 1:17=2:1 2:1-10=2:2
        ACT 19:40+41=19:40 ROM 16:25-27=14:24 2CO 11:32+33=11:32 13:12+13=13:12 13:14=13:13 3JN 1:14=1:14+15""",
    left="JOS 24:34 24:35 24:36 PRO 4:28 4:29 13:14",repairs={"EZK 48:35":(" стих24 гл 32",""),"JHN 21:11":("наполненую","наполненную")},titled=True,greek=True,clean=russian),
"chinese":Language("chinese","创世记,出埃及记,利未记,民数记,申命记,约书亚记,士师记,路得记,撒母耳记上,撒母耳记下,列王纪上,列王纪下,历代志上,历代志下,以斯拉记,尼希米记,以斯帖记,约伯记,诗篇,箴言,传道书,雅歌,以赛亚书,耶利米书,耶利米哀歌,以西结书,但以理书,何西阿书,约珥书,阿摩司书,俄巴底亚书,约拿书,弥迦书,那鸿书,哈巴谷书,西番雅书,哈该书,撒迦利亚书,玛拉基书,马太福音,马可福音,路加福音,约翰福音,使徒行传,罗马书,哥林多前书,哥林多后书,加拉太书,以弗所书,腓立比书,歌罗西书,帖撒罗尼迦前书,帖撒罗尼迦后书,提摩太前书,提摩太后书,提多书,腓利门书,希伯来书,雅各书,彼得前书,彼得后书,约翰一书,约翰二书,约翰三书,犹大书,启示录",
    moves="3JN 1:14=1:14+15 REV 12:17=12:17+18",joined=True,clean=chinese),
"arabic":Language("arabic","التكوين,الخروج,اللاويين,العدد,التثنية,يشوع,القضاة,راعوث,صموئيل الأول,صموئيل الثاني,الملوك الأول,الملوك الثاني,أخبار الأيام الأول,أخبار الأيام الثاني,عزرا,نحميا,أستير,أيوب,مزمور,الأمثال,الجامعة,نشيد الأنشاد,إشعياء,إرميا,مراثي إرميا,حزقيال,دانيال,هوشع,يوئيل,عاموس,عوبديا,يونان,ميخا,ناحوم,حبقوق,صفنيا,حجي,زكريا,ملاخي,متى,مرقس,لوقا,يوحنا,أعمال الرسل,رومية,كورنثوس الأولى,كورنثوس الثانية,غلاطية,أفسس,فيلبي,كولوسي,تسالونيكي الأولى,تسالونيكي الثانية,تيموثاوس الأولى,تيموثاوس الثانية,تيطس,فليمون,العبرانيين,يعقوب,بطرس الأولى,بطرس الثانية,يوحنا الأولى,يوحنا الثانية,يوحنا الثالثة,يهوذا,رؤيا يوحنا",
    moves="1TI 6:21=6:21+22 3JN 1:14=1:14+15",clean=arabic),
}

def book(words):
    b=None
    for w in words.split():
        if ":" in w: yield b,w
        else: b=BOOKS.index(w)
def joined(b,s):
    out=[];c=None
    for part in s.split("+"):
        if ":" in part: c,part=part.split(":")
        out.append((b,int(c),int(part)))
    return out
def table(moves):
    out={}
    for b,move in book(moves):
        left,right=move.split("=");run=re.fullmatch(r"(\d+):(\d+)-(\d+)",left);start=joined(b,right) if right else []
        if run: c,first,last=map(int,run.groups());[(_,d,n)]=start;rows=[([(b,c,v)],[(b,d,n+v-first)]) for v in range(first,last+1)]
        else: rows=[(joined(b,left),start)]
        for to,start in rows:
            for k in to: assert k not in out,(BOOKS[b],k);out[k]=(to,start)
    return out

def books(name):
    data=json.loads(source(name+".json").read_text())
    if name!="chinese": return data["books"]
    part=lambda x:{"type":"hebrew_subtitle","content":[x["contents"]]} if x["type"]=="heading" else {"type":"note","content":[]}
    def content(chapter):
        for v,xs in enumerate(chapter[1:],1): yield from (part(x) for x in xs if not isinstance(x,str));yield {"type":"verse","number":v,"content":[x for x in xs if isinstance(x,str)]}
    return [{"id":b["book"].upper(),"chapters":[{"chapter":{"number":c,"content":[*content(ch)]}} for c,ch in enumerate(b["contents"][1:],1)]} for b in data]

def verses(l,name):
    at=lambda d:{joined(*next(book(w)))[0]:x for w,x in d.items()};found={};heads={};fixes,cuts=at(l.repairs),at(l.splits)
    for bk in books(name):
        b=BOOKS.index(bk["id"])
        for ch in bk["chapters"]:
            c=ch["chapter"]["number"]
            for it in ch["chapter"]["content"]:
                words=lambda:l.clean(" ".join(re.sub(r" +(?=[”’»\)\],.;:!?؟،؛])","",re.sub(r"([«“‘(]) +",r"\1"," ".join(" ".join(x if isinstance(x,str) else x.get("text","") for x in it["content"]).split()))).split()))
                if it["type"]=="hebrew_subtitle": heads[b,c]=words()
                if it["type"]!="verse": continue
                k=(b,c,it["number"]);s=words()
                if k in fixes: old,new=fixes.pop(k);assert s.count(old)==1,(name,k,s);s=s.replace(old,new)
                parts=re.split("|".join(f" (?={x})" for x in cuts.pop(k)),s) if k in cuts else [s]
                found.update({(b,c,it["number"]+i):x for i,x in enumerate(parts) if x})
    assert not fixes and not cuts,(name,fixes,cuts);return found,heads

def translate(name):
    l=LANGUAGES[name];found,heads=verses(l,name);moves=table(l.moves);left={k for b,w in book(l.left) for k in joined(b,w)};out=[];used=[];before=None
    size={}
    for b,c,v in found: size[b,c]=max(size.get((b,c),0),v)
    whole={c for b,c,_ in moves if b==PSALMS}
    for b,chapters in enumerate(text()["english"]):
        out.append([])
        for c,ch in enumerate(chapters,1):
            row=[];out[-1].append(row)
            for v in range(1,len(ch)+1):
                k=(b,c,v)
                if k in moves: to,start=moves[k]
                elif b==PSALMS and l.titled and c not in whole:
                    p=GREEK[c] if l.greek else c;extra=size[b,p]-len(ch);assert 0<=extra<=2,(name,c,extra);to,start=[k],[(b,p,x) for x in (range(1,extra+2) if v==1 else [v+extra])]
                elif l.joined and k not in found: to,start=before;to.append(k)
                else: to,start=[k],[k]
                before=to,start
                if to[0]==k: used+=start
                parts=[found[x] for x in start];title=" ".join([heads[x[:2]] for x in start if x[2]==1 and x[:2] in heads]+parts[:-1]) if b==PSALMS and to[0][2]==1 else ""
                row.append((to,title+"\n"+parts[-1] if title else " ".join(parts)))
    assert len(used)==len(set(used)) and not set(used)&left and set(used)|left==set(found),(name,set(found)-set(used)-left,set(used)-set(found),[x for x in used if used.count(x)>1][:9] if len(used)!=len(set(used)) else [])
    def label(to):
        (_,c,v),(_,d,w)=to[0],to[-1];return [c,str(v)+("" if to[0]==to[-1] else f"–{w}" if c==d else f"–{d}:{w}")]
    return [[[[t,*label(to)] for to,t in ch] for ch in bk] for bk in out]

def translation(name):
    if name in ("english","original"): return [[[[t,c,str(v)] for v,t in enumerate(ch,1)] for c,ch in enumerate(bk,1)] for bk in text()[name]]
    recipe=Path(__file__).read_bytes()+Path(__file__).with_name("sources.py").read_bytes();path=OUT/"sources"/f"{name}-{hashlib.sha256(recipe).hexdigest()[:16]}.json"
    if not path.exists():
        part=path.with_suffix(".part");part.write_text(json.dumps(translate(name),ensure_ascii=False));part.replace(path)
        for old in path.parent.glob(f"{name}-*.json"):
            if old!=path: old.unlink()
    return json.loads(path.read_text())
