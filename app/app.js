/* KP26 Shrink OS: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
   Author: KEYUR SHAILESHKUMAR PATEL
   ORCID: https://orcid.org/0009-0008-5261-043X
   Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
   Conducted independently; not an official Brunel University London project.
   SPDX-License-Identifier: AGPL-3.0-only

   The app is this file, app.css and index.html, and two files that undo the
   compressors a browser does not know: unpack.js and brotli-words.js. The page
   carries a content security policy that allows scripts and styles from these
   files only, so there is no script and no style inside index.html itself. */
"use strict";
const APP_VERSION="1.3.0";
// Phones with Android 8 and 9 can have a browser part from before 2019, which
// cannot read a file this way yet.
if(!Blob.prototype.arrayBuffer)
  Blob.prototype.arrayBuffer=function(){return new Response(this).arrayBuffer()};
/* ---------- tiny ZIP (stored) writer/reader + CRC32 ---------- */
const CRC_TABLE=(()=>{const t=new Int32Array(256);for(let n=0;n<256;n++){let c=n;
for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c}return t})();
function crc32(bytes){let c=-1;for(let i=0;i<bytes.length;i++)
c=CRC_TABLE[(c^bytes[i])&0xFF]^(c>>>8);return (c^-1)>>>0}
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
const MAX_ENTRIES=10000;   // same limit as the Python tools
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
/* A .kp26 file is a ZIP archive, and a ZIP archive can be read from its
   front (entry after entry) or from its back (the list at the end). A file
   can be built so that the two ways find different entries. A container
   therefore has ONE layout (docs/CONTAINER_SPEC.md, "Layout"):

     entry, entry, ...   from the first byte, each stored as it is
     the list            exactly those entries, in the same order
     the end record      22 bytes, and the file ends with it

   and nothing before, between or after these parts. zipRead checks all of it
   before anything in the file is believed, so this app and the Python tools
   can never be shown two different contents by one file. */
const ENTRY_NAME=/^[A-Za-z0-9._-]+(\/[A-Za-z0-9._-]+)*$/;
async function zipRead(blob){
  if(blob.size>=4*1024**3)throw new Error("this file is 4 GiB or larger; a container is smaller");
  const buf=new Uint8Array(await blob.arrayBuffer());
  const dv=new DataView(buf.buffer,buf.byteOffset,buf.byteLength);
  const no=why=>{throw new Error("not laid out as a .kp26 container: "+why)};
  const out=Object.create(null);  // no inherited names: "__proto__" is just a name
  const found=[];let i=0;
  while(i+4<=buf.length&&dv.getUint32(i,true)===0x04034b50){
    if(i+30>buf.length)throw new Error("truncated container");
    if(found.length>=MAX_ENTRIES)throw new Error("hostile archive: too many entries");
    const flags=dv.getUint16(i+6,true),method=dv.getUint16(i+8,true);
    const crc=dv.getUint32(i+14,true),packed=dv.getUint32(i+18,true);
    const size=dv.getUint32(i+22,true);
    const nameLen=dv.getUint16(i+26,true),extraLen=dv.getUint16(i+28,true);
    const start=i+30+nameLen;
    if(start>buf.length)throw new Error("truncated container");
    let name="";
    for(let k=i+30;k<start;k++){
      if(buf[k]<32||buf[k]>126)no("an entry name has characters outside plain ASCII");
      name+=String.fromCharCode(buf[k]);
    }
    const parts=name.split("/");
    if(name.startsWith("/")||name.includes("\\")||parts.includes(".."))
      throw new Error("hostile archive: path traversal "+name);
    if(!name||name.length>255||!ENTRY_NAME.test(name)||parts.includes("."))
      no("the entry name "+JSON.stringify(name)+" is not allowed");
    if(method!==0||packed!==size)
      no("entry "+name+" is compressed; entries are stored as they are");
    if(flags!==0||extraLen!==0)
      no("entry "+name+" uses a ZIP feature a container does not have");
    if(name in out)throw new Error("hostile archive: duplicate entry "+name);
    if(start+size>buf.length)throw new Error("truncated container");
    const data=buf.slice(start,start+size);
    if(crc32(data)!==crc)no("entry "+name+" does not match its CRC-32");
    out[name]=data;found.push({name,at:i,nameLen});
    i=start+size;
  }
  if(!found.length)throw new Error("not a .kp26 container");
  const listAt=i;
  for(const e of found){
    if(i+46+e.nameLen>buf.length||dv.getUint32(i,true)!==0x02014b50)
      no("the list of entries does not follow the last entry, or is shorter than the entries themselves");
    // The 24 bytes from "version needed" to "length of the name" come in the
    // same order in front of an entry (from byte 4) and in the list (from 6).
    let same=dv.getUint16(i+30,true)===0&&dv.getUint16(i+32,true)===0&&
      dv.getUint16(i+34,true)===0&&dv.getUint32(i+42,true)===e.at;
    for(let k=0;k<24&&same;k++)same=buf[i+6+k]===buf[e.at+4+k];
    for(let k=0;k<e.nameLen&&same;k++)same=buf[i+46+k]===buf[e.at+30+k];
    if(!same)no("the list of entries says something else about "+e.name+" than the entry itself");
    if(((dv.getUint32(i+38,true)>>>16)&0o170000)===0o120000)
      throw new Error("hostile archive: symlink entry "+e.name);
    i+=46+e.nameLen;
  }
  if(i+22!==buf.length||dv.getUint32(i,true)!==0x06054b50)
    no("the end record does not follow the list of entries, or something follows it");
  if(dv.getUint16(i+4,true)!==0||dv.getUint16(i+6,true)!==0||dv.getUint16(i+20,true)!==0||
     dv.getUint16(i+8,true)!==found.length||dv.getUint16(i+10,true)!==found.length||
     dv.getUint32(i+12,true)!==i-listAt||dv.getUint32(i+16,true)!==listAt)
    no("the end record does not describe this file");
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
// Strategies whose payload is the original file itself, stored or packed as
// bytes: the same list as BYTE_STRATEGIES in kp26shrink.py.
const BYTE_STRATEGY=/^(?:stored-raw|zstd-19|xz-9|lzma-9|bz2-9|brotli-11|gzip.*)$/;
const isBundle=m=>m!==null&&typeof m==="object"&&typeof m.format==="string"&&
  /^kp26shrink-bundle\/[0-9]{1,3}$/.test(m.format);
// The files a manifest speaks of: one, or every file of a bundle.
const filesOf=m=>isBundle(m)?m.items.map(it=>({...it,format:"kp26shrink/2"})):[m];
const payloadEntry=m=>m.payload===undefined||m.payload===null?"payload."+m.payload_ext:m.payload;
// The original file itself comes back. An engine up to 0.5.2 also wrote
// exact_reconstruction for a picture, sound or video it had encoded again.
const givesOriginal=m=>m.exact_reconstruction===true&&typeof m.strategy==="string"&&BYTE_STRATEGY.test(m.strategy);
const isRecipe=m=>m.kind==="recipe";
const sameContentOnly=m=>!givesOriginal(m)&&!isRecipe(m)&&(m.canonical_exact===true||m.exact_reconstruction===true);
function checkManifest(m){
  // Returns the manifest when every field the app reads has the right
  // type. Throws "manifest refused: ..." otherwise.
  const no=why=>{throw new Error("manifest refused: "+why)};
  const isObject=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
  const absent=v=>v===undefined||v===null;
  if(!isObject(m))no("it is not a JSON object");
  if(typeof m.format!=="string")no("format is missing");
  if(isBundle(m)){
    // One container with several files. Each file in it has to pass the very
    // same rules as a file on its own.
    if(!Array.isArray(m.items)||m.items.length<1||m.items.length>MAX_ENTRIES)
      no("a bundle needs a list of 1 to "+MAX_ENTRIES+" files");
    const used=new Set();
    m.items.forEach((it,i)=>{
      if(!isObject(it))no("file "+(i+1)+" of the bundle is not a JSON object");
      try{checkManifest({...it,format:"kp26shrink/2"})}
      catch(e){no("file "+(i+1)+" of the bundle: "+e.message.replace(/^manifest refused: /,""))}
      const at=payloadEntry(it);
      if(typeof at!=="string"||at.length>255||!ENTRY_NAME.test(at)||used.has(at))
        no("file "+(i+1)+" of the bundle has no payload of its own");
      used.add(at);
    });
    return m;
  }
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
  // Since engine 0.5.3: "exact" is said only of the same file. A picture,
  // sound or video that was encoded again says so with canonical_form, and
  // canonical_exact tells whether its pixels or samples are still the same.
  for(const k of ["canonical_exact","fallback_to_exact"])
    if(!absent(m[k])&&typeof m[k]!=="boolean")no(k+" must be true or false");
  if(!absent(m.canonical_form)){
    if(!isObject(m.canonical_form))no("canonical_form must be an object");
    if(m.exact_reconstruction===true)
      no("it promises the original file itself, but its payload was encoded again");
  }
  if(m.canonical_exact===true&&absent(m.canonical_form))
    no("canonical_exact needs canonical_form");
  if(BYTE_STRATEGY.test(typeof m.strategy==="string"?m.strategy:"")&&!absent(m.canonical_form))
    no("canonical_form describes a payload that was encoded again; this payload is the file itself");
  if(!absent(m.reductions)&&!(Array.isArray(m.reductions)&&m.reductions.length<=64&&
      m.reductions.every(r=>typeof r==="string"&&r.length<=400)))
    no("reductions must be a short list of short texts");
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
  const bundle=!refused&&isBundle(m),files=refused?[]:filesOf(m);
  const total=k=>files.reduce((a,f)=>a+size(f[k]),0);
  const orig=bundle?total("original_bytes"):size(m.original_bytes),
    pay=bundle?total("payload_bytes"):size(m.payload_bytes),kind=bundle?"bundle":text(m.kind,32);
  const stored=it.container&&typeof it.container==="object"?size(it.container.size):0;
  return{item:it,refused,
    bundle,files,
    name:bundle?(plainName(it.label)?it.label:"Bundle of "+files.length+" files"):text(m.original_name,255)||"(no name)",
    fileName:bundle?(plainName(it.label)?it.label:"bundle"):plainName(m.original_name)?m.original_name:"item",
    kind,group:["image","video","audio"].includes(kind)?kind:"file",
    orig,pay,stored:stored||pay,
    ratio:typeof m.shrink_ratio==="number"&&Number.isFinite(m.shrink_ratio)&&m.shrink_ratio>=0
      ?m.shrink_ratio:(pay?+(orig/pay).toFixed(2):0),
    exact:files.length>0&&files.every(givesOriginal),
    recipe:files.length===1&&isRecipe(m),
    // the same pixels or samples as the original, in a file that is a new one
    sameContent:files.length===1&&sameContentOnly(m),
    mode:text(m.mode,32),
    sha:bundle?files.map(f=>f.original_sha256).join(" "):typeof m.original_sha256==="string"?m.original_sha256:"",
    payloadSha:bundle?files.map(f=>f.payload_sha256).join(" "):typeof m.payload_sha256==="string"?m.payload_sha256:"",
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
  if(/\.(mp3|wav|opus|flac|m4a|aac|ogg|oga|amr|awb|wma|aiff|aif|caf)$/i.test(name))return"audio";
  return"file";
}
let lastShrinkError="";
function isAnimated(b){
  // True for a GIF with more than one picture, an animated PNG, an animated
  // WebP and an AVIF sequence. The app shrinks a picture by drawing it once,
  // so of an animation it would keep the first frame only.
  const n=b.length,is=(at,word)=>{for(let i=0;i<word.length;i++)
    if(b[at+i]!==word.charCodeAt(i))return false;return true};
  if(n>=13&&(is(0,"GIF87a")||is(0,"GIF89a"))){
    let at=13,pictures=0;                    // header and screen description
    if(b[10]&0x80)at+=3*(1<<((b[10]&7)+1)); // colours for the whole file
    const skipBlocks=()=>{while(at<n&&b[at]!==0)at+=b[at]+1;at++};
    while(at<n){
      if(b[at]===0x21){at+=2;skipBlocks()}  // an extension
      else if(b[at]===0x2C){                // a picture
        if(++pictures>1)return true;
        if(at+10>n)return false;
        const packed=b[at+9];at+=10;
        if(packed&0x80)at+=3*(1<<((packed&7)+1));
        at++;skipBlocks();
      }else return false;                   // the end mark, or not a GIF block
    }
    return false;
  }
  if(n>=8&&b[0]===0x89&&is(1,"PNG")){
    for(let at=8;at+8<=n;){                 // chunks: length, name, data, check
      if(is(at+4,"acTL"))return true;       // the mark of an animated PNG
      if(is(at+4,"IDAT"))return false;      // it stands before the picture data
      at+=12+(((b[at]<<24)|(b[at+1]<<16)|(b[at+2]<<8)|b[at+3])>>>0);
    }
    return false;
  }
  if(n>=21&&is(0,"RIFF")&&is(8,"WEBP")&&is(12,"VP8X"))return (b[20]&0x02)!==0;
  if(n>=12&&is(4,"ftyp")&&is(8,"avis"))return true;
  return false;
}
function ownColourProfile(b){
  // Does the picture carry a colour profile of its own? true or false for a
  // JPEG, PNG, WebP or GIF picture, null where the app cannot tell. A browser
  // draws a picture into sRGB before the shrunk copy is written: a profile is
  // applied to the colours and then left behind, which the copy declares.
  const n=b.length,is=(at,word)=>{for(let i=0;i<word.length;i++)
    if(b[at+i]!==word.charCodeAt(i))return false;return true};
  if(n>=4&&b[0]===0xFF&&b[1]===0xD8){        // JPEG: the parts before the picture data
    for(let at=2;at+4<=n;){
      if(b[at]!==0xFF)return null;
      const mark=b[at+1];
      if(mark===0xFF){at++;continue}         // a fill byte
      if(mark===0xDA||mark===0xD9)return false;
      if(mark===0x01||(mark>=0xD0&&mark<=0xD7)){at+=2;continue}
      const len=(b[at+2]<<8)|b[at+3];
      if(len<2)return null;
      if(mark===0xE2&&is(at+4,"ICC_PROFILE\0"))return true;
      at+=2+len;
    }
    return null;
  }
  if(n>=8&&b[0]===0x89&&is(1,"PNG")){
    for(let at=8;at+8<=n;){
      if(is(at+4,"iCCP")||is(at+4,"cICP"))return true;
      if(is(at+4,"IDAT"))return false;
      at+=12+(((b[at]<<24)|(b[at+1]<<16)|(b[at+2]<<8)|b[at+3])>>>0);
    }
    return null;
  }
  if(n>=16&&is(0,"RIFF")&&is(8,"WEBP"))
    return is(12,"VP8X")?(n>=21?(b[20]&0x20)!==0:null):false;
  if(n>=6&&(is(0,"GIF87a")||is(0,"GIF89a")))return false;
  return null;
}
function webmFacts(b){
  // What a WebM or Matroska file says in its headers: the number of channels
  // of its first sound track (0 when it has none) and whether it states its
  // own length. The app reads this from a video it has just recorded, to say
  // exactly what the recording keeps; nothing else depends on it. A file that
  // cannot be read this way gives nulls.
  const facts={channels:null,length:null},n=Math.min(b.length,8<<20);
  const number=(at,keepMark)=>{              // a number of 1 to 8 bytes: [value, bytes, "size not known"]
    if(at>=n||!b[at])return null;
    let len=1;while(!(b[at]&(0x80>>(len-1))))len++;
    if(at+len>n)return null;
    const rest=0xFF>>len;
    let value=keepMark?b[at]:b[at]&rest,open=(b[at]&rest)===rest;
    for(let i=1;i<len;i++){value=value*256+b[at+i];if(b[at+i]!==0xFF)open=false}
    return[value,len,open];
  };
  const SEGMENT=0x18538067,INFO=0x1549A966,LENGTH=0x4489,TRACKS=0x1654AE6B,
    TRACK=0xAE,SOUND=0xE1,CHANNELS=0x9F,CLUSTER=0x1F43B675;
  let steps=0,soundTracks=0,sawTracks=false,done=false;
  const walk=(at,end,inside)=>{
    while(at<end&&!done&&++steps<20000){
      const id=number(at,true);if(!id||id[1]>4){done=true;return}
      const size=number(at+id[1],false);if(!size){done=true;return}
      at+=id[1]+size[1];
      const stop=size[2]?end:Math.min(end,at+size[0]);
      const what=id[0];
      if(inside===SEGMENT&&what===CLUSTER){done=true;return}   // the headers are over
      if((inside===0&&what===SEGMENT)||(inside===SEGMENT&&(what===INFO||what===TRACKS))||
         (inside===TRACKS&&what===TRACK)||(inside===TRACK&&what===SOUND)){
        if(what===INFO&&facts.length===null)facts.length=false;
        if(what===TRACKS)sawTracks=true;
        if(what===SOUND&&++soundTracks===1)facts.channels=1;   // one channel unless it says more
        walk(at,stop,what);
      }else if(size[2]){done=true;return}                      // no size: it cannot be stepped over
      else if(inside===INFO&&what===LENGTH)facts.length=true;
      else if(inside===SOUND&&what===CHANNELS&&soundTracks===1&&stop-at>=1&&stop-at<=4){
        let count=0;for(let i=at;i<stop;i++)count=count*256+b[i];
        facts.channels=count;
      }
      at=stop;
    }
  };
  if(n>=4&&b[0]===0x1A&&b[1]===0x45&&b[2]===0xDF&&b[3]===0xA3)walk(0,n,0);
  if(sawTracks&&!soundTracks)facts.channels=0;
  return facts;
}
function recordedVideoReductions(v){
  // What a video that the browser played and recorded again does not carry,
  // in plain sentences. `v.facts` is what the recorded file itself says.
  const list=["the video is played and recorded again; its quality is not measured in the app",
    "the picture is "+v.width+" x "+v.height+" pixels (the original is "+v.originalWidth+" x "+
    v.originalHeight+"), at up to 30 frames a second"];
  const kept=v.facts?v.facts.channels:null,had=v.soundChannels||null;
  if(!v.canHandOver)
    list.push("sound is not carried: this browser cannot pass the sound of a video on to the app");
  else if(!v.soundTracks)
    list.push("no sound is recorded: this browser found no sound track in the video");
  else if(kept===0)
    list.push("sound is not carried: the recorder wrote no sound track");
  else if(kept&&had&&kept<had)
    list.push("the sound is recorded again with a lossy codec, as "+kept+" channel"+(kept===1?"":"s")+
      " where the original has "+had+": the channels are mixed down");
  else if(!kept&&had>2)
    list.push("the sound is recorded again with a lossy codec; the original has "+had+
      " channels, and the app could not read how many the recording keeps");
  else list.push("the sound is recorded again with a lossy codec");
  if(v.facts&&v.facts.length===false)
    list.push("the recorded file does not state how long it is: a player may show no length for it");
  list.push("other tracks and tags are not carried");
  return list;
}
function addSummary(added,keptExact,notAdded,cancelled){
  // One message for a whole run of files: how many went in, and in words
  // what was kept exact against the asked mode and what did not go in.
  const said=[];
  if(added)said.push(added+" item(s) sealed into your library ✓");
  const tell=(list,many)=>{if(list.length===1)said.push(list[0]);
    else if(list.length>1)said.push(list.length+" "+many+"; the first: "+list[0])};
  tell(keptExact,"pictures were kept exact");
  tell(notAdded,"files were not added");
  if(cancelled)said.push("Cancelled: the files after that were not added");
  return said.join(" · ");
}
function pixelQualityDb(a,b){
  // a and b: the RGBA bytes of two pictures of the same size. Colour is
  // compared the way it is seen (each pixel weighted by how solid it is),
  // and the transparency itself is compared too. The lower number counts,
  // so a picture cannot pass on its colours when its transparency is gone.
  // For a picture without transparency this is the plain PSNR over R, G and
  // B, as before 1.1.2. 99 stands for "no difference".
  let colour=0,clear=0;const n=a.length/4;
  for(let i=0;i<a.length;i+=4){
    const wa=a[i+3]/255,wb=b[i+3]/255;
    for(let ch=0;ch<3;ch++){const d=a[i+ch]*wa-b[i+ch]*wb;colour+=d*d}
    const d=a[i+3]-b[i+3];clear+=d*d;
  }
  const db=mse=>mse===0?99:10*Math.log10(255*255/mse);
  return +Math.min(db(colour/Math.max(1,3*n)),db(clear/Math.max(1,n))).toFixed(2);
}
async function imagePsnrDb(originalBmp, candidateBlob, width, height){
  // Quality of the candidate against the original, both drawn at the SAME
  // dimensions (the candidate's output size). Returns dB (99 = identical
  // pixels at this size) or null if it cannot be measured.
  try{
    const candBmp=await createImageBitmap(candidateBlob);
    const mk=()=>{const c=document.createElement("canvas");
      c.width=width;c.height=height;return c;};
    const ca=mk(),cb=mk();
    ca.getContext("2d").drawImage(originalBmp,0,0,width,height);
    cb.getContext("2d").drawImage(candBmp,0,0,width,height);
    return pixelQualityDb(ca.getContext("2d").getImageData(0,0,width,height).data,
                          cb.getContext("2d").getImageData(0,0,width,height).data);
  }catch(e){return null;}
}
async function shrinkImage(file,bytes){
  // Quality gate: Smart >= 30 dB, Max >= 24 dB measured PSNR vs the
  // original at output dimensions. Candidates failing the gate are
  // rejected (recorded in the decision), never silently accepted;
  // if none pass, return null and the file is held exact, declared.
  const floorDb=packMode==="max"?24:30;
  try{
    if(isAnimated(bytes)){
      lastShrinkError="the picture is an animation; a shrunk copy would keep only its first frame";
      return null;}
    const bmp=await createImageBitmap(file);
    const maxEdge=(window.KP26_ADVANCED&&KP26_ADVANCED.active)?Math.max(KP26_ADVANCED.width,KP26_ADVANCED.height):packMode==="max"?1280:1920;
    const scale=Math.min(1,maxEdge/Math.max(bmp.width,bmp.height));
    const canvas=document.createElement("canvas");
    canvas.width=Math.max(1,Math.round(bmp.width*scale));
    canvas.height=Math.max(1,Math.round(bmp.height*scale));
    canvas.getContext("2d").drawImage(bmp,0,0,canvas.width,canvas.height);
    const qualities=(window.KP26_ADVANCED&&KP26_ADVANCED.active)?[KP26_ADVANCED.quality/100,Math.max(0.1,KP26_ADVANCED.quality/100-0.14)]:packMode==="max"?[0.68,0.5,0.38]:[0.82,0.68];
    let best=null,written=0,reached=0;const trials=[];
    for(const q of qualities){
      const blob=await new Promise(r=>canvas.toBlob(r,"image/webp",q));
      // A browser that cannot write WebP hands back a PNG instead. That is
      // not the candidate that was asked for, and it is not stored as one.
      if(!blob||blob.type!=="image/webp")continue;
      written++;
      const psnr=await imagePsnrDb(bmp,blob,canvas.width,canvas.height);
      trials.push({q,bytes:blob.size,psnr_db:psnr});
      const passes=psnr!==null&&psnr>=floorDb;
      if(passes)reached++;
      if(passes&&blob.size<file.size&&(!best||blob.size<best.blob.size))
        best={blob,q,psnr};
    }
    // What the shrunk copy does not carry. Tags are lost with every picture
    // that a browser draws and writes again; the profile and the size depend
    // on the picture.
    const reductions=["tags such as camera data, date and place are not carried"];
    const profile=ownColourProfile(bytes);
    if(profile!==false)reductions.push((profile
      ?"the picture's own colour profile is not carried"
      :"a colour profile of the picture's own, if it has one, is not carried")+
      ": the colours are converted to sRGB, the standard colour space of the web, and colours that sRGB cannot hold are lost");
    if(canvas.width!==bmp.width||canvas.height!==bmp.height)
      reductions.push("the picture is made smaller: "+canvas.width+" x "+canvas.height+
        " pixels instead of "+bmp.width+" x "+bmp.height);
    if(best)return{data:new Uint8Array(await best.blob.arrayBuffer()),ext:"webp",
      strategy:"webp-q"+Math.round(best.q*100)+"-trial"+qualities.length+" ("+packMode+")",
      exact:false,quality_db:best.psnr,quality_floor_db:floorDb,
      quality_measured:true,quality_trials:trials,reductions,
      output_width:canvas.width,output_height:canvas.height};
    lastShrinkError=!written?"this browser cannot write WebP pictures"
      :reached?"no WebP candidate that reached "+floorDb+" dB was smaller than the file itself"
      :"image quality gate: no WebP candidate reached "+floorDb+
      " dB PSNR (trials: "+trials.map(x=>"q"+x.q+"="+(x.psnr_db===null?"unmeasured":x.psnr_db+"dB")).join(", ")+")";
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
          strategy:"native-mediacodec-avc-"+ratio+"pct (720p max)",exact:false,quality_db:null,quality_measured:false,quality_note:"video PSNR not measured in-app; perceptual transcode declared, not quality-gated",
          reductions:["the video is encoded again; its quality is not measured in the app",
            "the longer side of the picture is at most 1,280 pixels",
            "one video track and one sound track are kept, the sound as it is; other tracks and tags are not carried"]};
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
    // The address carries a video type or none. So it is never a page of
    // text or HTML, whatever type the picked file claims to have.
    const type=/^video\/[\w.+-]+$/.test(file.type||"")?file.type:"";
    const url=URL.createObjectURL(new Blob([file],{type}));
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
        // The sound comes from the playing video. A browser that cannot hand
        // it over records the picture alone, and the copy says so.
        let soundTracks=0,firstSound=null,canHandOver=false;
        try{const vs=video.captureStream?video.captureStream():null;
          if(vs){canHandOver=true;vs.getAudioTracks().forEach(t=>{stream.addTrack(t);
            if(!soundTracks++)firstSound=t})}}catch(e){}
        // How many channels the sound of the original has: the browser knows
        // it only once the video plays, so it is asked on the way and at the end.
        let soundChannels=null;
        const askChannels=()=>{try{const c=firstSound&&firstSound.getSettings().channelCount;
          if(c>0&&(soundChannels===null||c>soundChannels))soundChannels=c}catch(e){}};
        if(!window.MediaRecorder){lastShrinkError="this browser cannot record video (no MediaRecorder)";resolve(null);return;}
        const candidates=['video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm','video/mp4'];
        const mime=candidates.find(c=>MediaRecorder.isTypeSupported(c));
        if(!mime){lastShrinkError="this browser has no video encoder the app can use";resolve(null);return;}
        const targetBps=Math.max(400000,Math.min(2500000,
          Math.floor(file.size*8/Math.max(1,video.duration)*(packMode==='max'?0.18:0.35))));
        const rec=new MediaRecorder(stream,{mimeType:mime,
          videoBitsPerSecond:targetBps,audioBitsPerSecond:(window.KP26_ADVANCED&&KP26_ADVANCED.active?KP26_ADVANCED.abit*1000:96000)});
        const chunks=[];rec.ondataavailable=e=>chunks.push(e.data);
        rec.onstop=async()=>{
          askChannels();
          URL.revokeObjectURL(url);
          const blob=new Blob(chunks,{type:'video/webm'});
          if(blob.size>0&&blob.size<file.size){
            const data=new Uint8Array(await blob.arrayBuffer());
            resolve({data,ext:mime.includes('mp4')?'mp4':'webm',
              strategy:'browser-recode-'+Math.round(targetBps/1000)+'kbps',exact:false,quality_db:null,quality_measured:false,quality_note:'video PSNR not measured in-app; perceptual recode declared, not quality-gated',
              reductions:recordedVideoReductions({width:canvas.width,height:canvas.height,
                originalWidth:video.videoWidth,originalHeight:video.videoHeight,
                soundTracks,soundChannels,canHandOver,facts:webmFacts(data)})});
          }else{lastShrinkError=blob.size>0?"the browser's re-encode was not smaller than the original":"the browser's re-encode produced nothing";resolve(null);}
        };
        const draw=()=>{if(video.ended||video.paused){if(rec.state!=='inactive')rec.stop();return;}
          if(soundChannels===null)askChannels();
          ctx.drawImage(video,0,0,canvas.width,canvas.height);
          progress(Math.min(99,Math.round(video.currentTime/video.duration*100)),
            'Shrinking video '+Math.round(video.currentTime)+'s / '+
            Math.round(video.duration)+'s');
          requestAnimationFrame(draw);};
        // Start both tracks from the same zero: rewind, paint frame 0
        // into the canvas before recording, then play and draw.
        if(video.currentTime>0)await new Promise(r=>{video.onseeked=()=>r();video.currentTime=0;});
        ctx.drawImage(video,0,0,canvas.width,canvas.height);
        rec.start(500);
        await video.play();
        draw();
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
  let sealOk=true;
  for(const f of filesOf(manifest)){
    const payloadName=payloadEntry(f),payload=entries[payloadName];
    if(!payload||(await sha256hex(payload))!==f.payload_sha256){
      sealOk=false;failures.push("payload seal broken: "+payloadName)}
  }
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
// Audio recode for Smart/Max. Exact mode never reaches here: it stays
// bit-for-bit gzip. Smart keeps stereo up to 96 kbit/s AAC; Max is
// mono up to 40 kbit/s. Both are capped below the source bitrate so
// an already-small file still shrinks, and both are quality-gated by
// decoding the result and measuring SNR against the original.
function audioTarget(file,mode,duration,channels,sampleRate){
  const srcBps=duration>0?file.size*8/duration:0;
  if(mode==="max")return{channels:1,sampleRate:Math.min(sampleRate,32000),
    bitrate:Math.round(Math.max(24000,Math.min(40000,srcBps?srcBps*0.45:40000)))};
  const ch=Math.min(Math.max(channels,1),2);
  return{channels:ch,sampleRate:Math.min(sampleRate,44100),
    bitrate:(window.KP26_ADVANCED&&KP26_ADVANCED.active)?KP26_ADVANCED.abit*1000:Math.round(Math.max(32000,Math.min(ch>1?96000:64000,srcBps?srcBps*0.72:96000)))};
}
async function decodeAudioBlob(blob){
  const Ctx=window.AudioContext||window.webkitAudioContext;
  if(!Ctx)throw new Error("Web Audio is not available in this browser");
  const ctx=new Ctx();
  try{return await ctx.decodeAudioData(await blob.arrayBuffer());}
  finally{if(ctx.close)ctx.close().catch(()=>{});}
}
function audioMono(buffer){
  const n=buffer.length,out=new Float32Array(n);
  for(let c=0;c<buffer.numberOfChannels;c++){
    const d=buffer.getChannelData(c);
    for(let i=0;i<n;i++)out[i]+=d[i]/buffer.numberOfChannels;
  } return out;
}
function audioQuality(original,decoded,mode){
  const a=audioMono(original),b=audioMono(decoded);
  const rate=16000,n=Math.floor(Math.min(original.duration,decoded.duration)*rate);
  let sig=0,err=0,ra=0,rb=0;
  const sample=(buf,data,t)=>{const p=t*buf.sampleRate,i=Math.min(data.length-2,Math.max(0,Math.floor(p)));
    return data[i]+(data[i+1]-data[i])*(p-i);};
  for(let i=0;i<n;i++){const t=i/rate,x=sample(original,a,t),y=sample(decoded,b,t);
    sig+=x*x;err+=(x-y)*(x-y);ra+=x*x;rb+=y*y;}
  const snr=err>0?10*Math.log10(sig/err):99;
  const floor=mode==="max"?8:15;
  const durDiff=Math.abs(original.duration-decoded.duration);
  const rmsRatio=ra>0?Math.sqrt(rb/ra):0;
  return{quality_db:Math.round(snr*10)/10,quality_floor_db:floor,
    quality_measured:"audio SNR dB",duration_s:Math.round(decoded.duration*100)/100,
    duration_diff_s:Math.round(durDiff*1000)/1000,rms_ratio:Math.round(rmsRatio*1000)/1000,
    ok:snr>=floor&&durDiff<=0.35&&rmsRatio>=0.5&&rmsRatio<=2};
}
const ADTS_RATES=[96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000,7350];
function adtsHeader(frameBytes,sampleRate,channels){
  const idx=ADTS_RATES.indexOf(sampleRate); if(idx<0)throw new Error("unsupported AAC sample rate");
  const len=frameBytes+7,h=new Uint8Array(7);
  h[0]=0xff;h[1]=0xf1;h[2]=((1)<<6)|(idx<<2)|(channels>>2);
  h[3]=((channels&3)<<6)|(len>>11);h[4]=(len>>3)&0xff;
  h[5]=((len&7)<<5)|0x1f;h[6]=0xfc;return h;
}
async function encodeAacAdts(buffer,bitrate,onProgress){
  if(typeof AudioEncoder==="undefined"||typeof AudioData==="undefined")throw new Error("WebCodecs audio encoding is not available");
  const config={codec:"mp4a.40.2",sampleRate:buffer.sampleRate,
    numberOfChannels:buffer.numberOfChannels,bitrate};
  const support=await AudioEncoder.isConfigSupported(config);
  if(!support||!support.supported)throw new Error("AAC encoding is not supported by this browser");
  const parts=[];let failure=null;
  const encoder=new AudioEncoder({output:chunk=>{
      const data=new Uint8Array(chunk.byteLength);chunk.copyTo(data);
      parts.push(adtsHeader(data.length,buffer.sampleRate,buffer.numberOfChannels),data);},
    error:e=>{failure=e;}});
  encoder.configure(config);
  const frame=1024;
  for(let off=0;off<buffer.length;off+=frame){
    const n=Math.min(frame,buffer.length-off);
    const planar=new Float32Array(n*buffer.numberOfChannels);
    for(let c=0;c<buffer.numberOfChannels;c++)
      planar.set(buffer.getChannelData(c).subarray(off,off+n),c*n);
    const data=new AudioData({format:"f32-planar",sampleRate:buffer.sampleRate,
      numberOfFrames:n,numberOfChannels:buffer.numberOfChannels,
      timestamp:Math.round(off*1000000/buffer.sampleRate),data:planar});
    encoder.encode(data);data.close();
    if(onProgress&&(off%(frame*50)===0))onProgress(Math.round(off*100/buffer.length));
    while(encoder.encodeQueueSize>20)await new Promise(r=>setTimeout(r,10));
  }
  await encoder.flush();encoder.close();
  if(failure)throw failure;
  return new Blob(parts,{type:"audio/aac"});
}
async function encodeAudioRecorder(buffer,bitrate){
  if(typeof MediaRecorder==="undefined")throw new Error("MediaRecorder is not available");
  const mimes=["audio/webm;codecs=opus","audio/ogg;codecs=opus","audio/mp4","audio/webm"];
  const mime=mimes.find(m=>MediaRecorder.isTypeSupported(m));
  if(!mime)throw new Error("no supported audio recording format");
  const Ctx=window.AudioContext||window.webkitAudioContext;
  const ctx=new Ctx({sampleRate:buffer.sampleRate});
  try{
    const dest=ctx.createMediaStreamDestination();
    const src=ctx.createBufferSource();src.buffer=buffer;src.connect(dest);
    const rec=new MediaRecorder(dest.stream,{mimeType:mime,audioBitsPerSecond:bitrate});
    const parts=[];rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
    const done=new Promise((resolve,reject)=>{rec.onstop=resolve;rec.onerror=e=>reject(e.error||new Error("audio recording failed"));});
    rec.start(500);src.start();
    await new Promise(r=>{src.onended=r;});
    await new Promise(r=>setTimeout(r,150));rec.stop();await done;
    const ext=mime.includes("ogg")?"ogg":mime.includes("mp4")?"m4a":"webm";
    return{blob:new Blob(parts,{type:mime.split(";")[0]}),ext,mime:mime.split(";")[0]};
  }finally{if(ctx.close)ctx.close().catch(()=>{});}
}
async function shrinkAudioNative(file,mode,onProgress){
  const bridge=window.KP26Android;
  if(!bridge||typeof bridge.finishAudioShrink!=="function")return null;
  const id="a"+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
  if(!bridge.beginShrink(id))return null;
  const buf=new Uint8Array(await file.arrayBuffer());
  const CH=256*1024;
  for(let off=0;off<buf.length;off+=CH){
    if(!bridge.writeShrinkChunk(id,btoa(String.fromCharCode(...buf.subarray(off,Math.min(buf.length,off+CH))))))return null;
    if(onProgress)onProgress(Math.round(off*20/buf.length));
  }
  const done=new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error("native audio recode timed out")),30*60*1000);
    window.onNativeShrinkProgress=(got,pct)=>{if(got===id&&onProgress)onProgress(20+Math.round(pct*0.75));};
    window.onNativeShrink=(got,ok,size,error)=>{if(got!==id)return;clearTimeout(timer);
      if(ok)resolve(size);else reject(new Error(error||"native audio recode failed"));};
  });
  bridge.finishAudioShrink(id,mode);
  const size=await done;
  const parts=[];let got=0;
  while(got<size){const b64=bridge.readResultChunk(id,got,Math.min(CH,size-got));
    if(!b64)throw new Error("native audio result could not be read");
    const bin=atob(b64);const chunk=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)chunk[i]=bin.charCodeAt(i);parts.push(chunk);got+=chunk.length;
    if(onProgress)onProgress(95+Math.round(got*5/size));}
  let meta={};try{meta=JSON.parse(bridge.shrinkMeta(id)||"{}");}catch(e){} if(bridge.cleanupShrink)bridge.cleanupShrink(id);
  return{blob:new Blob(parts,{type:"audio/mp4"}),ext:"m4a",mime:"audio/mp4",meta};
}
async function shrinkAudio(file,mode,onProgress){
  const original=await decodeAudioBlob(file);
  const target=audioTarget(file,mode,original.duration,original.numberOfChannels,original.sampleRate);
  let encoded=null,lastError=null;
  try{encoded=await shrinkAudioNative(file,mode,onProgress);}catch(e){lastError=e;}
  if(!encoded){
    const frames=Math.ceil(original.duration*target.sampleRate);
    const offline=new OfflineAudioContext(target.channels,frames,target.sampleRate);
    const src=offline.createBufferSource();src.buffer=original;src.connect(offline.destination);src.start();
    const rendered=await offline.startRendering();
    try{const blob=await encodeAacAdts(rendered,target.bitrate,onProgress);
      encoded={blob,ext:"aac",mime:"audio/aac",meta:{codec:"aac"}};}
    catch(e){lastError=e;const rec=await encodeAudioRecorder(rendered,target.bitrate);
      encoded={blob:rec.blob,ext:rec.ext,mime:rec.mime,meta:{codec:rec.ext}};}
  }
  const decoded=await decodeAudioBlob(encoded.blob);
  const q=audioQuality(original,decoded,mode);
  if(!q.ok)throw new Error("audio quality gate failed: SNR "+q.quality_db+" dB (floor "+q.quality_floor_db+"), duration difference "+q.duration_diff_s+" s");
  const data=new Uint8Array(await encoded.blob.arrayBuffer());
  return{data,ext:encoded.ext,mime:encoded.mime,strategy:"audio-recode-"+mode,exact:false,
    quality_db:q.quality_db,quality_floor_db:q.quality_floor_db,quality_measured:q.quality_measured,
    quality_trials:1,reductions:["audio bitrate to "+Math.round(target.bitrate/1000)+" kbit/s",
      target.channels+" channel(s) at "+target.sampleRate+" Hz"],
    audio_codec:(encoded.meta&&encoded.meta.codec)||encoded.ext,
    audio_bitrate_bps:target.bitrate,audio_sample_rate_hz:target.sampleRate,
    audio_channels:target.channels,audio_duration_s:q.duration_s};
}
async function packFile(file){
  if(!plainName(file.name))
    throw new Error("its name has characters a container cannot hold (a control character, / or \\, or a drive-style start such as C:). Rename the file and add it again");
  const original=new Uint8Array(await file.arrayBuffer());
  lastShrinkError="";               // the reason belongs to this file only
  const kind=kindOf(file.name,file.type||"");
  const typed=/\.([A-Za-z0-9]{1,16})$/.exec(file.name);
  let payload=original,ext=typed?typed[1].toLowerCase():"bin",
      strategy="stored-raw",exact=true,mode="exact",quality={};
  if(packMode!=="exact"&&kind==="image"){
    const shrunk=await shrinkImage(file,original);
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
    if(packMode!=="exact"&&kind==="audio"){
      toast("Shrinking audio ("+packMode+")...");
      let shrunk=null;
      try{shrunk=await shrinkAudio(file,packMode,pct=>toast("Shrinking audio... "+pct+"%"));}
      catch(e){lastShrinkError=e&&e.message?e.message:String(e);}
      if(shrunk&&shrunk.data.length<file.size){payload=shrunk.data;ext=shrunk.ext;strategy=shrunk.strategy;
        exact=false;mode=packMode;quality=shrunk;}
      else{mode="failed-shrink";
        const reason=lastShrinkError||"recoded audio was not smaller";
        document.getElementById("errText").textContent="Reason: "+reason+"\nFile: "+file.name+" ("+file.size+" bytes)";
        document.getElementById("errBox").style.display="block";
        toast("FAILED-SHRINK: "+reason);}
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
    // In plain words, what the shrunk copy does not carry of the original.
    ...(exact?{}:{reductions:quality.reductions||[]}),
    // Smart or Max was asked for and the file is kept exact after all. That
    // is written down here and in the decision, never only shown and gone.
    ...(packMode==="exact"?{}:{fallback_to_exact:exact&&(kind==="image"||kind==="video"||kind==="audio")}),
    shrink_ratio:+(original.length/Math.max(1,payload.length)).toFixed(2),
    contract:{level:exact?"Level 1 — EXACT":"Level 2 — PERCEPTUAL",
      guarantee:exact?"bit-identical reconstruction; original SHA-256 must match"
        :(quality.quality_measured
          ?"perceptual; measured PSNR "+quality.quality_db+" dB >= "+quality.quality_floor_db+" dB floor at output dimensions; hashes recorded"
          :"perceptual, declared; quality NOT measured in-app (quality_db null, never claimed); hashes of original and payload recorded")},
    decision:strategy+" selected in KP26 Shrink OS; seal verified on open."
      +(packMode==="exact"||!exact?""
        :kind==="image"||kind==="video"||kind==="audio"
        ?" Shrink attempted, fallback reason: "+(lastShrinkError||"already at max / not smaller")+"."
        :" The app has no lossy way for this kind of file: it is kept exact in every mode."),
    tool_version:"kp26-shrink-os/"+APP_VERSION,created_at:new Date().toISOString(),
  };
  return{manifest,container:await sealContainer(manifest,payload),payload};
}
async function openKp26(blob){
  const entries=await zipRead(blob);
  if(!entries["manifest.json"])throw new Error("no manifest.json");
  const manifest=checkManifest(jsonEntry(entries["manifest.json"],"manifest").value);
  const files=filesOf(manifest).map(m=>({manifest:m,payload:entries[payloadEntry(m)]}));
  if(files.some(f=>!f.payload))throw new Error("missing payload");
  const verification=await verifyEntries(entries,manifest);
  return{manifest,files,payload:files[0].payload,verification,
         sealOk:verification.ok,merkleOk:verification.merkleOk,
         signed:verification.signed,
         manifestBytes:entries["manifest.json"],signatureBytes:entries["signature.json"]||null};
}
const MAX_RESTORE_BYTES=2*1024**3;   // more than a browser tab can hold anyway
let unpackWorker=null,unpackJob=0;    // one worker, made when it is first needed
function unpackApart(strategy,bytes,limit){
  // Unpack in a worker, so that the screen stays alive. Resolves to null when
  // there is no worker here (the Android app opens its page from a file, and
  // a page from a file may not have one): the caller then does the work itself.
  return new Promise((res,rej)=>{
    try{if(!unpackWorker)unpackWorker=new Worker("unpack.js")}catch(e){return res(null)}
    const w=unpackWorker,job=++unpackJob;
    const end=(go,v)=>{w.removeEventListener("message",said);w.removeEventListener("error",broke);go(v)};
    const said=e=>{if(e.data.job!==job)return;
      if(e.data.error)end(rej,new Error(e.data.error));else end(res,e.data.data)};
    const broke=()=>{if(unpackWorker===w){w.terminate();unpackWorker=null}end(res,null)};
    w.addEventListener("message",said);w.addEventListener("error",broke);
    w.postMessage({job,strategy,bytes,limit});
  });
}
async function undoPacking(strategy,bytes,limit){
  // The bytes a plain compressor packed, never more of them than `limit`.
  if(strategy==="stored-raw")return bytes;
  if(strategy.startsWith("gzip"))return inflateCapped(bytes,"gzip",limit);
  if(typeof Worker!=="undefined"&&(bytes.length>200000||limit>2000000)){
    const data=await unpackApart(strategy,bytes,limit);
    if(data)return data;
  }
  return KP26Unpack.unpack(strategy,bytes,limit);
}
async function restorePayload(opened){
  // What a person gets for one file of a container: {data,name,exactVerified}.
  // An original is given only when its SHA-256 is the one in the container.
  const m=opened.manifest;
  if(givesOriginal(m)){
    if(opened.restored)return opened.restored;
    if(m.original_bytes>MAX_RESTORE_BYTES)
      throw new Error("too large to restore inside the app; use kp26shrink.py unpack");
    const data=await undoPacking(m.strategy,opened.payload,m.original_bytes);
    if((await sha256hex(data))!==m.original_sha256)
      throw new Error("restored bytes do not match original SHA-256; download refused");
    return opened.restored={data,name:m.original_name,exactVerified:true};
  }
  if(isRecipe(m))
    throw new Error("this container holds a recipe, not a file. The Python tool makes the file from it: kp26shrink.py unpack");
  if(m.exact_reconstruction===true&&!/^(?:webp-lossless|png|flac-lossless|h264-lossless\+flac)$/.test(m.strategy))
    throw new Error("the app cannot undo the way this file was packed ("+String(m.strategy||m.kind).slice(0,60)+
      "). Restore it with the Python tool: kp26shrink.py unpack");
  return{data:opened.payload,name:m.original_name.replace(/\.[^.]+$/,"")+"."+m.payload_ext,exactVerified:false};
}
async function checkSignature(opened,pemBytes){
  // Ed25519 over the bytes of manifest.json, as kp26shrink.py sign writes it
  // and kp26verify.py --pubkey checks it. The manifest holds the SHA-256 of
  // the payload, so a signature under it stands for the payload too, but only
  // in a container whose seal holds.
  if(!opened.verification.ok)throw new Error("the seal of this container does not hold, so a signature says nothing");
  if(!opened.signatureBytes)throw new Error("this container is not signed");
  const sig=jsonEntry(opened.signatureBytes,"signature.json").value;
  if(sig===null||typeof sig!=="object"||sig.algorithm!=="Ed25519"||
     typeof sig.signature_hex!=="string"||!/^[0-9a-fA-F]{128}$/.test(sig.signature_hex))
    throw new Error("the signature in this container is not one the app knows (Ed25519)");
  const pem=/^\s*-----BEGIN PUBLIC KEY-----([A-Za-z0-9+\/=\s]+)-----END PUBLIC KEY-----\s*$/
    .exec(pemBytes.length<=10000?new TextDecoder().decode(pemBytes):"");
  if(!pem)throw new Error("this file is not a public key (it should begin with BEGIN PUBLIC KEY)");
  let key;
  try{key=await crypto.subtle.importKey("spki",Uint8Array.from(atob(pem[1].replace(/\s/g,"")),c=>c.charCodeAt(0)),
    {name:"Ed25519"},false,["verify"])}
  catch(e){throw new Error(e.name==="NotSupportedError"
    ?"this browser cannot check Ed25519 signatures; use kp26verify.py --pubkey"
    :"this file is not an Ed25519 public key")}
  const good=await crypto.subtle.verify({name:"Ed25519"},key,
    Uint8Array.from(sig.signature_hex.match(/../g),h=>parseInt(h,16)),opened.manifestBytes);
  return{good,keyId:(await sha256hex(pemBytes)).slice(0,16)};
}
function whatIsThisFile(sha,all){
  // Where in the library a file with this SHA-256 is known. "original": it is
  // the file an item was made from. "copy": it is the smaller or newly
  // written file that an item holds.
  const found=[];
  for(const v of all){
    if(v.refused)continue;
    for(const m of v.files){
      if(m.original_sha256===sha)found.push({v,m,as:"original"});
      else if(m.payload_sha256===sha&&!givesOriginal(m)&&!isRecipe(m))found.push({v,m,as:"copy"});
    }
  }
  return found;
}
function originalIn(sha,all,not){
  // The first item of the library that gives back the original with this
  // SHA-256: {v, n} with n the place of the file inside a bundle.
  for(const v of all){
    if(v===not||v.refused)continue;
    const n=v.files.findIndex(m=>m.original_sha256===sha&&givesOriginal(m));
    if(n>=0)return{v,n};
  }
  return null;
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
  $("modeNote").textContent=m==="exact"?"Exact keeps the original file itself. You can always download it again."
    :(m==="max"?"Max":"Smart")+" keeps a smaller copy of a photo or video, NOT the original. Keep the original yourself, or add it in Exact mode too. Sound and other files are always kept exact.";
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
/* The Android app: a file goes to the phone in pieces, so its size is not
   limited by what fits into one message. Android answers through
   onNativeSaved: "saved", "cancelled", or what went wrong. */
const nativeSaves={};
window.onNativeSaved=(id,how)=>{const done=nativeSaves[id];delete nativeSaves[id];if(done)done(how)};
async function nativeSave(blob,name,mime,share){
  const bridge=window.KP26Android,CHUNK=512*1024;
  const id=bridge.beginSave(name,mime||"application/octet-stream");
  if(!id)throw new Error("the phone did not give a place for the file");
  try{
    for(let off=0;off<blob.size;off+=CHUNK)
      if(!bridge.appendSave(id,b64encodeChunk(new Uint8Array(await blob.slice(off,off+CHUNK).arrayBuffer()))))
        throw new Error("the phone could not write the file (is it full?)");
  }catch(e){bridge.abortSave(id);throw e}
  return new Promise(done=>{nativeSaves[id]=done;bridge.finishSave(id,share)});
}
async function saveToPhone(blob,name){
  if(window.KP26Android){
    const how=await nativeSave(blob,name,blob.type,false).catch(e=>e.message);
    toast(how==="saved"?"Saved: "+name:how==="cancelled"?"Not saved":"Save failed: "+how);
    return how==="saved";
  }
  const url=URL.createObjectURL(blob);
  const a=el("a",{href:url,download:name});a.click();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
  toast("Downloading "+name);return true;
}
let items=[],views=[],filter="all",query="",sortMode="new",selectMode=false;const selected=new Set();let cancelFlag=false;
const ICONS={image:"🖼️",video:"🎬",audio:"🎵",file:"📄",bundle:"🗂️"};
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
            (v.exact?(v.bundle?v.files.length+" files · exact ✓":"exact ✓"):v.recipe?"recipe · sealed ✓":v.bundle?v.files.length+" files · sealed ✓"
              :v.sameContent?"same content, new file ✓"
              :originalIn(v.sha,views,v)?"smaller copy · original here too ✓":"smaller copy · sealed ✓"))));
    const open=()=>{
      if(selectMode){selected.has(id)?selected.delete(id):selected.add(id);refresh();}
      else showDetail(v);};
    card.onclick=open;
    card.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();open()}};
    return card}));
  $("bulkBar").style.display=selectMode?"flex":"none";
  $("hint").style.display=views.length?"none":"block";
}
function storedLike(manifest){
  const files=filesOf(manifest),all=k=>files.map(f=>f[k]).join(" ");
  return views.find(v=>v.sha===all("original_sha256")&&v.payloadSha===all("payload_sha256"))||null;
}
function alreadyHeld(sha,kind,mode){
  // Is there an item that already is what this would become? An original
  // counts once. A smaller copy may stand beside its original, once per mode.
  if(originalIn(sha,views,null)&&(mode==="exact"||(kind!=="image"&&kind!=="video")))return true;
  return mode!=="exact"&&views.some(v=>!v.bundle&&v.sha===sha&&v.mode===mode&&!v.exact);
}
async function addFiles(fileList,asContainers){
  let added=0,cancelled=false,show=null;cancelFlag=false;
  // What did not go as asked is said once more when all files are through:
  // a message shown on the way is covered by the next one before it is read.
  const notAdded=[],keptExact=[],files=Array.from(fileList);
  for(const file of files){
    if(cancelFlag){cancelled=true;break;}
    progress(5,"Sealing "+file.name+"…");
    try{
      if(asContainers||file.name.toLowerCase().endsWith(".kp26")){
        const opened=await openKp26(file);
        if(!opened.verification.ok){notAdded.push("SEAL BROKEN: "+file.name+" refused ("+opened.verification.failures.join("; ")+")");continue}
        const held=storedLike(opened.manifest);
        if(held){show=held.item.id;notAdded.push("Already in your library: "+file.name);continue}
        show=await saveItem(opened.manifest,file,opened,file.name.replace(/\.kp26$/i,""));
      }else{
        const sha=await sha256hex(new Uint8Array(await file.arrayBuffer()));
        if(alreadyHeld(sha,kindOf(file.name,file.type||""),packMode)){notAdded.push("Duplicate skipped (same SHA-256): "+file.name);continue;}
        const{manifest,container}=await packFile(file);
        if(manifest.exact_reconstruction&&originalIn(sha,views,null)){
          notAdded.push(file.name+" is already here as the original, and no smaller copy came out"+(lastShrinkError?": "+lastShrinkError:""));continue}
        const opened=await openKp26(container);
        if(!opened.verification.ok)throw new Error("the new seal did not verify: "+opened.verification.failures.join("; "));
        await saveItem(manifest,container,opened);
        if(manifest.kind==="image"&&manifest.fallback_to_exact===true&&lastShrinkError)
          keptExact.push(file.name+" was kept exact: "+lastShrinkError);
      }
      added++;
      views=(await dbAll()).map(viewOf);
    }catch(e){notAdded.push("Could not hold "+file.name+": "+(e.name==="QuotaExceededError"?"phone storage quota — try Shrink mode":e.message))}
  }
  progress(null);
  const said=addSummary(added,keptExact,notAdded,cancelled);
  if(said)toast(said);
  await refresh();
  // One container was opened: go straight to what is in it.
  if(files.length===1&&show){const v=views.find(x=>x.item.id===show);if(v)showDetail(v)}
}
async function saveItem(manifest,container,opened,label){
  // Returns the id of the new library entry.
  let thumb=null,payload=opened.payload;
  if(manifest.kind==="image"&&givesOriginal(manifest)&&manifest.original_bytes<=64*1024*1024)
    try{payload=(await restorePayload(opened)).data}catch(e){}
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
  const id=(isBundle(manifest)?"bundle-"+opened.files[0].manifest.payload_sha256:manifest.payload_sha256)+"-"+Date.now();
  await dbPut({id,manifest,container,thumb,addedAt:Date.now(),
               ...(isBundle(manifest)&&plainName(label)?{label}:{})});
  return id;
}
function ask(question,yes){
  // A question before something is lost. Resolves to true or false.
  return new Promise(res=>{
    const end=v=>{$("askBox").style.display="none";ask.end=null;res(v)};
    if(ask.end)ask.end(false);
    ask.end=end;
    $("askText").textContent=question;$("askYes").textContent=yes;
    $("askYes").onclick=()=>end(true);$("askNo").onclick=()=>end(false);
    $("askBox").style.display="block";$("askNo").focus();
  });
}
function lostWith(list){
  // Originals that would be gone from the library with these entries.
  const rest=views.filter(v=>!list.includes(v)),gone=[];
  for(const v of list)if(!v.refused)for(const m of v.files)
    if(givesOriginal(m)&&!originalIn(m.original_sha256,rest,null))gone.push(m.original_name);
  return gone;
}
async function mayRemove(list){
  const gone=lostWith(list);
  return !gone.length||ask((gone.length===1?"\u201c"+gone[0]+"\u201d is an original":gone.length+" of these files are originals")+
    ", and there is no other exact copy in this library. Remove anyway? This cannot be undone.","Remove");
}
function say(title,...body){
  // A plain answer that stays until it is closed.
  closeDetail();
  const closeBtn=button("Close","secondary");closeBtn.onclick=closeDetail;
  fill($("sheet"),el("div",{class:"row head"},el("b",{class:"title"},title),closeBtn),...body);
  $("detail").classList.add("open");
}
async function checkFile(file){
  // "Is this the original?" for any file the person picks.
  progress(30,"Reading "+file.name+"…");
  let sha;
  try{sha=await sha256hex(new Uint8Array(await file.arrayBuffer()))}
  catch(e){progress(null);toast("Could not read "+file.name+": "+e.message);return}
  progress(null);
  const found=whatIsThisFile(sha,views),line=f=>{
    const open=button("Open","secondary small");open.onclick=()=>showDetail(f.v);
    const what=f.as==="copy"?(sameContentOnly(f.m)?"the new file with the same content":"the smaller copy")+" that this item holds, not the original"
      :givesOriginal(f.m)?"the original, byte for byte; this item gives it back":"the original, byte for byte; this item holds only a "+(isRecipe(f.m)?"recipe for it":"copy made from it");
    return el("li",null,el("b",null,f.m.original_name),f.v.bundle?" (in "+f.v.name+")":"",": this file is "+what+". ",open)};
  const original=found.some(f=>f.as==="original");
  say(original?"Yes: this is an original ✓":found.length?"No: this is a copy, not the original":"This file is not known here",
    el("p",null,file.name+" · "+fmtBytes(file.size)),
    found.length?el("ul",{class:"found"},
      [...found].sort((a,b)=>givesOriginal(b.m)-givesOriginal(a.m)).map(line))
      :el("p",null,"No item in your library was made from this file, and none holds it. One changed byte is enough for that. If you expected a match, the file is not the one that was packed."),
    el("p",{class:"hash small"},"SHA-256 "+sha));
}
function closeDetail(){$("detail").classList.remove("open");
  if(closeDetail.url){URL.revokeObjectURL(closeDetail.url);closeDetail.url=null}
  fill($("sheet"));}
const button=(label,cls)=>el("button",{type:"button",class:cls||false},label);
const mimeOf=(m,ext)=>["image","video","audio"].includes(m.kind)
  ?m.kind+"/"+(m.kind==="image"&&ext==="svg"?"svg+xml":ext==="jpg"?"jpeg":ext==="mov"?"quicktime":m.kind==="audio"&&ext==="mp3"?"mpeg":ext):"application/octet-stream";
const comesBack=m=>givesOriginal(m)?"the original file, byte for byte"
  :isRecipe(m)?"a recipe: the Python tool makes the original file from it"
  :sameContentOnly(m)?"the same pixels or samples as the original, in a new file"
  :"a smaller version of the original — perceptual, declared";
async function showDetail(v){
  const item=v.item;
  closeDetail();
  const closeBtn=button("Close","secondary"),delBtn=button("Remove from library","secondary");
  closeBtn.onclick=closeDetail;
  delBtn.onclick=async()=>{if(!await mayRemove([v]))return;
    await dbDel(item.id);closeDetail();toast("Removed");refresh()};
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
  const seal=!opened.sealOk?"BROKEN ✗ "+ver.failures.join("; "):
    ver.integrityFile?"FULLY VERIFIED ✓ "+ver.level+" ("+ver.entriesChecked+" entries)":
    "PAYLOAD SEAL ONLY ✓ older container without integrity.json: the payload matches its hash, the manifest itself is not sealed";
  const row=(label,value,cls)=>el("tr",null,el("td",null,label),el("td",{class:cls||false},value));
  const give=async f=>{
    // Download one file of the container. Says exactly what it was.
    try{
      if(!ver.ok){toast("Seal broken - download refused: "+ver.failures.join("; "));return false;}
      if(f.manifest.original_bytes>5000000&&!f.restored)progress(50,"Unpacking "+f.manifest.original_name+"…");
      const got=await restorePayload(f);
      progress(null);
      const type=got.exactVerified?"application/octet-stream":mimeOf(f.manifest,f.manifest.payload_ext);
      if(await saveToPhone(new Blob([got.data],{type}),got.name)&&got.exactVerified)
        toast("Original restored exactly, SHA-256 verified ✓ "+got.name);
      return true;
    }catch(e){progress(null);toast("Restore refused: "+e.message);return false}};
  const signedCell=el("td",null,opened.signed?"a signature is in the file, not checked yet ":"no — integrity only");
  if(opened.signed){
    const keyBtn=button("Check with a public key","secondary small");
    keyBtn.onclick=()=>pickOne("keyInput",async file=>{
      try{const r=await checkSignature(opened,new Uint8Array(await file.arrayBuffer()));
        fill(signedCell,r.good?el("span",{class:"ok"},"SIGNED ✓ by the owner of this key (key "+r.keyId+"). Whose key it is, you have to know yourself.")
          :el("span",{class:"bad"},"✗ NOT signed with this key"),keyBtn)}
      catch(e){fill(signedCell,el("span",{class:"bad"},"Not checked: "+e.message+" "),keyBtn)}});
    signedCell.appendChild(keyBtn);
  }
  const signedRow=el("tr",null,el("td",null,"Signed"),signedCell);
  if(v.bundle){
    const SHOW=300,all=button("Download all files");
    all.onclick=async()=>{let n=0;all.disabled=true;
      for(const f of opened.files)if(await give(f))n++;
      all.disabled=false;toast(n+" of "+opened.files.length+" files downloaded")};
    fill($("sheet"),
      el("div",{class:"row head"},el("b",{class:"title"},v.name),closeBtn),
      el("p",null,"One container with "+opened.files.length+" files. Each one is checked against its own SHA-256 when you download it."),
      el("div",{class:"row main"},all),
      el("div",{class:"bundle"},opened.files.slice(0,SHOW).map(f=>{
        const get=button(givesOriginal(f.manifest)?"Download original":"Download copy","secondary small");
        get.onclick=()=>give(f);
        return el("div",{class:"bundleRow"},el("span",{class:"bundleName"},f.manifest.original_name,el("br"),
          el("span",{class:"small"},fmtBytes(f.manifest.original_bytes)+" · "+comesBack(f.manifest))),get)})),
      opened.files.length>SHOW&&el("p",null,"… and "+(opened.files.length-SHOW)+" more. \u201cDownload all files\u201d gives them too."),
      el("table",null,row("Seal",seal,opened.sealOk?"ok":"bad"),
        row("Size",fmtBytes(v.orig)+" → "+fmtBytes(v.pay)+" (×"+v.ratio+")"),signedRow),
      el("div",{class:"row"},dlKp26,delBtn));
    $("detail").classList.add("open");return;
  }
  const gives=givesOriginal(m),pair=gives?null:originalIn(m.original_sha256,views,v);
  // What is previewed: the original where the item gives it back (a player
  // cannot play a packed file), else the copy the item holds.
  let shown=opened.payload,shownExt=m.payload_ext,restoreNote="";
  if(gives&&v.group!=="file"){
    shownExt=(/\.([A-Za-z0-9]{1,8})$/.exec(m.original_name)||[0,"bin"])[1].toLowerCase();
    if(m.strategy!=="stored-raw"&&m.original_bytes>64*1024*1024)restoreNote="the file is large; download it to look at it";
    else try{shown=(await restorePayload(opened)).data}catch(e){restoreNote=e.message}
  }
  const shownMime=mimeOf(m,shownExt),mime=mimeOf(m,m.payload_ext);
  const url=closeDetail.url=URL.createObjectURL(new Blob([shown],{type:shownMime}));
  const preview=v.group==="image"?el("img",{src:url,alt:""}):
    v.group==="video"?el("video",{src:url,controls:true,playsinline:true}):
    v.group==="audio"?el("audio",{src:url,controls:true}):
    el("div",{class:"empty"},ICONS.file+" "+v.name);
  const quality=typeof m.quality_db==="number"
    ?m.quality_db+" dB"+(m.quality_measured===true?" measured PSNR":", measured when it was packed")+
      (typeof m.quality_floor_db==="number"?" (floor "+m.quality_floor_db+" dB)":"")+
      (typeof m.segment_min_db==="number"?", worst part "+m.segment_min_db+" dB":"")+
      (m.provenance&&m.provenance.parent_strategy!=="stored-raw"?" — measured against the previous shrunk copy, not the original":"")
    :(gives||v.recipe?"exact - no quality loss"
      :v.sameContent?"lossless - the same pixels or samples"
      :"not measured in-app (declared, quality_db null)");
  const dlPayload=button(gives?"Download original":v.sameContent?"Download file":"Download smaller copy",pair?"secondary":""),
    shareBtn=button("Share file","secondary"),
    againBtn=button(gives?"Add a smaller copy (Max)":"Shrink again (Max)","secondary"),copyShaBtn=button("Copy SHA-256","secondary"),
    checkBtn=button("Is this the original? Check a file","secondary"),
    dlPair=button("Download original"),openPair=button("Open that item","secondary small");
  if(pair){
    openPair.onclick=()=>showDetail(pair.v);
    dlPair.onclick=async()=>{
      let o;
      try{o=await openKp26(pair.v.item.container);if(!o.verification.ok)throw new Error("its seal is broken")}
      catch(e){toast("Restore refused: "+e.message);return}
      await give(o.files[pair.n]);};
  }
  checkBtn.onclick=()=>pickOne("checkInput",checkFile);
  fill($("sheet"),
    el("div",{class:"row head"},el("b",{class:"title"},v.name),closeBtn),
    preview,
    restoreNote&&el("p",{class:"bad"},"Preview not available: "+restoreNote),
    gives?false:pair?el("p",{class:"note good"},"This item is a copy. The original is in your library too"+(pair.v.bundle?", in the bundle \u201c"+pair.v.name+"\u201d":"")+". ",openPair)
      :v.recipe?el("p",{class:"note"},"This container holds a recipe, not a file. The Python tool makes the file from it and checks its SHA-256.")
      :el("p",{class:"note"},v.sameContent?"The original file itself is not in this container: it holds a new file with the same content."
        :"The original is NOT in this container: it holds only the smaller copy. Keep your original somewhere, or add it here in Exact mode, and this item will find it."),
    !v.recipe&&el("div",{class:"row main"},pair&&dlPair,dlPayload),
    el("table",null,
      row("Seal",seal,opened.sealOk?"ok":"bad"),
      row("Contract",m.contract&&typeof m.contract.level==="string"?m.contract.level:(m.mode||"")),
      row("Strategy",m.strategy||""),
      row("Size",fmtBytes(m.original_bytes)+" → "+fmtBytes(m.payload_bytes)+" (×"+v.ratio+")"),
      row("What comes back",comesBack(m)),
      Array.isArray(m.reductions)&&m.reductions.length>0&&row("Not carried",m.reductions.join("; ")),
      m.fallback_to_exact===true&&row("Shrink","asked for; the file was kept exact instead (the reason is in Decision)"),
      row("Quality",quality),
      signedRow,
      row("Original SHA-256",m.original_sha256,"hash"),
      row("Decision",m.decision||"")),
    el("div",{class:"row"},dlKp26,!v.recipe&&shareBtn,
      (v.group==="image"||v.group==="video")&&againBtn,checkBtn,copyShaBtn,delBtn));
  $("detail").classList.add("open");
  dlPayload.onclick=()=>give(opened);
  copyShaBtn.onclick=async()=>{try{await navigator.clipboard.writeText(m.original_sha256);toast("SHA-256 copied")}catch(e){toast(m.original_sha256)}};
  shareBtn.onclick=async()=>{
    let restored;
    try{if(!ver.ok)throw new Error("seal broken");restored=await restorePayload(opened);}
    catch(e){toast("Share refused: "+e.message);return;}
    const name=restored.name,shareMime=restored.exactVerified?shownMime:mime;
    if(window.KP26Android){
      const how=await nativeSave(new Blob([restored.data]),name,shareMime,true).catch(e=>e.message);
      toast(how==="saved"?"Saved: "+name+". Pick an app to share it with":how==="cancelled"?"Not shared":"Share failed: "+how);return;}
    try{await navigator.share({title:name,files:[new File([restored.data],name,{type:shareMime})]})}catch(e){toast("Share unavailable — use Download")}};
  againBtn.onclick=async()=>{
    // From an original: the smaller copy is added beside it, and the original
    // stays. From a copy: a still smaller one takes its place, after a question.
    if(!gives&&!await ask("The copy you have now will be replaced by a smaller one of lower quality."+
      (pair?" The original in your library stays.":" The original is not in your library.")+" Go on?","Shrink again"))return;
    if(gives&&alreadyHeld(m.original_sha256,v.group,"max")){toast("A Max copy of this file is already in your library");return}
    const prev=packMode;packMode="max";toast("Trying max shrink…");
    try{
      if(!ver.ok)throw new Error("seal broken");
      // Is the stored copy the original itself? Then a new pass is measured
      // against the original, like any first shrink.
      const fromOriginal=gives;
      const f=fromOriginal?new File([(await restorePayload(opened)).data],m.original_name,{type:shownMime})
        :new File([opened.payload],m.original_name.replace(/\.[^.]+$/,"")+"."+m.payload_ext,{type:mime});
      const{manifest:nm,payload:np}=await packFile(f);
      // A second pass over a copy that is not the original can only be
      // described honestly when it is perceptual: an "exact" one would have
      // to be undone twice, which a container cannot say.
      if(nm.payload_bytes<m.payload_bytes&&nm.exact_reconstruction===false){
        // The new container is sealed again with these fields inside it, so
        // the file that is downloaded says the same as the library does.
        nm.original_name=m.original_name;nm.original_bytes=m.original_bytes;nm.original_sha256=m.original_sha256;
        nm.shrink_ratio=+(m.original_bytes/Math.max(1,nm.payload_bytes)).toFixed(2);
        if(!fromOriginal){
          // what the earlier pass did not carry is still not there
          if(Array.isArray(m.reductions))
            nm.reductions=[...new Set([...m.reductions,...(nm.reductions||[])])].slice(0,64);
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
        // The new item is saved first: if there is no room for it, nothing is lost.
        await saveItem(no.manifest,nc,no);
        if(!fromOriginal)await dbDel(item.id);
        toast((fromOriginal?"Smaller copy added, the original stays: ":"Shrunk further: ")+fmtBytes(m.payload_bytes)+" → "+fmtBytes(nm.payload_bytes));
        closeDetail();refresh();
      }else toast(fromOriginal?"No smaller copy came out"+(lastShrinkError?": "+lastShrinkError:"")+". Nothing was changed.":"Already at max shrink — kept as is ✓");
    }catch(e){toast("Shrink again failed: "+e.message)}
    packMode=prev;};
}

const pick=asContainers=>e=>{const files=Array.from(e.target.files||[]);
  e.target.value="";   // so the same file can be picked again
  addFiles(files,asContainers)};
function pickOne(id,then){
  const input=$(id);
  input.onchange=()=>{const file=(input.files||[])[0];input.value="";if(file)then(file)};
  input.click();
}
$("checkBtn").onclick=()=>pickOne("checkInput",checkFile);
$("addBtn").onclick=()=>$("fileInput").click();
$("openBtn").onclick=()=>$("kp26Input").click();
$("fileInput").onchange=pick(false);
$("kp26Input").onchange=pick(true);
$("search").oninput=e=>{query=e.target.value.toLowerCase();refresh()};
$("errOk").onclick=()=>{$("errBox").style.display="none"};
$("detail").addEventListener("click",e=>{if(e.target===$("detail"))closeDetail()});
addEventListener("keydown",e=>{if(e.key==="Escape"){
  if(ask.end)ask.end(false);
  else if($("errBox").style.display==="block")$("errBox").style.display="none";
  else if($("detail").classList.contains("open"))closeDetail()}});
const drop=$("drop");
["dragover","dragenter"].forEach(ev=>drop.addEventListener(ev,e=>{
  e.preventDefault();drop.classList.add("over")}));
["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{
  e.preventDefault();drop.classList.remove("over")}));
/* The Android app: files that another app opened with this one, or shared to
   it. Each waits in a temporary file and is fetched in pieces. */
window.openFromNative=async list=>{
  const files=[],CHUNK=512*1024;
  for(const f of list){
    try{
      const parts=[];
      for(let off=0;off<f.size;off+=CHUNK){
        const bin=atob(window.KP26Android.readHandover(f.id,off,CHUNK));
        if(bin.length!==Math.min(CHUNK,f.size-off))throw new Error("only a part of it arrived");
        parts.push(Uint8Array.from(bin,c=>c.charCodeAt(0)));
      }
      files.push(new File(parts,f.name,{type:f.type}));
    }catch(e){toast("Could not open "+f.name+": "+e.message)}
    window.KP26Android.dropHandover(f.id);
  }
  if(files.length)await addFiles(files);
};
drop.addEventListener("drop",e=>addFiles(e.dataTransfer.files));
$("modeExact").onclick=()=>setMode("exact");
$("modeSmart").onclick=()=>setMode("smart");
$("modeMax").onclick=()=>setMode("max");
setMode(packMode,true);
$("sortSel").onchange=e=>{sortMode=e.target.value;refresh()};
$("cancelBtn").onclick=()=>{cancelFlag=true;progress(null);toast("Cancelling…")};
$("selectBtn").onclick=()=>{selectMode=!selectMode;selected.clear();$("selectBtn").textContent=selectMode?"Done":"Select";refresh()};
$("bulkDel").onclick=async()=>{
  if(!await mayRemove(views.filter(v=>selected.has(v.item.id))))return;
  for(const id of selected)await dbDel(id);toast(selected.size+" removed");selected.clear();refresh()};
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
    lines.push("bridge methods: "+["beginSave","appendSave","finishSave","abortSave","readHandover","dropHandover","beginShrink","appendChunk","finishShrink","readResultChunk","cleanupShrink","bridgeInfo"].map(m=>m+"="+(typeof b[m])).join(" "));
    try{lines.push("bridgeInfo: "+(b.bridgeInfo?b.bridgeInfo():"missing"))}catch(e){lines.push("bridgeInfo error: "+e.message)}
  }
  lines.push("download bridge: "+!!(b&&b.beginSave));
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

/* Advanced interface (v1.3.0): normal page unchanged; the Advanced page
   appears only when ⚙ Advanced is selected in the existing mode row.
   Same colours/logo/design: reuses .modeBtn, .caps and .secondary. */
(function(){
"use strict";
const row=document.querySelector(".modeRow"),note=document.getElementById("modeNote");
if(!row||!note||document.getElementById("modeAdvanced"))return;
const clamp=(v,a,b)=>Math.min(b,Math.max(a,+v||a));
const F=[
["target","Target size",1,500,1,"MB",[[1,"1 MB"],[5,"5 MB"],[10,"10 MB"],[16,"16 MB messaging"],[25,"25 MB email"],[100,"100 MB"]]],
["quality","Quality",1,100,1,"%",[[50,"50 small"],[62,"62 Max"],[75,"75"],[82,"82 Smart"],[90,"90 high"],[100,"100 maximum"]]],
["width","Resolution max width",16,7680,16,"px",[[320,"320"],[640,"640"],[864,"864"],[1280,"1280 720p"],[1920,"1920 1080p"],[2560,"2560 1440p"],[3840,"3840 4K"]]],
["height","Resolution max height",16,4320,8,"px",[[240,"240"],[480,"480"],[720,"720"],[1080,"1080"],[1440,"1440"],[2160,"2160 4K"]]],
["vbit","Video bitrate",100,50000,100,"kbps",[[400,"400 tiny"],[800,"800"],[1200,"1200 Max"],[2500,"2500 Smart"],[5000,"5000 HD"],[12000,"12000 4K"]]],
["abit","Audio bitrate",8,512,8,"kbps",[[32,"32 speech"],[48,"48 Max"],[96,"96 Smart"],[128,"128"],[192,"192"],[320,"320 high"]]],
["fps","Frame rate cap",1,120,1,"fps",[[12,"12"],[24,"24 film"],[25,"25"],[30,"30"],[60,"60"],[120,"120"]]],
["passes","Encoding passes",1,5,1,"",[[1,"1 fast"],[2,"2 balanced"],[3,"3"],[5,"5 best fit"]]],
["denoise","Denoise",0,100,5,"%",[[0,"Off"],[25,"Light"],[50,"Medium"],[80,"Strong"]]],
["sharpen","Sharpen after resize",0,100,5,"%",[[0,"Off"],[25,"Light"],[50,"Medium"],[80,"Strong"]]],
["sampleMB","Estimate sample input",10,10000,10,"MB",[[10,"10 MB"],[100,"100 MB"],[1000,"1 GB"]]],
["duration","Estimate duration",10,86400,10,"s",[[30,"30 s"],[60,"1 min"],[600,"10 min"],[3600,"1 hour"]]]];
const SEL=[
["targetOn","Target size",[["true","On enforce cap"],["false","Off quality-led"]]],
["aspect","Aspect ratio",[["true","Lock aspect ratio"],["false","Free width x height"]]],
["fit","Fit within box",[["contain","Contain no crop"],["cover","Cover crop to fill"],["stretch","Stretch may distort"]]],
["img","Image format",[["auto","Auto WebP"],["webp","WebP"],["avif","AVIF"],["jpeg","JPEG"],["png","PNG lossless"]]],
["vid","Video format",[["auto","Auto"],["webm","WebM VP9/Opus"],["mp4","MP4 H.264/AAC"]]],
["aud","Audio format",[["auto","Auto Opus"],["opus","Opus"],["aac","AAC"],["mp3","MP3"]]],
["channels","Audio channels",[["original","Original"],["stereo","Stereo"],["mono","Mono"]]],
["sampleRate","Audio sample rate",[["original","Original"],["48000","48 kHz"],["44100","44.1 kHz"],["32000","32 kHz"],["16000","16 kHz speech"]]],
["timestamp","Timestamp",[["preserve","Preserve original timestamp"],["file","Use file modified time"],["now","Use sealing time (now)"],["custom","Custom timestamp below"]]],
["meta","Metadata",[["strip","Strip EXIF/location"],["keep","Keep metadata"]]],
["alpha","Transparency",[["preserve","Preserve alpha"],["flatten","Flatten"]]],
["colour","Colour profile",[["preserve","Preserve ICC"],["srgb","Convert to sRGB"]]],
["upscale","Upscaling",[["never","Never upscale"],["allow","Allow up to box"]]]];
const DEF={target:10,quality:82,width:1920,height:1080,vbit:2500,abit:96,fps:30,passes:2,denoise:0,sharpen:25,sampleMB:100,duration:60,targetOn:true,aspect:true,fit:"contain",img:"auto",vid:"auto",aud:"auto",channels:"original",sampleRate:"original",timestamp:"preserve",timestampCustom:"",meta:"strip",alpha:"preserve",colour:"preserve",upscale:"never"};
let S={...DEF};
try{S={...DEF,...JSON.parse(localStorage.getItem("kp26-advanced-v1")||"{}")}}catch(e){}
S.active=false;window.KP26_ADVANCED=S;
const btn=document.createElement("button");
btn.className="modeBtn";btn.id="modeAdvanced";btn.type="button";
btn.textContent="⚙ Advanced";btn.setAttribute("aria-expanded","false");
row.appendChild(btn);
const panel=document.createElement("section");
panel.className="caps";panel.id="advancedPanel";panel.hidden=true;
panel.innerHTML="<h2 style='color:#f5b942'>⚙ Advanced</h2>"
+"<p style='font-size:12px'>All facilities: minus/plus, slider, direct entry, limits and select/choose presets. Values clamp to limits.</p>"
+"<div id='advGrid' style='display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px'></div>"
+"<h3 style='color:#f5b942;margin-top:14px'>Choose formats, timestamp and audio</h3>"
+"<div id='advSel' style='display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px'></div>"
+"<div style='margin-top:10px'><label>Custom timestamp <input id='advTs' type='datetime-local'></label></div>"
+"<h3 style='color:#f5b942;margin-top:14px'>Presets: create, read, update, delete</h3>"
+"<div style='display:flex;gap:7px;flex-wrap:wrap;margin-top:8px'><input id='advName' placeholder='Preset name, e.g. Email under 10 MB' style='flex:1;min-width:150px'><select id='advList' aria-label='Saved presets'></select></div>"
+"<div style='display:flex;gap:7px;flex-wrap:wrap;margin-top:8px'>"
+"<button id='advCreate'>＋ Create</button><button class='secondary' id='advLoad'>Load / read</button>"
+"<button class='secondary' id='advUpdate'>Update selected</button><button class='secondary' id='advDup'>Duplicate</button>"
+"<button class='secondary' id='advDel'>Delete</button><button class='secondary' id='advReset'>Reset defaults</button>"
+"<button class='secondary' id='advExport'>Export JSON</button></div>"
+"<p id='advMsg' role='status' style='font-size:12px;margin-top:6px'></p>"
+"<h3 style='color:#f5b942;margin-top:14px'>Effective settings and estimate</h3><pre id='advSummary' style='white-space:pre-wrap;font-size:12px;margin-top:8px'></pre>";
note.after(panel);
const $=id=>document.getElementById(id);
$("advGrid").innerHTML=F.map(f=>"<div style='background:var(--panel);border:1px solid #ffffff14;border-radius:14px;padding:12px'>"
+"<label for='adv-n-"+f[0]+"' style='font-weight:700'>"+f[1]+"</label>"
+"<div style='display:flex;gap:6px;align-items:center;margin-top:8px'>"
+"<button class='secondary adv-pm' data-k='"+f[0]+"' data-d='-1' aria-label='Decrease "+f[1]+"'>−</button>"
+"<input type='number' id='adv-n-"+f[0]+"' min='"+f[2]+"' max='"+f[3]+"' step='"+f[4]+"' style='width:88px'><span>"+f[5]+"</span>"
+"<button class='secondary adv-pm' data-k='"+f[0]+"' data-d='1' aria-label='Increase "+f[1]+"'>+</button></div>"
+"<div style='display:flex;gap:6px;align-items:center;margin-top:8px'>"
+"<input type='range' id='adv-r-"+f[0]+"' min='"+f[2]+"' max='"+f[3]+"' step='"+f[4]+"' aria-label='"+f[1]+" slider' style='flex:1;accent-color:var(--gold)'>"
+"<select id='adv-s-"+f[0]+"' aria-label='Choose "+f[1]+" preset'><option value=''>Choose…</option>"
+f[7].map(o=>"<option value='"+o[0]+"'>"+o[1]+"</option>").join("")+"</select></div>"
+"<div style='font-size:12px;color:var(--muted)'>Limits "+f[2]+"–"+f[3]+" "+f[5]+" · step "+f[4]+"</div></div>").join("");
$("advSel").innerHTML=SEL.map(s=>"<div style='background:var(--panel);border:1px solid #ffffff14;border-radius:14px;padding:12px'>"
+"<label for='adv-x-"+s[0]+"' style='font-weight:700'>"+s[1]+"</label>"
+"<div style='margin-top:8px'><select id='adv-x-"+s[0]+"' style='width:100%'>"
+s[2].map(o=>"<option value='"+o[0]+"'>"+o[1]+"</option>").join("")+"</select></div></div>").join("");
function save(){try{const{active,...rest}=S;localStorage.setItem("kp26-advanced-v1",JSON.stringify(rest))}catch(e){}}
function sync(){
F.forEach(f=>{const k=f[0];S[k]=clamp(S[k],f[2],f[3]);
$("adv-n-"+k).value=S[k];$("adv-r-"+k).value=S[k];
panel.querySelectorAll("[data-k='"+k+"']").forEach(b=>{b.disabled=(+b.dataset.d<0&&S[k]<=f[2])||(+b.dataset.d>0&&S[k]>=f[3])})});
SEL.forEach(s=>{$("adv-x-"+s[0]).value=String(S[s[0]])});
$("advTs").value=S.timestampCustom||"";
const est=S.targetOn?S.target+" MB (target cap)":(((S.vbit+S.abit)*S.duration/8)/1024).toFixed(2)+" MB from bitrates";
$("advSummary").textContent=JSON.stringify({...S,estimatedOutput:est,
estimatedSaving:Math.max(0,100-(parseFloat(est)/S.sampleMB*100)).toFixed(1)+"%"},null,2);
save();}
F.forEach(f=>{const k=f[0];
$("adv-n-"+k).addEventListener("input",e=>{S[k]=e.target.value;sync()});
$("adv-r-"+k).addEventListener("input",e=>{S[k]=e.target.value;sync()});
$("adv-s-"+k).addEventListener("change",e=>{if(e.target.value){S[k]=e.target.value;sync()}})});
panel.querySelectorAll(".adv-pm").forEach(b=>b.addEventListener("click",()=>{
const f=F.find(x=>x[0]===b.dataset.k);S[f[0]]=+S[f[0]]+ +b.dataset.d*f[4];sync()}));
SEL.forEach(s=>$("adv-x-"+s[0]).addEventListener("change",e=>{
S[s[0]]=e.target.value==="true"?true:e.target.value==="false"?false:e.target.value;sync()}));
$("advTs").addEventListener("change",e=>{S.timestampCustom=e.target.value;sync()});
const KEY="kp26-advanced-presets-v1";
const loadAll=()=>{try{return JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){return{}}};
const saveAll=o=>localStorage.setItem(KEY,JSON.stringify(o));
const say=t=>{$("advMsg").textContent=t};
function refreshList(sel){const o=loadAll(),list=$("advList");list.innerHTML="";
const names=Object.keys(o);
if(!names.length){const op=document.createElement("option");op.value="";op.textContent="No presets yet";list.appendChild(op)}
names.forEach(n=>{const op=document.createElement("option");op.textContent=n;op.value=n;list.appendChild(op)});
if(sel)list.value=sel}
$("advCreate").onclick=()=>{const n=$("advName").value.trim();
if(!n)return say("Name the preset first.");const o=loadAll();
if(o[n])return say("That name exists; use Update selected.");
const{active,...rest}=S;o[n]={...rest};saveAll(o);refreshList(n);say("Created preset "+n+".")};
$("advLoad").onclick=()=>{const o=loadAll(),n=$("advList").value;
if(!o[n])return say("Choose a saved preset.");
Object.assign(S,o[n]);$("advName").value=n;sync();say("Loaded "+n+".")};
$("advUpdate").onclick=()=>{const o=loadAll(),n=$("advList").value;
if(!o[n])return say("Choose a preset to update.");
const{active,...rest}=S;o[n]={...rest};saveAll(o);say("Updated "+n+".")};
$("advDup").onclick=()=>{const o=loadAll(),n=$("advList").value;
if(!o[n])return say("Choose a preset to duplicate.");
let c=n+" copy",i=2;while(o[c])c=n+" copy "+(i++);
o[c]={...o[n]};saveAll(o);refreshList(c);say("Duplicated as "+c+".")};
$("advDel").onclick=()=>{const o=loadAll(),n=$("advList").value;
if(!o[n])return say("Choose a preset to delete.");
delete o[n];saveAll(o);refreshList();say("Deleted "+n+".")};
$("advReset").onclick=()=>{const active=S.active;Object.assign(S,{...DEF,active});sync();say("Reset to Smart defaults.")};
$("advExport").onclick=async()=>{try{await navigator.clipboard.writeText(JSON.stringify(S,null,2));
say("Settings JSON copied.")}catch(e){say("Copy blocked; JSON is shown below.")}};
function show(on){
S.active=on;panel.hidden=!on;
btn.classList.toggle("on",on);btn.setAttribute("aria-expanded",String(on));
if(on){const smart=document.getElementById("modeSmart");
if(smart)smart.click();
row.querySelectorAll(".modeBtn").forEach(b=>b.classList.toggle("on",b===btn));
S.active=true;panel.hidden=false;btn.classList.add("on");btn.setAttribute("aria-expanded","true");
note.textContent="Advanced — target size, quality, resolution, bitrate, timestamp and audio under your control.";}
sync();}
btn.addEventListener("click",()=>{
if(panel.hidden)show(true);
else{const smart=document.getElementById("modeSmart");if(smart)smart.click();}});
["modeExact","modeSmart","modeMax"].forEach(id=>{
const b=document.getElementById(id);
if(b)b.addEventListener("click",()=>{S.active=false;panel.hidden=true;
btn.classList.remove("on");btn.setAttribute("aria-expanded","false");sync()})});
refreshList();sync();
})();
/* Advanced interface (v1.3.0): normal page unchanged; the Advanced page
   appears only when Advanced is selected in the existing mode row.
   Same colours/logo/design: reuses .modeBtn, .caps and .secondary.
   Built with DOM nodes only, like the rest of the UI. */
(function(){
"use strict";
const row=document.querySelector(".modeRow"),note=document.getElementById("modeNote");
if(!row||!note||document.getElementById("modeAdvanced"))return;
const clamp=(v,a,b)=>Math.min(b,Math.max(a,+v||a));
const F=[
["target","Target size",1,500,1,"MB",[[1,"1 MB"],[5,"5 MB"],[10,"10 MB"],[16,"16 MB messaging"],[25,"25 MB email"],[100,"100 MB"]]],
["quality","Quality",1,100,1,"%",[[50,"50 small"],[62,"62 Max"],[75,"75"],[82,"82 Smart"],[90,"90 high"],[100,"100 maximum"]]],
["width","Resolution max width",16,7680,16,"px",[[320,"320"],[640,"640"],[864,"864"],[1280,"1280 720p"],[1920,"1920 1080p"],[2560,"2560 1440p"],[3840,"3840 4K"]]],
["height","Resolution max height",16,4320,8,"px",[[240,"240"],[480,"480"],[720,"720"],[1080,"1080"],[1440,"1440"],[2160,"2160 4K"]]],
["vbit","Video bitrate",100,50000,100,"kbps",[[400,"400 tiny"],[800,"800"],[1200,"1200 Max"],[2500,"2500 Smart"],[5000,"5000 HD"],[12000,"12000 4K"]]],
["abit","Audio bitrate",8,512,8,"kbps",[[32,"32 speech"],[48,"48 Max"],[96,"96 Smart"],[128,"128"],[192,"192"],[320,"320 high"]]],
["fps","Frame rate cap",1,120,1,"fps",[[12,"12"],[24,"24 film"],[25,"25"],[30,"30"],[60,"60"],[120,"120"]]],
["passes","Encoding passes",1,5,1,"",[[1,"1 fast"],[2,"2 balanced"],[3,"3"],[5,"5 best fit"]]],
["denoise","Denoise",0,100,5,"%",[[0,"Off"],[25,"Light"],[50,"Medium"],[80,"Strong"]]],
["sharpen","Sharpen after resize",0,100,5,"%",[[0,"Off"],[25,"Light"],[50,"Medium"],[80,"Strong"]]],
["sampleMB","Estimate sample input",10,10000,10,"MB",[[10,"10 MB"],[100,"100 MB"],[1000,"1 GB"]]],
["duration","Estimate duration",10,86400,10,"s",[[30,"30 s"],[60,"1 min"],[600,"10 min"],[3600,"1 hour"]]]];
const SEL=[
["targetOn","Target size",[["true","On enforce cap"],["false","Off quality-led"]]],
["aspect","Aspect ratio",[["true","Lock aspect ratio"],["false","Free width x height"]]],
["fit","Fit within box",[["contain","Contain no crop"],["cover","Cover crop to fill"],["stretch","Stretch may distort"]]],
["img","Image format",[["auto","Auto WebP"],["webp","WebP"],["avif","AVIF"],["jpeg","JPEG"],["png","PNG lossless"]]],
["vid","Video format",[["auto","Auto"],["webm","WebM VP9/Opus"],["mp4","MP4 H.264/AAC"]]],
["aud","Audio format",[["auto","Auto Opus"],["opus","Opus"],["aac","AAC"],["mp3","MP3"]]],
["channels","Audio channels",[["original","Original"],["stereo","Stereo"],["mono","Mono"]]],
["sampleRate","Audio sample rate",[["original","Original"],["48000","48 kHz"],["44100","44.1 kHz"],["32000","32 kHz"],["16000","16 kHz speech"]]],
["timestamp","Timestamp",[["preserve","Preserve original timestamp"],["file","Use file modified time"],["now","Use sealing time (now)"],["custom","Custom timestamp below"]]],
["meta","Metadata",[["strip","Strip EXIF/location"],["keep","Keep metadata"]]],
["alpha","Transparency",[["preserve","Preserve alpha"],["flatten","Flatten"]]],
["colour","Colour profile",[["preserve","Preserve ICC"],["srgb","Convert to sRGB"]]],
["upscale","Upscaling",[["never","Never upscale"],["allow","Allow up to box"]]]];
const DEF={target:10,quality:82,width:1920,height:1080,vbit:2500,abit:96,fps:30,passes:2,denoise:0,sharpen:25,sampleMB:100,duration:60,targetOn:true,aspect:true,fit:"contain",img:"auto",vid:"auto",aud:"auto",channels:"original",sampleRate:"original",timestamp:"preserve",timestampCustom:"",meta:"strip",alpha:"preserve",colour:"preserve",upscale:"never"};
let S={...DEF};
try{S={...DEF,...JSON.parse(localStorage.getItem("kp26-advanced-v1")||"{}")}}catch(e){}
S.active=false;window.KP26_ADVANCED=S;
function mk(tag,cls,text,parent,attrs){const n=el(tag,cls||null,text||null);
if(attrs)Object.keys(attrs).forEach(k=>n.setAttribute(k,attrs[k]));
if(parent)parent.appendChild(n);return n}
function grid(parent){const g=mk("div",null,null,parent);
g.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px";return g}
function card(parent){const c=mk("div",null,null,parent);
c.style.cssText="background:var(--panel);border:1px solid #ffffff14;border-radius:14px;padding:12px";return c}
function flexRow(parent){const r=mk("div",null,null,parent);
r.style.cssText="display:flex;gap:6px;align-items:center;margin-top:8px;flex-wrap:wrap";return r}
const btn=mk("button","modeBtn","⚙ Advanced",row,{id:"modeAdvanced",type:"button","aria-expanded":"false"});
const panel=mk("section","caps",null,null,{id:"advancedPanel"});panel.hidden=true;
note.after(panel);
mk("h2",null,"⚙ Advanced",panel).style.color="#f5b942";
mk("p",null,"All facilities: minus/plus, slider, direct entry, limits and select/choose presets. Values clamp to limits.",panel).style.fontSize="12px";
const advGrid=grid(panel);
const inputs={};
F.forEach(f=>{const c=card(advGrid);
const lab=mk("label",null,f[1],c,{for:"adv-n-"+f[0]});lab.style.fontWeight="700";
const r1=flexRow(c);
const minus=mk("button","secondary","−",r1,{type:"button","aria-label":"Decrease "+f[1]});
const num=mk("input",null,null,r1,{type:"number",id:"adv-n-"+f[0],min:f[2],max:f[3],step:f[4]});
num.style.width="88px";mk("span",null,f[5],r1);
const plus=mk("button","secondary","+",r1,{type:"button","aria-label":"Increase "+f[1]});
const r2=flexRow(c);
const range=mk("input",null,null,r2,{type:"range",id:"adv-r-"+f[0],min:f[2],max:f[3],step:f[4],"aria-label":f[1]+" slider"});
range.style.cssText="flex:1;accent-color:var(--gold)";
const sel=mk("select",null,null,r2,{id:"adv-s-"+f[0],"aria-label":"Choose "+f[1]+" preset"});
mk("option",null,"Choose…",sel,{value:""});
f[7].forEach(o=>mk("option",null,o[1],sel,{value:o[0]}));
const lim=mk("div",null,"Limits "+f[2]+"–"+f[3]+" "+f[5]+" · step "+f[4],c);
lim.style.cssText="font-size:12px;color:var(--muted)";
inputs[f[0]]={num,range,sel,minus,plus};
minus.addEventListener("click",()=>{S[f[0]]=+S[f[0]]-f[4];sync()});
plus.addEventListener("click",()=>{S[f[0]]=+S[f[0]]+f[4];sync()});
num.addEventListener("input",e=>{S[f[0]]=e.target.value;sync()});
range.addEventListener("input",e=>{S[f[0]]=e.target.value;sync()});
sel.addEventListener("change",e=>{if(e.target.value){S[f[0]]=e.target.value;sync()}})});
mk("h3",null,"Choose formats, timestamp and audio",panel).style.cssText="color:#f5b942;margin-top:14px";
const advSel=grid(panel);const selects={};
SEL.forEach(s=>{const c=card(advSel);
const lab=mk("label",null,s[1],c,{for:"adv-x-"+s[0]});lab.style.fontWeight="700";
const r=flexRow(c);const sel=mk("select",null,null,r,{id:"adv-x-"+s[0]});sel.style.width="100%";
s[2].forEach(o=>mk("option",null,o[1],sel,{value:o[0]}));
selects[s[0]]=sel;
sel.addEventListener("change",e=>{
S[s[0]]=e.target.value==="true"?true:e.target.value==="false"?false:e.target.value;sync()})});
const tsRow=flexRow(panel);
mk("label",null,"Custom timestamp",tsRow,{for:"advTs"});
const ts=mk("input",null,null,tsRow,{type:"datetime-local",id:"advTs"});
ts.addEventListener("change",e=>{S.timestampCustom=e.target.value;sync()});
mk("h3",null,"Presets: create, read, update, delete",panel).style.cssText="color:#f5b942;margin-top:14px";
const pRow=flexRow(panel);
const pName=mk("input",null,null,pRow,{id:"advName",placeholder:"Preset name, e.g. Email under 10 MB"});
pName.style.cssText="flex:1;min-width:150px";
const pList=mk("select",null,null,pRow,{id:"advList","aria-label":"Saved presets"});
const bRow=flexRow(panel);
function pBtn(id,label,cls){return mk("button",cls||null,label,bRow,{type:"button",id})}
const bCreate=pBtn("advCreate","＋ Create");
const bLoad=pBtn("advLoad","Load / read","secondary");
const bUpdate=pBtn("advUpdate","Update selected","secondary");
const bDup=pBtn("advDup","Duplicate","secondary");
const bDel=pBtn("advDel","Delete","secondary");
const bReset=pBtn("advReset","Reset defaults","secondary");
const bExport=pBtn("advExport","Export JSON","secondary");
const msg=mk("p",null,"",panel,{id:"advMsg",role:"status"});
msg.style.cssText="font-size:12px;margin-top:6px";
mk("h3",null,"Effective settings and estimate",panel).style.cssText="color:#f5b942;margin-top:14px";
const summary=mk("pre",null,"",panel,{id:"advSummary"});
summary.style.cssText="white-space:pre-wrap;font-size:12px;margin-top:8px";
function save(){try{const{active,...rest}=S;
localStorage.setItem("kp26-advanced-v1",JSON.stringify(rest))}catch(e){}}
function sync(){
F.forEach(f=>{const k=f[0],i=inputs[k];S[k]=clamp(S[k],f[2],f[3]);
i.num.value=S[k];i.range.value=S[k];
i.minus.disabled=S[k]<=f[2];i.plus.disabled=S[k]>=f[3]});
SEL.forEach(s=>{selects[s[0]].value=String(S[s[0]])});
ts.value=S.timestampCustom||"";
const est=S.targetOn?S.target+" MB (target cap)":(((S.vbit+S.abit)*S.duration/8)/1024).toFixed(2)+" MB from bitrates";
summary.textContent=JSON.stringify({...S,estimatedOutput:est,
estimatedSaving:Math.max(0,100-(parseFloat(est)/S.sampleMB*100)).toFixed(1)+"%"},null,2);
save();}
const KEY="kp26-advanced-presets-v1";
const loadAll=()=>{try{return JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){return{}}};
const saveAll=o=>localStorage.setItem(KEY,JSON.stringify(o));
const say=t=>{msg.textContent=t};
function refreshList(sel){const o=loadAll();pList.replaceChildren();
const names=Object.keys(o);
if(!names.length)mk("option",null,"No presets yet",pList,{value:""});
names.forEach(n=>mk("option",null,n,pList,{value:n}));
if(sel)pList.value=sel}
bCreate.onclick=()=>{const n=pName.value.trim();
if(!n)return say("Name the preset first.");const o=loadAll();
if(o[n])return say("That name exists; use Update selected.");
const{active,...rest}=S;o[n]={...rest};saveAll(o);refreshList(n);say("Created preset "+n+".")};
bLoad.onclick=()=>{const o=loadAll(),n=pList.value;
if(!o[n])return say("Choose a saved preset.");
Object.assign(S,o[n]);pName.value=n;sync();say("Loaded "+n+".")};
bUpdate.onclick=()=>{const o=loadAll(),n=pList.value;
if(!o[n])return say("Choose a preset to update.");
const{active,...rest}=S;o[n]={...rest};saveAll(o);say("Updated "+n+".")};
bDup.onclick=()=>{const o=loadAll(),n=pList.value;
if(!o[n])return say("Choose a preset to duplicate.");
let c=n+" copy",i=2;while(o[c])c=n+" copy "+(i++);
o[c]={...o[n]};saveAll(o);refreshList(c);say("Duplicated as "+c+".")};
bDel.onclick=()=>{const o=loadAll(),n=pList.value;
if(!o[n])return say("Choose a preset to delete.");
delete o[n];saveAll(o);refreshList();say("Deleted "+n+".")};
bReset.onclick=()=>{const active=S.active;Object.assign(S,{...DEF,active});
sync();say("Reset to Smart defaults.")};
bExport.onclick=async()=>{try{await navigator.clipboard.writeText(JSON.stringify(S,null,2));
say("Settings JSON copied.")}catch(e){say("Copy blocked; JSON is shown below.")}};
function show(on){
if(on){const smart=document.getElementById("modeSmart");
if(smart)smart.click();
S.active=true;panel.hidden=false;
row.querySelectorAll(".modeBtn").forEach(b=>b.classList.toggle("active",b===btn));
btn.setAttribute("aria-expanded","true");
note.textContent="Advanced — target size, quality, resolution, bitrate, timestamp and audio under your control.";}
else{S.active=false;panel.hidden=true;
btn.classList.remove("active");btn.setAttribute("aria-expanded","false")}
sync();}
btn.addEventListener("click",()=>{
if(panel.hidden)show(true);
else{const smart=document.getElementById("modeSmart");if(smart)smart.click();}});
["modeExact","modeSmart","modeMax"].forEach(id=>{
const b=document.getElementById(id);
if(b)b.addEventListener("click",()=>show(false))});
refreshList();sync();
})();
