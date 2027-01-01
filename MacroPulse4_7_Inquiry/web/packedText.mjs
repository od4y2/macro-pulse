// Collect *data only* from final chunks. In particular, do not touch imports,
// directives, regular expressions, templates or computed properties.
// A literal translation table includes both the lookup keys and their values.
// Require an exact JSON round trip before replacing such a subtree.
// Adjacent translations share a single offset. No source text is evaluated.
function table(n){
  if(n?.type==='Literal'&&typeof n.value==='string')return n.value
  if(n?.type==='ArrayExpression'){
    const list=n.elements.map(table)
    if(list.every(x=>x!==undefined))return list
  }
  if(n?.type==='ObjectExpression'){
    const data=Object.create(null)
    for(const p of n.properties){
      if(p.type!=='Property'||p.kind!=='init'||p.method||p.shorthand||p.computed)return
      const key=p.key.type==='Identifier'?p.key.name:p.key.value
      if(typeof key!=='string'||key==='__proto__'||Object.hasOwn(data,key))return
      const value=table(p.value)
      if(value===undefined)return
      data[key]=value
    }
    return data
  }
}
// Keys, insertion order, nesting and individual strings must all survive.
// A fresh JSON.parse at the original site preserves allocation and identity.
function equal(a,b){
  if(a===b)return true
  if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false
  const keys=Object.keys(a),other=Object.keys(b)
  return keys.length===other.length&&keys.every((k,i)=>k===other[i]&&equal(a[k],b[k]))
}

export function packedText(){
  const bank=[],seen=new Map()
  const han=/[\u3400-\u9fff\u3000-\u303f\uff01-\uffef]/
  const safe=s=>typeof s==='string'&&!s.includes('\0')&&s.isWellFormed()
  function add(...words){
    const key=words.join('\0')
    if(!seen.has(key)){
      seen.set(key,bank.length)
      bank.push(...words)
    }
    return seen.get(key)
  }
  return {
    text:()=>bank.join('\0'),
    plugin:{
      name:'mp-text',apply:'build',enforce:'post',
      buildStart(){bank.length=0;seen.clear()},
      renderChunk:{order:'post',handler(code,chunk){
        // Keep the optional views' own Unicode literals with their code.
        // They are fetched and parsed only when that view is requested.
        // The shared shell still uses one checked bilingual dictionary.
        if(/^(Daily|DailyBrief|Desk|Personal|ReferencePlan|FactorStudy|journal|views)$/.test(chunk?.name))return
        if(!han.test(code))return
        const edits=[],tables=new Map()
        function visit(n,parent){
          if(!n||typeof n!=='object')return
          if(Array.isArray(n)){for(const child of n)visit(child,parent);return}
          if(!n.type||/^(Import|ExportAll|Directive|TemplateElement)/.test(n.type))return
          if((n.type==='ObjectExpression'||n.type==='ArrayExpression')&&n.end-n.start>=110){
            const data=table(n)
            if(data&&han.test(code.slice(n.start,n.end))){
              const i=add(JSON.stringify(data))
              tables.set(i,n)
              edits.push([n,'$D('+i+')'])
              return
            }
          }
          if(n.type==='ConditionalExpression'){
            const a=n.consequent,b=n.alternate
            if(a.type==='Literal'&&b.type==='Literal'&&safe(a.value)&&safe(b.value)&&
              (han.test(a.value)||han.test(b.value))){
              edits.push([n,'$Q('+(n.test.type==='SequenceExpression'?'('+code.slice(n.test.start,n.test.end)+')':code.slice(n.test.start,n.test.end))+','+add(a.value,b.value)+')'])
              return
            }
          }
          if(n.type==='Literal'){
            const v=n.value
            if(parent.source!==n&&!parent.directive&&parent.key!==n&&safe(v)&&
              (han.test(v)||v.length>=10&&/[a-z] [a-z]/i.test(v)))edits.push([n,'$W['+add(v)+']'])
            return
          }
          for(const child of Object.values(n))visit(child,n)
        }
        const original=this.parse(code)
        visit(original)
        if(!edits.length)return
        if(/\$[QWD]\b/.test(code))throw Error('Text binding collision')
        let i=0,out='const $W=globalThis.mpWords,$Q=(x,k)=>$W[x?k:k+1]'+(tables.size?',$D=k=>JSON.parse($W[k])':'')+';'
        for(const [n,value] of edits.sort(([a],[b])=>a.start-b.start)){
          if(n.start<i)throw Error('Overlapping literal edits')
          // A quoted literal is its own token after return/typeof. An identifier needs a space.
          out+=code.slice(i,n.start)+(/[\w$]/.test(code[n.start-1])?' ':'')+value
          i=n.end
        }
        const result=out+code.slice(i)
        // Reverse the generated references at build time. Require every
        // literal, both branches, and the rest of the parsed tree to match.
        const rebuilt=this.parse(result)
        rebuilt.body.shift()
        function expand(n){
          if(!n||typeof n!=='object')return n
          if(n.type==='CallExpression'&&n.callee.name==='$D'){
            const index=n.arguments[0].value
            const tree=tables.get(index)
            if(!tree||!equal(table(tree),JSON.parse(bank[index])))throw Error('Static table mismatch')
            return tree
          }
          if(n.type==='MemberExpression'&&n.object.name==='$W')
            return {type:'Literal',value:bank[n.property.value]}
          if(n.type==='CallExpression'&&n.callee.name==='$Q'){
            const [test,k]=n.arguments
            return {type:'ConditionalExpression',test,consequent:{type:'Literal',value:bank[k.value]},
              alternate:{type:'Literal',value:bank[k.value+1]}}
          }
          for(const key in n)n[key]=expand(n[key])
          return n
        }
        const compact=n=>JSON.stringify(n,(k,v)=>['start','end','raw'].includes(k)?undefined:
          typeof v==='bigint'?String(v):v)
        if(compact(original)!==compact(expand(rebuilt)))throw Error('Text transformation changed a program')
        return {code:result,map:null}
      }},
    }
  }
}
