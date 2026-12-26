// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// SPDX-License-Identifier: AGPL-3.0-only
//
// Tries the app in a real browser, the way a person uses it: it taps, types,
// picks files, and then looks at the files that come out. It changes every
// setting of the Advanced page and asks each time: is the new file different
// in just this way? Words in the source are not asked.
//   node tests/app_in_browser.mjs [FOLDER FOR THE FILES]
// Needs Node 22, Chrome or Chromium (its path in CHROME, if it is not found),
// ffmpeg, ffprobe and Python 3. Nothing is installed or loaded from outside.
import {execFileSync,spawn,spawnSync} from "node:child_process";
import {createHash} from "node:crypto";
import {createReadStream,existsSync,mkdirSync,mkdtempSync,readFileSync,rmSync,statSync,writeFileSync} from "node:fs";
import http from "node:http";
import {tmpdir} from "node:os";
import {dirname,extname,join,resolve} from "node:path";
import {fileURLToPath} from "node:url";

const ROOT=resolve(dirname(fileURLToPath(import.meta.url)),".."),SITE=join(ROOT,"docs");
const DIR=resolve(process.argv[2]||mkdtempSync(join(tmpdir(),"kp26-browser-")));
mkdirSync(DIR,{recursive:true});
const LIMIT_MS=8*60000,sleep=ms=>new Promise(r=>setTimeout(r,ms));
const sha=b=>createHash("sha256").update(b).digest("hex");
const tool=(name,...args)=>execFileSync(name,args,{encoding:"utf8",maxBuffer:1<<28,stdio:["ignore","pipe","pipe"]});
let checks=0,bad=0;
function ok(what,good,seen){
  checks++;if(!good)bad++;
  console.log((good?"ok    ":"FAIL  ")+what+(good?"":"\n        seen: "+JSON.stringify(seen).slice(0,600)));
}

// ---------- the files to try, made here ----------
const file=n=>join(DIR,n);
function makeFiles(){
  const ff=(...a)=>tool("ffmpeg","-v","error","-y",...a);
  // A photo with noise in it, and with a tag as a camera writes it.
  ff("-f","lavfi","-i","testsrc2=s=3000x2000,noise=alls=22:allf=t","-frames:v","1","-q:v","2",file("plain.jpg"));
  const tag=Buffer.from("Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x0f\0\x02\0\0\0\x0c\0\0\0\x1a\0\0\0\0KP26 camera\0","latin1");
  const jpg=readFileSync(file("plain.jpg")),head=Buffer.from([0xFF,0xD8,0xFF,0xE1,0,0]);head.writeUInt16BE(tag.length+2,4);
  writeFileSync(file("photo.jpg"),Buffer.concat([head,tag,jpg.subarray(2)]));
  // A picture one can see through, and a small one that takes many bytes.
  ff("-f","lavfi","-i","testsrc2=s=1200x800,noise=alls=12:allf=t,format=rgba,colorchannelmixer=aa=0.5","-frames:v","1",file("clear.png"));
  ff("-f","lavfi","-i","testsrc2=s=320x200,noise=alls=30:allf=t","-frames:v","1","-pix_fmt","rgb24",file("small.bmp"));
  ff("-f","lavfi","-i","testsrc2=s=1280x720:r=30:d=2.5","-f","lavfi","-i","sine=f=440:d=2.5:r=48000",
    "-c:v","libvpx","-b:v","9M","-crf","4","-c:a","libopus",file("clip.webm"));
  // A white flash and a beep at 2.0 seconds. The picture starts a second later than the sound.
  ff("-f","lavfi","-i","testsrc2=s=640x360:r=30:d=4,noise=alls=16:allf=t,drawbox=c=white:t=fill:enable='between(t,2,2.2)'","-f","lavfi","-i",
    "sine=f=1000:d=4:r=48000,volume='between(t,2,2.2)':eval=frame","-vf","trim=start=1","-c:v","libvpx","-b:v","6M","-crf","4",
    "-deadline","realtime","-cpu-used","8","-c:a","libopus",file("flash.webm"));
  // The same without a word about its length, and one that breaks off.
  ff("-i",file("flash.webm"),"-c","copy","-live","1",file("open.webm"));
  const flash=readFileSync(file("flash.webm"));writeFileSync(file("broken.webm"),flash.subarray(0,flash.length*0.6));
  // Chrome does not know AC-3, the sound of many films, and plays such a video without a sound.
  ff("-i",file("flash.webm"),"-c:v","copy","-c:a","ac3","-f","matroska",file("strange.webm"));
  ff("-i",file("clip.webm"),"-c","copy","-an",file("silent.webm"));
  ff("-i",file("flash.webm"),"-c","copy","-vn",file("sound.webm"));
  // A sound with low and high parts in stereo: short, and long enough for a size limit.
  const song=d=>["-f","lavfi","-i","sine=f=220:d="+d+":r=48000","-f","lavfi","-i","sine=f=1320:d="+d+":r=48000",
    "-f","lavfi","-i","sine=f=11000:d="+d+":r=48000","-filter_complex",
    "[0]tremolo=f=3:d=0.6[a];[1]tremolo=f=5:d=0.8,volume=0.4[b];[2]volume=0.25[c];[a][b]amix=2:normalize=0[l];[l]asplit[l1][l2];"+
    "[l2][c]amix=2:normalize=0[r];[l1][r]join=inputs=2:channel_layout=stereo,volume=1.5[o]","-map","[o]","-c:a","pcm_s16le"];
  ff(...song(8),file("song.wav"));ff(...song(100),file("long.wav"));
  ff("-i",file("song.wav"),"-c:a","libmp3lame","-b:a","320k",file("song.mp3"));
  writeFileSync(file("text.txt"),"a line of text that repeats\n".repeat(4000));
}
const probe=(path,...entries)=>JSON.parse(tool("ffprobe","-v","error","-of","json",...entries,path));
function stream(path,kind){return probe(path,"-select_streams",kind,"-show_entries","stream=codec_name,width,height,channels,sample_rate").streams[0]||{}}
function picturesPerSecond(path){
  const t=probe(path,"-select_streams","v:0","-show_entries","packet=pts_time").packets.map(p=>+p.pts_time).filter(Number.isFinite).sort((a,b)=>a-b);
  return(t.length-1)/(t.at(-1)-t[0]);
}
const inStep=path=>{ // how much later than its flash the beep of a film comes, in seconds, and the longest time a picture stands
  const[flash,beep]=JSON.parse(tool("python3","-c","import json,sys;sys.path.insert(0,sys.argv[1]);from test_video_timestamps import flash_and_beep;print(json.dumps(flash_and_beep(sys.argv[2])))",join(ROOT,"tests"),path));
  const t=probe(path,"-select_streams","v:0","-show_entries","packet=pts_time").packets.map(p=>+p.pts_time);
  return{flash,beep,late:beep-flash,stands:Math.max(...t.slice(1).map((x,i)=>x-t[i])),length:t.at(-1)};
};
const pixels=(path,w,h)=>execFileSync("ffmpeg",["-v","error","-i",path,"-frames:v","1","-vf","scale="+w+":"+h+",format=rgba","-f","rawvideo","-"],{maxBuffer:1<<28});
function grain(path){ // how much neighbours differ: noise and sharp edges raise it
  const s=stream(path,"v:0"),p=pixels(path,s.width,s.height);let sum=0,n=0;
  for(let y=5;y<s.height-5;y+=3)for(let x=5;x<s.width-5;x+=2){const i=(y*s.width+x)*4;sum+=Math.abs(p[i]-p[i+4]);n++}
  return sum/n;
}
const readThrough=(...how)=>spawnSync("ffmpeg",[...how,"-f","null","-"],{encoding:"utf8"}).stderr; // what ffmpeg says while it reads a file to its end
const loudness=(path,filter)=> // mean volume in dB after a filter
  +/mean_volume: (-?[\d.]+) dB/.exec(readThrough("-i",path,"-af",(filter?filter+",":"")+"volumedetect"))[1];

// ---------- the browser ----------
function findChrome(){
  const names=[process.env.CHROME,"google-chrome","google-chrome-stable","chromium","chromium-browser"].filter(Boolean);
  for(const n of names)try{if(n.includes("/")){if(existsSync(n))return n}else return tool("sh","-c","command -v "+n).trim()}catch(e){}
  throw new Error("no Chrome or Chromium found; set CHROME to its path");
}
const TYPES={".html":"text/html",".js":"text/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",
  ".png":"image/png",".webmanifest":"application/manifest+json"};
const server=http.createServer((q,r)=>{
  const path=decodeURIComponent(new URL(q.url,"http://x").pathname),at=resolve(SITE,"."+(path.endsWith("/")?path+"index.html":path));
  if(!at.startsWith(SITE)||!existsSync(at)||!statSync(at).isFile()){r.writeHead(404);r.end();return}
  r.writeHead(200,{"content-type":TYPES[extname(at)]||"application/octet-stream","cache-control":"no-store"});createReadStream(at).pipe(r);
});
let chrome,profile;
async function startChrome(){
  profile=mkdtempSync(join(tmpdir(),"kp26-chrome-"));
  chrome=spawn(findChrome(),["--headless=new","--remote-debugging-port=0","--user-data-dir="+profile,"--no-first-run",
    "--no-default-browser-check","--disable-background-networking","--disable-component-update","--disable-gpu","--mute-audio","--hide-scrollbars",...(process.getuid&&process.getuid()===0?["--no-sandbox"]:[]),"about:blank"],
    {stdio:["ignore","ignore","pipe"]});
  return new Promise((done,fail)=>{let said="";
    chrome.stderr.on("data",d=>{said+=d;const m=/DevTools listening on (ws:\S+)/.exec(said);if(m)done(new URL(m[1]).host)});
    chrome.on("exit",c=>fail(new Error("the browser ended ("+c+"): "+said.slice(-400))));});
}
class Page{
  // One window, seen as a phone. Not a tab: a tab in the background draws nothing, so no video would run.
  static async open(host,url){
    const p=new Page(),json=async what=>(await fetch("http://"+host+"/json/"+what)).json();
    const main=new WebSocket((await json("version")).webSocketDebuggerUrl);
    await new Promise((a,b)=>{main.onopen=a;main.onerror=b});
    const made=new Promise(r=>{main.onmessage=m=>r(JSON.parse(m.data).result.targetId)});
    main.send(JSON.stringify({id:1,method:"Target.createTarget",params:{url:"about:blank",newWindow:true}}));
    const id=await made;main.close();
    const info=(await json("list")).find(t=>t.id===id);
    p.seq=0;p.waiting=new Map();p.errors=[];p.toPick=null;
    p.ws=new WebSocket(info.webSocketDebuggerUrl);
    await new Promise((a,b)=>{p.ws.onopen=a;p.ws.onerror=b});
    p.ws.onmessage=m=>{const r=JSON.parse(m.data);
      if(r.id){const w=p.waiting.get(r.id);p.waiting.delete(r.id);r.error?w.fail(new Error(r.error.message)):w.done(r.result);return}
      if(r.method==="Runtime.exceptionThrown"){const d=r.params.exceptionDetails;p.errors.push((d.exception&&d.exception.description||d.text).slice(0,300))}
      if(r.method==="Page.fileChooserOpened"&&p.toPick){const files=p.toPick;p.toPick=null;
        p.send("DOM.setFileInputFiles",{files,backendNodeId:r.params.backendNodeId})}};
    for(const d of["Page","Runtime","DOM"])await p.send(d+".enable");
    await p.send("Emulation.setDeviceMetricsOverride",{width:412,height:839,deviceScaleFactor:1,mobile:true});
    await p.send("Page.setInterceptFileChooserDialog",{enabled:true});
    await p.go(url);
    return p;
  }
  send(method,params={}){return new Promise((done,fail)=>{const id=++this.seq;this.waiting.set(id,{done,fail});this.ws.send(JSON.stringify({id,method,params}))})}
  async go(url){
    await this.send("Page.navigate",{url});
    await this.until("the page to be ready",()=>this.run("document.readyState==='complete'&&typeof showDetail==='function'&&!!($('grid').firstChild||$('empty').firstChild)"));
  }
  async run(js){return this.answer(await this.send("Runtime.evaluate",{expression:js,awaitPromise:true,returnByValue:true,userGesture:true}))}
  async call(work,...values){
    // Runs a function in the page. The values go in as values: they never become a part of the code.
    const page=await this.send("Runtime.evaluate",{expression:"globalThis"});
    return this.answer(await this.send("Runtime.callFunctionOn",{objectId:page.result.objectId,functionDeclaration:String(work),
      arguments:values.map(value=>({value})),awaitPromise:true,returnByValue:true,userGesture:true}));
  }
  answer(r){
    if(r.exceptionDetails)throw new Error((r.exceptionDetails.exception&&r.exceptionDetails.exception.description||r.exceptionDetails.text).slice(0,400));
    return r.result.value;
  }
  async until(what,test,ms=60000){
    const end=Date.now()+ms;let last;
    while(Date.now()<end){try{last=await test();if(last)return last}catch(e){last=String(e)}await sleep(100)}
    throw new Error("waited in vain for "+what+" (last: "+JSON.stringify(last)+")");
  }
  async tap(css){
    // A tap in the middle of the thing. It must be there, be seen and lie on top.
    let last=null;
    const at=await this.until("a free place on "+css,async()=>{
      last=await this.call(css=>{const n=document.querySelector(css);if(!n)return{no:"it is not there"};
        n.scrollIntoView({block:"center",behavior:"instant"});const r=n.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,top=document.elementFromPoint(x,y);
        return r.width>0&&top&&(top===n||n.contains(top))?{x,y}:{no:(top?"covered by "+top.tagName+" "+(top.id||top.className):"out of sight")+" at "+[x,y,r.width,innerWidth,innerHeight,scrollY]}},css);
      return last.no?null:last},10000).catch(e=>{throw new Error(e.message+" "+JSON.stringify(last))});
    for(const type of["mousePressed","mouseReleased"])
      await this.send("Input.dispatchMouseEvent",{type,x:at.x,y:at.y,button:"left",clickCount:1});
    await sleep(30);
  }
  async type(css,text){
    await this.tap(css);await this.call(css=>document.querySelector(css).select(),css);
    await this.send("Input.insertText",{text:String(text)});
    for(const type of["keyDown","keyUp"])await this.send("Input.dispatchKeyEvent",{type,key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
  }
  async choose(css,value){
    // The list of a <select> opens outside the page, so the choice is made as the browser makes it.
    const done=await this.call((css,value)=>{const s=document.querySelector(css),o=[...s.options].find(o=>o.value===value);
      if(!o||o.disabled||!s.getClientRects().length)return false;s.value=o.value;for(const t of["input","change"])s.dispatchEvent(new Event(t,{bubbles:true}));return true},css,String(value));
    if(!done)throw new Error("cannot choose "+value+" in "+css);
  }
  async openGroups(){for(const g of["all","size","photo","video","sound","sets"])
    if(!await this.call(id=>document.getElementById(id).open,"own-group-"+g))await this.tap("#own-group-"+g+" summary")}
  async set(settings){
    // Every setting is put in by hand: a number is typed, a choice is picked.
    for(const[k,v]of Object.entries(settings))
      if(typeof v==="number")await this.type("#own-"+k,v);
      else if(k==="ownDate")await this.call(day=>{const n=document.getElementById("own-ownDate");if(!n.getClientRects().length)throw new Error("the date cannot be seen");n.value=day;n.dispatchEvent(new Event("change"))},v);
      else await this.choose("#own-"+k,v);
  }
  async add(name,button="#addBtn"){
    // Taps the button, picks the file in the browser's window, waits for the end and returns what was stored.
    const before=await this.run("dbAll().then(l=>l.map(i=>i.id))");
    await this.run('$("toast").textContent=""');
    this.toPick=[].concat(name).map(file);await this.tap(button);
    await this.until("the browser to ask for a file",()=>!this.toPick);
    await this.until(name+" to be done",()=>this.run('$("progress").style.display==="none"&&!!$("toast").textContent'),120000);
    const said=await this.run('$("toast").textContent'),box=await this.run('getComputedStyle($("errBox")).display!=="none"');
    if(box)await this.tap("#errOk");
    const item=await this.call(before=>dbAll().then(async l=>{const i=l.find(i=>!before.includes(i.id));if(!i)return null;
      const o=await openKp26(i.container),b64=async b=>{const u=new Uint8Array(await b.arrayBuffer());let s="";for(let k=0;k<u.length;k+=32768)s+=String.fromCharCode.apply(null,u.subarray(k,k+32768));return btoa(s)};
      return{ok:o.verification.ok,m:o.manifest,payload:await b64(new Blob([o.payload])),kp26:await b64(i.container)}}),before);
    if(!item)return{said,box,m:null};
    const n=Page.count=(Page.count||0)+1,path=file("out-"+n+"."+item.m.payload_ext),box26=file("out-"+n+".kp26");
    writeFileSync(path,Buffer.from(item.payload,"base64"));writeFileSync(box26,Buffer.from(item.kp26,"base64"));
    return{said,box,ok:item.ok,m:item.m,path,kp26:box26,size:item.m.payload_bytes};
  }
  async window(windowState){
    // "minimized" puts the page away, as another app or a dark screen does; "normal" brings it back.
    const{windowId}=await this.send("Browser.getWindowForTarget");await this.send("Browser.setWindowBounds",{windowId,bounds:{windowState}});
    await this.until("the page to be "+windowState,async()=>await this.run("document.hidden")===(windowState==="minimized"));
  }
  close(){this.ws.close()}
}
const short=r=>r&&r.m?{strategy:r.m.strategy,size:r.size,exact:r.m.exact_reconstruction,said:r.said,decision:r.m.decision}:r;
const START={target:10,width:1920,height:1920,quality:82,denoise:0,sharpen:0,vbit:2500,fps:30,abit:96,
  limit:"off",date:"keep",fit:"contain",upscale:"never",img:"webp",alpha:"preserve",vid:"auto",aud:"auto",channels:"original",rate:"48000"};
const tried=new Set();
async function own(page,change,name){
  // From the start values, only `change` is set. Returns what comes out.
  await page.tap("#advReset");await page.set(change);
  for(const k of Object.keys(change))tried.add(k);
  return page.add(name,"#advAdd");
}

// ---------- what is tried ----------
async function photos(page){
  const base=await own(page,{},"photo.jpg");
  let s=stream(base.path,"v:0");
  ok("photo: made smaller with the start values",base.ok&&base.m.mode==="advanced"&&base.m.payload_ext==="webp"&&s.width===1920&&s.height===1280&&base.m.quality_db>=24,short(base));
  ok("photo: a camera tag does not get into the copy",readFileSync(file("photo.jpg")).includes("KP26 camera")&&!readFileSync(base.path).includes("KP26 camera"));
  ok("the same photo with the same settings is not stored twice",(await page.add("photo.jpg","#advAdd")).m===null);
  let r=await own(page,{quality:45},"photo.jpg");
  ok("quality: 45 % gives a smaller file than 82 %",r.m&&r.size<base.size*0.8&&/q45/.test(r.m.strategy)&&r.m.advanced_settings.quality===45,short(r));
  r=await own(page,{img:"jpeg"},"photo.jpg");
  ok("photo format: JPEG",r.m&&r.m.payload_ext==="jpg"&&readFileSync(r.path).subarray(0,3).toString("hex")==="ffd8ff",short(r));
  r=await own(page,{img:"png",width:640},"clear.png");s=r.m?stream(r.path,"v:0"):{};
  ok("photo format: PNG, and largest width 640",r.m&&s.codec_name==="png"&&s.width===640&&s.height===427&&r.m.quality_db===99,{...short(r),s});
  r=await own(page,{height:320},"photo.jpg");s=r.m?stream(r.path,"v:0"):{};
  ok("largest height 320",s.height===320&&s.width===480,s);
  r=await own(page,{fit:"cover",width:640,height:640},"photo.jpg");s=r.m?stream(r.path,"v:0"):{};
  ok("shape: filled and cut",s.width===640&&s.height===640&&r.m.reductions.some(x=>/middle 2000 x 2000/.test(x)),{s,r:r.m&&r.m.reductions});
  // The middle of the cut picture is the middle of the whole one, and not a stretched one.
  const whole=pixels(file("photo.jpg"),960,640),cut=r.m?pixels(r.path,640,640):Buffer.alloc(0);let d=0,n=0;
  for(let y=20;y<620&&cut.length;y+=7)for(let x=20;x<620;x+=7){const i=(y*640+x)*4,j=(y*960+x+160)*4;for(let c=0;c<3;c++){d+=Math.abs(cut[i+c]-whole[j+c]);n++}}
  ok("shape: the cut picture shows the middle",n>0&&d/n<14,d/n);
  r=await own(page,{fit:"stretch",width:400,height:1000},"photo.jpg");s=r.m?stream(r.path,"v:0"):{};
  ok("shape: stretched",s.width===400&&s.height===1000&&r.m.reductions.some(x=>/stretched/.test(x)),s);
  r=await own(page,{upscale:"allow",width:640,height:640},"small.bmp");s=r.m?stream(r.path,"v:0"):{};
  const small=await own(page,{width:640,height:640},"small.bmp"),s2=small.m?stream(small.path,"v:0"):{};
  ok("smaller pictures: made larger only when asked",s.width===640&&s.height===400&&s2.width===320&&s2.height===200,{s,s2,a:short(r),b:short(small)});
  const clear=await own(page,{},"clear.png");r=await own(page,{alpha:"flatten"},"clear.png");
  const seen=x=>x.m?page.call(sha=>dbAll().then(async l=>{const i=l.find(i=>i.manifest.payload_sha256===sha),o=await openKp26(i.container),b=await createImageBitmap(new Blob([o.payload]));
    const c=document.createElement("canvas");c.width=b.width;c.height=b.height;const p=c.getContext("2d");p.drawImage(b,0,0);return[...p.getImageData(600,400,1,1).data]}),x.m.payload_sha256):null;
  const before=await seen(clear),after=await seen(r);
  ok("see-through parts: kept, or filled with white",before&&after&&Math.abs(before[3]-128)<12&&after[3]===255,{before,after});
  r=await own(page,{denoise:80},"photo.jpg");const g=grain(base.path);
  ok("remove noise: the copy is calmer and smaller",r.m&&grain(r.path)<g*0.75&&r.size<base.size,{was:g,now:r.m&&grain(r.path),size:[base.size,r.size]});
  r=await own(page,{sharpen:80},"photo.jpg");
  ok("sharpen: edges are stronger",r.m&&grain(r.path)>g*1.25,{was:g,now:r.m&&grain(r.path),r:short(r)});
  r=await own(page,{limit:"on",target:1,quality:100,width:3000,height:3000},"photo.jpg");
  const free=await own(page,{quality:100,width:3000,height:3000},"photo.jpg");
  ok("size limit: 1 MB is held, also by the container",r.m&&statSync(r.kp26).size<=1000000&&!r.m.exact_reconstruction&&(free.m===null||free.size>1000000),{r:short(r),free:short(free)});
  const when=statSync(file("photo.jpg")).mtime;
  ok("date: written into the container, and shown",Math.abs(Date.parse(base.m.original_modified_at)-when)<2000,{at:base.m.original_modified_at,when});
  r=await own(page,{date:"none",quality:70},"photo.jpg");
  ok("date: left out",r.m&&!("original_modified_at"in r.m),r.m&&r.m.original_modified_at);
  r=await own(page,{date:"own",ownDate:"2001-02-03T04:05",quality:71},"photo.jpg");
  ok("date: another one",r.m&&Date.parse(r.m.original_modified_at)===Date.parse("2001-02-03T04:05"),r.m&&r.m.original_modified_at);
  return base;
}
async function videos(page){
  const base=await own(page,{},"clip.webm");let s=base.m?stream(base.path,"v:0"):{};
  ok("video: made smaller with the start values",base.ok&&!base.box&&base.m.payload_ext==="webm"&&s.width===1280&&s.height===720&&base.size<statSync(file("clip.webm")).size,short(base));
  ok("video: the sound is in it",base.m&&stream(base.path,"a:0").codec_name==="opus"&&loudness(base.path)>-45,base.m&&loudness(base.path));
  let r=await own(page,{vbit:400,abit:32},"clip.webm");
  ok("video bitrate: 400 gives less than half of 2,500",r.m&&r.size<base.size*0.5,[base.size,r.size]);
  r=await own(page,{fps:8},"clip.webm");
  const now=r.m?picturesPerSecond(r.path):0,was=picturesPerSecond(base.path);
  // A slow computer writes fewer pictures anyway, so "before" is only asked to be more than now.
  ok("pictures a second: at most 8",now>2&&now<=8.5&&was>now*1.1&&r.m.reductions.some(x=>/up to 8 frames/.test(x)),{was,now});
  r=await own(page,{vid:"webm",width:640,height:640},"clip.webm");s=r.m?stream(r.path,"v:0"):{};
  ok("video: at most 640 pixels wide, as WebM",s.width===640&&s.height===360&&r.m.payload_ext==="webm",s);
  r=await own(page,{fit:"cover",width:480,height:480},"clip.webm");s=r.m?stream(r.path,"v:0"):{};
  ok("video: filled and cut",s.width===480&&s.height===480,s);
  if(await page.run(`!![...$("own-vid").options].find(o=>o.value==="mp4"&&!o.disabled)`)){
    r=await own(page,{vid:"mp4"},"clip.webm");
    ok("video format: MP4",r.m&&r.m.payload_ext==="mp4"&&readFileSync(r.path).subarray(4,8).toString()==="ftyp",short(r));
  }else ok("video format: MP4 is offered, but not to be picked in this browser",true);
  r=await own(page,{limit:"on",target:1,vbit:20000},"clip.webm");
  ok("size limit: a video of more than 1 MB comes under it",statSync(file("clip.webm")).size>1500000&&r.m&&statSync(r.kp26).size<=1000000&&!r.m.exact_reconstruction,short(r));
}
async function films(page){
  // Videos that are not as they should be, and browsers that do not do all.
  let r=await own(page,{},"open.webm");
  ok("video: one that does not say how long it is gets smaller as it was set",r.m&&/-2500kbps/.test(r.m.strategy)&&probe(r.path,"-show_entries","packet=pts_time","-select_streams","v:0").packets.length>40,short(r));
  r=await own(page,{},"broken.webm");
  ok("video: no copy is made of one that breaks off, and the reason is given",r.m&&r.box&&r.m.exact_reconstruction&&/did not play evenly|cannot read the video/.test(r.m.decision),short(r));
  await page.run("window.PLAY=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){setTimeout(()=>this.pause(),1500);return PLAY.call(this)}");
  r=await own(page,{vbit:2400},"flash.webm");
  ok("video: one that the phone stops half-way is kept whole, and the reason is given",r.m&&r.box&&r.m.exact_reconstruction&&/stopped from outside/.test(r.m.decision),short(r));
  await page.run("HTMLMediaElement.prototype.play=PLAY;window.AudioContext=class{resume(){return new Promise(()=>{})}close(){return Promise.resolve()}}");
  r=await own(page,{vbit:2300},"flash.webm");
  ok("video: where the page may play no sound yet, it is taken straight from the player, and that is said",
    r.m&&!r.m.exact_reconstruction&&stream(r.path,"a:0").codec_name==="opus"&&loudness(r.path)>-45&&r.m.reductions.some(x=>/tenth of a second/.test(x)),short(r));
  const whole=(r,why)=>r.m&&r.box&&r.m.exact_reconstruction&&why.test(r.m.decision);
  r=await own(page,{},"strange.webm");
  ok("video: one whose sound this browser cannot read is kept whole, and not made silent",whole(r,/cannot read the sound/),short(r));
  r=await own(page,{},"sound.webm");
  ok("video: a file without a picture is kept whole",whole(r,/cannot show the picture/),short(r));
  await page.run("void Object.defineProperty(HTMLMediaElement.prototype,'captureStream',{value:undefined})");
  r=await own(page,{vbit:2200},"open.webm");
  ok("video: a browser that hands over no sound keeps the video whole",whole(r,/hand over the sound/),short(r));
  r=await own(page,{vbit:2200},"silent.webm");
  ok("video: … and still makes one smaller that has no sound",r.m&&!r.m.exact_reconstruction&&r.m.reductions.some(x=>/no sound track was found/.test(x)),short(r));
}
async function together(page){
  // Tried alone, because a busy computer draws its pictures late.
  const was=inStep(file("flash.webm"));
  // Each copy differs by a picture or two, and its sound is about 0.03 s late on average. People notice a sound that
  // comes 0.045 s too early or 0.125 s too late (ITU-R BT.1359). Up to app 1.3.1 it came about 0.1 s too early.
  const inTime=now=>now.late-was.late>-0.07&&now.late-was.late<0.1;
  let r=await own(page,{},"flash.webm"),now=r.m&&!r.m.exact_reconstruction?inStep(r.path):null;
  ok("video: the flash and the beep come together as in the original",now&&inTime(now)&&!r.m.reductions.some(x=>/tenth of a second/.test(x)),{was,now,r:short(r)});
  await page.run("window.LAMPS=[];Object.defineProperty(navigator,'wakeLock',{value:{request:async()=>{const l={on:true,release:async()=>{l.on=false}};LAMPS.push(l);return l}}})");
  const going=own(page,{vbit:2400},"flash.webm");
  await page.until("the video to run",()=>page.run('/^Shrinking video 1s/.test($("progressText").textContent)'));
  await page.window("minimized");await sleep(1500);const said=await page.run('$("progressText").textContent');await page.window("normal");
  r=await going;now=r.m&&!r.m.exact_reconstruction?inStep(r.path):null;
  ok("video: when the page is left, the video waits: no picture is missing, and the two still come together",
    /goes on when/.test(said)&&now&&now.stands<0.5&&now.length<4.6&&inTime(now),{was,now,said,r:short(r)});
  const lamps=await page.run("LAMPS.map(l=>l.on)");
  ok("video: the screen is asked to stay on, once more after the break, and is let go at the end",lamps.length===2&&!lamps[1],lamps);
  // The sound stalls for 0.6 s, just before the flash. The browser lets the picture run on meanwhile.
  await page.run("window.AudioContext=class extends AudioContext{constructor(o){super(o);setTimeout(()=>this.suspend(),1750);setTimeout(()=>this.resume(),2350)}}");
  r=await own(page,{vbit:2350},"flash.webm");now=r.m&&!r.m.exact_reconstruction?inStep(r.path):null;
  ok("video: when the sound stalls, the picture does not run ahead of it",now&&now.beep>2.3&&inTime(now),{was,now,r:short(r)});
}
async function sounds(page){
  const base=await own(page,{},"song.wav");let s=base.m?stream(base.path,"a:0"):{};
  ok("sound: made smaller, compared with the original",base.ok&&!base.box&&!base.m.exact_reconstruction&&base.size<statSync(file("song.wav")).size/8&&s.channels===2&&base.m.quality_db>=8,short(base));
  let r=await own(page,{abit:32},"song.wav");
  ok("sound bitrate: 32 gives less than half of 96",r.m&&!r.m.exact_reconstruction&&r.size<base.size*0.55,[base.size,r.size]);
  r=await own(page,{aud:"opus"},"song.wav");
  ok("sound format: Opus",r.m&&readFileSync(r.path).subarray(0,4).toString()==="OggS"&&stream(r.path,"a:0").codec_name==="opus",short(r));
  if(r.m){const said=readThrough("-v","warning","-i",r.path),length=+probe(r.path,"-show_entries","format=duration").format.duration;
    ok("sound: the Ogg file is without fault and as long as the original",said.trim()===""&&Math.abs(length-8)<0.02,{said,length})}
  if(await page.run(`!![...$("own-aud").options].find(o=>o.value==="aac"&&!o.disabled)`)){
    r=await own(page,{aud:"aac"},"song.wav");
    ok("sound format: AAC",r.m&&stream(r.path,"a:0").codec_name==="aac",short(r));
  }else{tried.add("aud");ok("sound format: AAC is offered, but not to be picked in this browser",true)}
  r=await own(page,{channels:"mono"},"song.wav");
  ok("channels: one",r.m&&!r.m.exact_reconstruction&&stream(r.path,"a:0").channels===1,short(r));
  r=await own(page,{rate:"16000"},"song.wav");
  ok("samples a second: 16,000 leaves out the high tones",r.m&&!r.m.exact_reconstruction&&loudness(r.path,"highpass=f=9500,highpass=f=9500")<loudness(base.path,"highpass=f=9500,highpass=f=9500")-20,
    r.m&&[loudness(base.path,"highpass=f=9500,highpass=f=9500"),loudness(r.path,"highpass=f=9500,highpass=f=9500")]);
  r=await own(page,{limit:"on",target:1,abit:320},"long.wav");
  ok("size limit: 100 seconds of sound come under 1 MB",r.m&&!r.m.exact_reconstruction&&statSync(r.kp26).size<=1000000&&r.size>700000,short(r));
  // An older browser has no encoder for pages: there the sound is played, unheard, and recorded.
  await page.run("window.AudioEncoder=undefined");
  r=await own(page,{abit:64},"song.wav");
  ok("sound: a browser without an encoder records it",r.m&&!r.box&&!r.m.exact_reconstruction&&r.m.payload_ext==="webm"&&r.m.quality_db>=8&&stream(r.path,"a:0").codec_name==="opus",short(r));
  // And one that can do neither keeps the file as it is and says why.
  await page.run("window.MediaRecorder=undefined");
  r=await own(page,{abit:56},"song.wav");
  ok("sound: a browser that can do neither keeps it exact and says why",r.m&&!r.box&&r.m.exact_reconstruction&&r.m.fallback_to_exact&&/kept exact: .*MediaRecorder/.test(r.said),short(r));
}
async function everyday(page){
  // Exact, Smart and Max, and going to the Advanced page and back.
  const songBytes=readFileSync(file("song.mp3"));
  await page.tap("#modeSmart");
  ok("the Advanced page is closed in Smart",await page.run('$("advancedPanel").hidden&&$("modeAdvanced").getAttribute("aria-expanded")==="false"'));
  let r=await page.add("song.mp3");
  ok("Smart: a sound gets smaller, 15 dB or better, two channels",r.ok&&!r.box&&r.m.mode==="smart"&&r.m.quality_db>=15&&stream(r.path,"a:0").channels===2&&r.size<songBytes.length*0.5&&!("advanced_settings"in r.m),short(r));
  r=await page.add("photo.jpg");
  ok("Smart: a photo as before",r.m&&/^webp-q(68|82)-trial2 \(smart\)$/.test(r.m.strategy)&&r.m.quality_db>=30,short(r));
  await page.tap("#modeMax");
  r=await page.add("song.mp3");
  ok("Max: a sound gets smaller still, one channel",r.ok&&!r.box&&r.m.mode==="max"&&r.m.quality_db>=8&&stream(r.path,"a:0").channels===1&&r.size<songBytes.length*0.2,short(r));
  r=await page.add("photo.jpg");
  ok("Max: a photo as before",r.m&&/^webp-q(38|50|68)-trial3 \(max\)$/.test(r.m.strategy),short(r));
  await page.tap("#modeExact");
  r=await page.add("song.mp3");
  const back=await page.run(`dbAll().then(async l=>{const i=l.find(i=>i.manifest.original_name==="song.mp3"&&i.manifest.exact_reconstruction);const g=await restorePayload(await openKp26(i.container));return sha256hex(g.data)})`);
  ok("Exact: the same file comes back",r.m&&r.m.exact_reconstruction&&back===sha(songBytes),{back});
  await page.tap("#modeAdvanced");
  r=await page.add("text.txt");
  ok("Advanced: a text is packed without loss",r.m&&r.m.exact_reconstruction&&r.m.advanced_settings&&!("quality"in r.m.advanced_settings),short(r));
  // The other readers of this format take the containers as well.
  for(const [what,item] of [["Advanced",r],["photo",await own(page,{quality:60},"photo.jpg")]])
    ok("the second checker accepts the container ("+what+")",/^VERIFIED /.test(tool("python3",join(ROOT,"kp26verify.py"),item.kp26)),item.kp26);
}
async function thePage(page){
  ok("the page loads without a script error",!page.errors.length,page.errors);
  const moved=await page.run(`new Promise(done=>{const seen=[];new PerformanceObserver(list=>{for(const e of list.getEntries())for(const{node,previousRect:a,currentRect:b}of e.sources)
    if(node&&node.nodeType===1&&!node.closest("main,footer"))seen.push([node.id||node.className||node.tagName,a.y,b.y])}).observe({type:"layout-shift",buffered:true});setTimeout(done,300,seen)})`);
  ok("no button moves away while the page starts",!moved.length,moved);
  ok("the note under the modes is in the page from the start",await page.run('fetch("./").then(r=>r.text()).then(t=>new DOMParser().parseFromString(t,"text/html").getElementById("modeNote").textContent===$("modeNote").textContent)'));
  ok("the Advanced page is closed at first",await page.run('$("advancedPanel").hidden'));
  await page.tap("#modeAdvanced");
  ok("a tap on Advanced opens its page",await page.run('!$("advancedPanel").hidden&&$("modeAdvanced").classList.contains("active")&&/Advanced/.test($("modeNote").textContent)'));
  await page.openGroups();
  const offered=await page.run('[...OWN_NUMBERS,...OWN_CHOICES].map(s=>s[0]).filter(k=>!document.getElementById("own-"+k))');
  ok("every setting has its field",offered.length===0,offered);
  // One number in all its ways: typed, stepped, slid, picked, and out of range.
  const value=()=>page.run("own.width");
  await page.type("#own-width",1000);ok("a number can be typed",await value()===1000,await value());
  const row="#own-group-size .ownCard:has(#own-width) ";
  await page.tap(row+"button:last-of-type");ok("… made larger by a step",await value()===1016,await value());
  await page.tap(row+"button:first-of-type");ok("… made smaller by a step",await value()===1000,await value());
  await page.tap(row+"input[type=range]");const slid=await value();ok("… slid to the middle",slid>3000&&slid<4700,slid);
  await page.choose(row+"select","1280");ok("… picked from the list",await value()===1280,await value());
  await page.type("#own-width",99999);ok("… and never goes over its limit",await value()===7680&&await page.run('$("own-width").value')==="7680",await value());
  // Saved sets.
  await page.type("#own-quality",33);await page.type("#advName","Letters");await page.tap("#advCreate");
  await page.type("#own-quality",77);await page.tap("#advLoad");ok("a saved set is loaded",await page.run("own.quality")===33,await page.run("own.quality"));
  await page.type("#own-quality",34);await page.tap("#advUpdate");await page.tap("#advDup");await page.tap("#advReset");
  const names=()=>page.run('[...$("advList").options].map(o=>o.value)');
  ok("a set is overwritten and duplicated",(await names()).join()==="Letters,Letters copy",await names());
  await page.tap("#advLoad");ok("the duplicate holds the new value",await page.run("own.quality")===34,await page.run("own.quality"));
  await page.tap("#advDel");ok("a set is deleted",(await names()).join()==="Letters",await names());
  await page.go(await page.run("location.href"));
  ok("mode, settings and sets are there after a reload",await page.run('packMode==="advanced"&&own.quality===34&&!$("advancedPanel").hidden&&$("advList").value==="Letters"'));
  await page.openGroups();
  const wide=await page.run("document.documentElement.scrollWidth");ok("nothing is wider than the phone",wide<=412,wide);
  const shot=await page.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:true,clip:{x:0,y:0,width:412,height:Math.min(6000,await page.run("document.documentElement.scrollHeight")),scale:1}});
  writeFileSync(file("advanced.png"),Buffer.from(shot.data,"base64"));
}

setTimeout(()=>{console.log("FAIL  not finished after "+LIMIT_MS/60000+" minutes");process.exit(1)},LIMIT_MS).unref();
try{
  makeFiles();
  await new Promise(r=>server.listen(0,"127.0.0.1",r));
  // Each kind of file has an address of its own, so that each has its own library.
  const host=await startChrome(),port=server.address().port,pages=[];
  const open=async name=>{const p=await Page.open(host,"http://"+name+".localhost:"+port+"/");pages.push(p);return p};
  const first=await open("page");await thePage(first);
  const ready=async name=>{const p=await open(name);await p.tap("#modeAdvanced");await p.openGroups();return p};
  await Promise.all([ready("photos").then(photos),ready("videos").then(videos),ready("films").then(films),ready("sounds").then(sounds),ready("everyday").then(everyday)]);
  await together(await ready("together"));
  const settings=await first.run("[...OWN_NUMBERS,...OWN_CHOICES].map(s=>s[0])");
  ok("every setting of the page was changed here, and its effect was looked at",settings.every(k=>tried.has(k)),settings.filter(k=>!tried.has(k)));
  ok("the start values of the page are the ones this test starts from",JSON.stringify(START)===JSON.stringify(await first.run("(()=>{const{ownDate,...s}=OWN_START;return s})()")));
  const errors=pages.flatMap(p=>p.errors);ok("no script error on any page",!errors.length,errors);
}catch(e){ok(e.message,false,e.stack)}
console.log(bad?bad+" of "+checks+" FAILED":"all "+checks+" checks passed");
chrome&&chrome.removeAllListeners("exit");chrome&&chrome.kill();server.close();
await sleep(300);try{rmSync(profile,{recursive:true,force:true,maxRetries:5})}catch(e){}
process.exit(bad?1:0);
