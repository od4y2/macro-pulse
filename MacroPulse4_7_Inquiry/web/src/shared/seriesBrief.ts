import { bilingual } from './bilingual.ts'
import type {Metric} from './model.ts'

export type Observation={period:string,value:number}
export type Brief={title:string,text:string,note?:string,span:string,limited?:boolean}
export type Describe=(period:string)=>string

// Name the actual denominator in the reading, even where a control uses a short label.
const subjects:Record<Metric,[string,string]>={
  gdp_real_growth:['实际 GDP 增速','Real GDP growth'],
  cpi_inflation:['通胀率','Inflation'],
  unemployment_rate:['失业率','Unemployment'],
  youth_unemployment_rate:['青年失业率','Youth unemployment'],
  policy_rate:['政策利率','The policy rate'],
  policy_rate_international:['政策利率','The policy rate'],
  account_ownership_pct:['成年人账户拥有率','Account ownership among adults'],
  digital_payments_made_pct:['过去一年使用数字支付或收款的成年人占比','The share of adults who made or received digital payments in the past year'],
  gdp_real_level:['实际 GDP','Real GDP'],
  gdp_real_level_usa:['实际 GDP','Real GDP'],
  health_expenditure_pct_gdp:['卫生支出占 GDP 比重','The health spending share of GDP'],
  internet_users_pct:['互联网使用率','Internet use'],
  mobile_subscriptions_per100:['每百人移动通信订阅数','Mobile subscriptions per 100 people'],
  neet_rate:['未就业且未接受教育或培训的青年占比','The youth NEET rate'],
  tertiary_enrollment:['高等教育毛入学率','Gross tertiary enrollment'],
}
export const subject=(metric:Metric,zh:boolean)=>subjects[metric][zh?0:1]
const fixed=new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2,useGrouping:false})
export const readingText=(v:number)=>v!==0&&Math.abs(v)<.01?String(+v.toPrecision(3)):fixed.format(v)
export const amount=(v:number)=>String(+readingText(Math.abs(v)))
export const isLevel=(m:Metric)=>m==='gdp_real_level'||m==='gdp_real_level_usa'
export function unitOf(m:Metric,zh:boolean,index=false){
  return index?(zh?' 个指数点':' index points'):m==='mobile_subscriptions_per100'?
    (zh?' 户/百人':' subscriptions per 100 people'):(zh?' 个百分点':' pp')
}

const caveats:Record<Metric,[string,string]>={
  health_expenditure_pct_gdp:['占比也受 GDP 变化影响，不能据此判断人均医疗支出。','GDP also affects this share. It cannot tell us spending per person.'],
  mobile_subscriptions_per100:['一人可以有多个订阅，超过 100 也不代表人人都在使用。','One person can hold several subscriptions. A count above 100 does not imply universal access.'],
  tertiary_enrollment:['毛入学率计入所有年龄的在校生，不能直接当作适龄人口的入学比例。','Gross enrollment includes students of all ages, so it can exceed the share enrolled among people of typical college age.'],
  internet_users_pct:['这里统计使用互联网的人口占比，不能据此比较网速或使用时长。','Population shares describe internet use. They say nothing about connection quality or time online.'],
  account_ownership_pct:['调查记录成年人是否有账户，无法说明使用频率。','The survey measures whether adults have an account. It does not measure frequency of use.'],
  digital_payments_made_pct:['两轮调查之间没有逐年读数，无法确定变化发生在哪一年。','Survey waves leave the timing of any change between them unknown.'],
  neet_rate:['分母包括所有同龄青年，退出劳动力市场的青年也可能计入。','This is a share of all young people, including those outside the labor force.'],
  youth_unemployment_rate:['分母为 15–24 岁劳动力，含就业者和失业者。','The denominator is the labor force aged 15–24.'],
  unemployment_rate:['还要结合劳动参与率，才能判断失业率变化是否伴随更多人就业。','Labor force participation helps distinguish changes in employment from people entering or leaving the labor force.'],
  gdp_real_level_usa:['比较的是季调年率水平，季度间的变幅没有再折算成年率。','The levels are seasonally adjusted annual rates. The change between them is not annualized.'],
  gdp_real_level:['按不变价衡量，变化反映实际产出。','Constant prices isolate changes in real output.'],
  gdp_real_growth:['增速为正时，即使增速回落，实际产出仍在增长。','With positive growth, output still expands even if growth slows.'],
  cpi_inflation:['通胀率降到零以下，年均物价才会低于上年。','Annual average prices fall only when inflation is negative.'],
  policy_rate:['月度读数不能还原月内每一次利率调整。','Monthly readings do not capture every rate decision within a month.'],
  policy_rate_international:['各地政策工具不同，仅凭利率高低无法判断政策松紧。','Policy instruments differ. Rate levels alone cannot establish how restrictive policy is.'],
}

export function context(m:Metric,zh:boolean,ids:string[],start:string,end:string){
  if(m==='policy_rate_international'&&ids.includes('CHN')&&start<'2019-08'&&end>='2019-08')return zh?
    '中国在 2019 年 8 月从一年期贷款基准利率切换到一年期 LPR，跨越这次调整的变化需分段看。':
    'China switched from the one-year benchmark lending rate to the one-year LPR in August 2019. Interpret the two segments separately.'
  return caveats[m]?.[zh?0:1]
}

const calendar=(s:string,zh:boolean)=>zh&&/^\d{4}$/.test(s)?s+' 年':s
function direction(move:number,zh:boolean){
  const t=bilingual(zh)
  return move>0?t('上升','rose'):move<0?t('下降','fell'):t('持平','held steady')
}

function comparisonWindow(metric:Metric,first:Observation,prev:Observation,last:Observation,date:Describe,zh:boolean){
  const name=subject(metric,zh)
  const from=date(first.period),to=date(last.period)
  const year=(s:string)=>calendar(s,zh)
  const net=last.value-first.value,move=last.value-prev.value
  const level=isLevel(metric)
  const close=!level&&metric!=='mobile_subscriptions_per100'&&Math.abs(move)<.005
  const span=from+' – '+to
  const comparison=net>0?(zh?'高于':'above'):net<0?(zh?'低于':'below'):(zh?'回到':'at')
  const change=level?amount(net/first.value*100)+'%':amount(net)+unitOf(metric,zh)
  const baseline=zh?year(to)+'比 '+year(from)+(net?(net>0?'高 ':'低 ')+change:'没有变化')+'。':
    'Compared with '+from+', the reading in '+to+' was '+(net?change+(net>0?' higher':' lower'):'unchanged')+'.'
  return {metric,first,prev,last,date,year,zh,move,net,level,close,comparison,from,to,baseline,span,name}
}
type WindowReading=ReturnType<typeof comparisonWindow>

// A change in the growth rate and a change in output or prices have different subjects.
function rateTitle({metric,name,close,last,prev,move,zh}:WindowReading,what:string){
  const t=bilingual(zh)
  if(close)return name+t('与上次观测基本持平',' was little changed from the previous observation')
  if(last.value>0&&move<0)return what+(metric==='gdp_real_growth'?
    t('仍在增长，增速放缓',' kept growing, but more slowly'):t('仍在上涨，涨幅收窄',' kept rising as inflation eased'))
  if(last.value<0&&move>0)return what+t('仍在下降，但降幅收窄',' fell at a slower rate')
  if(last.value>0&&prev.value<=0)return what+t('转为上升',' turned upward')
  if(last.value<0&&prev.value>=0)return what+t('转为下降',' turned downward')
}

function trendTitle(w:WindowReading,points:Observation[],what:string){
  const {name,zh,year,from,comparison,net,move,close,last}=w
  if(close&&points.length>2&&Math.abs(net)>=.01){
    return zh?name+'近期基本持平，仍'+comparison+' '+year(from)+'的水平':
      name+' was little changed and remained '+comparison+' its '+from+' level'
  }
  const title=what&&rateTitle(w,what)
  if(title)return title
  if(points.length>2){
    const earlier=points.slice(0,-1)
    const peak=earlier.every(p=>p.value<last.value),low=earlier.every(p=>p.value>last.value)
    if(peak||low)return zh?name+'达到所选期内'+(peak?'最高点':'最低点'):name+' reached its '+(peak?'highest':'lowest')+' level in this period'
    if(move&&move*net<=0){
      const verb=zh?(move>0?'回升':'回落'):(move>0?'rebounded':'fell back')
      return zh?name+verb+(net?'，仍':'，已')+comparison+'起点水平':
        name+' '+verb+' and is '+(net?'still ':'back ')+comparison+' its starting level'
    }
    if(!move&&net)return zh?name+'近期持平，仍'+comparison+'起点水平':name+' held steady '+comparison+' its starting level'
  }
  return name+(zh?'':' ')+direction(move,zh)
}

function recentChange({move,net,prev,first,zh,date,year,level,metric,close}:WindowReading,long:boolean){
  if(!long||close||!move)return ''
  const prior=prev.value-first.value
  return move*prior<0&&net*prior>0?(zh?'最近一次变化抵消了此前部分'+(prior>0?'涨幅':'降幅')+'。':
    ' The last move partly reversed the earlier '+(prior>0?'rise':'fall')+'.'):
    (zh?'与 '+year(date(prev.period))+'相比'+(move>0?'上升':'下降')+(level?'':' '+amount(move)+unitOf(metric,zh))+'。':
      ' Since '+date(prev.period)+' it '+(move>0?'rose':'fell')+(level?'':' by '+amount(move)+unitOf(metric,zh))+'.')
}

function priceChange({move,prev,last,to,date,year,zh,metric}:WindowReading,adjacent:boolean){
  const value=(v:number)=>readingText(v)+'%'
  const before=date(prev.period)
  const pair=zh?year(before)+'和 '+year(to)+'的 CPI 涨幅分别为 '+value(prev.value)+' 和 '+value(last.value)+'。':
    'CPI inflation was '+value(prev.value)+' in '+before+' and '+value(last.value)+' in '+to+'. '
  const step=direction(move,zh)
  const size=move?' '+amount(move)+unitOf(metric,zh):''
  const delta=zh?(adjacent?'涨幅较上年':'两次观测之间，涨幅')+step+size+'。':
    'Inflation '+step+(move?' by'+size:'')+(adjacent?' year over year. ':' between observations. ')
  return pair+delta
}

function rateBrief(w:WindowReading,title:string,what:string,long:boolean):Brief{
  const {last,prev,zh,metric,name,close,date,to,baseline,span}=w
  const adjacent=Number(last.period.slice(0,4))===Number(prev.period.slice(0,4))+1
  const t=bilingual(zh)
  const meaning=what+(last.value>0?t('高于',' exceeded'):last.value<0?t('低于',' fell below'):t('持平于',' matched'))+t('上年。',' the previous year’s level.')
  if(metric==='cpi_inflation'){
    if(!adjacent)title=zh?'两个观测年之间缺少读数，无法判断逐年变化':'Missing years prevent a year-by-year comparison'
    return {title,text:priceChange(w,adjacent)+(long?baseline:''),span,note:adjacent&&!title.startsWith(what)?meaning:''}
  }
  if(close&&adjacent&&last.value.toFixed(2)===prev.value.toFixed(2)&&Math.abs(last.value)>=.01){
    const rateText=last.value.toFixed(2)+'%'
    const period=date(prev.period)+(zh?' 和 ':' and ')+to
    const text=zh?period+' 年的'+name+'都约为 '+rateText+'。':
      name+' was about '+rateText+' in both '+period+'. '
    return {title,text:text+(long?baseline:''),span,note:meaning}
  }
  return {title,text:baseline+recentChange(w,long),span,note:title.startsWith(what)?'':meaning}
}

// Compare observed endpoints, never assume an intervening reading or a consecutive run.
export function seriesBrief(metric:Metric,iso:string,points:Observation[],date:Describe,zh:boolean):Brief|null{
  const first=points[0],last=points.at(-1),prev=points.at(-2)
  if(!first||!last||points.some((p,i)=>!Number.isFinite(p.value)||i>0&&p.period<=points[i-1].period))return null
  if(!prev){
    const name=subject(metric,zh),to=date(last.period)
    const unit=metric==='gdp_real_level_usa'?(zh?' 十亿链式美元（2017 年，季调年率）':' billion chained 2017 USD, SAAR'):
      metric==='gdp_real_level'?(zh?' 不变价本币':' in constant local currency'):
        metric==='mobile_subscriptions_per100'?unitOf(metric,zh):'%'
    return {span:to,title:zh?'只有一期记录，无法判断'+name+'的走势':'One observation cannot establish a trend',
      text:calendar(to,zh)+' · '+last.value+unit,limited:true}
  }
  if(isLevel(metric)&&first.value<=0)return null
  const w=comparisonWindow(metric,first,prev,last,date,zh)
  const what=metric==='gdp_real_growth'?(zh?'实际产出':'Real output'):metric==='cpi_inflation'?(zh?'年均物价':'Average prices'):''
  const title=trendTitle(w,points,what)
  const long=points.length>2
  if(what)return rateBrief(w,title,what,long)
  const note=context(metric,zh,[iso],first.period,last.period)
  return {title,text:w.baseline+recentChange(w,long),span:w.span,note}
}
