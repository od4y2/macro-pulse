import { completeYears, type AnnualQuestion, type Objective } from './annualQuestion.ts'
import { englishTerms } from './englishQuestion.ts'
import { describesOkun, measurement, sourceLookup, type SourceLookup } from './questionQualifiers.ts'
import { metrics, series, type Card, type Metric, type Span } from '../shared/model.ts'
import { validYear } from './guideRoute.ts'
import { definitionGap, inferInterests, inferSubject, type SuggestedMetric } from './questionIntent.ts'
import { identifySubject, referenceWindow, type Reference, type Subject } from './researchSubjects.ts'

export { comparisonHref, comparisonOffer, laborHref, studyHref } from './studyLinks.ts'

// Match the canonical PAIR_PRESETS without starting the default lab request.
const pairs = {
  phillips: ['unemployment_rate','cpi_inflation'],
  okun: ['gdp_real_growth','unemployment_rate'],
  policy_rate: ['policy_rate','cpi_inflation'],
  financial_inclusion: ['internet_users_pct','account_ownership_pct'],
} as const satisfies Record<string, readonly [Metric,Metric]>
export type Preset = keyof typeof pairs
export type Topic = Preset | 'labor' | 'recovery' | 'indicators'
type Period = {from:string, through?:string}
type Common = {country:string, period?:Period}
export type Draft = Common & (
  {topic:'shares',share:'p'|'e'|'check'} |
  Reference | ({topic:'economies',peer:string,metric:Metric,split?:string} & AnnualQuestion) | {topic:'labor',year?:string} | {topic:Preset|'recovery',omitYear?:string} |
  {topic:'comparison',x:Metric,y:Metric|'',yCountry?:string,changes?:boolean|'x'|'y',annual?:boolean} |
  {topic:'indicators',metrics:SuggestedMetric[],broad:boolean,missingIncome?:boolean}
)
export type Plan = Record<string,string>

export function presetPlan(key:Preset, period?:Period):Plan {
  const [x,y] = pairs[key]
  return {
    mode:key==='financial_inclusion'?'cross_section':'time_series',
    x,y,tx:'level',ty:key==='okun'?'pp_change':'level',lag:'0',
    annual:key==='policy_rate'?'1':'',
    ...(period ? {start:period.from+'-01-01'} : {}),
    ...(period?.through ? {end:period.through+'-12-31'} : {}),
  }
}

export function comparisonPlan({x,y,yCountry,period,changes,annual}:Extract<Draft,{topic:'comparison'}>):Plan{
  const {from,through}=period??{}
  const transform=(axis:string)=>changes===true||changes===axis?'pp_change':'level'
  return {mode:'time_series',x,y,tx:transform('x'),ty:transform('y'),lag:'0',annual:annual?'1':'',
    ...(yCountry?{yCountry}:{}),
    ...(from?{start:from+'-01-01'}:{}),...(through?{end:through+'-12-31'}:{})}
}
export function comparisonRoute(params:URLSearchParams,countries:string[]):Extract<Draft,{topic:'comparison'}>|null{
  if(!params.has('pair') || params.get('page')!=='research' || params.get('guide')!=='1' ||
    ['page','guide','country','yCountry','pair','pairFrom','pairTo','pairChanges','pairMean'].some(k=>params.getAll(k).length>1))return null
  const ids=params.get('pair')!.split(',')
  const [x,y]=ids
  const country=params.get('country')??''
  const yCountry=params.get('yCountry')
  if(yCountry!==null&&(!countries.includes(yCountry)||country===yCountry))return null
  const from=params.get('pairFrom')??'',through=params.get('pairTo')??''
  const change=params.get('pairChanges')
  const known=(id:string):id is Metric=>Object.hasOwn(metrics,id)
  if(!countries.includes(country)||ids.length!==2||!known(x)||!known(y)||x===y||
    (params.has('pairFrom')&&!validYear(from))||(params.has('pairTo')&&!validYear(through))||(through&&from>through)||
    (change!==null&&change!=='1'&&change!=='x'&&change!=='y')||
    (params.has('pairMean')&&params.get('pairMean')!=='1')||
    ['opt_study','plan','tx','ty','lag','annual','laborYear','draftYear','okun'].some(k=>params.has(k)))return null
  return {topic:'comparison',country,x,y,...(yCountry?{yCountry}:{}),...(from||through?{period:{from,...(through?{through}:{})}}:{}),
    ...(change?{changes:change==='1'?true:change}:{}),...(params.has('pairMean')?{annual:true}:{})}
}
export {validYear}

// A drawer restoration is always a draft. Never read readFilter's fallback
// economy as evidence that the person confirmed that specific country.
export function laborRoute(params:URLSearchParams, countries:string[]) {
  const applied = params.has('laborYear')
  const country = params.get('country')??''
  const year = params.get('draftYear')??params.get('laborYear')??'2023'
  const invalid = !countries.includes(country) || !validYear(year) ||
    ['guide','topic','country','draftYear','laborYear','laborMethod'].some(k=>params.getAll(k).length>1) ||
    (applied && params.has('draftYear')) ||
    (params.has('laborMethod') && params.get('laborMethod')!=='1')
  return {country,year,invalid,confirmed:applied && !invalid && params.get('guide')==='1' && params.get('page')==='research'}
}

type Parsed = Draft | {error:'future'|'denominator'|'population'|'scope'|'country'|'unsupported'|'rate'|'period'|'coverage'|'combined',denominator?:Common,clarify?:Common,missing?:Common & {subject:Subject},
  repair?:Common & AnnualQuestion & {topic:'economies',peer:string,metric:Metric|''},
  mismatch?:{label:[string,string],known:string[],period?:Period,alternative?:Draft,lookup?:SourceLookup}}
const countries:Record<string,string> = {
  美国:'USA',中国:'CHN',日本:'JPN',巴西:'BRA',德国:'DEU',英国:'GBR',
  印度:'IND',韩国:'KOR',墨西哥:'MEX',南非:'ZAF',
}

// The country directory defines coverage. Intl supplies names only, including
// places outside that directory, so an unserved second country cannot vanish.
const supported:Record<string,string>={US:'USA',CN:'CHN',JP:'JPN',BR:'BRA',DE:'DEU',GB:'GBR',IN:'IND',KR:'KOR',MX:'MEX',ZA:'ZAF'}
const regionCodes='AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ')
const places=new Map<string,string>()
for(const locale of ['zh-CN','en']){
  const names=new Intl.DisplayNames([locale],{type:'region',fallback:'none'})
  for(const code of regionCodes){
    const name=names.of(code)?.toUpperCase().replace(/\s/g,'')
    if(name)places.set(name,supported[code]??'')
  }
}
for(const [name,iso] of Object.entries(countries)){places.set(name,iso);places.set(iso,iso)}
for(const [name,iso] of Object.entries({美國:'USA',中國:'CHN',英国:'GBR',UK:'GBR',US:'USA',美国:'USA',大韩民国:'KOR',美利坚合众国:'USA',中华人民共和国:'CHN',
  'U.S.':'USA','U.K.':'GBR',UNITEDSTATESOFAMERICA:'USA',AMERICA:'USA',BRITAIN:'GBR',GREATBRITAIN:'GBR',KOREA:'KOR',
  CHE:'',CAN:'',FRA:'',AUS:'',SGP:'',台湾:'',香港:'',澳门:'',澳洲:'',欧洲:'',欧盟:'',东南亚:'',北美:'',全球:'',世界各地:'',中美洲:'',中东:'',美洲:''}))places.set(name,iso)
const placePattern=new RegExp([...places.keys()].sort((a,b)=>b.length-a.length).map(name=>
  name.replace(/[.*+?^${()|[\]\\]/g,'\\$&')).join('|'),'gu')
const short:Record<string,string>={中:'中国',美:'美国',日:'日本',英:'英国',德:'德国',韩:'韩国',印:'印度'}
// Resolve whole words before removing spaces. IN is a preposition and
// "can you" is a question, not an economy code.
const byIso=Object.fromEntries(Object.entries(countries).map(([name,id])=>[id,name]))
const adjectives:Record<string,string>={AMERICAN:'USA',CHINESE:'CHN',JAPANESE:'JPN',GERMAN:'DEU',
  BRITISH:'GBR',BRAZILIAN:'BRA',INDIAN:'IND',SOUTHKOREAN:'KOR',KOREAN:'KOR',MEXICAN:'MEX',SOUTHAFRICAN:'ZAF'}
function questionTerms(raw:string){
  const text=raw.replace(/[’']S\b/g,'').replace(/\b(?:CAN|COULD|WOULD) (?:YOU|WE|I)\b/g,'')
  const named=text.replace(/\b(?:UNITED (?:STATES(?: OF AMERICA)?|KINGDOM)|SOUTH (?:AFRICAN?|KOREAN?)|NORTH KOREA|GREAT BRITAIN|U\.(?:S\.A|[SK])|[A-Z]+)\b\.?/g,word=>{
    const key=word.replace(/[\s.]/g,'')
    const id=places.get(key)??adjectives[key]??(key==='IN'?'':supported[key])
    return id?byIso[id]:word
  })
  return englishTerms(named)
}
// Preserve economy positions until each measure has been assigned to a clause.
const placeMark='\u0001'
function identifyPlaces(text:string){
  const seen:string[]=[],unknown:string[]=[]
  const marked=text.replaceAll(placeMark,'').replace(/(?:[中美日英德韩印]){2,}(?=两国|三国|双方|对比|比较|近|过去|失业|青年|通胀|实际|GDP|CPI|经济|物价|谁|哪国|的|[0-9])/g,
    letters=>Array.from(letters,letter=>short[letter]).join(''))
    .replace(placePattern,(place,index,source)=>{
      // Never split a common word such as CONSUMER or INDUSTRY at a code.
      if(/^[A-Z]+$/.test(place)){
        const before=source.slice(0,index),after=source.slice(index+place.length)
        if((/[A-Z]$/.test(before)&&!/(?:GDP|CPI|VS|AND|OF|IN)$/.test(before)) ||
          (/^[A-Z]/.test(after)&&!/^(?:GDP|CPI|VS|AND|UNEMPLOYMENT|INFLATION|NOMINAL|REAL)/.test(after)))return place
      }
      const id=places.get(place)
      if(!seen.length&&!unknown.length&&id){
        const before=source.slice(0,index).replace(/请问|请|对比|比较|\d{4}年?/g,'')
        const candidate=/^([\p{Letter}]{2,12}?)(?:和|与|跟|及|、|VS|AND)$/u.exec(before)?.[1]
        if(candidate&&!/GDP|CPI|失业|通胀|利率|青年|税收/.test(candidate))unknown.push(candidate)
      }
      if(id)seen.push(id);else unknown.push(place)
      return placeMark
    })
  return {rest:marked.replaceAll(placeMark,''),marked,seen,unknown}
}

// "年后" excludes the named year. "年以来" and both ends of a range include it.
// Leave unrecognised modifiers in the question for the topic checks below.
function readPeriod(q:string,asOf:number):{rest:string,period?:Period,recent?:boolean,calendar?:boolean}|null {
  const relative=/(今年|去年|前年)|(?:过去|最近|近|这)(\d{1,2}|[一二两三四五六七八九十几])年/.exec(q)
  if(relative){
    if(!Number.isInteger(asOf))return null
    const rest=q.replace(relative[0],'')
    if(/\d|今年|去年|前年/.test(rest))return null
    if(relative[1]){
      const year=String(asOf-['今年','去年','前年'].indexOf(relative[1]))
      return {rest,period:{from:year,through:year}}
    }
    const n=relative[2].replace('两','二').replace('几','五')
    const length=Number(n)||'〇一二三四五六七八九十'.indexOf(n)
    if(length<=0)return null
    const period=completeYears(asOf,length)
    return period?{rest,calendar:true,period}:null
  }
  const pandemic=/(?:在|自)?(?:新冠)?(?:疫情(?:之后|以后|过后|后|以来)|疫后)/.exec(q)
  if(pandemic){
    if(/\d/.test(q))return null
    return {rest:q.replace(pandemic[0],''),period:{from:pandemic[0].endsWith('后')?'2021':'2020'}}
  }
  const range=/(?:在|从|自)?(\d{4})年?(?:至|到|[-–—~])(\d{4})年?(?:期间|之间)?/.exec(q)
  const since=/(?:在|从|自)?(\d{4})年?(之后|以后|后|以来|起|开始|至今|到现在|到目前为止)/.exec(q)
  const single=/在?(\d{4})(?:年度?|(?=$|[^\d年月日元块]))/.exec(q)
  const match=range??since??single
  if(!match){
    if(/\d/.test(q))return null
    if(/(?:回到|恢复到|比|达到)疫情前|从疫情中/.test(q))return {rest:q,period:{from:'2021'}}
    if(/疫情前/.test(q))return null
    return {rest:q}
  }
  const rest=q.replace(match[0],'')
  const after=match===since && match[2].endsWith('后')
  const from=String(+match[1]+Number(after))
  const through=range?.[2]??(match===single?from:undefined)
  if(/\d/.test(rest) || (!range&&!since&&/(?:至|到)$/.test(q.replace(/[?,。!]/g,''))) || !validYear(match[1]) || !validYear(from) ||
    (through && (!validYear(through)||through<from)))return null
  return {rest,period:through?{from,through}:{from}}
}

function suggest(text:string,context:Common):Parsed {
  // Offer a draft, never run a study before explicit confirmation.
  if(/核心|环比|滞后|季度|月度|每月|按月|人均/.test(text))return {error:'unsupported'}
  if(/PPI|大宗商品|出厂价|生产者价格|批发价|商品零售价格指数|仅商品|只看商品|不含服务|剔除服务/.test(text))return {error:'coverage'}
  if(/工资|薪水|薪资|收入/.test(text)){
    if(/物价|涨价|通胀|CPI|生活成本|购买力/.test(text)){
      return {topic:'indicators',...context,metrics:['cpi_inflation'],broad:false,missingIncome:true}
    }
    return {error:'coverage'}
  }
  if(/房价|房租|股价|股票|股市|美股|黄金|汇率|油价|房贷|存银行|比特币|出生率/.test(text))return {error:'coverage'}
  const match=inferInterests(text)
  if(!match){
    const vague=/^(?:请问|我想知道)?(?:这个|那个|目前|现在|整体|大概|的)*(?:情况|状况|形势)?(?:怎么样|如何|好不好|怎样)?[?,。!]*$/.test(text)
    return vague?{error:'unsupported',clarify:context}:{error:'unsupported'}
  }
  if(match.kind==='recovery')return {topic:'recovery',...context}
  if(/同比/.test(text) && !match.metrics.includes('cpi_inflation'))return {error:'unsupported'}
  if(match.metrics.includes('policy_rate') && context.country && context.country!=='USA')return {error:'rate'}
  const relates=/关系|相关|关联|联系|有关|相干|联动|同向|反向|同步|同期|一起(?:涨|跌|变动|变化)|对比|比较|越(?!来).+越|影响|伴随|对应/.test(text)
  const joined=/(?:以及|与|和|跟(?!着)|、|时候|时.)/.test(text) && !/了吗|了没|好找吗|贵吗/.test(text)
  if(!match.broad && match.metrics.length<=2 && (relates || (joined && match.metrics.length===2))){
    const [x,y]=match.metrics
    return {topic:'comparison',...context,x,y:y??''}
  }
  return {topic:'indicators',...context,metrics:match.metrics,broad:match.broad}
}

// Cross-country questions require an explicit measure. Do not infer a
// population, currency basis, interest rate or second measure by similarity.
const comparable:readonly [RegExp,Metric][]=[
  [/通货膨胀率?|通胀率?|CPI涨幅|CPI增速|(?:CPI)?INFLATION(?:RATES?)?|CPI|物价涨幅/g,'cpi_inflation'],
  [/青年失业率|YOUTHUNEMPLOYMENT(?:RATES?)?/g,'youth_unemployment_rate'],
  [/(?:总体|整体)?失业率|UNEMPLOYMENT(?:RATES?)?/g,'unemployment_rate'],
  [/(?:实际)?(?:GDP|国内生产总值|经济)(?:增速|增长率?)|(?:REAL)?GDPGROWTH(?:RATES?)?/g,'gdp_real_growth'],
  [/上网率|互联网使用率|INTERNETUSERS/g,'internet_users_pct'],
  [/账户拥有率|ACCOUNTOWNERSHIP/g,'account_ownership_pct'],
  [/高等教育毛?入学率|TERTIARYENROLL?MENT/g,'tertiary_enrollment'],
  [/(?:医疗)?卫生支出占GDP(?:的)?(?:比重|比例)?|HEALTHEXPENDITURE(?:\(?%OFGDP\)?)?/g,'health_expenditure_pct_gdp'],
  [/数字支付(?:使用率|比例)?|DIGITALPAYMENTS/g,'digital_payments_made_pct'],
  [/(?:每百人)?移动通信订阅数?|MOBILESUBSCRIPTIONS/g,'mobile_subscriptions_per100'],
  [/未就业且未在接受教育或培训的青年比例|(?:青年)?NEET(?:率|比例|RATE(?:\(YOUTH\))?)?/g,'neet_rate'],
]
const pairMeasures:readonly [RegExp,Metric][]=[
  ...comparable,[/联邦基金有效利率|联邦基金利率|FEDFUNDS|政策利率|利率/g,'policy_rate'],
]

// Accept "China CPI" and "CPI in China". Each clause must name exactly one
// economy and one complete measure. Never assign a grouped list by position.
function clauseMeasure(clause:string){
  if(!clause.startsWith(placeMark)&&!clause.endsWith(placeMark))return
  const label=clause.replace(placeMark,'')
  return pairMeasures.find(([pattern])=>label.match(pattern)?.[0]===label)?.[1]
}
function assignedPair(text:string,seen:string[],period?:Period):Parsed|undefined{
  const cleaned=text.replace(/请问|请|我想|研究|分析|查看|对比|比较|看看?|年度|每年|同期|走势|变化|趋势|如何|怎么样|之间|是否|有没有|有何|有什么|什么|有(?=关|联)|是|关系|关联|相关(?:性|系数)?|联系|联动|同步|同向|反向|一起涨跌|的|在|吗|呢|[?。!]/g,'')
  let clauses=cleaned.split(/以及|和|与|跟|及|对|[、,;/&×+]/)
  // Adjacent country-first phrases can also be separated by whitespace alone.
  if(clauses.length===1&&cleaned.startsWith(placeMark)){
    const second=cleaned.indexOf(placeMark,1)
    if(second>1)clauses=[cleaned.slice(0,second),cleaned.slice(second)]
  }
  if(clauses.length!==2)return
  const [x,y]=clauses.map(clauseMeasure)
  if(!x||!y||x===y)return
  const [country,yCountry]=seen
  const rate=[x,y].indexOf('policy_rate')
  if(rate>=0 && seen[rate]!=='USA')return {error:'rate'}
  return {topic:'comparison',country,x,y,...(country===yCountry?{}:{yCountry}),
    ...(rate>=0?{annual:true}:{}),...(period?{period}:{})}
}

function objective(text:string,period?:Period):Objective|'ambiguous'{
  const goals:Objective[]=[]
  if(/平均|年均|均值|\b(?:AVERAGE|MEAN)\b/.test(text))goals.push('mean')
  if(/更多年|多少年|几年更|年份数|年数|\b(?:MORE YEARS|HOW MANY YEARS|MOST YEARS)\b/.test(text))goals.push('count')
  if(/末年|最后一年|最新一年|最近一年|\b(?:LATEST|FINAL|LAST) (?:OBSERVATION|VALUE|READING|YEAR\b)/.test(text))goals.push('last')
  if(/差距|相差|差多少|扩大|缩小|\b(?:GAP|DISTANCE|DIFFERENCE)\b/.test(text)){
    if(!goals.length)goals.push('distance')
  }else if(/趋势|走势|变化|\b(?:TRENDS?|CHANGES?|CHANGED|EVOLVED)\b/.test(text))goals.push('trend')
  if(goals.length>1)return 'ambiguous'
  if(period&&period.from===period.through)return 'last'
  return goals[0]??'mean'
}

function twoEconomies(dated:ReturnType<typeof readPeriod>,seen:string[],asOf:number):Parsed{
  if(!dated)return {error:'period'}
  if(dated.period && +(dated.period.through??dated.period.from)>asOf)return {error:'future'}
  const pair=assignedPair(dated.rest,seen,dated.period)
  if(pair)return pair
  if(seen[0]===seen[1])return {error:'country'}
  const shared=dated.rest.replaceAll(placeMark,'')
  for(const [pattern,metric] of comparable){
    const rest=shared.replace(pattern,'')
    if(rest===shared)continue
    // Leftover qualifiers (e.g. core, monthly, wages, an unlisted country)
    // make a generic comparison misleading. Only allow connective wording.
    if(rest.replace(/在更多年份|更多年份?|多少年|几年|年份数|有|共同年|较高|绝对|水平|年数|末年|最后一年|最新一年|走势|均值|扩大|缩小|拉大|收窄|还是|了|请问|请|比较|对比|相比|哪个国家|哪个|哪国|谁|两国|两地|经济体|分别|年度|每年|平均值?|年均|变化|差异|差距|相差|差|逐年|趋势|情况|如何|怎样|怎么样|多少|更|最|高|低|快|慢|看|与|和|跟|及|比|于|的|从|在|吗|呢|AND|VS\.?|VERSUS|COMPARE|WHAT(?:IS|WAS)|THE|GAP|DIFFERENCE|BETWEEN|IN|FOR|FROM|ANNUAL|AVERAGE|[、,:。?!·/&]/g,''))continue
    const period=dated.period?{from:dated.period.from,through:dated.period.through??String(asOf)}:undefined
    return {topic:'economies',country:seen[0],peer:seen[1],metric,...(period?{period}:{})}
  }
  return {error:'country'}
}

// The overview includes full history for headline cards. Other cards may
// carry only a latest value, in which case coverage is unknown, not zero.
export function comparableYears(cards:(Card|undefined)[],range:Span,period:Period){
  const [first,second]=cards.map(card=>card?.latest?.frequency==='annual' && card.points.length?
    new Set(series(card,range).filter(p=>p.value!==null).map(p=>p.period)):null)
  if(!first || !second)return
  const common=new Set([...first].filter(date=>second.has(date)).map(date=>date.slice(0,4)))
  return [...common].filter(year=>year>=period.from && (!period.through||year<=period.through)).sort()
}

type Dated = NonNullable<ReturnType<typeof readPeriod>>
type Review = (label:[string,string],alternative?:Draft,error?:'country'|'coverage'|'unsupported'|'future'|'period')=>Parsed

function countryReview(seen:string[],unknown:string[],question:string|undefined,context:Common,review:Review){
  if(unknown.length){
    const names=unknown.join('、')
    const clean=question?.replace(/比较|对比|相比|差距|两国|与|和|及|跟|VS|AND|[、,]/g,'')
    const suggested=clean && seen.length===1 && !/名义|现价|城镇|调查|登记|核心|季度|月度/.test(clean)?
      suggest(clean,context):undefined
    return review([names+' 暂未收录，请选择已收录的经济体。',names+' is not covered. Choose a covered economy.'],
      suggested && 'topic' in suggested && suggested.topic==='indicators'?suggested:undefined)
  }
  if(seen.length>2)return review(['请保留一个或两个不同的经济体。','Choose one or two distinct economies.'])
}

// A single-economy draft may offer a related series. Comparisons must
// preserve the original definition on both sides.
function definitionReview(q:string,dual:boolean,context:Common|undefined,review:Review):Parsed|undefined{
  if(/不要|不看|而非|(?<!是)不是|不用|不查|非青年|不包括|NOT|INSTEAD|EXCEPT/.test(q)){
    return review(['请单独写出要查的口径，以免选中已排除的指标。','Specify the requested measure alone to avoid selecting an excluded definition.'],undefined,'unsupported')
  }
  const gap=definitionGap(q)
  if(gap)return review(gap,undefined,'unsupported')
  // Don't let an unknown English qualifier disappear behind a known indicator.
  if(/[A-Z]/.test(q.replace(/GDP|CPI|NEET|FEDFUNDS|PPI/g,'')))return {error:'unsupported'}
  const gdp=/GDP|国内生产总值/.test(q)||(!dual && /经济增长/.test(q))
  if(gdp && /名义|现价|NOMINAL/.test(q)){
    if(dual)return review(['未收录名义 GDP 指标，请核对两国的比较口径。','Nominal GDP is unavailable. Review the definition for both economies.'],undefined,'coverage')
    const growth=/增速|增长|增幅|GROWTH/.test(q)
    return review([growth?'暂未收录名义 GDP 增速。实际增速扣除了价格变化。':'暂未收录名义 GDP。实际 GDP 使用不变价。',
      growth?'Nominal GDP growth is unavailable. Real growth adjusts for price changes.':'Nominal GDP is unavailable. Real GDP uses constant prices.'],
      context?{topic:'indicators',...context,metrics:[growth?'gdp_real_growth':'gdp_real_level'],broad:false}:undefined,'coverage')
  }
  if(/城镇|调查|登记|农村|城乡/.test(q)&&/失业/.test(q)){
    if(dual)return review(['无法按所问分组比较失业率，请核对两国的比较口径。','This unemployment breakdown is unavailable for comparison.'],undefined,'coverage')
    return review([(/城镇调查/.test(q)?'未收录城镇调查失业率。':'未收录该分组的失业率。')+'总体失业率覆盖的人群与所问口径不同。','This unemployment breakdown is unavailable. Headline unemployment covers a different population.'],
      context?{topic:'indicators',...context,metrics:['unemployment_rate'],broad:false}:undefined,'coverage')
  }
}

function comparisonQuestion(q:string,detected:Dated|null,seen:string[],asOf:number,review:Review,raw:string):Parsed{
  const result=twoEconomies(detected,seen,asOf)
  if('topic' in result&&result.topic==='economies'){
    const intent=objective(raw,result.period)
    if(intent==='ambiguous')return review(['请先选择一个比较目标，再切换目标查看另一项。','Choose one comparison goal first, then switch to the other.'],undefined,'unsupported')
    return {...result,intent,...(detected?.calendar?{timeMode:'calendar' as const}:{})}
  }
  if('topic' in result || result.error==='rate')return result
  if(result.error==='period')return review(['请核对起止年份和先后顺序。','Check the comparison years and their order.'],undefined,'period')
  if(result.error==='future')return review(['超出本批次的读取年份，请改选历史年份。','The dates exceed the batch year. Choose earlier years.'],undefined,'future')
  return review(/平均|累计|总体差/.test(q)?['可按年对照差距，请确认是否要逐年比较。','Specify whether to compare yearly differences.']:
    ['请写明两国共用的年度指标，或分别写出国家和指标，例如“中国的 CPI 和美国的政策利率”。','Name one annual measure for both economies, or specify each pair, e.g. “China CPI and US policy rate”.'])
}

const crossSection=/各国|不同国家|跨国|不同经济体/

function referenceQuestion(q:string,subject:Subject,country:string,asOf:number):Parsed{
  if(crossSection.test(q))return {error:'country'}
  if(/关系|相关|有关|关联|同向|联动|影响/.test(q) || /税/.test(q) && /失业率|通胀|物价|利率|经济增长/.test(q))return {error:'combined'}
  const fiscal=q.replace(/4月?(?:至|到|[-–—~])(\d{1,2}月)/,'$1')
  const month=/(\d{1,2})月/.exec(fiscal)
  if(month && (+month[1]<1 || +month[1]>12))return {error:'period'}
  const dates=fiscal.replace(/\d{1,2}月/,'').replace(/财年/g,'年')
    .replace(/(?:跟|和|与|较|比|比起)去年(?:同期)?(?:相比)?|去年同期相比/g,'')
  const dated=readPeriod(dates,asOf)
  if(!dated)return {error:'period'}
  const context={country,subject,...(dated.period?{period:dated.period}:{})}
  if(['homes','rents','wages','energy','stocks','exchange','fiscal'].includes(subject)){
    return {error:'coverage',missing:context}
  }
  const latest=!dated.period || (dated.period.from===String(asOf) && dated.period.through===String(asOf))
  return {topic:'reference',...context,window:referenceWindow(q,latest),...(month?{month:+month[1]}:{})}
}

// Employment accepts one endpoint or two consecutive years.
function laborPeriod(q:string){
  const years=q.match(/\d{4}/g)??[]
  if(!years.length)return {rest:q}
  const year=years.at(-1)!
  if(!validYear(year)||years.length>2||(years.length===2 && +years[0]+1!==+year))return null
  return {rest:q.replace(/\d{4}年?/g,'').replace(/至|到|–|-/,''),year}
}

function presetQuestion(dated:Dated & {year?:string},labor:boolean,country:string,asOf:number):Parsed{
  const {rest:natural,period,recent,year}=dated
  const normalized=natural.replace(/[?,。!]/g,'')
  const q=labor?normalized.replace(/(?:各自?|分别)?(?:是多少|有多少|多少|相差多少|差多少|比较)$/,''):normalized
  const context={country,...(period?{period}:{})}
  function recommendation():Parsed {
    const result=suggest(natural,context)
    // A public indicator window such as “近五年” must not expand when the
    // link is opened next year. Preserve the open-ended convention for pairs.
    if(recent && period && 'topic' in result && result.topic==='indicators')
      return {...result,period:{...period,through:String(asOf)}}
    return result
  }
  const job=/失业/.test(q), prices=/通胀|通货膨胀|CPI/.test(q)
  const topics:(Preset|'labor')[] = []
  if(labor)topics.push('labor')
  if(job && prices)topics.push('phillips')
  if(job && /增长|GDP|增速/.test(q))topics.push('okun')
  if(prices && /利率|FEDFUNDS/.test(q))topics.push('policy_rate')
  if(crossSection.test(q)){
    if(!/上网率|互联网使用率/.test(q) || !/账户拥有率/.test(q))return {error:'unsupported'}
    topics.push('financial_inclusion')
  }
  // The Phillips and Okun presets use headline unemployment. Preserve an
  // explicitly named population instead of substituting the preset's series.
  if(!labor && /青年|年轻|毕业|应届/.test(q))return recommendation()
  const other = q.replace(/不同经济体|不同国家|各国|跨国|互联网使用率|上网率|账户拥有率|通货膨胀|通胀|CPI|总体|整体|总失业率|全体|青年|年轻人|失业率?|实际|经济|GDP|增长|增速|放缓|减速|时|联邦基金有效利率|政策利率|利率|FEDFUNDS|请问|的|和|与|在|是|什么|如何|关系|关联|相关|否|同向|有关|吗|也|跟着|同步|变化|下降|上升|了吗|相比|怎样|有/g,'')
  if(topics.length>1 || (labor && other))return {error:'unsupported'}
  if(!topics.length || other)return recommendation()
  const topic=topics[0]
  if(topic==='financial_inclusion'){
    if(period)return {error:'unsupported'}
    return country ? {error:'country'} : {topic,country:''}
  }
  if(topic==='policy_rate' && country && country!=='USA')return {error:'rate'}
  return topic==='labor'?{topic,country,...(year?{year}:{})}:{topic,...context}
}

function laborLookup(q:string,asOf:number):Parsed|undefined{
  const p=/劳动(?:力)?参与率|劳参率|LFPR/.test(q)
  const e=/就业人口(?:比例|比重|比率|占比|比)|就业占比/.test(q)
  const check=/失业率/.test(q)&&/找到工作|更多人就业|就业人数|PEOPLE.*(?:WORK|JOB|就业形势|EMPLOYED)/.test(q)
  if(!p&&!e&&!check&&!q.includes('就业率'))return
  const {rest,seen,unknown}=identifyPlaces(q.replace(/(?<!\d)(?:AGES?|AGED)?15(?:岁及以上|\+|ANDOVER|ANDABOVE)/g,''))
  if(unknown.length||seen.length>1)return {error:'country'}
  if(/青年|年轻|男|女|性别|老人|老年|MAN|MEN|MALE|SEX|GENDER|AGES|季度|月|按季|城镇|农村|学生|毕业|[0-9]岁/.test(rest)||
      /人数|COUNT|NUMBER/.test(rest)&&(!check||p||e))return {error:'population'}
  const dated=readPeriod(rest,asOf)
  if(!dated)return {error:'period'}
  const period=dated.period
  if(period&&Number(period.through??period.from)>asOf)return {error:'future'}
  const scope={country:seen[0]??'',...(period?{period}:{})}
  if(q.includes('就业率'))return {error:'denominator',denominator:scope}
  if(/平均|均值|相关|回归|CPI|GDP|收入|利率|工资|增长率|人均|总人数|剔除|去掉|减去/.test(rest))return {error:'unsupported'}
  return {topic:'shares',share:check||p&&e||q.includes('失业率')?'check':p?'p':'e',...scope}
}

export function parseQuestion(text:string,asOf=NaN):Parsed {
  const raw=text.normalize('NFKC').trim().toUpperCase().replace(/\s+/g,' ')
  const q = questionTerms(raw.replace(/SL\.TLF\.CACT\.ZS|LABOU?R PARTICIPATION(?: RATE)?/g,'劳动参与率')
    .replace(/SL\.EMP\.TOTL\.SP\.ZS|EMPLOYMENT SHARE/g,'就业人口比')).replace(/\s/g,'').replace(/COVID-?19|新冠(?:肺炎)?(?:疫情)?/g,'疫情').replaceAll('稅','税')
  if(/预测|明天|明年|未来|接下来|下个月|将来|会继续|还会不会|证明|导致|因果|政策效果|显著/.test(q))return {error:'scope'}
  const supplement=laborLookup(q,asOf)
  if(supplement)return supplement
  if(/SOFR|国债利率|国债收益率|贷款|存款|目标|BIS|中点|LPR/.test(q))return {error:'rate'}
  const {rest,marked,seen,unknown}=identifyPlaces(q)
  const country=seen[0]??''
  const dual=seen.length===2
  const detail=!dual?measurement(rest):undefined
  const detected=readPeriod(dual&&!unknown.length?marked:detail?.text??rest,asOf)
  const periodHint=detected?.period
  const hint=periodHint && detected?.recent?{...periodHint,through:String(asOf)}:periodHint
  const review:Review=(label,alternative,error='country')=>
    ({error,mismatch:{label,known:seen,period:hint,alternative}})
  const issue=countryReview(seen,unknown,detected?.rest,{country,period:hint},review)
  if(issue)return issue
  const lookup=!dual&&sourceLookup(rest,country)
  if(lookup){
    const label:[string,string]=lookup.metric==='gdp_real_level_usa'?
      ['美国实际 GDP 有季度水平值。本方案按年分析，可核对季度原表。','US real GDP levels are available quarterly. This plan is annual. Check the quarterly series.']:
      ['国际政策利率可按所选经济体核对。联邦基金有效利率示例仅限美国。','Check the international policy rate for this economy. The federal funds example is US-only.']
    return {error:'unsupported',mismatch:{label,known:seen,lookup}}
  }
  const vague=/谁表现更?好|哪国表现更?好|谁更好|PERFORM(?:ED|S)?BETTER|DIDBETTER|BETTER/
  if(detected&&(vague.test(rest)||!dual&&/谁(?:更|较)?[高低]|哪国(?:更|较)?[高低]|\b(?:WHICH|WHO)\b.*\b(?:HIGHER|LOWER)\b/.test(raw))){
    const clean=detected.rest.replace(vague,'')
    const attempt=twoEconomies({...detected,rest:clean},seen,asOf)
    const empty=!clean.replaceAll(placeMark,'').replace(/比较|和|与|的|[?,。!]/g,'')
    const metric='topic' in attempt&&attempt.topic==='economies'?attempt.metric:''
    const target=objective(raw,hint)
    if((empty||metric)&&(!hint||+(hint.through??hint.from)<=asOf))return {error:'country',repair:{
      topic:'economies',country,peer:seen[1]??'',metric,period:hint,timeMode:detected.calendar?'calendar':undefined,
      intent:vague.test(rest)||target==='ambiguous'?undefined:target}}
  }
  const mismatch=definitionReview(rest,dual,detected?{country,period:hint}:undefined,review)
  if(mismatch)return mismatch
  if(detail){
    if(detail.invalid)return review(['本方案解释增速每高 1 个百分点的样本差异，请核对数量和单位。','This plan describes a one-percentage-point difference in growth. Check the amount and unit.'],undefined,'unsupported')
    if(!detected)return {error:'period'}
    if(!describesOkun(detected.rest))return {error:'unsupported'}
    const {year}=detail
    if(year&&(!validYear(year)||+year>asOf))return {error:+year>asOf?'future':'period'}
    if(periodHint&&Number(periodHint.through??periodHint.from)>asOf)return {error:'future'}
    return {topic:'okun',country,...(periodHint?{period:periodHint}:{}),...(year?{omitYear:year}:{})}
  }
  if(dual)return comparisonQuestion(rest,detected,seen,asOf,review,raw)
  if(country && /^(?:和|与|跟|及|、|VS|AND)[\p{Letter}]{2,10}(?:的|[0-9]|近|过去|失业率|CPI|GDP|通胀)/u.test(detected?.rest??rest))
    return review(['另一个对象尚未确认，请核对国家名称。','The second subject is unclear. Check the economy names.'])
  const single=rest.replace(/15(?:岁)?(?:至|到|[-–—~])24岁/g,'青年').replace(/\d+(?:元|块钱?)/g,'钱')
  const subject=identifySubject(single)??inferSubject(single)
  if(subject && !(subject==='wages' && /物价|涨价|通胀|CPI|生活成本|购买力/.test(single))){
    return referenceQuestion(single,subject,country,asOf)
  }
  if(/国债/.test(single))return {error:'rate'}
  const labor = /青年|年轻人/.test(single) && /失业/.test(single) && /总体|整体|总失业|全体/.test(single)
  if(labor){
    const dated=laborPeriod(single)
    return dated?presetQuestion(dated,true,country,asOf):{error:'unsupported'}
  }
  // Only age and currency normalization can change the period we already read.
  const dated=single===rest?detected:readPeriod(single,asOf)
  return dated?presetQuestion(dated,false,country,asOf):{error:'period'}
}

// Resolve names with the same vocabulary and exclusion list as explicit plans.
export function questionPlaces(raw:string){
  // Keep word boundaries. MINUS ends in US and a modal CAN is not Canada.
  return identifyPlaces(questionTerms(raw.toUpperCase().replace(/\b(?:MINUS|CAN)\b/g,' ')))
}
