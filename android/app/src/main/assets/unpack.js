/* KP26 Shrink OS: unpackers for zstd, xz, bzip2 and brotli
   Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. ORCID https://orcid.org/0009-0008-5261-043X
   Conducted independently; not an official Brunel University London project.
   SPDX-License-Identifier: AGPL-3.0-only

   The Python tool packs a file with the plain compressor that makes it
   smallest. A browser can undo gzip by itself, but not the other four. These
   unpackers are written from the published formats and use no outside code:

     zstd    RFC 8878
     xz      The .xz File Format 1.x, with the LZMA2 filter (the only one the
             Python tool writes; it writes this format for "lzma-9" too)
     bzip2   the format as the program bzip2 1.0 writes it
     brotli  RFC 7932 (its word list is in brotli-words.js)

   The rules they all keep:
   - The input is hostile until proven otherwise. Every length, distance and
     table is checked before it is used; damaged data ends in an Error.
   - The output never grows past `limit`, and memory is taken as the output
     grows, never all at once because a header says so.
   - The checksums inside the four formats are not what the app relies on:
     the caller compares the SHA-256 of the result with the container.

   The file is used twice: by the page, and as a worker, so that a long
   unpacking does not freeze the screen. */
"use strict";
const KP26Unpack=(()=>{
const damaged=()=>{throw new Error("the compressed data is damaged or cut short")};
const unsupported=what=>{throw new Error("the compressed data uses "+what+", which this app does not unpack")};

/* ---------- the output: grows as needed, never past the limit ---------- */
class Out{
  constructor(limit){this.limit=limit;this.n=0;this.b=new Uint8Array(Math.min(limit,65536))}
  room(k){                                 // make place for k more bytes
    const need=this.n+k;
    if(need>this.limit)throw new Error("data expands beyond its declared size (possible decompression bomb)");
    if(need>this.b.length){
      const bigger=new Uint8Array(Math.min(this.limit,Math.max(need,this.b.length*2)));
      bigger.set(this.b.subarray(0,this.n));this.b=bigger;
    }
  }
  add(from,start,end){this.room(end-start);this.b.set(from.subarray(start,end),this.n);this.n+=end-start}
  repeat(value,k){this.room(k);this.b.fill(value,this.n,this.n+k);this.n+=k}
  copy(distance,k){                        // k bytes from `distance` back; the two may overlap
    this.room(k);
    const b=this.b;let to=this.n,from=to-distance;
    if(distance>=k&&k>32)b.copyWithin(to,from,from+k);
    else if(distance===1)b.fill(b[from],to,to+k);
    else for(const end=to+k;to<end;)b[to++]=b[from++];
    this.n+=k;
  }
  done(){return this.n===this.b.length?this.b:this.b.slice(0,this.n)}
}
const highBit=v=>31-Math.clz32(v);

/* ================= zstd (RFC 8878) ================= */
const zstd=(()=>{
  // n bits whose lowest bit is bit `p` of the bytes from `start`. A stream is
  // read from its end; bits "before" its first byte (p<0) count as zero.
  function bitsAt(b,start,p,n){
    if(n===0||p+n<=0)return 0;
    if(p<0)return bitsAt(b,start,0,n+p)*2**-p;
    if(n>24)return bitsAt(b,start,p,16)+bitsAt(b,start,p+16,n-16)*65536;
    const i=start+(p>>>3);
    return((b[i]|b[i+1]<<8|b[i+2]<<16|b[i+3]<<24)>>>(p&7))&((1<<n)-1);
  }
  // How many bits a backward stream holds: a last 1 bit marks its end.
  function backward(b,start,end){
    if(end<=start||b[end-1]===0)damaged();
    return(end-start-1)*8+highBit(b[end-1]);
  }
  function fseTable(norm,log){
    const size=1<<log,sym=new Uint8Array(size),nb=new Uint8Array(size),base=new Uint16Array(size);
    const next=new Uint16Array(norm.length);let high=size;
    norm.forEach((v,s)=>{if(v===-1){sym[--high]=s;next[s]=1}});
    const step=(size>>1)+(size>>3)+3;let pos=0;
    norm.forEach((v,s)=>{if(v<=0)return;next[s]=v;
      for(let i=0;i<v;i++){sym[pos]=s;do{pos=(pos+step)&(size-1)}while(pos>=high)}});
    if(pos!==0)damaged();
    for(let i=0;i<size;i++){const x=next[sym[i]]++;nb[i]=log-highBit(x);base[i]=(x<<nb[i])-size}
    return{log,sym,nb,base};
  }
  function readFse(b,at,end,maxLog,maxSym){       // -> {table, at: first byte after it}
    let p=0;const total=(end-at)*8;
    const peek=n=>bitsAt(b,at,p,n);
    const log=peek(4)+5;p=4;
    if(log>maxLog)damaged();
    let left=1<<log;const norm=[];
    while(left>0){
      if(norm.length>maxSym||p>total)damaged();
      const bits=highBit(left+1)+1,low=(1<<(bits-1))-1,cut=(1<<bits)-1-(left+1);
      let v=peek(bits);
      if((v&low)<cut){v&=low;p+=bits-1}
      else{if(v>low)v-=cut;p+=bits}
      const prob=v-1;norm.push(prob);left-=Math.abs(prob);
      if(prob===0)for(;;){
        const again=peek(2);p+=2;
        for(let i=0;i<again;i++)norm.push(0);
        if(norm.length>maxSym+1)damaged();
        if(again!==3)break;
        if(p>total)damaged();
      }
    }
    if(left!==0||norm.length>maxSym+1||p>total)damaged();
    return{table:fseTable(norm,log),at:at+((p+7)>>3)};
  }
  const oneSymbol=s=>({log:0,sym:Uint8Array.of(s),nb:new Uint8Array(1),base:new Uint16Array(1)});
  const LL_BASE=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18,20,22,24,28,32,40,48,64,128,256,512,1024,2048,4096,8192,16384,32768,65536];
  const LL_BITS=[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,2,2,3,3,4,6,7,8,9,10,11,12,13,14,15,16];
  const ML_BASE=[3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,37,39,41,43,47,51,59,67,83,99,131,259,515,1027,2051,4099,8195,16387,32771,65539];
  const ML_BITS=[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,2,2,3,3,4,4,5,7,8,9,10,11,12,13,14,15,16];
  const KINDS=[{maxLog:9,maxSym:35,usual:fseTable([4,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,2,2,2,2,2,2,2,2,2,3,2,1,1,1,1,1,-1,-1,-1,-1],6)},
    {maxLog:8,maxSym:31,usual:fseTable([1,1,1,1,1,1,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,-1,-1,-1,-1,-1],5)},
    {maxLog:9,maxSym:52,usual:fseTable([1,4,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,-1,-1,-1,-1,-1,-1,-1],6)}];

  function huffTable(weights){                    // the last weight is not stored: it fills the table
    let sum=0;for(const w of weights){if(w>11)damaged();if(w)sum+=1<<(w-1)}
    if(!sum)damaged();
    const max=highBit(sum)+1,rest=(1<<max)-sum;
    if(max>11||(rest&(rest-1))!==0)damaged();
    weights.push(highBit(rest)+1);
    const sym=new Uint8Array(1<<max),nb=new Uint8Array(1<<max);let at=0;
    for(let w=1;w<=max;w++)for(let s=0;s<weights.length;s++)if(weights[s]===w){
      const span=1<<(w-1);sym.fill(s,at,at+span);nb.fill(max+1-w,at,at+span);at+=span}
    if(at!==1<<max)damaged();
    return{max,sym,nb};
  }
  function readHuffman(b,at,end){
    if(at>=end)damaged();
    const head=b[at++],weights=[];
    if(head>=128){
      const n=head-127;if(at+((n+1)>>1)>end)damaged();
      for(let i=0;i<n;i++)weights.push(i&1?b[at+(i>>1)]&15:b[at+(i>>1)]>>4);
      return{huff:huffTable(weights),at:at+((n+1)>>1)};
    }
    const stop=at+head;if(stop>end)damaged();
    const f=readFse(b,at,stop,6,255),t=f.table;
    let p=backward(b,f.at,stop);
    const take=n=>{p-=n;return bitsAt(b,f.at,p,n)};
    let s1=take(t.log),s2=take(t.log);
    if(p<0)damaged();
    for(;;){                                      // two states take turns until the bits run out
      if(weights.length>253)damaged();
      weights.push(t.sym[s1]);s1=t.base[s1]+take(t.nb[s1]);
      if(p<0){weights.push(t.sym[s2]);break}
      weights.push(t.sym[s2]);s2=t.base[s2]+take(t.nb[s2]);
      if(p<0){weights.push(t.sym[s1]);break}
    }
    return{huff:huffTable(weights),at:stop};
  }
  function huffStream(b,start,end,h,out,from,to){
    let p=backward(b,start,end);const{max,sym,nb}=h;
    for(let i=from;i<to;i++){
      const k=bitsAt(b,start,p-max,max);out[i]=sym[k];p-=nb[k];
      if(p<0)damaged();
    }
    if(p!==0)damaged();
  }
  const BLOCK_MAX=131072;
  function block(b,at,end,st,out){
    // --- the literals: bytes that are not copied from earlier output
    if(at>=end)damaged();
    const h0=b[at],type=h0&3,form=(h0>>2)&3;
    let size,packed=0,streams=1,lit;
    if(type<2){
      const len=form===1?2:form===3?3:1;if(at+len>end)damaged();
      size=len===1?h0>>3:len===2?(h0>>4)|b[at+1]<<4:(h0>>4)|b[at+1]<<4|b[at+2]<<12;at+=len;
      if(size>BLOCK_MAX)damaged();
      if(type===0){if(at+size>end)damaged();lit=b.subarray(at,at+size);at+=size}
      else{if(at>=end)damaged();lit=new Uint8Array(size).fill(b[at++])}
    }else{
      const len=form<2?3:form+2,bits=form<2?10:form===2?14:18;if(at+len>end)damaged();
      size=bitsAt(b,at,4,bits);packed=bitsAt(b,at,4+bits,bits);streams=form===0?1:4;at+=len;
      const stop=at+packed;
      if(size>BLOCK_MAX||size===0||stop>end)damaged();
      if(type===2){const r=readHuffman(b,at,stop);st.huff=r.huff;at=r.at}
      else if(!st.huff)damaged();
      lit=new Uint8Array(size);
      if(streams===1)huffStream(b,at,stop,st.huff,lit,0,size);
      else{
        if(at+6>stop)damaged();
        let from=at+6;const part=(size+3)>>2;if(part*3>size)damaged();
        for(let k=0;k<4;k++){
          const till=k<3?from+(b[at+2*k]|b[at+2*k+1]<<8):stop;
          if(till>stop)damaged();
          huffStream(b,from,till,st.huff,lit,part*k,k<3?part*(k+1):size);from=till;
        }
      }
      at=stop;
    }
    // --- the sequences: "copy so many literals, then so much from earlier output"
    if(at>=end)damaged();
    let count=b[at++];
    if(count>=128){
      if(count<255){if(at>=end)damaged();count=((count-128)<<8)+b[at++]}
      else{if(at+2>end)damaged();count=b[at]+(b[at+1]<<8)+0x7F00;at+=2}
    }
    const blockStart=out.n;
    if(count===0){if(at!==end)damaged();out.add(lit,0,size);return}
    if(at>=end)damaged();
    const modes=b[at++];if(modes&3)damaged();
    for(let k=0;k<3;k++){                         // literal lengths, offsets, match lengths
      const mode=(modes>>(6-2*k))&3,kind=KINDS[k];
      if(mode===0)st.tables[k]=kind.usual;
      else if(mode===1){if(at>=end||b[at]>kind.maxSym)damaged();st.tables[k]=oneSymbol(b[at++])}
      else if(mode===2){const r=readFse(b,at,end,kind.maxLog,kind.maxSym);st.tables[k]=r.table;at=r.at}
      else if(!st.tables[k])damaged();
    }
    const[L,O,M]=st.tables,rep=st.rep;
    let p=backward(b,at,end),used=0;
    const take=n=>{p-=n;return bitsAt(b,at,p,n)};
    let sl=take(L.log),so=take(O.log),sm=take(M.log);
    for(let i=0;i<count;i++){
      const oc=O.sym[so],ov=2**oc+take(oc);
      const mc=M.sym[sm],ml=ML_BASE[mc]+take(ML_BITS[mc]);
      const lc=L.sym[sl],ll=LL_BASE[lc]+take(LL_BITS[lc]);
      if(p<0)damaged();
      let offset;
      if(ov>3){offset=ov-3;rep[2]=rep[1];rep[1]=rep[0];rep[0]=offset}
      else{
        const k=ov-1+(ll===0?1:0);offset=k===3?rep[0]-1:rep[k];
        if(offset<1)damaged();
        if(k>0){if(k>1)rep[2]=rep[1];rep[1]=rep[0];rep[0]=offset}
      }
      if(used+ll>size||out.n-blockStart+ll+ml>BLOCK_MAX)damaged();
      out.add(lit,used,used+ll);used+=ll;
      if(offset>out.n-st.start)damaged();
      out.copy(offset,ml);
      if(i<count-1){sl=L.base[sl]+take(L.nb[sl]);sm=M.base[sm]+take(M.nb[sm]);so=O.base[so]+take(O.nb[so]);if(p<0)damaged()}
    }
    if(p!==0||out.n-blockStart+size-used>BLOCK_MAX)damaged();
    out.add(lit,used,size);
  }
  return(b,limit)=>{
    const out=new Out(limit);let at=0,frames=0;
    while(at<b.length){
      if(at+4>b.length)damaged();
      const magic=(b[at]|b[at+1]<<8|b[at+2]<<16|b[at+3]<<24)>>>0;at+=4;
      if((magic&0xFFFFFFF0)>>>0===0x184D2A50){    // a frame to be skipped
        if(at+4>b.length)damaged();
        at+=4+((b[at]|b[at+1]<<8|b[at+2]<<16|b[at+3]<<24)>>>0);if(at>b.length)damaged();continue;
      }
      if(magic!==0xFD2FB528||at>=b.length)damaged();
      const flags=b[at++],single=(flags>>5)&1;
      if(flags&8)damaged();
      if(!single)at++;
      const idLen=[0,1,2,4][flags&3];
      for(let i=0;i<idLen;i++)if(b[at+i])unsupported("a zstd dictionary");
      at+=idLen;
      const sizeLen=[single,2,4,8][flags>>6];let says=null;
      if(at+sizeLen>b.length)damaged();
      if(sizeLen){says=0;for(let i=sizeLen-1;i>=0;i--)says=says*256+b[at+i];if(sizeLen===2)says+=256;at+=sizeLen}
      const st={huff:null,tables:[null,null,null],rep:[1,4,8],start:out.n};
      for(let last=0;!last;){
        if(at+3>b.length)damaged();
        const head=b[at]|b[at+1]<<8|b[at+2]<<16,type=(head>>1)&3,size=head>>>3;at+=3;last=head&1;
        if(size>BLOCK_MAX)damaged();
        if(type===1){if(at>=b.length)damaged();out.repeat(b[at++],size);continue}
        if(type===3||at+size>b.length)damaged();
        if(type===0)out.add(b,at,at+size);else block(b,at,at+size,st,out);
        at+=size;
      }
      if(flags&4)at+=4;                           // a checksum of the content: see the note at the top
      if(at>b.length||(says!==null&&says!==out.n-st.start))damaged();
      frames++;
    }
    if(!frames)damaged();
    return out.done();
  };
})();

/* ================= xz with LZMA2 ================= */
const xz=(()=>{
  let crcTable=null;
  function crc32(b,from,to){
    if(!crcTable){crcTable=new Int32Array(256);for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;crcTable[n]=c}}
    let c=-1;for(let i=from;i<to;i++)c=crcTable[(c^b[i])&255]^(c>>>8);return(c^-1)>>>0;
  }
  const u32=(b,i)=>(b[i]|b[i+1]<<8|b[i+2]<<16|b[i+3]<<24)>>>0;
  // The LZMA decoder: every bit is told by a probability that learns.
  class Lzma{
    constructor(out){this.out=out;this.dictStart=out.n;this.dictSize=0;this.p=null}
    props(v){if(v>=225)damaged();this.lc=v%9;v=(v/9)|0;this.lp=v%5;this.pb=(v/5)|0;
      if(this.lc+this.lp>4)damaged();this.reset()}
    reset(){
      const half=n=>new Uint16Array(n).fill(1024);
      this.p={match:half(192),rep:half(12),rep0:half(12),rep1:half(12),rep2:half(12),rep0Long:half(192),
        slot:half(256),special:half(128),align:half(16),lenOf:half(1+1+128+128+256),repLenOf:half(1+1+128+128+256),
        lit:half(0x300<<(this.lc+this.lp))};
      this.state=0;this.r0=this.r1=this.r2=this.r3=0;
    }
    bit(t,i){
      const v=t[i],bound=(this.range>>>11)*v;let r;
      if(this.code<bound){this.range=bound;t[i]=v+((2048-v)>>5);r=0}
      else{this.range-=bound;this.code-=bound;t[i]=v-(v>>5);r=1}
      if(this.range<16777216){this.range=this.range*256;this.code=this.code*256+this.b[this.at++]}
      return r;
    }
    tree(t,base,bits){let m=1;for(let i=0;i<bits;i++)m=m*2+this.bit(t,base+m);return m-(1<<bits)}
    treeBack(t,base,bits){let m=1,v=0;for(let i=0;i<bits;i++){const x=this.bit(t,base+m);m=m*2+x;v|=x<<i}return v}
    direct(n){let v=0;while(n--){this.range=Math.floor(this.range/2);let x=0;if(this.code>=this.range){this.code-=this.range;x=1}
      v=v*2+x;if(this.range<16777216){this.range*=256;this.code=this.code*256+this.b[this.at++]}}return v}
    len(t,ps){if(!this.bit(t,0))return 2+this.tree(t,2+ps*8,3);if(!this.bit(t,1))return 10+this.tree(t,130+ps*8,3);return 18+this.tree(t,258,8)}
    chunk(b,at,end,size){                         // exactly `size` bytes of output from exactly these bytes
      if(end-at<5||b[at]!==0)damaged();
      this.b=b;this.range=4294967295;this.code=(b[at+1]*16777216+(b[at+2]<<16|b[at+3]<<8|b[at+4]));this.at=at+5;
      const out=this.out,stop=out.n+size,p=this.p,pbMask=(1<<this.pb)-1,lpMask=(1<<this.lp)-1,lc=this.lc;
      out.room(size);const o=out.b;
      while(out.n<stop){
        if(this.at>end)damaged();
        const pos=out.n-this.dictStart,ps=pos&pbMask,s=this.state;
        if(!this.bit(p.match,s*16+ps)){
          const prev=pos?o[out.n-1]:0,base=0x300*(((pos&lpMask)<<lc)+(prev>>(8-lc)));let m=1;
          if(s>=7){
            let mb=o[out.n-this.r0-1],off=256;     // the byte the last copy would have given is a hint
            while(m<256){mb<<=1;const hint=mb&off,x=this.bit(p.lit,base+off+hint+m);m=m*2+x;if(x)off&=mb;else off&=~mb}
          }else while(m<256)m=m*2+this.bit(p.lit,base+m);
          o[out.n++]=m;this.state=s<4?0:s<10?s-3:s-6;continue;
        }
        let len;
        if(this.bit(p.rep,s)){
          if(!pos)damaged();
          if(!this.bit(p.rep0,s)){
            if(!this.bit(p.rep0Long,s*16+ps)){
              if(this.r0>=pos)damaged();
              o[out.n]=o[out.n-this.r0-1];out.n++;this.state=s<7?9:11;continue;
            }
          }else{
            let d;
            if(!this.bit(p.rep1,s))d=this.r1;
            else{if(!this.bit(p.rep2,s))d=this.r2;else{d=this.r3;this.r3=this.r2}this.r2=this.r1}
            this.r1=this.r0;this.r0=d;
          }
          len=this.len(p.repLenOf,ps);this.state=s<7?8:11;
        }else{
          this.r3=this.r2;this.r2=this.r1;this.r1=this.r0;
          len=this.len(p.lenOf,ps);this.state=s<7?7:10;
          const slot=this.tree(p.slot,Math.min(len-2,3)*64,6);
          if(slot<4)this.r0=slot;
          else{
            const n=(slot>>1)-1;let d=(2|(slot&1))*2**n;
            if(slot<14)d+=this.treeBack(p.special,d-slot,n);
            else d+=this.direct(n-4)*16+this.treeBack(p.align,0,4);
            this.r0=d;                             // 0xFFFFFFFF, "end here", is not allowed in LZMA2: it fails below
          }
        }
        if(this.r0>=pos||this.r0>=this.dictSize||out.n+len>stop)damaged();
        out.copy(this.r0+1,len);
      }
      if(this.at!==end||this.code!==0)damaged();
    }
  }
  function vli(b,c,end){let v=0,m=1;for(let i=0;i<9;i++){if(c.at>=end)damaged();const x=b[c.at++];v+=(x&127)*m;m*=128;
    if(!(x&128)){if(x===0&&i>0)damaged();if(v>Number.MAX_SAFE_INTEGER)damaged();return v}}return damaged()}
  function lzma2(b,at,dictSize,out){               // -> first byte after the last chunk
    const z=new Lzma(out);z.dictSize=dictSize;let needDict=true,needProps=true,needState=true;
    for(;;){
      if(at>=b.length)damaged();
      const c=b[at++];
      if(c===0)return at;
      if(c<128){                                   // stored as it is
        if(c>2||at+2>b.length)damaged();
        if(c===1){z.dictStart=out.n;needDict=false}else if(needDict)damaged();
        const n=(b[at]<<8|b[at+1])+1;at+=2;if(at+n>b.length)damaged();
        out.add(b,at,at+n);at+=n;
        if(c===1)needProps=true;                   // after a new dictionary, properties must come again
        needState=true;continue;
      }
      if(at+4>b.length)damaged();
      const size=((c&31)<<16|b[at]<<8|b[at+1])+1,packed=(b[at+2]<<8|b[at+3])+1,reset=(c>>5)&3;at+=4;
      if(reset===3){z.dictStart=out.n;needDict=false}else if(needDict)damaged();
      if(reset>=2){if(at>=b.length)damaged();z.props(b[at++]);needProps=needState=false}
      else if(needProps)damaged();
      else if(reset===1){z.reset();needState=false}
      else if(needState&&!z.p)damaged();
      if(at+packed>b.length)damaged();
      z.chunk(b,at,at+packed,size);at+=packed;
    }
  }
  return(b,limit)=>{
    const out=new Out(limit);let at=0,streams=0;
    while(at<b.length){
      if(streams&&b[at]===0){if(at+4>b.length||u32(b,at)!==0)damaged();at+=4;continue}   // padding between streams
      const head=[0xFD,0x37,0x7A,0x58,0x5A,0];
      if(at+12>b.length||head.some((v,i)=>b[at+i]!==v)||b[at+6]!==0||b[at+7]>15||u32(b,at+8)!==crc32(b,at+6,at+8))damaged();
      const kind=b[at+7],checkLen=kind?4<<Math.floor((kind-1)/3):0;
      const streamAt=at;at+=12;const blocks=[];
      while(b[at]!==0){
        if(at>=b.length)damaged();
        const start=at,headLen=(b[at]+1)*4,headEnd=at+headLen-4;
        if(headEnd+4>b.length||u32(b,headEnd)!==crc32(b,at,headEnd))damaged();
        const flags=b[at+1],c={at:at+2};
        if(flags&0x3C)damaged();
        const saysPacked=flags&64?vli(b,c,headEnd):null,saysSize=flags&128?vli(b,c,headEnd):null;
        if((flags&3)!==0||vli(b,c,headEnd)!==0x21)unsupported("an xz filter other than LZMA2");
        if(vli(b,c,headEnd)!==1||c.at>=headEnd)damaged();
        const d=b[c.at++];if(d>40)damaged();
        while(c.at<headEnd)if(b[c.at++]!==0)damaged();
        const dict=d===40?4294967295:(2|(d&1))*2**((d>>1)+11);
        const from=out.n,dataAt=start+headLen;
        at=lzma2(b,dataAt,dict,out);
        const packed=at-dataAt,size=out.n-from;
        if((saysPacked!==null&&saysPacked!==packed)||(saysSize!==null&&saysSize!==size))damaged();
        while((at-streamAt)%4)if(at>=b.length||b[at++]!==0)damaged();
        at+=checkLen;if(at>b.length)damaged();     // a checksum of the content: see the note at the top
        blocks.push([headLen+packed+checkLen,size]);
      }
      const indexAt=at,c={at:at+1};
      if(at>=b.length||vli(b,c,b.length)!==blocks.length)damaged();
      for(const[a,s]of blocks)if(vli(b,c,b.length)!==a||vli(b,c,b.length)!==s)damaged();
      at=c.at;while((at-indexAt)%4)if(b[at++]!==0)damaged();
      if(at+16>b.length||u32(b,at)!==crc32(b,indexAt,at))damaged();
      at+=4;const indexLen=at-indexAt;
      if(u32(b,at)!==crc32(b,at+4,at+10)||(u32(b,at+4)+1)*4!==indexLen||b[at+8]!==0||b[at+9]!==kind||b[at+10]!==0x59||b[at+11]!==0x5A)damaged();
      at+=12;streams++;
    }
    if(!streams)damaged();
    return out.done();
  };
})();

/* ================= bzip2 ================= */
const bzip2=(b,limit)=>{
  const out=new Out(limit);let acc=0,have=0,at=4;
  if(b.length<14||b[0]!==0x42||b[1]!==0x5A||b[2]!==0x68||b[3]<0x31||b[3]>0x39)damaged();
  const max=(b[3]-0x30)*100000;
  const need=n=>{while(have<n){if(at>=b.length+4)damaged();acc=acc<<8|(at<b.length?b[at]:0);at++;have+=8}};
  const bits=n=>{let v=0;if(n>16){v=bits(n-16)*65536;n=16}need(n);have-=n;v+=(acc>>>have)&((1<<n)-1);
    if((at-b.length)*8>have)damaged();return v};
  const tt=new Uint32Array(max);
  for(;;){
    const m1=bits(24),m2=bits(24);
    if(m1===0x177245&&m2===0x385090){
      bits(32);
      if(at-(have>>3)!==b.length)damaged();        // nothing may follow the end
      return out.done();
    }
    if(m1!==0x314159||m2!==0x265359)damaged();
    bits(32);                                      // a checksum of the block: see the note at the top
    if(bits(1))unsupported("the old randomised form of bzip2");
    const origin=bits(24),groups16=bits(16),used=[];
    for(let i=0;i<16;i++)if(groups16&(0x8000>>i)){const g=bits(16);for(let j=0;j<16;j++)if(g&(0x8000>>j))used.push(i*16+j)}
    if(!used.length)damaged();
    const alpha=used.length+2,nTables=bits(3),nSel=bits(15);
    if(nTables<2||nTables>6||!nSel)damaged();
    const order=[0,1,2,3,4,5].slice(0,nTables),sel=new Uint8Array(nSel);
    for(let i=0;i<nSel;i++){let j=0;while(bits(1))if(++j>=nTables)damaged();const v=order.splice(j,1)[0];order.unshift(v);sel[i]=v}
    const tables=[];
    for(let t=0;t<nTables;t++){
      let len=bits(5);const lens=new Uint8Array(alpha);
      for(let i=0;i<alpha;i++){for(;;){if(len<1||len>20)damaged();if(!bits(1))break;len+=bits(1)?-1:1}lens[i]=len}
      const count=new Int32Array(22),limitOf=new Int32Array(22).fill(-1),baseOf=new Int32Array(22),perm=[];let minLen=20;
      for(const l of lens){count[l]++;if(l<minLen)minLen=l}
      for(let l=1;l<=20;l++)for(let i=0;i<alpha;i++)if(lens[i]===l)perm.push(i);
      let code=0,k=0,bad=false;
      for(let l=1;l<=20;l++){baseOf[l]=k-code;code+=count[l];k+=count[l];limitOf[l]=code-1;if(code>1<<l)bad=true;code<<=1}
      if(bad){tables.push(null);continue}          // no such code can exist; it matters only if it is used
      // the first 10 bits of a code give the symbol at once when the code is that short
      const quick=new Uint16Array(1024);code=0;k=0;
      for(let l=1;l<=10;l++){for(let i=0;i<count[l];i++){const from=code<<(10-l);quick.fill(perm[k]<<5|l,from,from+(1<<(10-l)));code++;k++}code<<=1}
      tables.push({limitOf,baseOf,perm,quick,minLen});
    }
    const mtf=Uint8Array.from(used),counts=new Int32Array(257);
    let n=0,run=0,runBit=1,group=0,left=0,T=null;
    for(;;){
      if(left===0){if(group>=nSel)damaged();T=tables[sel[group++]];if(!T)damaged();left=50}
      left--;
      need(20);let s;const q=T.quick[(acc>>>(have-10))&1023];
      if(q){have-=q&31;s=q>>5}
      else{let l=Math.max(T.minLen,1);for(;;l++){if(l>20)damaged();const v=(acc>>>(have-l))&((1<<l)-1);if(v<=T.limitOf[l]&&v+T.baseOf[l]>=0){s=T.perm[v+T.baseOf[l]];break}}have-=l}
      if((at-b.length)*8>have||s===undefined)damaged();
      if(s<2){run+=runBit<<s;runBit<<=1;if(run>max)damaged();continue}   // how often the first byte repeats
      if(run){const v=mtf[0];if(n+run>max)damaged();tt.fill(v,n,n+run);counts[v]+=run;n+=run;run=0}
      runBit=1;
      if(s===alpha-1)break;                         // the end of the block
      if(n>=max)damaged();
      const v=mtf[s-1];mtf.copyWithin(1,0,s-1);mtf[0]=v;tt[n++]=v;counts[v]++;
    }
    if(!n||origin>=n)damaged();
    let sum=0;for(let i=0;i<256;i++){const c=counts[i];counts[i]=sum;sum+=c}
    for(let i=0;i<n;i++)tt[counts[tt[i]&255]++]|=i<<8;
    // read the block back; four equal bytes are followed by a count of more
    let pos=tt[origin]>>>8,same=0,last=-1;
    for(let i=0;i<n;i++){
      const x=tt[pos],v=x&255;pos=x>>>8;
      if(same===4){if(v)out.repeat(last,v);same=0;last=-1;continue}
      if(v===last)same++;else{same=1;last=v}
      if(out.n>=out.b.length)out.room(1);
      out.b[out.n++]=v;
    }
  }
};

/* ================= brotli (RFC 7932) ================= */
const brotli=(()=>{
  const INS_BASE=[0,1,2,3,4,5,6,8,10,14,18,26,34,50,66,98,130,194,322,578,1090,2114,6210,22594];
  const INS_BITS=[0,0,0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,7,8,9,10,12,14,24];
  const COPY_BASE=[2,3,4,5,6,7,8,9,10,12,14,18,22,30,38,54,70,102,134,198,326,582,1094,2118];
  const COPY_BITS=[0,0,0,0,0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,7,8,9,10,24];
  const CELL_INS=[0,0,0,0,8,8,0,16,8,16,16],CELL_COPY=[0,8,0,8,0,8,16,0,16,8,16];
  const COUNT_BASE=[1,5,9,13,17,25,33,41,49,65,81,97,113,145,177,209,241,305,369,497,753,1265,2289,4337,8433,16625];
  const COUNT_BITS=[2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,6,6,7,8,9,10,11,12,13,24];
  const WORD_BITS=[0,0,0,0,10,10,11,11,10,10,10,10,10,9,9,8,7,7,8,7,7,6,6,5,5];
  const WORD_AT=[];{let at=0;for(let l=0;l<25;l++){WORD_AT.push(at);if(l>3)at+=l<<WORD_BITS[l]}}
  const LUT0=new Uint8Array(256),LUT1=new Uint8Array(256),LUT2=new Uint8Array(256);
  {
    const ascii=[0,0,0,0,0,0,0,0,0,4,4,0,0,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
      8,12,16,12,12,20,12,16,24,28,12,12,32,12,36,12,44,44,44,44,44,44,44,44,44,44,32,32,24,40,28,12,
      12,48,52,52,52,48,52,52,52,48,52,52,52,52,52,48,52,52,52,52,52,48,52,52,52,52,52,24,12,28,12,12,
      12,56,60,60,60,56,60,60,60,56,60,60,60,60,60,56,60,60,60,60,60,56,60,60,60,60,60,24,12,28,12,0];
    for(let i=0;i<256;i++){
      LUT0[i]=i<128?ascii[i]:(i<192?0:2)+(i&1);
      LUT1[i]=i<33||(i>=127&&i<224)?0:i>=224||(i>=48&&i<58)||(i>=65&&i<91)?2:i>=97&&i<123?3:1;
      LUT2[i]=i===0?0:i<16?1:i<64?2:i<128?3:i<192?4:i<240?5:i<255?6:7;
    }
  }
  // A prefix code. The first 8 bits are looked up; longer codes are followed bit by bit.
  function prefixCode(lens,only){
    if(only!==undefined)return{only};
    const count=new Int32Array(16),perm=new Uint16Array(lens.length),next=new Int32Array(17);
    for(const l of lens)count[l]++;count[0]=0;
    for(let l=1;l<16;l++)next[l+1]=next[l]+count[l];
    const at=next.slice();lens.forEach((l,s)=>{if(l)perm[at[l]++]=s});
    const quick=new Uint16Array(256),quickLen=new Uint8Array(256);let code=0,k=0;
    for(let l=1;l<=8;l++){
      for(let i=0;i<count[l];i++,code++,k++){
        let r=0;for(let j=0;j<l;j++)if(code&(1<<j))r|=1<<(l-1-j);
        for(let x=r;x<256;x+=1<<l){quick[x]=perm[k];quickLen[x]=l}
      }
      code<<=1;
    }
    return{only:-1,count,perm,quick,quickLen};
  }
  let words=null;
  return(b,limit,wordList)=>{
    const out=new Out(limit);let acc=0,have=0,at=0;
    const need=n=>{while(have<n){acc|=(at<b.length?b[at]:0)<<have;at++;have+=8}};
    const checkEnd=()=>{if(at-(have>>3)>b.length)damaged()};
    const bits=n=>{if(n>16){const low=bits(16);return low+bits(n-16)*65536}
      if(!n)return 0;need(n);const v=acc&((1<<n)-1);acc>>>=n;have-=n;return v};
    const symbol=c=>{
      if(c.only>=0)return c.only;
      need(15);const q=acc&255,l=c.quickLen[q];
      if(l){acc>>>=l;have-=l;return c.quick[q]}
      let code=0,first=0,k=0;
      for(let i=1;i<16;i++){
        code|=(acc>>>(i-1))&1;const n=c.count[i];
        if(code-n<first){acc>>>=i;have-=i;return c.perm[k+code-first]}
        k+=n;first=(first+n)<<1;code<<=1;
      }
      return damaged();
    };
    const smallCount=()=>{if(!bits(1))return 1;const n=bits(3);return(1<<n)+1+bits(n)};
    const LEN_ORDER=[1,2,3,4,0,5,17,6,16,7,8,9,10,11,12,13,14,15];
    const LEN_LEN=[2,2,2,3,2,2,2,4,2,2,2,3,2,2,2,4],LEN_VAL=[0,4,3,2,0,4,3,1,0,4,3,2,0,4,3,5];
    const readCode=alpha=>{
      checkEnd();
      const skip=bits(2),lens=new Uint8Array(alpha);
      if(skip===1){
        const n=bits(2)+1,w=alpha>1?highBit(alpha-1)+1:0,s=[];
        for(let i=0;i<n;i++){const v=bits(w);if(v>=alpha||s.includes(v))damaged();s.push(v)}
        if(n===1)return prefixCode(lens,s[0]);
        const shape=n===2?[1,1]:n===3?[1,2,2]:bits(1)?[1,2,3,3]:[2,2,2,2];
        s.forEach((v,i)=>{lens[v]=shape[i]});
        return prefixCode(lens);
      }
      const lenLens=new Uint8Array(18);let space=32,seen=0,lone=0;
      for(let i=skip;i<18&&space>0;i++){
        need(4);const v=acc&15,l=LEN_VAL[v];acc>>>=LEN_LEN[v];have-=LEN_LEN[v];
        if(l){lenLens[LEN_ORDER[i]]=l;space-=32>>l;seen++;lone=LEN_ORDER[i]}
      }
      if(space!==0&&seen!==1)damaged();
      const lenCode=seen===1?prefixCode(lenLens,lone):prefixCode(lenLens);
      let room=32768,s=0,prev=8,again=0,againLen=0;
      while(s<alpha&&room>0){
        const v=symbol(lenCode);
        if(v<16){again=0;lens[s++]=v;if(v){prev=v;room-=32768>>v}continue}
        const extra=v-14,l=v===16?prev:0;
        if(againLen!==l){again=0;againLen=l}
        const old=again;if(again>0)again=(again-2)<<extra;
        again+=bits(extra)+3;const add=again-old;
        if(s+add>alpha)damaged();
        if(l){lens.fill(l,s,s+add);room-=add*(32768>>l)}
        s+=add;
      }
      if(room!==0)damaged();
      return prefixCode(lens);
    };
    const contextMap=(size,trees)=>{
      const map=new Uint8Array(size);if(trees<2)return map;
      const runMax=bits(1)?bits(4)+1:0,code=readCode(trees+runMax);
      for(let i=0;i<size;){
        const v=symbol(code);checkEnd();
        if(v===0)i++;
        else if(v<=runMax){i+=(1<<v)+bits(v);if(i>size)damaged()}
        else map[i++]=v-runMax;
      }
      if(bits(1)){                                  // the numbers are places in a list that moves to front
        const list=Uint8Array.from({length:256},(_,i)=>i);
        for(let i=0;i<size;i++){const k=map[i],v=list[k];map[i]=v;if(k){list.copyWithin(1,0,k);list[0]=v}}
      }
      return map;
    };
    let window;
    if(!bits(1))window=16;else{const n=bits(3);if(n)window=17+n;else{const m=bits(3);if(m===1)damaged();window=m?8+m:17}}
    window=2**window-16;
    const last=[16,15,11,4];let lastAt=0;            // the last four distances; lastAt is the oldest
    let p1=0,p2=0;
    for(let final=0;!final;){
      checkEnd();
      final=bits(1);
      if(final&&bits(1))break;
      const nib=bits(2);
      if(nib===3){                                   // data about data: skipped
        if(final||bits(1))damaged();
        const n=bits(2);let skip=0;
        for(let i=0;i<n;i++){const v=bits(8);if(i===n-1&&n>1&&v===0)damaged();skip+=v*2**(8*i)}
        if(n)skip++;
        const pad=have&7;if(bits(pad))damaged();
        at+=skip-(have>>3);acc=have=0;
        if(at>b.length)damaged();continue;
      }
      let size=0;
      for(let i=0;i<nib+4;i++){const v=bits(4);if(i===nib+3&&nib>0&&v===0)damaged();size+=v*2**(4*i)}
      size++;
      if(!final&&bits(1)){                           // stored as it is
        const pad=have&7;if(bits(pad))damaged();
        at-=have>>3;acc=have=0;
        if(at+size>b.length)damaged();
        out.add(b,at,at+size);at+=size;
        p1=out.b[out.n-1];p2=out.n>1?out.b[out.n-2]:0;continue;
      }
      // literals, commands and distances each come in blocks with a type of their own
      const kinds=[0,1,2].map(()=>{
        const n=smallCount(),k={n,type:0,before:1,left:16777216,types:null,counts:null};
        if(n>1){k.types=readCode(n+2);k.counts=readCode(26);const c=symbol(k.counts);k.left=COUNT_BASE[c]+bits(COUNT_BITS[c])}
        return k});
      const next=k=>{
        if(k.n<2)damaged();
        const c=symbol(k.types),t=c===0?k.before:c===1?(k.type+1)%k.n:c-2;
        k.before=k.type;k.type=t;
        const q=symbol(k.counts);k.left=COUNT_BASE[q]+bits(COUNT_BITS[q]);
      };
      const[litK,cmdK,distK]=kinds;
      // `before` starts as type 1 and `type` as 0; with that, code 0 means "the one before the last"
      const post=bits(2),direct=bits(4)<<post,modes=new Uint8Array(litK.n);
      for(let i=0;i<litK.n;i++)modes[i]=bits(2);
      const litTrees=smallCount(),litMap=contextMap(64*litK.n,litTrees);
      const distTrees=smallCount(),distMap=contextMap(4*distK.n,distTrees);
      const read=(n,alpha)=>{const list=[];for(let i=0;i<n;i++)list.push(readCode(alpha));return list};
      const litCodes=read(litTrees,256),cmdCodes=read(cmdK.n,704),distCodes=read(distTrees,16+direct+(48<<post));
      const end=out.n+size;out.room(size);const o=out.b;
      while(out.n<end){
        checkEnd();
        if(cmdK.left===0)next(cmdK);
        cmdK.left--;
        const cmd=symbol(cmdCodes[cmdK.type]),cell=cmd>>6;
        const ic=CELL_INS[cell]+((cmd>>3)&7),cc=CELL_COPY[cell]+(cmd&7);
        let ins=INS_BASE[ic]+bits(INS_BITS[ic]);const copy=COPY_BASE[cc]+bits(COPY_BITS[cc]);
        if(out.n+ins>end)damaged();
        while(ins--){
          if(litK.left===0)next(litK);
          litK.left--;
          const mode=modes[litK.type];
          const ctx=mode===2?LUT0[p1]|LUT1[p2]:mode===0?p1&63:mode===1?p1>>2:LUT2[p1]<<3|LUT2[p2];
          p2=p1;o[out.n++]=p1=symbol(litCodes[litMap[64*litK.type+ctx]]);
          if((ins&1023)===0)checkEnd();
        }
        if(out.n>=end)break;
        let dc=0,distance;
        if(cell>=2){
          if(distK.left===0)next(distK);
          distK.left--;
          dc=symbol(distCodes[distMap[4*distK.type+Math.min(copy-2,3)]]);
        }
        if(dc<16){
          distance=dc<4?last[(lastAt+3-dc)&3]:dc<10?last[(lastAt+3)&3]:last[(lastAt+2)&3];
          if(dc>3){const k=(dc-4)%6,d=(k>>1)+1;distance+=k&1?d:-d}
          if(distance<1)damaged();
        }else if(dc<16+direct)distance=dc-15;
        else{
          const v=dc-direct-16,h=v>>post,nb=1+(v>>(post+1));
          distance=((2+(h&1))*2**nb-4+bits(nb))*2**post+(v&((1<<post)-1))+direct+1;
        }
        const reach=Math.min(window,out.n);
        if(distance<=reach){
          if(dc){last[lastAt]=distance;lastAt=(lastAt+1)&3}
          if(out.n+copy>end)damaged();
          out.copy(distance,copy);
        }else{                                       // a word from the fixed list, changed in a fixed way
          const id=distance-reach-1;
          if(copy<4||copy>24)damaged();
          const T=wordList.transforms,how=Math.floor(id/2**WORD_BITS[copy]);
          if(how*3>=T.length)damaged();
          if(!words)words=wordList.words();
          const from=WORD_AT[copy]+copy*(id%2**WORD_BITS[copy]),act=T[how*3+1];
          let w=words.slice(from,from+copy);
          if(act>=1&&act<=9)w=w.subarray(0,Math.max(0,copy-act));
          else if(act>=12)w=w.subarray(Math.min(copy,act-11));
          else if(act>=10)for(let i=0;i<w.length;){
            if(w[i]<0xC0){if(w[i]>=97&&w[i]<=122)w[i]^=32;i++}
            else if(w[i]<0xE0){if(i+1<w.length)w[i+1]^=32;i+=2}
            else{if(i+2<w.length)w[i+2]^=5;i+=3}
            if(act===10)break;
          }
          const pre=wordList.affixes[T[how*3]],suf=wordList.affixes[T[how*3+2]];
          if(out.n+pre.length+w.length+suf.length>end)damaged();
          for(const part of[pre,w,suf])for(let i=0;i<part.length;i++)o[out.n++]=part[i];
        }
        p1=o[out.n-1];p2=out.n>1?o[out.n-2]:0;
      }
    }
    if(bits(have&7))damaged();
    if(at-(have>>3)!==b.length)damaged();            // cut short, or something follows the end
    return out.done();
  };
})();

/* ---------- which strategy of the Python tool needs which unpacker ---------- */
const BY_STRATEGY={"zstd-19":zstd,"xz-9":xz,"lzma-9":xz,"bz2-9":bzip2,
  "brotli-11":(b,limit)=>brotli(b,limit,KP26_BROTLI_WORDS(xz))};
function unpack(strategy,bytes,limit){
  if(!Object.prototype.hasOwnProperty.call(BY_STRATEGY,strategy))throw new Error("no unpacker for "+strategy);
  if(!Number.isSafeInteger(limit)||limit<0)throw new Error("no size limit given");
  try{return BY_STRATEGY[strategy](bytes,limit)}
  catch(e){
    // A size the device cannot give memory for, or an index that a damaged
    // file led astray: one plain sentence, never a program error.
    if(e instanceof RangeError)throw new Error("this device does not have enough memory to unpack it");
    if(e instanceof TypeError)damaged();
    throw e;
  }
}
return{can:s=>Object.prototype.hasOwnProperty.call(BY_STRATEGY,s),unpack};
})();

/* ---------- the same file as a worker ---------- */
if(typeof WorkerGlobalScope!=="undefined"&&typeof importScripts==="function"&&self instanceof WorkerGlobalScope){
  importScripts("brotli-words.js");
  self.onmessage=e=>{
    const job=e.data.job;
    try{const data=KP26Unpack.unpack(e.data.strategy,e.data.bytes,e.data.limit);self.postMessage({job,data},[data.buffer])}
    catch(err){self.postMessage({job,error:err.message})}
  };
}
