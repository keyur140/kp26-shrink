/* KP26 Shrink OS: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
   Author: KEYUR SHAILESHKUMAR PATEL
   ORCID: https://orcid.org/0009-0008-5261-043X
   Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
   Conducted independently; not an official Brunel University London project.
   SPDX-License-Identifier: AGPL-3.0-only

   The whole app is this one file, app.css and index.html. The page carries a
   content security policy that allows scripts and styles from these files
   only, so there is no script and no style inside index.html itself. */
"use strict";
const APP_VERSION="1.1.1";
/* ---------- tiny ZIP (stored) writer/reader + CRC32 ---------- */
const CRC_TABLE=(()=>{const t=[];for(let n=0;n<256;n++){let c=n;
for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c>>>0}return t})();
function crc32(bytes){let c=0xFFFFFFFF;for(const b of bytes)
c=CRC_TABLE[(c^b)&0xFF]^(c>>>8);return (c^0xFFFFFFFF)>>>0}
function zipStore(entries){ // entries: [{name, data:Uint8Array}]
  const enc=new TextEncoder(),parts=[],central=[];let offset=0;
  for(const e of entries){
    const name=enc.encode(e.name),crc=crc32(e.data),size=e.data.length;
    const head=new DataView(new ArrayBuffer(30));
    head.setUint32(0,0x04034b50,true);head.setUint16(4,20,true);
    head.setUint32(14,crc,true);head.setUint32(18,size,true);
    head.setUint32(22,size,true);head.setUint16(26,name.length,true);
    parts.push(new Uint8Array(head.buffer),name,e.data);
    const cen=new DataView(new ArrayBuffer(46));
    cen.setUint32(0,0x02014b50,true);cen.setUint16(4,20,true);
    cen.setUint16(6,20,true);cen.setUint32(16,crc,true);
    cen.setUint32(20,size,true);cen.setUint32(24,size,true);
    cen.setUint16(28,name.length,true);cen.setUint32(42,offset,true);
    central.push(new Uint8Array(cen.buffer),name);
    offset+=30+name.length+size;
  }
  const cenSize=central.reduce((a,p)=>a+p.length,0);
  const end=new DataView(new ArrayBuffer(22));
  end.setUint32(0,0x06054b50,true);end.setUint16(8,entries.length,true);
  end.setUint16(10,entries.length,true);end.setUint32(12,cenSize,true);
  end.setUint32(16,offset,true);
  return new Blob([...parts,...central,new Uint8Array(end.buffer)],
                  {type:"application/octet-stream"});
}
const MAX_ENTRIES=10000,MAX_RATIO=10000;   // same limits as kp26verify.py
async function inflateCapped(bytes,format,limit){
  // Decompress, but stop as soon as the output passes `limit` bytes, so a
  // few hostile kilobytes cannot fill the memory of the device.
  if(typeof DecompressionStream==="undefined")
    throw new Error(format+" decompression is not available in this browser");
  const reader=new Blob([bytes]).stream()
    .pipeThrough(new DecompressionStream(format)).getReader();
  const chunks=[];let total=0;
  for(;;){
    let step;
    try{step=await reader.read()}
    catch(e){throw new Error("the compressed data is damaged or cut short")}
    const{done,value}=step;
    if(done)break;
    total+=value.length;
    if(total>limit){
      try{await reader.cancel()}catch(e){}
      throw new Error("data expands beyond its declared size (possible decompression bomb)");
    }
    chunks.push(value);
  }
  const out=new Uint8Array(total);let at=0;
  for(const c of chunks){out.set(c,at);at+=c.length}
  return out;
}
async function zipRead(blob){
  const buf=new Uint8Array(await blob.arrayBuffer());
  const dv=new DataView(buf.buffer),dec=new TextDecoder();
  const out=Object.create(null);  // no inherited names: "__proto__" is just a name
  let i=0,count=0,declared=0;
  while(i+30<=buf.length&&dv.getUint32(i,true)===0x04034b50){
    const method=dv.getUint16(i+8,true),size=dv.getUint32(i+18,true);
    const fullSize=dv.getUint32(i+22,true);
    const nameLen=dv.getUint16(i+26,true),extraLen=dv.getUint16(i+28,true);
    const name=dec.decode(buf.slice(i+30,i+30+nameLen));
    const start=i+30+nameLen+extraLen;
    if(start+size>buf.length)throw new Error("truncated container");
    if(++count>MAX_ENTRIES)throw new Error("hostile archive: too many entries");
    if(name.includes("..")||name.startsWith("/"))
      throw new Error("hostile archive: path traversal "+name);
    if(name in out)throw new Error("hostile archive: duplicate entry "+name);
    let data=buf.slice(start,start+size);
    if(method===8){ // deflate: inflate no further than the entry declares
      declared+=fullSize;
      if(declared>MAX_RATIO*Math.max(1,buf.length))
        throw new Error("hostile archive: decompression ratio too high (possible bomb)");
      data=await inflateCapped(data,"deflate-raw",fullSize);
    }else if(method!==0)throw new Error("unsupported zip method "+method);
    out[name]=data;i=start+size;
  }
  if(!count)throw new Error("not a .kp26 container");
  return out;
}
async function sha256hex(bytes){
  const h=await crypto.subtle.digest("SHA-256",bytes);
  return [...new Uint8Array(h)].map(b=>b.toString(16).padStart(2,"0")).join("");
}
const canonical=o=>JSON.stringify(o,Object.keys(o).sort());
function canonicalDeep(o){
  if(Array.isArray(o))return "["+o.map(canonicalDeep).join(",")+"]";
  if(o&&typeof o==="object")return "{"+Object.keys(o).sort()
    .map(k=>JSON.stringify(k)+":"+canonicalDeep(o[k])).join(",")+"}";
  return JSON.stringify(o);
}
function canonicalAsWritten(text){
  // The canonical form of a manifest, with every number kept exactly as its
  // maker wrote it. Python writes 30.0 where JavaScript writes 30, so a
  // check that re-wrote the numbers refused every container made by the
  // other tool. Each number is swapped for a marker nobody can guess, the
  // rest is put in canonical form, and the numbers are put back.
  const nonce="n"+Array.from(crypto.getRandomValues(new Uint32Array(4))).join("");
  const numbers=[];let out="",i=0;
  while(i<text.length){
    const ch=text[i];
    if(ch==='"'){
      let j=i+1;
      while(j<text.length&&text[j]!=='"')j+=text[j]==="\\"?2:1;
      out+=text.slice(i,j+1);i=j+1;
    }else if(ch==="-"||(ch>="0"&&ch<="9")){
      let j=i;
      while(j<text.length&&/[-+0-9.eE]/.test(text[j]))j++;
      const written=text.slice(i,j);
      if(!/^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]+)?$/.test(written))
        throw new Error("not a JSON number: "+written.slice(0,40));
      numbers.push(written);out+='"'+nonce+":"+(numbers.length-1)+'"';i=j;
    }else{out+=ch;i++}
  }
  return canonicalDeep(JSON.parse(out))
    .replace(new RegExp('"'+nonce+':([0-9]+)"',"g"),(all,k)=>numbers[+k]);
}
function jsonEntry(bytes,what){
  // Text of one JSON entry. Bytes that are not valid UTF-8 are refused, as
  // the Python tools refuse them, instead of being quietly replaced.
  let text;
  try{text=new TextDecoder("utf-8",{fatal:true}).decode(bytes)}
  catch(e){throw new Error(what+" refused: it is not valid UTF-8 text")}
  try{return{text,value:JSON.parse(text)}}
  catch(e){throw new Error(what+" refused: it is not valid JSON")}
}

/* ---------- manifest rules ----------
   A .kp26 file is data from somewhere else, and so is every field of its
   manifest. Before a manifest is stored, shown or used to name a download,
   each field the app reads is checked here. The name rules are the ones in
   docs/CONTAINER_SPEC.md ("Names inside a container"); kp26shrink.py and
   kp26verify.py apply the same ones. */
const EXT_RULE=/^[A-Za-z0-9]{1,16}$/,SHA_RULE=/^[0-9a-f]{64}$/;
const has=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
function plainName(name){
  // ONE plain file name: 1-255 characters, no folder separator, no drive,
  // not "." or "..", no control character.
  if(typeof name!=="string")return false;
  const chars=Array.from(name);          // characters, as Python counts them
  if(chars.length<1||chars.length>255||name==="."||name==="..")return false;
  if(/[\/\\]/.test(name)||chars[1]===":")return false;
  return !/[\u0000-\u001f\u007f]/.test(name);
}
function checkManifest(m){
  // Returns the manifest when every field the app reads has the right
  // type. Throws "manifest refused: ..." otherwise.
  const no=why=>{throw new Error("manifest refused: "+why)};
  const isObject=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
  const absent=v=>v===undefined||v===null;
  if(!isObject(m))no("it is not a JSON object");
  if(typeof m.format!=="string")no("format is missing");
  if(/^kp26shrink-bundle\/[0-9]{1,3}$/.test(m.format))
    no("this is a bundle of several files; the app opens single files. Unpack a bundle with kp26shrink.py");
  if(!/^kp26shrink\/[0-9]{1,3}$/.test(m.format))no("unknown format");
  if(!plainName(m.original_name))no("original_name is not a plain file name");
  if(typeof m.payload_ext!=="string"||!EXT_RULE.test(m.payload_ext))
    no("payload_ext must be 1 to 16 letters or digits");
  if(has(m,"generated_filename")&&!plainName(m.generated_filename))
    no("generated_filename is not a plain file name");
  if(typeof m.kind!=="string")no("kind must be text");
  for(const k of ["mode","strategy","decision","quality_note","tool_version","created_at"])
    if(!absent(m[k])&&typeof m[k]!=="string")no(k+" must be text");
  for(const k of ["original_bytes","payload_bytes"])
    if(!Number.isSafeInteger(m[k])||m[k]<0)no(k+" must be a size in bytes");
  for(const k of ["original_sha256","payload_sha256"])
    if(typeof m[k]!=="string"||!SHA_RULE.test(m[k]))no(k+" must be 64 hex digits");
  if(typeof m.exact_reconstruction!=="boolean")no("exact_reconstruction must be true or false");
  if(!absent(m.quality_measured)&&typeof m.quality_measured!=="boolean")
    no("quality_measured must be true or false");
  for(const k of ["shrink_ratio","quality_db","quality_floor_db","segment_min_db"])
    if(!absent(m[k])&&!(typeof m[k]==="number"&&Number.isFinite(m[k])))no(k+" must be a number");
  if(!absent(m.contract)){
    if(!isObject(m.contract))no("contract must be an object");
    for(const k of ["level","guarantee"])
      if(!absent(m.contract[k])&&typeof m.contract[k]!=="string")no("contract."+k+" must be text");
  }
  return m;
}
function viewOf(item){
  // One library entry as plain, typed values for the screen. The library
  // can hold entries saved before these checks existed, and any page on the
  // same web address can write to it, so an entry is never trusted: what
  // does not pass checkManifest is shown as refused, with text only.
  const it=item!==null&&typeof item==="object"?item:{};
  const m=it.manifest!==null&&typeof it.manifest==="object"&&!Array.isArray(it.manifest)?it.manifest:{};
  let refused=null;
  try{checkManifest(m)}catch(e){refused=e.message}
  if(!refused&&!(typeof Blob!=="undefined"&&it.container instanceof Blob))
    refused="the stored container is missing";
  const text=(v,max)=>{let s="";
    try{s=typeof v==="string"?v:(v===undefined||v===null?"":String(v))}catch(e){}
    return s.length>max?s.slice(0,max)+"…":s};
  const size=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0?v:0;
  const orig=size(m.original_bytes),pay=size(m.payload_bytes),kind=text(m.kind,32);
  const stored=it.container&&typeof it.container==="object"?size(it.container.size):0;
  return{item:it,refused,
    name:text(m.original_name,255)||"(no name)",
    fileName:plainName(m.original_name)?m.original_name:"item",
    kind,group:["image","video","audio"].includes(kind)?kind:"file",
    orig,pay,stored:stored||pay,
    ratio:typeof m.shrink_ratio==="number"&&Number.isFinite(m.shrink_ratio)&&m.shrink_ratio>=0
      ?m.shrink_ratio:(pay?+(orig/pay).toFixed(2):0),
    exact:m.exact_reconstruction===true,
    sha:typeof m.original_sha256==="string"?m.original_sha256:"",
    payloadSha:typeof m.payload_sha256==="string"?m.payload_sha256:"",
    thumb:typeof it.thumb==="string"&&it.thumb.length<2000000&&
      /^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+\/]+=*$/.test(it.thumb)?it.thumb:null,
    addedAt:typeof it.addedAt==="number"&&Number.isFinite(it.addedAt)?it.addedAt:0};
}

/* ---------- library (IndexedDB, stays on device) ---------- */
if(navigator.storage&&navigator.storage.persist)navigator.storage.persist();
const dbp=new Promise((res,rej)=>{
  const r=indexedDB.open("kp26-shrink-os",1);
  r.onupgradeneeded=()=>r.result.createObjectStore("items",{keyPath:"id"});
  r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);
});
async function dbAll(){const db=await dbp;return new Promise((res,rej)=>{
  const q=db.transaction("items").objectStore("items").getAll();
  q.onsuccess=()=>res(q.result);q.onerror=()=>rej(q.error)})}
async function dbPut(item){const db=await dbp;return new Promise((res,rej)=>{
  const q=db.transaction("items","readwrite").objectStore("items").put(item);
  q.onsuccess=()=>res();q.onerror=()=>rej(q.error)})}
async function dbDel(id){const db=await dbp;return new Promise((res,rej)=>{
  const q=db.transaction("items","readwrite").objectStore("items").delete(id);
  q.onsuccess=()=>res();q.onerror=()=>rej(q.error)})}

/* ---------- pack / verify ---------- */
function kindOf(name,type){
  if(type.startsWith("image/"))return"image";
  if(type.startsWith("video/"))return"video";
  if(type.startsWith("audio/"))return"audio";
  if(/\.(png|jpe?g|webp|gif|avif)$/i.test(name))return"image";
  if(/\.(mp4|webm|mov|mkv)$/i.test(name))return"video";
  if(/\.(mp3|wav|opus|flac|m4a)$/i.test(name))return"audio";
  return"file";
}
let lastShrinkError="";
async function imagePsnrDb(originalBmp, candidateBlob, width, height){
  // PSNR of candidate vs original, both drawn at the SAME dimensions
  // (candidate output size), RGB channels. Returns dB (99 = identical
  // pixels at this size) or null if it cannot be measured.
  try{
    const candBmp=await createImageBitmap(candidateBlob);
    const mk=()=>{const c=document.createElement("canvas");
      c.width=width;c.height=height;return c;};
    const ca=mk(),cb=mk();
    ca.getContext("2d").drawImage(originalBmp,0,0,width,height);
    cb.getContext("2d").drawImage(candBmp,0,0,width,height);
    const a=ca.getContext("2d").getImageData(0,0,width,height).data;
    const b=cb.getContext("2d").getImageData(0,0,width,height).data;
    let se=0,n=0;
    for(let i=0;i<a.length;i+=4){
      for(let ch=0;ch<3;ch++){const d=a[i+ch]-b[i+ch];se+=d*d;n++;}
    }
    const mse=se/Math.max(1,n);
    if(mse===0)return 99;
    return +(10*Math.log10(255*255/mse)).toFixed(2);
  }catch(e){return null;}
}
async function shrinkImage(file){
  // Quality gate: Smart >= 30 dB, Max >= 24 dB measured PSNR vs the
  // original at output dimensions. Candidates failing the gate are
  // rejected (recorded in the decision), never silently accepted;
  // if none pass, return null and the file is held exact, declared.
  const floorDb=packMode==="max"?24:30;
  try{
    const bmp=await createImageBitmap(file);
    const maxEdge=packMode==="max"?1280:1920;
    const scale=Math.min(1,maxEdge/Math.max(bmp.width,bmp.height));
    const canvas=document.createElement("canvas");
    canvas.width=Math.max(1,Math.round(bmp.width*scale));
    canvas.height=Math.max(1,Math.round(bmp.height*scale));
    canvas.getContext("2d").drawImage(bmp,0,0,canvas.width,canvas.height);
    const qualities=packMode==="max"?[0.68,0.5,0.38]:[0.82,0.68];
    let best=null;const trials=[];
    for(const q of qualities){
      const blob=await new Promise(r=>canvas.toBlob(r,"image/webp",q));
      if(!blob)continue;
      const psnr=await imagePsnrDb(bmp,blob,canvas.width,canvas.height);
      trials.push({q,bytes:blob.size,psnr_db:psnr});
      const passes=psnr!==null&&psnr>=floorDb;
      if(passes&&blob.size<file.size&&(!best||blob.size<best.blob.size))
        best={blob,q,psnr};
    }
    if(best)return{data:new Uint8Array(await best.blob.arrayBuffer()),ext:"webp",
      strategy:"webp-q"+Math.round(best.q*100)+"-trial"+qualities.length+" ("+packMode+")",
      exact:false,quality_db:best.psnr,quality_floor_db:floorDb,
      quality_measured:true,quality_trials:trials,
      output_width:canvas.width,output_height:canvas.height};
    lastShrinkError="image quality gate: no WebP candidate reached "+floorDb+
      " dB PSNR (trials: "+trials.map(x=>"q"+x.q+"="+(x.psnr_db===null?"unmeasured":x.psnr_db+"dB")).join(", ")+
      "); held exact, declared";
  }catch(e){lastShrinkError="image shrink failed: "+e.message;}
  return null;
}

/* Native Android video shrink: chunked bridge to MediaCodec transcoder.
   Returns {data,ext,strategy,exact} or null. Retries once at lower
   bitrate if first result is not smaller ("already shrunk? try max"). */
const nativeShrinkWaiters={};
window.onNativeShrink=(id,ok,size,err)=>{
  const w=nativeShrinkWaiters[id]; if(!w)return;
  delete nativeShrinkWaiters[id];
  ok?w.resolve(size):w.reject(new Error(err||"native shrink failed"));
};
window.onNativeShrinkProgress=(id,pct)=>{
  progress(pct,"Shrinking video natively "+pct+"%");
};
function b64encodeChunk(u8){
  let bin="";const step=32768;
  for(let i=0;i<u8.length;i+=step)
    bin+=String.fromCharCode.apply(null,u8.subarray(i,i+step));
  return btoa(bin);
}
async function shrinkVideoNative(file){
  const bridge=window.KP26Android;
  if(!bridge){lastShrinkError="native bridge missing (browser mode)";return null;}
  if(!bridge.beginShrink||!bridge.finishShrink){
    lastShrinkError="native bridge methods hidden: "+Object.keys(bridge).join(",");
    toast("Native shrink unavailable: "+lastShrinkError);return null;}
  const id="v"+Date.now().toString(36);
  try{
    if(!bridge.beginShrink(id))return null;
    const CHUNK=512*1024;
    for(let off=0;off<file.size;off+=CHUNK){
      const part=new Uint8Array(await file.slice(off,off+CHUNK).arrayBuffer());
      if(!bridge.appendChunk(id,b64encodeChunk(part)))throw new Error("upload chunk failed");
      progress(Math.round(off/file.size*20),"Sending video to native shrinker…");
    }
    for(const ratio of (packMode==='max'?[18,10]:[35,18])){
      const size=await new Promise((resolve,reject)=>{
        nativeShrinkWaiters[id]={resolve,reject};
        bridge.finishShrink(id,ratio);
      });
      if(size>0&&size<file.size){
        const out=new Uint8Array(size);
        for(let off=0;off<size;off+=CHUNK){
          const b64=bridge.readResultChunk(id,off,CHUNK);
          const bin=atob(b64);
          for(let i=0;i<bin.length;i++)out[off+i]=bin.charCodeAt(i);
        }
        bridge.cleanupShrink(id);
        return{data:out,ext:"mp4",
          strategy:"native-mediacodec-avc-"+ratio+"pct (720p max)",exact:false,quality_db:null,quality_measured:false,quality_note:"video PSNR not measured in-app; perceptual transcode declared, not quality-gated"};
      }
      toast("Video already small — trying max shrink…");
    }
    bridge.cleanupShrink(id);
    return null;
  }catch(e){
    try{bridge.cleanupShrink(id)}catch(_){}
    lastShrinkError=e.message;toast("Native video shrink failed: "+e.message);
    return null;
  }
}
async function shrinkVideo(file){
  return new Promise(resolve=>{
    const url=URL.createObjectURL(file);
    const video=document.createElement('video');
    video.muted=true;video.playsInline=true;video.src=url;
    video.onloadedmetadata=async()=>{
      try{
        const scale=Math.min(1,1280/Math.max(video.videoWidth,1));
        const canvas=document.createElement('canvas');
        canvas.width=Math.round(video.videoWidth*scale/2)*2;
        canvas.height=Math.round(video.videoHeight*scale/2)*2;
        const ctx=canvas.getContext('2d');
        const stream=canvas.captureStream(30);
        try{const vs=video.captureStream?video.captureStream():null;
          if(vs)vs.getAudioTracks().forEach(t=>stream.addTrack(t));}catch(e){}
        if(!window.MediaRecorder){lastShrinkError="this browser cannot record video (no MediaRecorder)";resolve(null);return;}
        const candidates=['video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm','video/mp4'];
        const mime=candidates.find(c=>MediaRecorder.isTypeSupported(c));
        if(!mime){lastShrinkError="this browser has no video encoder the app can use";resolve(null);return;}
        const targetBps=Math.max(400000,Math.min(2500000,
          Math.floor(file.size*8/Math.max(1,video.duration)*(packMode==='max'?0.18:0.35))));
        const rec=new MediaRecorder(stream,{mimeType:mime,
          videoBitsPerSecond:targetBps,audioBitsPerSecond:96000});
        const chunks=[];rec.ondataavailable=e=>chunks.push(e.data);
        rec.onstop=async()=>{
          URL.revokeObjectURL(url);
          const blob=new Blob(chunks,{type:'video/webm'});
          if(blob.size>0&&blob.size<file.size)
            resolve({data:new Uint8Array(await blob.arrayBuffer()),ext:mime.includes('mp4')?'mp4':'webm',
              strategy:'browser-recode-'+Math.round(targetBps/1000)+'kbps',exact:false,quality_db:null,quality_measured:false,quality_note:'video PSNR not measured in-app; perceptual recode declared, not quality-gated'});
          else{lastShrinkError=blob.size>0?"the browser's re-encode was not smaller than the original":"the browser's re-encode produced nothing";resolve(null);}
        };
        const draw=()=>{if(video.ended||video.paused){if(rec.state!=='inactive')rec.stop();return;}
          ctx.drawImage(video,0,0,canvas.width,canvas.height);
          progress(Math.min(99,Math.round(video.currentTime/video.duration*100)),
            'Shrinking video '+Math.round(video.currentTime)+'s / '+
            Math.round(video.duration)+'s');
          requestAnimationFrame(draw);};
        rec.start(500);await video.play();draw();
      }catch(e){URL.revokeObjectURL(url);lastShrinkError="browser video shrink failed: "+e.message;resolve(null);}
    };
    video.onerror=()=>{URL.revokeObjectURL(url);
      lastShrinkError="this browser cannot read the video (format not supported here, or the file is damaged)";resolve(null);};
  });
}
async function shrinkFileGzip(file){
  if(!window.CompressionStream)return null;
  try{
    const stream=file.stream().pipeThrough(new CompressionStream('gzip'));
    const blob=await new Response(stream).blob();
    if(blob.size>0&&blob.size<file.size)
      return{data:new Uint8Array(await blob.arrayBuffer()),ext:'gz',
        strategy:'gzip (browser)',exact:true};
  }catch(e){}
  return null;
}
async function merkleRoot(entryHashes){
  // Same rule as the Python engine / spec: leaf = sha256(name + NUL + hash),
  // pairwise sha256, odd leaf duplicated.
  let level=[];
  for(const name of Object.keys(entryHashes).sort()){
    const leaf=new TextEncoder().encode(name+"\0"+entryHashes[name]);
    level.push(new Uint8Array(await crypto.subtle.digest("SHA-256",leaf)));
  }
  if(!level.length)return sha256hex(new Uint8Array(0));
  while(level.length>1){
    if(level.length%2)level.push(level[level.length-1]);
    const next=[];
    for(let i=0;i<level.length;i+=2){
      const pair=new Uint8Array(level[i].length+level[i+1].length);
      pair.set(level[i]);pair.set(level[i+1],level[i].length);
      next.push(new Uint8Array(await crypto.subtle.digest("SHA-256",pair)));
    }
    level=next;
  }
  return [...level[0]].map(b=>b.toString(16).padStart(2,"0")).join("");
}
async function verifyEntries(entries,manifest){
  // FULL verification: recompute every entry hash, compare with
  // integrity.json, recompute the Merkle root, check manifest hash +
  // canonical form + payload seal. Structured result, failures named.
  const failures=[];
  const payloadName="payload."+manifest.payload_ext;
  const payload=entries[payloadName];
  const sealOk=!!payload&&(await sha256hex(payload))===manifest.payload_sha256;
  if(!sealOk)failures.push("payload seal broken: "+payloadName);
  let manifestOk=null,entryHashesOk=null,merkleOk=null,entriesChecked=0;
  const hasIntegrity=!!entries["integrity.json"];
  if(hasIntegrity){
    let integ=null;
    try{integ=jsonEntry(entries["integrity.json"],"integrity.json").value}catch(e){}
    if(integ===null||typeof integ!=="object"||Array.isArray(integ)){
      integ=null;failures.push("integrity.json malformed");}
    if(integ){
      const actual=Object.create(null);
      for(const name of Object.keys(entries)){
        if(name==="integrity.json"||name==="signature.json")continue;
        actual[name]=await sha256hex(entries[name]);entriesChecked++;
      }
      const recorded=integ.entry_hashes!==null&&typeof integ.entry_hashes==="object"
        ?integ.entry_hashes:{};
      entryHashesOk=Object.keys(actual).length===Object.keys(recorded).length&&
        Object.keys(actual).every(k=>has(recorded,k)&&recorded[k]===actual[k]);
      if(!entryHashesOk)failures.push("entry hashes do not match integrity.json");
      manifestOk=actual["manifest.json"]===integ.manifest_sha256;
      if(!manifestOk)failures.push("manifest hash mismatch");
      merkleOk=(await merkleRoot(actual))===integ.merkle_root;
      if(!merkleOk)failures.push("Merkle root mismatch");
      // Canonical form: sorted keys, no spare spaces, numbers as written.
      let canonicalOk=false;
      try{const text=jsonEntry(entries["manifest.json"],"manifest").text;
        canonicalOk=canonicalAsWritten(text)===text}catch(e){}
      if(!canonicalOk)failures.push("manifest is not canonical JSON");
    }
  }
  const ok=sealOk&&(!hasIntegrity||(manifestOk&&entryHashesOk&&merkleOk&&!failures.length));
  return{ok,sealOk,manifestOk,entryHashesOk,merkleOk,entriesChecked,
    integrityFile:hasIntegrity,signed:!!entries["signature.json"],
    level:hasIntegrity?"full (entry hashes + Merkle root + manifest + payload seal)"
                      :"payload-seal-only (v1 container, no integrity.json)",
    failures};
}
async function sealContainer(manifest,payload){
  // One sealed .kp26: canonical manifest, payload, and integrity.json with
  // the hash of every entry and their Merkle root.
  const ext=manifest.payload_ext;
  const manifestBytes=new TextEncoder().encode(canonicalDeep(manifest));
  const entryHashes={"manifest.json":await sha256hex(manifestBytes),
                     ["payload."+ext]:manifest.payload_sha256};
  const integrity={format:"kp26shrink-integrity/2",
    manifest_sha256:entryHashes["manifest.json"],entry_hashes:entryHashes,
    merkle_root:await merkleRoot(entryHashes)};
  return zipStore([
    {name:"manifest.json",data:manifestBytes},
    {name:"payload."+ext,data:payload},
    {name:"integrity.json",
     data:new TextEncoder().encode(canonicalDeep(integrity))},
  ]);
}
async function packFile(file){
  if(!plainName(file.name))
    throw new Error("its name has characters a container cannot hold (a control character, / or \\, or a drive-style start such as C:). Rename the file and add it again");
  const original=new Uint8Array(await file.arrayBuffer());
  const kind=kindOf(file.name,file.type||"");
  const typed=/\.([A-Za-z0-9]{1,16})$/.exec(file.name);
  let payload=original,ext=typed?typed[1].toLowerCase():"bin",
      strategy="stored-raw",exact=true,mode="exact",quality={};
  if(packMode!=="exact"&&kind==="image"){
    const shrunk=await shrinkImage(file);
    if(shrunk){payload=shrunk.data;ext=shrunk.ext;strategy=shrunk.strategy;
               exact=false;mode=packMode;quality=shrunk;}
    else if(lastShrinkError)toast("Held exact: "+lastShrinkError);
  }
  if(kind==="file"||kind==="audio"){
    const shrunk=await shrinkFileGzip(file);
    if(shrunk){payload=shrunk.data;ext=shrunk.ext;strategy=shrunk.strategy;
               exact=true;mode="exact"}
  }
  if(packMode!=="exact"&&kind==="video"){
    toast('Shrinking video in app…');
    const shrunk=(await shrinkVideoNative(file))||(await shrinkVideo(file));
    if(shrunk){payload=shrunk.data;ext=shrunk.ext;strategy=shrunk.strategy;
               exact=false;mode=packMode;quality=shrunk;}
    else{mode="failed-shrink";
      const reason=lastShrinkError||'already at max shrink / not smaller';
      document.getElementById('errText').textContent='Reason: '+reason+'\nFile: '+file.name+' ('+file.size+' bytes)\nMode: '+packMode;
      document.getElementById('errBox').style.display='block';
      toast('FAILED-SHRINK: '+reason);}
  }
  const manifest={
    format:"kp26shrink/2",original_name:file.name,kind,mode,
    original_bytes:original.length,original_sha256:await sha256hex(original),
    strategy,payload_ext:ext,payload_bytes:payload.length,
    payload_sha256:await sha256hex(payload),exact_reconstruction:exact,
    quality_db:(quality.quality_db!==undefined?quality.quality_db:null),
    segment_min_db:null,
    quality_measured:!!quality.quality_measured,
    quality_floor_db:(quality.quality_floor_db!==undefined?quality.quality_floor_db:null),
    quality_note:quality.quality_note||(exact?"exact reconstruction; quality gate not applicable":
      "perceptual; see quality_db / quality_measured"),
    quality_trials:quality.quality_trials||null,
    shrink_ratio:+(original.length/Math.max(1,payload.length)).toFixed(2),
    contract:{level:exact?"Level 1 — EXACT":"Level 2 — PERCEPTUAL",
      guarantee:exact?"bit-identical reconstruction; original SHA-256 must match"
        :(quality.quality_measured
          ?"perceptual; measured PSNR "+quality.quality_db+" dB >= "+quality.quality_floor_db+" dB floor at output dimensions; hashes recorded"
          :"perceptual, declared; quality NOT measured in-app (quality_db null, never claimed); hashes of original and payload recorded")},
    decision:strategy+" selected in KP26 Shrink OS; seal verified on open."
      +((packMode!=="exact"&&kind==="video"&&exact)
        ?" Shrink attempted, fallback reason: "+(lastShrinkError||"already at max / not smaller")+".":""),
    tool_version:"kp26-shrink-os/"+APP_VERSION,created_at:new Date().toISOString(),
  };
  return{manifest,container:await sealContainer(manifest,payload),payload};
}
async function openKp26(blob){
  const entries=await zipRead(blob);
  if(!entries["manifest.json"])throw new Error("no manifest.json");
  const manifest=checkManifest(jsonEntry(entries["manifest.json"],"manifest").value);
  const payloadName="payload."+manifest.payload_ext;
  const payload=entries[payloadName];
  if(!payload)throw new Error("missing payload");
  const verification=await verifyEntries(entries,manifest);
  return{manifest,payload,verification,
         sealOk:verification.ok,merkleOk:verification.merkleOk,
         signed:verification.signed};
}
const MAX_RESTORE_BYTES=2*1024**3;   // more than a browser tab can hold anyway
function isGzipExact(m){
  // Told by the strategy alone. A file that is itself a .gz and was stored
  // as it is also has the payload type "gz", and must not be unzipped.
  return m.exact_reconstruction===true&&typeof m.strategy==="string"&&
    m.strategy.startsWith("gzip");
}
async function restorePayload(opened){
  // Exact restore: gzip payloads are decompressed back to the original
  // bytes (never past the size the manifest declares); the result is
  // SHA-256 checked against original_sha256 before any download.
  // Returns {data,name,exactVerified}.
  const m=opened.manifest;
  let data=opened.payload;
  if(isGzipExact(m)){
    if(m.original_bytes>MAX_RESTORE_BYTES)
      throw new Error("too large to restore inside the app; use kp26shrink.py unpack");
    data=await inflateCapped(data,"gzip",m.original_bytes);
  }
  let exactVerified=false;
  if(m.exact_reconstruction){
    exactVerified=(await sha256hex(data))===m.original_sha256;
    if(!exactVerified){
      const known=isGzipExact(m)||m.strategy==="stored-raw";
      throw new Error(known
        ?"restored bytes do not match original SHA-256; download refused"
        :"the app cannot undo the way this file was packed ("+String(m.strategy||m.kind).slice(0,60)+
         "). Restore it with the Python tool: kp26shrink.py unpack");
    }
  }
  const name=m.exact_reconstruction?m.original_name
    :m.original_name.replace(/\.[^.]+$/,"")+"."+m.payload_ext;
  return{data,name,exactVerified};
}

/* ---------- UI ----------
   Nothing below writes HTML from a string. Every element is made with el()
   and every piece of text is added as text, so nothing that comes out of a
   container, a file name or the library can turn into markup or script. */
const $=id=>document.getElementById(id);
function addKids(node,kids){
  for(const kid of kids.flat(Infinity)){
    if(kid===false||kid===null||kid===undefined||kid==="")continue;
    node.appendChild(kid instanceof Node?kid:document.createTextNode(String(kid)));
  }
  return node;
}
function el(tag,attrs,...kids){
  const node=document.createElement(tag);
  for(const k of Object.keys(attrs||{})){
    const v=attrs[k];
    if(v===false||v===null||v===undefined)continue;
    node.setAttribute(k,v===true?"":String(v));
  }
  return addKids(node,kids);
}
function fill(node,...kids){
  while(node.firstChild)node.removeChild(node.firstChild);
  return addKids(node,kids);
}
const prefs={get(k){try{return localStorage.getItem(k)}catch(e){return null}},
             set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
let packMode=prefs.get("kp26-mode")||"smart";
if(!["exact","smart","max"].includes(packMode))packMode="smart";
let tapped=false;  // phones refuse to vibrate before the first tap
for(const ev of ["pointerdown","keydown"])
  addEventListener(ev,()=>{tapped=true},{capture:true,passive:true});
function setMode(m,quiet){packMode=m;prefs.set("kp26-mode",m);
  for(const[id,mode]of[["modeExact","exact"],["modeSmart","smart"],["modeMax","max"]]){
    $(id).classList.toggle("active",m===mode);
    $(id).setAttribute("aria-pressed",m===mode?"true":"false");
  }
  if(!quiet)toast(m==="exact"?"Exact: identical to original":m==="max"?"Max shrink: smallest, declared":"Smart shrink: balanced, declared");}
function toast(msg){const t=$("toast");msg=String(msg);
  if(msg.length>280)msg=msg.slice(0,279)+"…";   // a message, not a page: it must never cover the screen
  t.textContent=msg;t.classList.add("show");
  if(tapped&&navigator.vibrate)try{navigator.vibrate(30)}catch(e){}
  clearTimeout(t._h);
  t._h=setTimeout(()=>t.classList.remove("show"),Math.min(15000,2600+45*msg.length));}
function progress(pct,text){const box=$("progress");
  if(pct===null){box.style.display="none";document.body.classList.remove("progress-on");return;}
  box.style.display="block";document.body.classList.add("progress-on");$("progressBar").style.width=pct+"%";
  $("progressText").textContent=text;}
async function saveToPhone(blob,name){
  if(window.KP26Android&&window.KP26Android.saveFile){
    const buf=new Uint8Array(await blob.arrayBuffer());let bin="";
    for(let i=0;i<buf.length;i+=32768)
      bin+=String.fromCharCode.apply(null,buf.subarray(i,i+32768));
    const ok=window.KP26Android.saveFile(name,blob.type||"application/octet-stream",btoa(bin));
    toast(ok?("Saved to Downloads: "+name):"Save failed (saving needs Android 10 or newer)");
    return ok;
  }
  const url=URL.createObjectURL(blob);
  const a=el("a",{href:url,download:name});a.click();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
  toast("Downloading "+name);return true;
}
let items=[],views=[],filter="all",query="",sortMode="new",selectMode=false;const selected=new Set();let cancelFlag=false;
const ICONS={image:"🖼️",video:"🎬",audio:"🎵",file:"📄"};
const KINDS=["all","image","video","audio","file"];
function fmtBytes(n){if(n<1024)return n+" B";if(n<1048576)
  return(n/1024).toFixed(1)+" KB";if(n<1073741824)
  return(n/1048576).toFixed(2)+" MB";return(n/1073741824).toFixed(2)+" GB"}
async function refresh(){
  try{items=await dbAll()}catch(e){items=[];toast("The library could not be read: "+e.message)}
  views=items.map(viewOf);
  const saving=v=>v.orig-v.pay;
  views.sort(sortMode==="saving"?(a,b)=>saving(b)-saving(a):
    sortMode==="name"?(a,b)=>a.name.localeCompare(b.name):
    sortMode==="size"?(a,b)=>b.orig-a.orig:(a,b)=>b.addedAt-a.addedAt);
  const orig=views.reduce((a,v)=>a+v.orig,0);
  const stored=views.reduce((a,v)=>a+v.stored,0);
  const best=views.reduce((a,v)=>Math.max(a,saving(v)),0);
  const stat=(big,label)=>el("div",{class:"stat"},el("b",null,big),label);
  fill($("stats"),
    stat(views.length,"items sealed"),
    stat(fmtBytes(orig),"original"),
    stat(fmtBytes(stored),"stored"),
    stat(orig?"×"+(orig/Math.max(1,stored)).toFixed(2):"—","library shrink"),
    stat(fmtBytes(Math.max(0,orig-stored)),"total saved"),
    stat(views.length?fmtBytes(best):"—","biggest win"));
  fill($("filters"),KINDS.map(k=>{
    const chip=el("button",{type:"button",class:"chip"+(filter===k?" on":""),
      "aria-pressed":filter===k?"true":"false"},k);
    chip.onclick=()=>{filter=k;refresh()};
    return chip}));
  const shown=views.filter(v=>(filter==="all"||v.group===filter)&&
    v.name.toLowerCase().includes(query));
  fill($("empty"),shown.length?[]:(views.length?"Nothing matches.":
    ["Your library is empty.",el("br"),"Add a photo or video — it gets sealed, shrunk where honest, and stays here for you to browse."]));
  fill($("grid"),shown.map(v=>{
    const id=v.item.id,sel=selected.has(id);
    const card=el("div",{class:"card"+(sel?" sel":"")+(v.refused?" refused":""),tabindex:"0",role:"button"},
      selectMode&&el("input",{type:"checkbox",class:"selbox",checked:sel,tabindex:"-1","aria-label":"Select "+v.name}),
      el("div",{class:"thumb"},v.thumb?el("img",{src:v.thumb,alt:""}):(has(ICONS,v.kind)?ICONS[v.kind]:"📄")),
      el("div",{class:"meta"},
        el("div",{class:"name"},v.name),
        el("div",{class:"small"},
          el("span",{class:"badge"},v.kind||"file")," ",
          el("span",{class:"badge gold"},"×"+v.ratio),el("br"),
          fmtBytes(v.orig)+" → "+fmtBytes(v.pay),el("br"),
          v.refused?el("span",{class:"bad"},"refused ✗"):
            (v.exact?"exact ✓":"perceptual · sealed ✓"))));
    const open=()=>{
      if(selectMode){selected.has(id)?selected.delete(id):selected.add(id);refresh();}
      else showDetail(v);};
    card.onclick=open;
    card.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();open()}};
    return card}));
  $("bulkBar").style.display=selectMode?"flex":"none";
  $("hint").style.display=views.length?"none":"block";
}
function sameAsStored(manifest){
  return views.some(v=>v.sha===manifest.original_sha256&&v.payloadSha===manifest.payload_sha256);
}
async function addFiles(fileList){
  let added=0;cancelFlag=false;
  for(const file of Array.from(fileList)){
    if(cancelFlag){toast("Cancelled");break;}
    progress(5,"Sealing "+file.name+"…");
    try{
      if(file.name.toLowerCase().endsWith(".kp26")){
        const opened=await openKp26(file);
        if(!opened.verification.ok){toast("SEAL BROKEN: "+file.name+" refused ("+opened.verification.failures.join("; ")+")");continue}
        if(sameAsStored(opened.manifest)){toast("Already in your library: "+file.name);continue}
        await saveItem(opened.manifest,file,opened.payload);
      }else{
        const sha=await sha256hex(new Uint8Array(await file.arrayBuffer()));
        if(views.some(v=>v.sha===sha)){toast("Duplicate skipped (same SHA-256): "+file.name);continue;}
        const{manifest,container}=await packFile(file);
        const opened=await openKp26(container);
        if(!opened.verification.ok)throw new Error("the new seal did not verify: "+opened.verification.failures.join("; "));
        await saveItem(manifest,container,opened.payload);
      }
      added++;
      views=(await dbAll()).map(viewOf);
    }catch(e){toast("Could not hold "+file.name+": "+(e.name==="QuotaExceededError"?"phone storage quota — try Shrink mode":e.message))}
  }
  progress(null);
  if(added)toast(added+" item(s) sealed into your library ✓");
  refresh();
}
async function saveItem(manifest,container,payload){
  let thumb=null;
  if(manifest.kind==="image"){
    thumb=await new Promise(res=>{
      const url=URL.createObjectURL(new Blob([payload]));
      const img=new Image();
      img.onload=()=>{try{const c=document.createElement("canvas");
        c.width=320;c.height=Math.max(1,Math.round(320*img.height/Math.max(1,img.width)));
        c.getContext("2d").drawImage(img,0,0,c.width,c.height);
        res(c.toDataURL("image/jpeg",0.7))}catch(e){res(null)}
        URL.revokeObjectURL(url)};
      img.onerror=()=>{URL.revokeObjectURL(url);res(null)};img.src=url;
    });
  }
  await dbPut({id:manifest.payload_sha256+"-"+Date.now(),manifest,container,
               thumb,addedAt:Date.now()});
}
function closeDetail(){$("detail").classList.remove("open");
  if(closeDetail.url){URL.revokeObjectURL(closeDetail.url);closeDetail.url=null}
  fill($("sheet"));}
const button=(label,cls)=>el("button",{type:"button",class:cls||false},label);
async function showDetail(v){
  const item=v.item;
  closeDetail();
  const closeBtn=button("Close","secondary"),delBtn=button("Remove from library","secondary");
  closeBtn.onclick=closeDetail;
  delBtn.onclick=async()=>{await dbDel(item.id);closeDetail();toast("Removed");refresh()};
  const kp26Blob=()=>item.container instanceof Blob?item.container:new Blob([]);
  const dlKp26=button("Download .kp26","secondary");
  dlKp26.onclick=()=>saveToPhone(kp26Blob(),v.fileName+".kp26");
  let opened=null,problem=v.refused;
  if(!problem){try{opened=await openKp26(item.container)}catch(e){problem=e.message}}
  if(!opened){
    // Not a container this app accepts: show why, as text, and offer only
    // what is safe (take the file out, or remove it).
    fill($("sheet"),
      el("div",{class:"row head"},el("b",{class:"title"},v.name),closeBtn),
      el("p",{class:"bad"},"Refused: "+problem),
      el("p",null,"This item is not shown or restored by the app. You can download the .kp26 file to look at it with the Python tools, or remove it."),
      el("div",{class:"row"},item.container instanceof Blob&&dlKp26,delBtn));
    $("detail").classList.add("open");return;
  }
  const m=opened.manifest,ver=opened.verification;
  // What is previewed: the stored payload, or, for an exact item stored
  // gzipped, the restored original (a player cannot play gzip).
  let shown=opened.payload,shownExt=m.payload_ext,restoreNote="";
  if(isGzipExact(m)&&v.group!=="file"&&m.original_bytes<=64*1024*1024){
    try{shown=(await restorePayload(opened)).data;
      shownExt=(/\.([A-Za-z0-9]{1,8})$/.exec(m.original_name)||[0,"bin"])[1].toLowerCase()}
    catch(e){restoreNote=e.message}
  }
  const mime={image:"image/"+m.payload_ext,video:"video/"+m.payload_ext,
              audio:"audio/"+m.payload_ext}[v.group]||"application/octet-stream";
  const shownMime=v.group==="file"?"application/octet-stream":v.group+"/"+shownExt;
  const url=closeDetail.url=URL.createObjectURL(new Blob([shown],{type:shownMime}));
  const preview=v.group==="image"?el("img",{src:url,alt:""}):
    v.group==="video"?el("video",{src:url,controls:true,playsinline:true}):
    v.group==="audio"?el("audio",{src:url,controls:true}):
    el("div",{class:"empty"},ICONS.file+" "+v.name);
  const seal=!opened.sealOk?"BROKEN ✗ "+ver.failures.join("; "):
    ver.integrityFile?"FULLY VERIFIED ✓ "+ver.level+" ("+ver.entriesChecked+" entries)":
    "PAYLOAD SEAL ONLY ✓ older container without integrity.json: the payload matches its hash, the manifest itself is not sealed";
  const quality=typeof m.quality_db==="number"
    ?m.quality_db+" dB"+(m.quality_measured===true?" measured PSNR":", measured when it was packed")+
      (typeof m.quality_floor_db==="number"?" (floor "+m.quality_floor_db+" dB)":"")+
      (typeof m.segment_min_db==="number"?", worst part "+m.segment_min_db+" dB":"")+
      (m.provenance&&m.provenance.parent_strategy!=="stored-raw"?" — measured against the previous shrunk copy, not the original":"")
    :(m.exact_reconstruction?"exact - no quality loss":"not measured in-app (declared, quality_db null)");
  const row=(label,value,cls)=>el("tr",null,el("td",null,label),el("td",{class:cls||false},value));
  const dlPayload=button("Download file"),shareBtn=button("Share file","secondary"),
    againBtn=button("Shrink again (Max)","secondary"),copyShaBtn=button("Copy SHA-256","secondary");
  fill($("sheet"),
    el("div",{class:"row head"},el("b",{class:"title"},v.name),closeBtn),
    preview,
    restoreNote&&el("p",{class:"bad"},"Preview not available: "+restoreNote),
    el("table",null,
      row("Seal",seal,opened.sealOk?"ok":"bad"),
      row("Contract",m.contract&&typeof m.contract.level==="string"?m.contract.level:(m.mode||"")),
      row("Strategy",m.strategy||""),
      row("Size",fmtBytes(m.original_bytes)+" → "+fmtBytes(m.payload_bytes)+" (×"+v.ratio+")"),
      row("Exact reconstruction",m.exact_reconstruction?"yes":"no — perceptual, declared"),
      row("Quality",quality),
      row("Signed",opened.signed?"a signature file is present; the app does not check it (use kp26verify --pubkey)":"no — integrity only"),
      row("Original SHA-256",m.original_sha256,"hash"),
      row("Decision",m.decision||"")),
    el("div",{class:"row"},dlPayload,dlKp26,shareBtn,againBtn,copyShaBtn,delBtn));
  $("detail").classList.add("open");
  dlPayload.onclick=async()=>{
    try{
      if(!ver.ok){toast("Seal broken - download refused: "+ver.failures.join("; "));return;}
      const restored=await restorePayload(opened);
      const type=m.exact_reconstruction?"application/octet-stream":mime;
      await saveToPhone(new Blob([restored.data],{type}),restored.name);
      if(restored.exactVerified)toast("Original restored exactly, SHA-256 verified ✓");
    }catch(e){toast("Restore refused: "+e.message);}};
  copyShaBtn.onclick=async()=>{try{await navigator.clipboard.writeText(m.original_sha256);toast("SHA-256 copied")}catch(e){toast(m.original_sha256)}};
  shareBtn.onclick=async()=>{
    let restored;
    try{if(!ver.ok)throw new Error("seal broken");restored=await restorePayload(opened);}
    catch(e){toast("Share refused: "+e.message);return;}
    const name=restored.name;
    if(window.KP26Android&&window.KP26Android.shareFile){
      const buf=restored.data;let bin="";
      for(let i=0;i<buf.length;i+=32768)bin+=String.fromCharCode.apply(null,buf.subarray(i,i+32768));
      toast(window.KP26Android.shareFile(name,mime,btoa(bin))?"Share sheet opened":"Share failed (sharing needs Android 10 or newer)");return;}
    try{await navigator.share({title:name,files:[new File([restored.data],name,{type:mime})]})}catch(e){toast("Share unavailable — use Download")}};
  againBtn.onclick=async()=>{
    const prev=packMode;packMode="max";toast("Trying max shrink again…");
    try{
      if(!ver.ok)throw new Error("seal broken");
      // Is the stored copy the original itself? Then a new pass is measured
      // against the original, like any first shrink.
      const fromOriginal=m.strategy==="stored-raw"&&m.exact_reconstruction===true;
      const f=new File([opened.payload],m.original_name.replace(/\.[^.]+$/,"")+"."+m.payload_ext,{type:mime});
      const{manifest:nm,payload:np}=await packFile(f);
      // A second pass over a copy that is not the original can only be
      // described honestly when it is perceptual: an "exact" one would have
      // to be undone twice, which a container cannot say.
      if(nm.payload_bytes<m.payload_bytes&&(fromOriginal||nm.exact_reconstruction===false)){
        // The new container is sealed again with these fields inside it, so
        // the file that is downloaded says the same as the library does.
        nm.original_name=m.original_name;nm.original_bytes=m.original_bytes;nm.original_sha256=m.original_sha256;
        nm.shrink_ratio=+(m.original_bytes/Math.max(1,nm.payload_bytes)).toFixed(2);
        if(!fromOriginal){
          nm.contract={level:"Level 2 — PERCEPTUAL",guarantee:"perceptual; shrunk again from an already shrunk copy, so its quality is measured against that copy, not against the original; hashes recorded"};
          nm.quality_note="quality_db compares this payload with the previous shrunk copy, not with the original";
        }
        nm.decision+=fromOriginal?" Shrink-again at Max from the stored original.":" Shrink-again at Max from previous payload.";
        nm.provenance={parent_payload_sha256:m.payload_sha256,parent_strategy:m.strategy,
          parent_quality_db:(typeof m.quality_db==="number"?m.quality_db:null),
          note:fromOriginal?"shrink-again from the stored original: original identity preserved"
            :"shrink-again chain: original identity preserved, parent payload recorded"};
        const nc=await sealContainer(nm,np);
        const no=await openKp26(nc);
        if(!no.verification.ok)throw new Error("the new seal did not verify");
        await dbDel(item.id);
        await saveItem(no.manifest,nc,no.payload);toast("Shrunk further: "+fmtBytes(m.payload_bytes)+" → "+fmtBytes(nm.payload_bytes));
        closeDetail();refresh();
      }else toast("Already at max shrink — kept as is ✓");
    }catch(e){toast("Shrink again failed: "+e.message)}
    packMode=prev;};
}

const pick=input=>e=>{const files=Array.from(e.target.files||[]);
  e.target.value="";   // so the same file can be picked again
  addFiles(files)};
$("addBtn").onclick=()=>$("fileInput").click();
$("openBtn").onclick=()=>$("kp26Input").click();
$("fileInput").onchange=pick();
$("kp26Input").onchange=pick();
$("search").oninput=e=>{query=e.target.value.toLowerCase();refresh()};
$("errOk").onclick=()=>{$("errBox").style.display="none"};
$("detail").addEventListener("click",e=>{if(e.target===$("detail"))closeDetail()});
addEventListener("keydown",e=>{if(e.key==="Escape"){
  if($("errBox").style.display==="block")$("errBox").style.display="none";
  else if($("detail").classList.contains("open"))closeDetail()}});
const drop=$("drop");
["dragover","dragenter"].forEach(ev=>drop.addEventListener(ev,e=>{
  e.preventDefault();drop.classList.add("over")}));
["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{
  e.preventDefault();drop.classList.remove("over")}));
window.openKp26FromNative=async(b64,name)=>{try{const bin=atob(b64);const u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);await addFiles([new File([u],name||"opened.kp26")])}catch(e){toast("Could not open: "+e.message)}};
drop.addEventListener("drop",e=>addFiles(e.dataTransfer.files));
$("modeExact").onclick=()=>setMode("exact");
$("modeSmart").onclick=()=>setMode("smart");
$("modeMax").onclick=()=>setMode("max");
setMode(packMode,true);
$("sortSel").onchange=e=>{sortMode=e.target.value;refresh()};
$("cancelBtn").onclick=()=>{cancelFlag=true;progress(null);toast("Cancelling…")};
$("selectBtn").onclick=()=>{selectMode=!selectMode;selected.clear();$("selectBtn").textContent=selectMode?"Done":"Select";refresh()};
$("bulkDel").onclick=async()=>{for(const id of selected)await dbDel(id);toast(selected.size+" removed");selected.clear();refresh()};
$("bulkDl").onclick=async()=>{let n=0;
  for(const v of views){if(!selected.has(v.item.id)||!(v.item.container instanceof Blob))continue;
    await saveToPhone(v.item.container,v.fileName+".kp26");n++;}
  toast(n+" .kp26 saved to Downloads/KP26")};
$("verifyBtn").onclick=async()=>{
  // Counts only: the reason for each item that needs a look is on its card
  // and in its detail view, so the message stays short however many there are.
  let full=0,sealOnly=0,refused=0,broken=0;
  for(const v of views){
    if(v.refused){refused++;continue}
    try{const o=await openKp26(v.item.container);
      if(!o.verification.ok)broken++;
      else if(o.verification.integrityFile)full++;else sealOnly++;
    }catch(e){broken++}
  }
  const bad=refused+broken;
  toast("Vault health: "+full+" of "+views.length+" fully verified (entry hashes + Merkle root) ✓"+
    (sealOnly?", "+sealOnly+" payload seal only (older containers)":"")+
    (bad?", "+(broken?broken+" BROKEN ✗":"")+(broken&&refused?" and ":"")+(refused?refused+" refused ✗":"")+
         ". Open an item to see why.":", none broken"));
  if(tapped&&navigator.vibrate)try{navigator.vibrate(bad?[80,40,80]:40)}catch(e){}};
refresh();

/* ---------- updates ----------
   Nothing updates by itself. The app asks the website it came from whether
   there is a newer version at most once a day, and when "Check for updates"
   is pressed. The question is a plain download of version.json: nothing
   about the person or the library is sent. A new version is downloaded next
   to the old one, every file is checked against its SHA-256, and only then
   does the app switch. If a file does not match, or the connection drops,
   the old version stays. sw.js is the other half of this.
   The list is not signed: the check catches a damaged or half-finished
   upload, not someone who controls the website itself. */
const META="kp26-shrink-meta",PREFIX="kp26-shrink-v-",DAY=864e5;
const FILE_RULE=/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/,VERSION_RULE=/^[0-9A-Za-z.+-]{1,64}$/;
const updates={
  supported:()=>"serviceWorker" in navigator&&"caches" in window&&
    !!(window.crypto&&crypto.subtle)&&/^https?:$/.test(location.protocol),
  async currentName(){const r=await(await caches.open(META)).match("current");return r?r.text():null},
  async installed(){
    try{const cur=await updates.currentName();if(!cur)return null;
      const r=await(await caches.open(PREFIX+cur)).match("version.json");
      return r?await r.json():{version:cur}}catch(e){return null}},
  // The text that is fingerprinted: every file name with its SHA-256, in order.
  listText:m=>Object.keys(m.files).sort().map(k=>k+" "+m.files[k]+"\n").join(""),
  async trusted(m){
    // A list is used only if it is well formed, names nothing but plain
    // files next to the app, and carries the right fingerprint of itself.
    if(m===null||typeof m!=="object"||typeof m.version!=="string"||!VERSION_RULE.test(m.version)||
       m.files===null||typeof m.files!=="object"||Array.isArray(m.files))return false;
    const names=Object.keys(m.files);
    if(names.length<1||names.length>64||!names.includes("index.html"))return false;
    for(const k of names)
      if(!FILE_RULE.test(k)||typeof m.files[k]!=="string"||!SHA_RULE.test(m.files[k]))return false;
    return (await sha256hex(new TextEncoder().encode(updates.listText(m))))===m.digest;
  },
  // Ask the website for its newest version.
  // Returns {state:"none"|"available"|"offline"|"unsupported"|"refused"}.
  async check(){
    if(!updates.supported())return{state:"unsupported"};
    const have=await updates.installed();
    // No saved copy and no worker in charge yet: the first copy is still
    // being saved. (No saved copy under a running worker means the browser
    // dropped it; then the version on the website is offered like an update.)
    if(!have&&!navigator.serviceWorker.controller)return{state:"unsupported"};
    let m;
    try{const r=await fetch("version.json?fresh="+Date.now(),{cache:"no-store"});
      if(!r.ok)throw new Error(r.status);m=await r.json();}
    catch(e){return{state:"offline",installed:have}}
    if(have&&m&&m.version===have.version)return{state:"none",installed:have};
    return (await updates.trusted(m))?{state:"available",manifest:m,installed:have}
                                     :{state:"refused",installed:have};
  },
  // Download, check and switch. The old version is untouched until the end.
  async apply(m,onProgress){
    if(!(await updates.trusted(m)))return{ok:false,why:"the update list is damaged"};
    const tmpName=PREFIX+"next-"+m.version;
    for(const k of await caches.keys())if(k.startsWith(PREFIX+"next-"))await caches.delete(k);
    const next=await caches.open(tmpName),names=Object.keys(m.files);let done=0;
    try{
      for(const name of names){
        const r=await fetch(name+"?fresh="+encodeURIComponent(m.version),{cache:"no-store"});
        if(!r.ok)throw new Error("a file could not be downloaded: "+name);
        const buf=await r.arrayBuffer();
        if((await sha256hex(buf))!==m.files[name])
          throw new Error("a file did not match its SHA-256: "+name);
        const headers={"Content-Type":r.headers.get("Content-Type")||"application/octet-stream"};
        await next.put(name,new Response(buf,{headers}));
        if(name==="index.html")await next.put("./",new Response(buf,{headers}));
        if(onProgress)onProgress(++done,names.length);
      }
      await next.put("version.json",new Response(JSON.stringify(m),
        {headers:{"Content-Type":"application/json"}}));
      // Switch: copy into the final place, then move the "current" note;
      // only after that remove the old version, and any copy that an
      // earlier, interrupted switch may have left behind.
      const fin=await caches.open(PREFIX+m.version);
      for(const req of await next.keys())await fin.put(req,await next.match(req));
      await(await caches.open(META)).put("current",new Response(m.version));
      for(const k of await caches.keys())
        if(k.startsWith(PREFIX)&&k!==PREFIX+m.version)await caches.delete(k);
      return{ok:true};
    }catch(e){await caches.delete(tmpName);return{ok:false,why:String(e.message||e)}}
  }
};
let pendingUpdate=null;
async function showVersion(){
  const have=updates.supported()?await updates.installed():null;
  for(const node of document.querySelectorAll(".ver"))node.textContent="v"+APP_VERSION;
  $("verLine").textContent=APP_VERSION+(have&&have.version?" (build "+have.version+
    (have.built?", "+have.built:"")+"; every file checked against its SHA-256 when it was saved on this device)":"");
  $("updateHow").textContent=updates.supported()
    ?"nothing updates by itself. The app asks this website for a newer version at most once a day and when you press the button below, and you decide when to install it. Every file of a new version is checked against its SHA-256 before the switch."
    :"this copy does not update itself. To get a newer version, install a newer app file or open the website.";
  $("checkUpdateBtn").hidden=!updates.supported();
}
async function checkForUpdate(manual){
  if(!updates.supported())return;
  const say=text=>{$("updateStatus").textContent=text;if(manual)toast(text)};
  if(manual)$("updateStatus").textContent="Checking…";
  const r=await updates.check();
  if(r.state!=="offline"&&r.state!=="unsupported")prefs.set("kp26-update-checked",String(Date.now()));
  if(r.state==="none")say("You have the newest version.");
  else if(r.state==="offline")say(manual?"The website could not be reached. Try again when you are online.":"");
  else if(r.state==="unsupported")say(manual?"The app is still being saved on this device. Try again in a moment.":"");
  else if(r.state==="refused")say("A different version is on the website, but its file list is damaged, so it is not offered. Nothing was changed.");
  else{
    pendingUpdate=r.manifest;
    const notes=Array.isArray(r.manifest.notes)?r.manifest.notes.filter(n=>typeof n==="string").slice(0,3):[];
    $("updateText").textContent="Version "+r.manifest.version+" is ready to download."+
      (notes.length?" New: "+notes.join(" "):"");
    $("updateBtn").disabled=false;$("updateBar").hidden=false;
    say("A newer version is ready: "+r.manifest.version+".");
  }
}
$("updateLater").onclick=()=>{$("updateBar").hidden=true};
$("updateBtn").onclick=async()=>{
  const m=pendingUpdate;if(!m)return;
  $("updateBtn").disabled=true;
  const r=await updates.apply(m,(done,total)=>{
    $("updateText").textContent="Downloading and checking file "+done+" of "+total+"…"});
  if(r.ok){$("updateText").textContent="Updated. Restarting…";location.reload();}
  else{$("updateBtn").disabled=false;
    $("updateText").textContent="Update refused, the version you have stays: "+r.why+".";}
};
$("checkUpdateBtn").onclick=()=>checkForUpdate(true);
if(updates.supported()){
  navigator.serviceWorker.register("sw.js").catch(()=>{});
  // The worker saves the app on the first visit; show the build once it has.
  navigator.serviceWorker.ready.then(()=>setTimeout(showVersion,1500)).catch(()=>{});
  if(Date.now()-(+prefs.get("kp26-update-checked")||0)>=DAY)
    setTimeout(()=>checkForUpdate(false).catch(()=>{}),3000);
}
showVersion();

async function runDiagnostics(){
  const lines=["KP26 Shrink OS v"+APP_VERSION+" self-test"];
  const b=window.KP26Android;
  lines.push("native bridge present: "+!!b);
  if(b){
    lines.push("bridge methods: "+["saveFile","shareFile","beginShrink","appendChunk","finishShrink","readResultChunk","cleanupShrink","bridgeInfo"].map(m=>m+"="+(typeof b[m])).join(" "));
    try{lines.push("bridgeInfo: "+(b.bridgeInfo?b.bridgeInfo():"missing"))}catch(e){lines.push("bridgeInfo error: "+e.message)}
  }
  lines.push("download bridge: "+!!(b&&b.saveFile));
  lines.push("native shrink available: "+!!(b&&b.beginShrink&&b.finishShrink));
  lines.push("MediaRecorder (browser recode): "+!!window.MediaRecorder);
  lines.push("CompressionStream (gzip): "+!!window.CompressionStream);
  lines.push("WebCrypto SHA-256: "+!!(crypto&&crypto.subtle));
  lines.push("IndexedDB: "+!!window.indexedDB);
  try{
    if(navigator.storage&&navigator.storage.persisted)
      lines.push("storage persisted: "+await navigator.storage.persisted());
    if(navigator.storage&&navigator.storage.estimate){
      const e=await navigator.storage.estimate();
      lines.push("storage usage/quota MB: "+Math.round((e.usage||0)/1048576)+"/"+Math.round((e.quota||0)/1048576));
    }
  }catch(e){lines.push("storage check error: "+e.message)}
  lines.push("update system: "+(updates.supported()?"on (you press Update)":"off in this copy"));
  lines.push("mode: "+packMode);
  lines.push("last shrink error: "+(lastShrinkError||"none"));
  try{lines.push("bridge echo roundtrip: "+(b&&b.echo?b.echo("kp26-test-26"):"missing"))}catch(e){lines.push("echo error: "+e.message)}
  lines.push("progress element present: "+!!document.getElementById("progress"));
  lines.push("mode buttons wired: exact/smart/max present="+!!($("modeExact")&&$("modeSmart")&&$("modeMax")));
  const el=document.getElementById("diagnostics");
  if(el)el.textContent=lines.join("\n");
  return lines;
}
const _diagBtn=document.getElementById("diagBtn");
if(_diagBtn)_diagBtn.onclick=runDiagnostics;
runDiagnostics().catch(()=>{});
