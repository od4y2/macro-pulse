// Build-time Burrows–Wheeler transform. Radix-sort cyclic suffixes by
// doubling their known prefixes. The browser only performs the linear inverse.
function rotations(units){
  const n=units.length,order=new Uint32Array(n),shift=new Uint32Array(n)
  const count=new Uint32Array(Math.max(n,65536))
  let rank=new Uint32Array(units),next=new Uint32Array(n)
  const offsets=()=>{
    let start=0
    for(let i=0;i<count.length;i++){
      const length=count[i]
      count[i]=start
      start+=length
    }
  }
  for(const b of units)count[b]++
  offsets()
  for(let i=0;i<n;i++)order[count[units[i]]++]=i
  for(let width=1;width<n;width*=2){
    count.fill(0)
    for(let i=0;i<n;i++){
      const offset=order[i]-width
      shift[i]=offset<0?offset+n:offset
      count[rank[shift[i]]]++
    }
    offsets()
    for(const index of shift)order[count[rank[index]]++]=index
    let group=0
    next[order[0]]=0
    for(let i=1;i<n;i++){
      const a=order[i],b=order[i-1]
      if(rank[a]!==rank[b]||rank[(a+width)%n]!==rank[(b+width)%n])group++
      next[a]=group
    }
    if(group===n-1)break
    ;[rank,next]=[next,rank]
  }
  return {last:Uint16Array.from(order,i=>units[i?i-1:n-1]),start:order.indexOf(0)}
}

// The two directions share the rank model. Binary arithmetic coding uses
// 30-bit intervals so all shifts are nonnegative signed integers.
// Context is the last nonzero move-to-front rank (capped at 2),
// plus one bit indicating whether the previous item was a run.
function model(step){
  const counts=new Uint8Array(2048*2*8)
  return function number(group,value){
    function bit(key,b){
      const i=key*2,a=counts[i],z=counts[i+1]
      const result=step(b,(a+.5)/(a+z+1))
      if(a+z>=64){counts[i]>>=1;counts[i+1]>>=1}
      counts[i+result]++
      return result
    }
    const base=2048*group,rank=bit(base,Number(value>0))
    let length=0,v=1
    const target=31-Math.clz32(Math.abs(value))
    while(bit(base+(rank?1000:1)+length,Number(length<target))){
      if(++length>24)throw Error('Invalid length')
    }
    for(let j=length-1;j>=0;j--){
      // Model uncommon large ranks by bit position, bounding the prefix tree.
      const one=bit(rank&&length<6?1100+(1<<length)+v:35+32*length+j,(Math.abs(value)>>j)&1)
      v=2*v+one
    }
    return rank?v:-v
  }
}

function encode(units){
  const {last,start}=rotations(units)
  let low=0,high=2**30-1,pending=0,value=0,bits=0
  const output=[]
  function emit(bit){
    value=value*2+bit
    if(++bits===8){output.push(value);bits=value=0}
  }
  function flush(bit){
    emit(bit)
    while(pending){emit(1-bit);pending--}
  }
  const number=model((bit,prob)=>{
    const mid=low+Math.floor((high-low+1)*prob)
    if(bit)low=mid
    else high=mid-1
    while(true){
      if(high<2**29)flush(0)
      else if(low>=2**29){flush(1);low-=2**29;high-=2**29}
      else if(low>=2**28&&high<3*2**28){pending++;low-=2**28;high-=2**28}
      else break
      low*=2;high=high*2+1
    }
    return bit
  })
  // Start with ASCII. Ranks past the current alphabet introduce a new
  // UTF-16 code unit, so each repeated Chinese character costs one rank.
  const symbols=Array.from({length:128},(_,i)=>i)
  let previous=0,context=0
  for(let i=0;i<last.length;){
    const ch=last[i++],pos=symbols.indexOf(ch)
    if(pos){
      number(context,pos<0?symbols.length+ch-128:pos)
      if(pos>0)symbols.splice(pos,1)
      symbols.unshift(ch)
      previous=pos<0?2:Math.min(pos,2)
      context=previous*2
    }else{
      const from=i-1
      while(last[i]===ch)i++
      number(context,from-i)
      context=previous*2+1
    }
  }
  pending++
  flush(Number(low>=2**28))
  while(bits)emit(0)
  return [Buffer.from(output).toString('base64'),units.length,start]
}

// Only trusted, build-generated text is decoded. No executable source,
// additional requests, workers or changes to the script policy.
function decode(text,n,start){
  const data=atob(text),units=new Uint16Array(n)
  let bit=0,code=0,low=0,high=2**30-1
  const next=()=>data.charCodeAt(bit>>3)>>(7-(bit++&7))&1
  for(let i=0;i<30;i++)code=code*2+next()
  const number=model((_,prob)=>{
    const mid=low+Math.floor((high-low+1)*prob),result=Number(code>=mid)
    if(result)low=mid
    else high=mid-1
    while(true){
      const bias=high<2**29?0:low>=2**29?2**29:low>=2**28&&high<3*2**28?2**28:-1
      if(bias<0)break
      low=(low-bias)*2
      high=(high-bias)*2+1
      code=(code-bias)*2+next()
    }
    return result
  })
  const symbols=new Uint16Array(Math.min(n+128,65536))
  let previous=0,context=0,size=128
  for(let i=0;i<size;i++)symbols[i]=i
  for(let i=0;i<n;){
    const pos=number(context,0)
    if(pos>0){
      const fresh=pos>=size
      const ch=fresh?pos-size+128:symbols[pos]
      // Most ranks are very short. Avoid a native copy for these moves.
      if(pos<16){for(let j=pos;j>0;j--)symbols[j]=symbols[j-1]}
      else symbols.copyWithin(1,0,fresh?size++:pos)
      units[i++]=symbols[0]=ch
      previous=Math.min(pos,2)
      context=previous*2
    }else{
      units.fill(symbols[0],i,i-pos)
      i-=pos
      context=previous*2+1
    }
  }
  const offsets=new Uint32Array(65537),link=new Uint32Array(n),out=new Uint16Array(n)
  for(let i=0;i<n;i++)offsets[units[i]+1]++
  for(let i=1;i<offsets.length;i++)offsets[i]+=offsets[i-1]
  for(let i=0;i<n;i++)link[offsets[units[i]]++]=i
  for(let i=0;i<n;i++)out[i]=units[start=link[start]]
  const little=new Uint8Array(new Uint16Array([1]).buffer)[0]
  return new TextDecoder(little?'utf-16le':'utf-16be',{fatal:true,ignoreBOM:true}).decode(out)
}

export function pack(text){
  const encoded=encode(Uint16Array.from({length:text.length},(_,i)=>text.charCodeAt(i)))
  if(decode(...encoded)!==text)throw Error('Text round trip failed')
  return encoded
}
export function applyStyles(){
  const sheet=document.querySelector('style[data-sheet]')
  // Decode each block as soon as the parser reaches it, in either order.
  if(sheet){
    const [size,start,bits]=sheet.dataset.sheet.split(':')
    sheet.textContent=decode(bits,+size,+start)
    sheet.removeAttribute('data-sheet')
  }
  const words=sheet?.dataset.words?sheet:document.querySelector('meta[data-words]')
  if(words?.dataset.words){
    const [encoded,n,offset]=words.dataset.words.split(':')
    globalThis.mpWords=Object.freeze(decode(encoded,+n,+offset).split('\0'))
    words.removeAttribute('data-words')
    return true
  }
}

// The blocking startup script has already initiated both public reads. As
// soon as the parser creates the style element, do the inverse while the
// larger modules are still in flight. No script is evaluated from page data.
function watchStyles(){
  const watcher=new MutationObserver(check)
  function check(){
    applyStyles()
    if(globalThis.mpWords&&document.querySelector('style:not([data-sheet])'))watcher.disconnect()
  }
  watcher.observe(document.head,{childList:true})
  check()
}
export function styleStartup(){
  return '{'+[model,decode,applyStyles,watchStyles].map(f=>f.toString()).join('\n')+';watchStyles()}'
}
