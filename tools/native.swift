import AppKit
let d=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:CommandLine.arguments[1]) as CFURL) as! [CTFontDescriptor])
for x in d{print("face",CTFontDescriptorCopyAttribute(x,kCTFontStyleNameAttribute) as! String)}
let im=NSImage(size:NSSize(width:1500,height:900));im.lockFocus();NSColor.white.setFill();NSRect(x:0,y:0,width:1500,height:900).fill()
var y:CGFloat=850
for (i,size) in [(0,14.0),(0,44.0),(1,14.0),(1,44.0),(2,44.0)] where i<d.count{
 let f=CTFontCreateWithFontDescriptor(d[i],size,nil)
 for s in ["John 3:16","Genesis 1:1","John 3:99"]{
  let a=NSAttributedString(string:s,attributes:[.font:f]),l=CTLineCreateWithAttributedString(a)
  let w=CTLineGetTypographicBounds(l,nil,nil,nil)
  print("face",i,"size",size,s,"glyphs",CTLineGetGlyphCount(l),"width",Int(w))
  if s != "John 3:99" || size>20{let c=NSGraphicsContext.current!.cgContext;c.textPosition=CGPoint(x:s=="Genesis 1:1" ? 620:20,y:y);if s=="John 3:99"{c.textPosition.x=1300};CTLineDraw(l,c)}
 }
 y-=size>20||i>0 ? 210:50}
im.unlockFocus()
try! NSBitmapImageRep(data:im.tiffRepresentation!)!.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[2]))
NSApplication.shared.setActivationPolicy(.prohibited)
let font=CTFontCreateWithFontDescriptor(d[0],48,nil) as NSFont
var torn=0
for modern in [true,false]{
 for s in ["John 3:16","1 John 4:8","Song of Songs 2:1","Rom. 8:28","1st. John 4:19","Jn3:16"]{
  let line=NSAttributedString(string:"Read this today \(s) and then \(s), (\(s)), “\(s).” So \(s).",attributes:[.font:font]),text=line.string as NSString
  let v=NSTextView(usingTextLayoutManager:modern);v.textStorage!.setAttributedString(line);v.textContainer!.widthTracksTextView=false
  let least=Int(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(NSAttributedString(string:"“\(s).”",attributes:[.font:font])),nil,nil,nil))+24
  var refs:[NSRange]=[],from=0
  while true{let r=text.range(of:s,range:NSRange(location:from,length:text.length-from));if r.location==NSNotFound{break};refs.append(r);from=NSMaxRange(r)}
  var bad:[Int]=[]
  for w in least...1100{
   v.textContainer!.size=NSSize(width:CGFloat(w),height:9000);var starts:[Int]=[]
   if let t=v.textLayoutManager{
    t.ensureLayout(for:t.documentRange)
    t.enumerateTextLayoutFragments(from:t.documentRange.location){f in starts+=f.textLineFragments.map{$0.characterRange.location};return true}
   }else{
    let m=v.layoutManager!;m.ensureLayout(for:v.textContainer!);var i=0
    while i<m.numberOfGlyphs{var g=NSRange();m.lineFragmentRect(forGlyphAt:i,effectiveRange:&g);starts.append(m.characterIndexForGlyph(at:g.location));i=NSMaxRange(g)}
   }
   assert(starts.count>1 || w>900)
   if starts.contains(where:{c in refs.contains{$0.location<c && c<NSMaxRange($0)}}){bad.append(w)}
  }
  torn+=bad.count
  print("text view",modern ? 2:1,s,"widths",least,"to 1100, torn at",bad)
 }}
if torn>0{FileHandle.standardError.write(Data("Mac text views tear an opened reference, see dist/native.txt\n".utf8));exit(1)}
