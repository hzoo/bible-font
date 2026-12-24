import struct
from fontTools.cffLib.specializer import specializeProgram
from fontTools.pens.recordingPen import DecomposingRecordingPen,RecordingPen
from fontTools.pens.qu2cuPen import Qu2CuPen
OPS={"rmoveto":21,"hmoveto":22,"vmoveto":4,"rlineto":5,"hlineto":6,"vlineto":7,"rrcurveto":8,"hhcurveto":27,"hvcurveto":31,"rcurveline":24,"rlinecurve":25,"vhcurveto":30,"vvcurveto":26}
CALL_LOCAL,CALL_GLOBAL=b"\x0a",b"\x1d"
def number(v):
    if -107<=v<=107: return bytes([v+139])
    if 108<=v<=1131: v-=108;return bytes([(v>>8)+247,v&255])
    if -1131<=v<=-108: v=-v-108;return bytes([(v>>8)+251,v&255])
    assert -32768<=v<=32767,v
    return b"\x1c"+struct.pack(">h",v)
def encode(program): return b"".join(number(t) if isinstance(t,int) else bytes([OPS[t]]) for t in program)
def move(dx,dy):
    if not dy: return number(dx)+b"\x16" if dx else b""
    return number(dy)+b"\x04" if not dx else number(dx)+number(dy)+b"\x15"
def outline(glyphs,name,scale):
    whole=DecomposingRecordingPen(glyphs);glyphs[name].draw(whole);cubic=RecordingPen();whole.replay(Qu2CuPen(cubic,1.0,all_cubic=True))
    out=[];x=y=0
    def rel(points):
        nonlocal x,y;a=[]
        for px,py in points:
            px,py=round(px*scale),round(py*scale);a+=[px-x,py-y];x,y=px,py
        return a
    for op,pts in cubic.value:
        if op=="moveTo": out+=rel(pts)+["rmoveto"]
        elif op=="lineTo": out+=rel(pts)+["rlineto"]
        elif op=="curveTo": assert len(pts)==3;out+=rel(pts)+["rrcurveto"]
        else: assert op in("closePath","endPath"),op
    return encode(specializeProgram(out,generalizeFirst=True,maxstack=48)) if out else b"",x,y
def index(items):
    if not items: return struct.pack(">L",0)
    total=1+sum(map(len,items));size=(total.bit_length()+7)//8
    pos=1;off=[pos.to_bytes(size,"big")]
    for i in items: pos+=len(i);off.append(pos.to_bytes(size,"big"))
    return struct.pack(">LB",len(items),size)+b"".join(off)+b"".join(items)
def table(charstrings,globals_,locals_,ranges):
    fixed=lambda v:b"\x1d"+struct.pack(">l",v)
    head=5;top_size=3*5+1+2+2
    globals_=index(globals_)
    fdselect=b"\x03"+struct.pack(">H",len(ranges))+b"".join(struct.pack(">HB",g,f) for g,f in ranges)+struct.pack(">H",len(charstrings))
    chars=index(charstrings);subrs=[index(l) for l in locals_]
    at=head+top_size+len(globals_);select_at=at;at+=len(fdselect);chars_at=at;at+=len(chars)
    fonts=[];private=fixed(6)+b"\x13"
    for s in subrs: fonts.append(fixed(len(private))+fixed(at)+b"\x12");at+=len(private)+len(s)
    array_at=at
    top=fixed(chars_at)+b"\x11"+fixed(array_at)+b"\x0c\x24"+fixed(select_at)+b"\x0c\x25"
    assert len(top)==top_size
    return struct.pack(">BBBH",2,0,head,top_size)+top+globals_+fdselect+chars+b"".join(private+s for s in subrs)+index(fonts)
def bias(n): return 107 if n<1240 else 1131 if n<33900 else 32768
