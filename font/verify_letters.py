# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools[woff]==4.69.1", "uharfbuzz==0.57.0"]
# ///
from fontTools.misc.psCharStrings import T2CharString
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
import cff2
from draw import FACES
class Private: nominalWidthX=defaultWidthX=0;Subrs=[];vstore=None
n=0;worst=0
for k,make in FACES.items():
    f=make();used={g for u,g in f.cmap.items() if (k=="latin" and u<0x2045) or (k=="greek" and (0x370<=u<0x400 or 0x1f00<=u<0x2000)) or (k=="hebrew" and 0x590<=u<0x600) or (k=="cyrillic" and 0x400<=u<0x460) or (k=="arabic" and 0x600<=u<0x700) or k in ("chinese","japanese")}
    for g in sorted(used):
        code,x,y=cff2.outline(f.glyphs,g,f.scale);c=T2CharString(bytecode=code,private=Private,globalSubrs=[]);c.isCFF2=True
        a,b=AreaPen(f.glyphs),AreaPen(None);f.glyphs[g].draw(a);p,q=BoundsPen(f.glyphs),BoundsPen(None);f.glyphs[g].draw(p)
        if code: c.draw(b);c.draw(q)
        want,got=abs(a.value)*f.scale**2,abs(b.value)
        assert abs(want-got)<=max(400,.02*want),(k,g,want,got)
        if p.bounds: worst=max([worst]+[abs(s*f.scale-t) for s,t in zip(p.bounds,q.bounds)])
        n+=1
assert worst<3,worst
print(f"{n} letters match their source shapes, worst edge {worst:.1f}/1000 em")
