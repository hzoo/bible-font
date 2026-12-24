import AppKit
import WebKit
let page=URL(fileURLWithPath:CommandLine.arguments[1]),out=URL(fileURLWithPath:CommandLine.arguments[2])
let app=NSApplication.shared;app.setActivationPolicy(.prohibited)
class Done:NSObject,WKNavigationDelegate{func webView(_ v:WKWebView,didFinish n:WKNavigation!){
 v.callAsyncJavaScript("await document.fonts.ready;return [...document.fonts].map(f=>f.status).join()",arguments:[:],in:nil,in:.page){r in guard case .success(let s)=r,s as? String=="loaded" else{print("font did not load",r);exit(1)}
  DispatchQueue.main.asyncAfter(deadline:.now()+1){v.takeSnapshot(with:nil){i,e in
   guard let t=i?.tiffRepresentation else{print(e as Any);exit(1)}
   try! NSBitmapImageRep(data:t)!.representation(using:.png,properties:[:])!.write(to:out);exit(0)}}}}}
let v=WKWebView(frame:NSRect(x:0,y:0,width:1000,height:1080));let d=Done();v.navigationDelegate=d
v.loadFileURL(page,allowingReadAccessTo:page.deletingLastPathComponent().deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline:.now()+40){print("timeout");exit(1)}
app.run()
