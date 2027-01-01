import { questionPlaces } from './studyPlan.ts'
import type { topics } from '../home/storyRoute.ts'

type Topic=typeof topics[number]
export type Focus={
  country:string,year:number,end:number,topic:Topic,mode?:boolean,follow?:boolean,batch:string
}
export type Request=Partial<Focus>&{
  inherited?:string[],target?:string,compare?:'pair'|'gap',gap?:'which'|'level'|'change',
  issue?:'unsupported'|'future'|'time'|'frequency',counts?:boolean
}

// A draft never becomes a reference. Context comes from a confirmed chart
// or from the reader explicitly choosing to follow up on a verified answer.
export function inquiry(text:string,asOf:number,focus?:Focus):Request|null{
  const q=text.normalize('NFKC').trim().toLowerCase()
  if(!q||text.length>150||/\b[a-z]+\.[a-z]+\.|\b(?:average|mean of|omit|exclude|trend)\b|平均|均值|去掉|排除|趋势|参与率|就业人口比|劳动参与|employment share|participation rate/.test(q))return null
  const {seen,unknown}=questionPlaces(q)
  const named=[...new Set(seen)]
  if(named.length>1)return null
  const given=named[0]
  const years=[...new Set((q.match(/(?<!\d)\d{4}(?!\d)/g)??[]).map(Number))]
  const ref=/这|那|也|还有|同年|当年|同样|差距|差值|两组|两率|反向|其他|别的|换成|呢|之后|\b(?:both|two (?:groups|rates)|opposite directions?|those|here|this|that|these|same|also|too|else|gap|instead|switch\w*|what about|how about)\b/.test(q)
  const cause=/为什么|为啥|为何|怎么|原因|解释|造成|导致|证明|因为|因果|影响|\b(?:why|how|explain|cause\w*|causal\w*|prove\w*|because|due to|reason\w*|drive\w*)\b/.test(q)
  const counts=/人数|多少人|多少.*失业(?:者|青年|年轻人|人口|劳动力)|失业.*多少(?:位|名|个)|how many.*(?:people|young|youth|unemployed|jobless)|number of.*unemploy|headcount/.test(q)
  const future=/明年|未来|预[估测]|将来|\b(?:will|forecast\w*|predict\w*|next year)\b/.test(q)
  const gap=/差距|差[额值]|青年.*减.*总|gap|minus|spread|difference/.test(q)
  const others=/哪些|别的|其他|其它|还有.*国|别处|哪里|哪国|哪儿|where else|anywhere|other (?:econom|countr)|which (?:countr|econom)/.test(q)
  const jobs=/失业|unemploy|jobless/.test(q)
  const prices=/通胀|通货膨胀|物价|价格指数|cpi|inflation|prices?/.test(q)
  const output=/增长|增速|gdp|growth|output/.test(q)
  const relation=/相关|关系|关联|correlat|relat|linked/.test(q)
  const policy=/[加降减]息|利率|(?:interest|policy) rates?|rate (?:cut|hik)|cut(?:s|ting)? (?:the )?rates?|after (?:a |each |every )?cut/.test(q)
  if(prices&&(output||jobs||policy)||policy&&jobs)return null
  if(!cause&&!counts&&!gap&&!others&&!future&&/是多少|有多高|原值|what (?:is|was)|show me|look up/.test(q))return null
  const explicit:Topic|undefined=prices?'prices':policy?'rates':jobs&&(output||relation&&focus?.topic==='growth')?'growth':jobs?'jobs':undefined
  const prompt=/吗|呢|是否|为[啥何]|[升降涨跌]|都|反向|[?]|\b(?:did|was|is|are|rose|rise|fall|fell|increas\w*|dropp?\w*|held)\b/.test(q)
  const study=prices&&/物价|价格|prices?|index/.test(q)&&/通胀|cpi|inflation/.test(q)||policy&&output||explicit==='growth'&&relation
  if(!cause&&!counts&&!others&&!future&&!study&&!(prompt&&(ref||jobs&&/青年|年轻|youth|young/.test(q))))return null
  if(!explicit&&!ref&&!counts&&!/为什么|为何|怎么|why|both rates/.test(q))return null
  if(/(?:近|过去|最近)\s*\S{1,2}年|\d{4}\s*(?:年\s*)?(?:至|到|[-~—–]|以来|年后|以前)|\b(?:since|from|between|past|last)\b.*(?:\d{4}|years)/.test(q))return null
  const compatible=given===focus?.country&&!!given&&explicit===focus?.topic&&(!years.length||years[0]===focus?.year)
  const context=focus&&(compatible||ref||counts||!given&&cause&&!explicit)?focus:undefined
  const topic=explicit??context?.topic
  const same=topic===context?.topic?context:undefined
  const target=same&&given&&same.country!==given&&(!years.length||!explicit)&&
    (others||/也|同年|那|呢|also|same|too|what about|how about/.test(q))?given:undefined
  const country=topic==='jobs'&&target?same!.country:given||same?.country
  const year=years[0]??same?.year
  const end=same&&year&&year<=same.end&&same.end-year<10?same.end:undefined
  const result:Request={country,year,end,topic,follow:end?same?.follow:false,mode:same?.mode,counts,
    inherited:same?[!given||target?'country':'',!years.length?'year':'',!explicit?'topic':'',end?'end':''].filter(Boolean):undefined}
  if(unknown.length||/不要|不看|而非|不包括|城镇|登记|农村|核心|名义|房价|贷款|汇率|\b(?:urban|rural|registered|excluding|instead of|core|nominal|house prices|mortgage|exchange rate)\b/.test(q))return {issue:'unsupported'}
  if(/季[度调]|环比|\d月|月度|\b(?:monthly|quarterly)\b/.test(q.replace(/12月/g,'')))return {issue:'frequency'}
  if(years.length>1||year&&year<1801)return {...result,year:undefined,issue:'time'}
  if(future||year&&year>asOf)return {...result,issue:'future'}
  if(topic==='jobs'){
    if(others||target)Object.assign(result,{target,compare:gap?'gap':'pair'})
    if(gap&&!result.compare&&!/变化|变动|[升降增减]|水平|年差|(?:change|level|rose|fall|fell|rise|increas|widen|narrow)/.test(q))
      result.gap='which'
  }else if(topic==='growth'){
    const last=q.match(/水平|年差|变化|level|change/g)?.at(-1)
    if(last)result.mode=/水平|level/.test(last)
  }else if(topic==='rates'){
    const lag=q.match(/([\d一二两三四五六七八九十]+)\s*年后|滞后\s*([\d一二两三四五六七八九十]+)|\b(\d+|one|two|three|four|five) years? (?:after|later)|lag\s*(\d+)/)
    if(lag){
      const n=lag.slice(1).find(Boolean)
      if(!n||!/^(?:[一二两12]|one|two)$/.test(n))return {issue:'frequency'}
      result.mode=/[二两2]|two/.test(n)
    }else if(/次年|翌年|following year/.test(q))result.mode=false
  }
  return result
}
