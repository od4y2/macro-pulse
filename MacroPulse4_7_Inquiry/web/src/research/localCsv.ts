import { parse } from '@vanillaes/csv'

export const fields=['iso','year','frequency','unit','wage','cpi','jobs']
export const header=fields.join(',')

// The parser accepts an open quote at EOF and treats blank records as
// single empty fields. Keep quoted newlines (and explicit "") intact.
function csvRecords(text:string){
  const raw=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n')+'\n'
  return raw.replace(/"[^"]*"|(^|\n)\n+|"/g,(token,separator)=>{
    if(token==='"')throw new SyntaxError('Unclosed CSV quote')
    return separator??token
  })
}

export function parseCsv(text:string){
  if(text.length>60000)return null
  try{
    const rows=parse(csvRecords(text),{typed:false}) as string[][]
    if(!rows.length||rows[0].length>128||rows.some(row=>row.length!==rows[0].length))return null
    const [head,...body]=rows.map(row=>row.map(value=>value.trim()))
    return {head,body}
  }catch(error){
    if(error instanceof SyntaxError || error instanceof Error && error.message.startsWith('CSVError:'))return null
    throw error
  }
}

export function canonicalHeader(head?:string[]){
  return head?.length===fields.length && fields.every((field,i)=>head[i]===field)
}

export function inferColumns(head:string[]){
  const keys=head.map(k=>k.toLowerCase())
  return fields.map((field,i)=>{
    const index=keys.indexOf(field)
    return index!==-1 && keys.lastIndexOf(field)===index?index:i===6?-1:-2
  })
}

// -1 denotes an explicitly supplied constant, or omitted unemployment.
// -2 requires a choice. -3 denotes an official series, joined on the server.
export function project(raw:string,columns:number[],country:string){
  const table=parseCsv(raw)
  if(!table||columns.length!==fields.length)throw Error()
  const {head,body}=table
  // Keep the original bytes (BOM, quotes, CRLF) for canonical copies. A
  // comma inside a quoted header cannot stand for two distinct fields.
  if(canonicalHeader(head)&&columns.every((n,i)=>n===i))return {csv:raw,official:[]}
  const used=columns.filter(i=>i>=0)
  if(used.length!==new Set(used).size)throw Error()
  const defaults=[country,null,'annual','%',null,null,'']
  const official:string[]=[]
  columns.forEach((i,k)=>{
    if(i===-3&&k>=5)official.push(fields[k])
    else if(i===-1&&defaults[k]!==null)return
    else if(!Number.isInteger(i)||i<0||i>=head.length)throw Error()
  })
  const rows=body.map(row=>columns.map((i,k)=>{
    const v=i===-3?'':i===-1?defaults[k]!:row[i]
    if(/[",\n]/.test(v))throw Error()
    return v
  }).join(','))
  return {csv:[header,...rows].join('\n'),official}
}
