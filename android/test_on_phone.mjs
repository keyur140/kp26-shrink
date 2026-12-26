// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// SPDX-License-Identifier: AGPL-3.0-only
//
// Tries the Android app on a virtual phone that is already running (adb).
//   node android/test_on_phone.mjs NEW.apk OLD.apk SHARE.apk FOLDER
// FOLDER holds what android/make_test_files.py wrote. OLD.apk is the app of
// release v1.1.0, signed with the same test key as NEW.apk. SHARE.apk is the
// small app in android/test_share. The virtual phone
// must be a developer build of Android, where the page of any app can be read.
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {readFileSync,writeFileSync} from "node:fs";

const [NEW,OLD,SHARE,DIR]=process.argv.slice(2),PKG="lab.kp26.shrink";
// No command may hang: the virtual phone once gave no answer, and the test stood still.
const adb=(...a)=>execFileSync("adb",a,{encoding:"utf8",maxBuffer:1<<28,timeout:120000}).trim();
const sh=cmd=>adb("shell",cmd);
const find=(name,not="!")=>sh(`find /sdcard/ -name '${name}' -type f 2>/dev/null || true`).split("\n").filter(p=>p&&!p.includes(not)).pop();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const sha=b=>createHash("sha256").update(b).digest("hex");
const want=JSON.parse(readFileSync(DIR+"/expected.json","utf8"));
const API=+sh("getprop ro.build.version.sdk");
let bad=0;
const ok=(what,good,seen)=>{console.log((good?"ok    ":"FAIL  ")+what+(good?"":"  "+JSON.stringify(seen)));if(!good)bad++};
async function until(what,f,ms=60000){
  const end=Date.now()+ms;let last;
  while(Date.now()<end){try{last=await f();if(last)return last}catch(e){last=String(e)}await sleep(400)}
  throw new Error("waited in vain for: "+what+" (last: "+JSON.stringify(last)+")");
}
// What the phone shows and says when something went wrong.
function look(){
  try{
    sh("screencap -p /sdcard/fail.png");adb("pull","/sdcard/fail.png",DIR+"/fail.png");
    console.log("on top: "+onTop().trim());
    sh("uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true");
    console.log("on screen: "+[...sh("cat /sdcard/ui.xml || true").matchAll(/text="([^"]+)"/g)].map(m=>m[1]).join(" | ").slice(0,1500));
    console.log(sh("logcat -d -t 60 *:W"));
  }catch(e){console.log(String(e).slice(0,300))}
}
setTimeout(()=>{console.log("FAIL  not finished after 15 minutes");look();process.exit(1)},15*60000).unref();
// ---- the page inside the app
// The page that is on the screen. Android can make the app's window again, for one
// after the share sheet (seen once in six runs on Android 14). The old page then
// stays for a while, out of sight, beside the new one.
const shown=async()=>(await(await fetch("http://127.0.0.1:9333/json")).json())
  .find(p=>p.url.includes("index.html")&&!/"attached":false/.test(p.description||""));
let ws,seq=0,pageId=null;const waiting=new Map();
const stop=()=>{ws=null;sh("am force-stop "+PKG)};
process.exitCode=1;   // until the end says otherwise
async function connect(){
  const socket=await until("the app's page",()=>{const pid=sh("pidof "+PKG);
    return pid&&sh("cat /proc/net/unix").includes("webview_devtools_remote_"+pid)&&"webview_devtools_remote_"+pid});
  adb("forward","tcp:9333","localabstract:"+socket);
  const page=await until("the list of pages",shown);
  ws?.close();ws=null;
  pageId=page.id;
  ws=new WebSocket(page.webSocketDebuggerUrl.replace(/ws:\/\/[^/]*/,"ws://127.0.0.1:9333"));
  await new Promise((a,b)=>{ws.onopen=a;ws.onerror=b});
  const mine=ws;
  ws.onclose=()=>{if(ws!==mine)return;console.log("FAIL  the page of the app went away");look();
    console.log(sh("logcat -d -b crash,main,system -t 600 | grep -iE 'kp26|chromium|crash|died|kill|lowmem|webview' | tail -60 || true"));process.exit(1)};
  ws.onmessage=m=>{const r=JSON.parse(m.data);const done=waiting.get(r.id);waiting.delete(r.id);if(typeof done==="function")done(r)};
  await until("the page to be ready",()=>run("typeof showDetail==='function'&&document.readyState==='complete'"));
}
function ask(method,params){
  const id=++seq;
  return new Promise(done=>{waiting.set(id,done);
    setTimeout(()=>done({error:"no answer from the page in 4 minutes: "+JSON.stringify(params).slice(0,120)}),240000).unref();
    ws.send(JSON.stringify({id,method,params}))});
}
const answer=r=>{
  if(r.error||r.result.exceptionDetails)throw new Error(JSON.stringify(r.error||r.result.exceptionDetails).slice(0,600));
  return r.result.result;
};
const run=async js=>answer(await ask("Runtime.evaluate",{expression:js,awaitPromise:true,returnByValue:true})).value;
// Calls a function in the page. The name of a file goes along as a value, never as code.
const call=async(code,value)=>answer(await ask("Runtime.callFunctionOn",{functionDeclaration:code,arguments:[{value}],
  objectId:answer(await ask("Runtime.evaluate",{expression:"window"})).objectId,awaitPromise:true,returnByValue:true})).value;
// Without -W: on Android 11 that can wait for ever when the app is already open.
const start=(extra="")=>sh("am start -n "+PKG+"/.MainActivity "+extra);
const names=()=>run("dbAll().then(l=>l.map(viewOf).map(v=>v.fileName))");   // not in v1.1.0
// ---- a file that another app would hand over: an entry of the phone's media list
function shared(file){
  adb("push",DIR+"/"+file,"/sdcard/Download/"+file);
  if(API>=29)sh(`content call --uri content://media --method scan_volume --arg external_primary`);
  else sh(`am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "file:///sdcard/Download/${encodeURIComponent(file).replace(/'/g,"%27")}"`);
  const find=()=>{const m=sh(`content query --uri content://media/external/file --projection _id:_data`).split("\n").find(l=>l.endsWith("/Download/"+file));
    return m&&/_id=(\d+)/.exec(m)[1]};
  return until("the phone to list "+file,find).then(id=>"content://media/external/file/"+id);
}
// The small second app shares files of the phone's gallery with the app.
async function share(type,...files){
  const uris=[];
  for(const f of files)uris.push((await shared(f)).replace("/file/",type.startsWith("video")?"/video/media/":"/images/media/"));
  sh(`am start -n lab.kp26.testshare/.Share --es type '${type}' --es uris '${uris.join()}'`);
}
// ---- taps on Android's own screens
function tap(...labels){
  sh("uiautomator dump /sdcard/ui.xml >/dev/null 2>&1");const xml=sh("cat /sdcard/ui.xml");
  for(const label of labels){
    const m=new RegExp(`text="${label}"[^>]*bounds="\\[(\\d+),(\\d+)\\]\\[(\\d+),(\\d+)\\]"`,"i").exec(xml);
    if(m){sh(`input tap ${(+m[1]+ +m[3])>>1} ${(+m[2]+ +m[4])>>1}`);return label}}
  return "";
}
const onTop=()=>sh("dumpsys activity activities").split("\n").find(l=>/ResumedActivity/.test(l))||"";

async function main(){
  console.log("Android API",API,"| WebView",(/versionName=(\S+)/.exec(sh("dumpsys package com.google.android.webview"))||/versionName=(\S+)/.exec(sh("dumpsys package com.android.webview"))||[])[1]);
  try{adb("uninstall",PKG)}catch(e){}
  sh("rm -rf /sdcard/Download/*");

  // 1. A library made with the app of release v1.1.0 is still there after the update.
  adb("install",OLD);start();
  await connect();
  // A page engine from before 2020 has no gzip, and the old app held no file there.
  const gzip=await run("!!window.CompressionStream");
  if(gzip){
    await run(`(async()=>{setMode("exact");await addFiles([new File(["kept from the old app"],"old.txt",{type:"text/plain"})])})()`);
    await until("the old app to hold a file",async()=>(await run("dbAll().then(l=>l.length)"))===1);
  }
  stop();
  adb("install","-r",NEW);start();await connect();
  const info=JSON.parse(await run("KP26Android.bridgeInfo()"));
  ok("the app says its version",info.version===want.version&&await run("APP_VERSION")===want.version,info);
  if(gzip)ok("the library of v1.1.0 is still there",(await names()).includes("old.txt"),await names());

  // 2. Files handed over by other apps.
  const save=async name=>{
    // Reads the file back from the phone, as another app would see it.
    const saving=call(`async name=>{const v=(await dbAll()).map(viewOf).find(x=>x.fileName===name);const o=await openKp26(v.item.container);
      const r=await restorePayload(o);return saveToPhone(new Blob([r.data],{type:"application/octet-stream"}),r.name)}`,name);
    let where;
    if(API<29){
      await until("the place picker",()=>/documentsui/i.test(onTop()),30000);await sleep(1500);
      await until("the button to save",()=>tap("save"),30000);
    }
    const said=await saving;
    where=find(name);
    if(!where)return{said};
    adb("pull",where,DIR+"/back.bin");return{said,where,sha:sha(readFileSync(DIR+"/back.bin"))};
  };
  for(const[file,original]of Object.entries(want.containers)){
    const uri=await shared(file);
    start(`-a android.intent.action.VIEW -d ${uri} -t application/octet-stream --grant-read-uri-permission`);
    await until(file+" in the library",async()=>(await names()).includes(original.name));
    if(file==="gzip-9.kp26"&&!gzip){
      const said=await call(`async name=>{const v=(await dbAll()).map(viewOf).find(x=>x.fileName===name);
        try{await restorePayload(await openKp26(v.item.container));return""}catch(e){return e.message}}`,original.name);
      ok(file+": says that this phone cannot undo gzip",/not available/.test(said),said);continue}
    const back=await save(original.name);
    ok(file+": opened from another app, the original saved, same SHA-256",back.said===true&&back.sha===original.sha256,back);
  }
  adb("install","-g",SHARE);
  const hard="it's ünï.png",three=["picture1.png","picture2.png","picture3.png"];
  await run('setMode("exact")');
  await share("image/png",hard);
  await until("a shared file with its name",async()=>(await names()).includes(hard));
  ok("a picture shared to the app is added, with its name",true);
  await share("image/*",...three);
  await until("three pictures shared at once",async()=>{const l=await names();return three.every(n=>l.includes(n))});
  ok("three pictures shared at once are added",true);

  // 3. Private files of the app are not taken in through an address from outside.
  const before=(await names()).length;
  start(`-a android.intent.action.VIEW -d file:///data/data/${PKG}/app_webview/Default/Preferences -t application/octet-stream`);
  await sleep(4000);
  ok("an address into the app's own storage is refused",(await names()).length===before,await names());

  // 4. A file larger than one message.
  const big=await run(`(async()=>{const n=60*1024*1024,u=new Uint8Array(n);for(let i=0;i<n;i+=4096)u[i]=i>>12;
    const s=await sha256hex(u);window.bigDone=saveToPhone(new Blob([u]),"sixty.bin");return s})()`);
  if(API<29){await until("the place picker",()=>/documentsui/i.test(onTop()),60000);await sleep(1500);await until("save",()=>tap("save"),30000)}
  const bigSaid=await run("bigDone"),bigAt=find("sixty.bin");
  ok("60 MB saved in pieces, same SHA-256",bigSaid===true&&sh(`sha256sum ${bigAt}`).startsWith(big),{bigSaid,bigAt});

  // 5. The share sheet.
  run(`nativeSave(new Blob(["hello"]),"share.txt","text/plain",true)`).catch(()=>{});
  if(API<29){await until("the place picker",()=>/documentsui/i.test(onTop()),30000);await sleep(1500);await until("save",()=>tap("save"),30000)}
  await until("the share sheet",()=>/Chooser|Resolver/i.test(onTop()),30000);
  ok("the share sheet opens",true);
  sh("input keyevent 4");await sleep(1000);
  // The library must be the same in a new window of the app; the test goes on there.
  const now=await shown();
  if(now&&now.id!==pageId){const before=(await names()).sort().join();await connect();
    ok("the window of the app was made again: the library is the same",(await names()).sort().join()===before)}

  // 6. A video made smaller by the phone itself.
  const madeSmaller=async(v,strategy)=>{
    await share("video/mp4",v.file);
    await until(v.file+" in the library",async()=>(await names()).includes(v.file),240000);
    const r=await call(`async name=>{const x=(await dbAll()).map(viewOf).find(x=>x.fileName===name);const m=viewOf(x.item);const o=await openKp26(x.item.container);
      const q=o.manifest;const d=await restorePayload(o);let s="";for(let i=0;i<d.data.length;i+=32768)s+=String.fromCharCode.apply(null,d.data.subarray(i,i+32768));
      return{strategy:q.strategy,exact:q.exact_reconstruction,data:btoa(s),error:lastShrinkError}}`,v.file);
    writeFileSync(DIR+"/small-"+v.file,Buffer.from(r.data,"base64"));
    ok(v.file+": the phone's encoder made it smaller",strategy.test(r.strategy)&&!r.exact,{s:r.strategy,e:r.error});
  };
  await run('setMode("smart")');
  for(const v of want.videos)await madeSmaller(v,/^native-mediacodec-avc-\d+pct/);
  // A kind of sound that the phone may not know: a copy with that sound, or no copy. Never a silent one.
  await share("video/mp4","strange.mp4");
  await until("strange.mp4 in the library",async()=>(await names()).includes("strange.mp4"),120000);
  const strange=await run(`(async()=>{const x=(await dbAll()).map(viewOf).find(x=>x.fileName==="strange.mp4"),o=await openKp26(x.item.container);
    return{exact:o.manifest.exact_reconstruction,strategy:o.manifest.strategy,sound:hasSoundTrack(new Uint8Array(o.payload)),decision:o.manifest.decision}})()`);
  console.log("      a film with AC-3: "+JSON.stringify(strange));
  ok("a video with a sound the phone may not know is never made silent",strange.sound===true,strange);

  // 7. A sound. An old page engine has no encoder a page can use: there the sound is played and recorded, or
  // it is kept as it is and the app says why. It must never wait for ever.
  const wav=readFileSync(DIR+"/sound.wav").toString("base64");
  const sound=await call(`async b64=>{const b=atob(b64),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
    await addFiles([new File([u],"sound.wav",{type:"audio/wav"})]);const v=(await dbAll()).map(viewOf).find(x=>x.fileName==="sound.wav"),m=v&&v.item.manifest;
    return{encoder:typeof AudioEncoder!=="undefined",m:m&&{strategy:m.strategy,exact:m.exact_reconstruction,db:m.quality_db,bytes:m.payload_bytes},why:lastShrinkError}}`,wav);
  console.log("      the sound: "+JSON.stringify(sound));
  ok("a sound is made smaller at 15 dB or better"+(sound.encoder?"":", or kept as it is, with the reason"),
    !!sound.m&&(!sound.m.exact&&sound.m.db>=15&&sound.m.bytes<wav.length*0.75/5||!sound.encoder&&sound.m.exact&&!!sound.why),sound);

  // 8. The Advanced page: a tap opens it, and the phone's encoder does what is set there.
  await run('document.getElementById("modeAdvanced").click()');
  ok("a tap on Advanced opens its page",await run('packMode==="advanced"&&!document.getElementById("advancedPanel").hidden&&!!document.getElementById("own-width")'));
  for(const v of want.own){
    const taken=await call(`s=>{document.getElementById("advReset").click();
      for(const k in s){const n=document.getElementById("own-"+k);n.value=s[k];n.dispatchEvent(new Event("change"))}
      return Object.keys(s).every(k=>own[k]===s[k])}`,v.settings);
    ok(v.file+": the page takes the settings",taken,v.settings);
    await madeSmaller(v,/^native-mediacodec-avc \(advanced\)$/);
  }

  // 9. The library is still there after a restart, and nothing is left over.
  const all=(await names()).sort().join();
  stop();start();await connect();
  ok("the library is there after a restart",(await names()).sort().join()===all);
  sh("screencap -p /sdcard/app.png");adb("pull","/sdcard/app.png",DIR+"/app.png");
  const crashed=sh("logcat -d -b crash").split("\n").filter(l=>l.includes(PKG));
  ok("the app never crashed",!crashed.length,crashed.slice(0,5));
  console.log(bad?bad+" FAILED":"ALL OK on Android API "+API);process.exit(bad?1:0);
}
main().catch(e=>{console.log("FAIL  "+e.message);look();process.exit(1)});
