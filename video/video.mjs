import {spawn,execFileSync} from "node:child_process"
import {existsSync,mkdirSync,rmSync,writeFileSync,mkdtempSync} from "node:fs"
import {tmpdir} from "node:os"
const root=new URL("..",import.meta.url).pathname,FPS=60,WORKERS=3,args=process.argv.slice(2),modes=["short","start","tall"].filter(m=>args.includes(m)),tall=modes.includes("tall"),stills=args.filter(a=>!modes.includes(a)).map(Number),name=["biblefont",...modes].join("-"),[width,height]=tall?[1080,1920]:[1920,1080]
const browser=process.env.BROWSER||["Google Chrome","Chromium","Helium"].map(b=>`/Applications/${b}.app/Contents/MacOS/${b}`).find(existsSync),work=mkdtempSync(tmpdir()+"/biblefont-"),wait=ms=>new Promise(r=>setTimeout(r,ms))
const frames=work+"/frames";mkdirSync(frames);mkdirSync(root+"dist/video",{recursive:true})
const open=async n=>{
 const p=spawn(browser,["--headless=new","--remote-debugging-port="+(9450+n),"--user-data-dir="+work+"/b"+n,"--hide-scrollbars","--disable-gpu","--force-color-profile=srgb","--allow-file-access-from-files","about:blank"],{stdio:"ignore"});let ws
 for(let i=0;i<100&&!ws;i++){await wait(200);try{const t=(await (await fetch(`http://127.0.0.1:${9450+n}/json`)).json()).find(t=>t.type==="page");ws=new WebSocket(t.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r)}catch{ws=null}}
 let id=0;const calls=new Map;ws.onmessage=m=>{const d=JSON.parse(m.data);calls.get(d.id)?.(d);calls.delete(d.id)}
 const send=(method,params={})=>new Promise((r,no)=>{calls.set(++id,d=>d.error||d.result.exceptionDetails?no(Error(JSON.stringify(d.error||d.result.exceptionDetails))):r(d.result));ws.send(JSON.stringify({id,method,params}))})
 const run=expression=>send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true}).then(r=>r.result.value)
 await send("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:false});await send("Page.navigate",{url:"file://"+root+"video/video.html"+"?"+modes.join("&")})
 for(let i=0;i<100&&!await run("typeof seek==='function'&&document.readyState==='complete'").catch(()=>false);i++)await wait(100);await run("ready.then(()=>1)")
 const draw=async t=>{await run(`fresh(${t})`);return Buffer.from((await send("Page.captureScreenshot",{format:"jpeg",quality:98})).data,"base64")},shoot=async(t,file)=>writeFileSync(file,await draw(t))
 return {p,run,draw,shoot}
}
const tabs=[]
try{
 for(const n of stills.length?[0]:[...Array(WORKERS).keys()])tabs.push(await open(n))
 if(stills.length)for(const t of stills)await tabs[0].shoot(t,`${root}dist/video/${name}-${t}.jpg`)
 else{
  const total=Math.round(await tabs[0].run("LENGTH")*FPS);let next=0
  const check=async()=>{for(let i=30;i<total;i+=97){const [a,...rest]=await Promise.all(tabs.map(tab=>tab.draw(i/FPS)));if(rest.some(b=>!a.equals(b)))throw Error("browsers disagree on frame "+i)}}
  await Promise.all(tabs.map(async tab=>{for(let i;(i=next++)<total;)await tab.shoot(i/FPS,`${frames}/${String(i).padStart(5,"0")}.jpg`)}))
  await check()
  writeFileSync(work+"/cues.json",JSON.stringify(await tabs[0].run("cues()")));execFileSync("python3",["-I",root+"video/sound.py",work+"/cues.json",work+"/sound.wav"])
  execFileSync("ffmpeg",["-y","-loglevel","error","-framerate",FPS,"-i",frames+"/%05d.jpg","-i",work+"/sound.wav","-c:a","aac","-b:a","192k","-shortest","-vf","scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709","-c:v","libx264","-preset","slow","-crf","16","-profile:v","high","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-movflags","+faststart",root+"dist/video/"+name+".mp4"])
 }
}finally{for(const {p} of tabs){p.kill();await new Promise(r=>p.exitCode!==null||p.signalCode?r():p.on("exit",r))}rmSync(work,{recursive:true,force:true,maxRetries:5,retryDelay:200})}
