import { readFileSync, readdirSync } from 'node:fs'
import { resolve, sep } from 'node:path'

// Literal-only UTF-8 reduction. A frequent Han glyph needs one printable
// byte, a rarer one needs two. Copy other spans verbatim between tildes.
function unpack(text,alphabet,glyphs,limit){
  let output=''
  for(let i=0;i<text.length;){
    const ch=text[i++]
    if(ch==='~'){
      const end=text.indexOf('~',i)
      if(end<0)throw Error('Unclosed literal span')
      output+=text.slice(i,end)
      i=end+1
    }else{
      let n=alphabet.indexOf(ch)
      if(n>=limit)n=limit+(n-limit)*alphabet.length+alphabet.indexOf(text[i++])
      output+=glyphs[n]
    }
  }
  return output
}

export function packedText(){
  const alphabet=Array.from({length:94},(_,i)=>String.fromCharCode(32+i)).filter(c=>c!=='"'&&c!=='\\').join('')
  const limit=76
  const han=/[\u3400-\u9fff\u3000-\u303f\uff01-\uffef]/
  const name='virtual:mp-text'
  const table=new Map()
  let root,glyphs
  function encode(value){
    if(!han.test(value)||value.includes('~'))return
    let encoded='',literal=false
    for(const ch of value){
      const token=table.get(ch)
      if((token===undefined)!==literal){
        encoded+='~'
        literal=!literal
      }
      encoded+=token??ch
    }
    if(literal)encoded+='~'
    if(unpack(encoded,alphabet,glyphs,limit)!==value)throw Error('Text round-trip failed')
    return JSON.stringify(encoded)
  }
  return {
    name:'mp-text',apply:'build',enforce:'post',
    configResolved(config){root=resolve(config.root,'src')},
    buildStart(){
      const counts=new Map()
      for(const path of readdirSync(root,{recursive:true})){
        if(!/\.tsx?$/.test(path))continue
        const filename=resolve(root,path)
        this.addWatchFile(filename)
        for(const ch of readFileSync(filename,'utf8')){
          if(han.test(ch))counts.set(ch,(counts.get(ch)??0)+1)
        }
      }
      const capacity=limit+(alphabet.length-limit)*alphabet.length
      glyphs=[...counts.keys()].sort((a,b)=>counts.get(b)-counts.get(a)||a.charCodeAt(0)-b.charCodeAt(0)).slice(0,capacity).join('')
      table.clear()
      for(let i=0;i<glyphs.length;i++){
        const offset=i-limit
        table.set(glyphs[i],i<limit?alphabet[i]:alphabet[limit+Math.floor(offset/alphabet.length)]+alphabet[offset%alphabet.length])
      }
    },
    resolveId(id){if(id===name)return '\0'+name},
    load(id){
      if(id==='\0'+name)return `const a=${JSON.stringify(alphabet)},g=${JSON.stringify(glyphs)}; export default text=>(${unpack.toString()})(text,a,g,${limit})`
    },
    transform(code,id){
      if(!id.startsWith(root+sep)||!/\.tsx?$/.test(id)||!han.test(code))return
      const edits=[]
      function visit(n,parent){
        if(!n||typeof n!=='object')return
        if(Array.isArray(n)){for(const item of n)visit(item,parent);return}
        if(!n.type||/^(Import|ExportAll|Directive|TemplateElement)/.test(n.type))return
        if(n.type==='Literal'){
          if(typeof n.value!=='string'||parent.source===n||parent.directive)return
          // The archive dictionary contains whole Chinese sentences as
          // lookup keys. No other object keys are part of the text corpus.
          const key=parent.key===n
          if(key&&!(id.endsWith('/shared/archiveEnglish.ts')&&parent.type==='Property'&&
            parent.kind==='init'&&!parent.computed&&typeof parent.value.value==='string'))return
          const packed=encode(n.value)
          if(packed)edits.push([n.start,n.end,packed,key])
          return
        }
        for(const key of Object.keys(n))visit(n[key],n)
      }
      visit(this.parse(code))
      if(!edits.length)return
      if(code.includes('__mpText'))throw Error('Conflicting literal decoder alias')
      let output='import __mpText from "'+name+'";\n',start=0
      for(const [a,b,literal,key] of edits.sort((x,y)=>x[0]-y[0])){
        if(a<start)throw Error('Overlapping text literal')
        const value=' /*#__PURE__*/__mpText('+literal+')'
        output+=code.slice(start,a)+(key?'['+value+']':value)
        start=b
      }
      return {code:output+code.slice(start),map:null}
    },
  }
}
