import type {Issue} from './countryIssues.ts'

type Series={subject?:string,unit:string,version:string,source:string,points:[string,number][]}

// Keep the independent national accounts citation outside the WEO evidence.
export function contributionSection(issue:Issue|undefined,year:string){
  if(!issue||!/^\d{4}$/.test(year)||!issue.period[0].includes(year))return
  return issue.sections.find(s=>s.body[0].startsWith(year+' 年')&&s.body[0].includes('净出口拉动')&&
    s.body[1].includes('net exports')&&s.refs.some(ref=>{
      const source=issue.sources[ref-1]
      return source?.[1].startsWith('https://www.stats.gov.cn/')&&source[0][0].includes(year+' 年统计公报')
    }))
}

export function tradeContext(country:string,series:Series[],issue:Issue|undefined,zh:boolean){
  if(country!=='CHN')return
  const x=series.find(s=>s.subject==='exports'&&s.source==='IMF · WEO · TX_RPCH')
  const m=series.find(s=>s.subject==='imports'&&s.source==='IMF · WEO · TM_RPCH')
  if(!x||!m||x.unit!=='%'||m.unit!=='%'||!x.version||x.version!==m.version)return
  const now=x.points.at(-1),imports=m.points.at(-1)
  if(!now||!imports||now[0]!==imports[0]||![now[1],imports[1]].every(Number.isFinite))return
  const year=now[0],section=contributionSection(issue,year)
  const px=x.points.at(-2),pm=m.points.at(-2)
  let pace=''
  if(px&&pm&&px[0]===pm[0]&&Number(px[0])+1===Number(year)&&
    [px[1],pm[1]].every(Number.isFinite)&&px[1]>now[1]&&pm[1]>imports[1]&&now[1]>0&&imports[1]>0){
    const previous=px[1]-pm[1],current=now[1]-imports[1]
    const from=previous.toFixed(2),to=current.toFixed(2)
    if(previous>0&&current>previous&&from!==to)pace=zh?
      '出口和进口增速都放缓，进口放缓更多。出口增速领先幅度从 '+px[0]+' 年的 '+from+' 个百分点扩大到 '+year+' 年的 '+to+' 个百分点。':
      'Both growth rates slowed, imports more so. Export growth led import growth by '+from+' percentage points in '+px[0]+' and '+to+' in '+year+'.'
  }
  return {year,pace,cited:!!section}
}
