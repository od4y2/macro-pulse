import { bilingual } from '../shared/bilingual.ts'
import { pairedHistory, type Reading, type Readings } from './briefingEvidence.ts'
import type { Metric } from '../shared/model.ts'

export type Angle={
  label:string, title:string, observation:string, meaning:string,
  method:string, watch:string, refs:Reading[], inputs?:ReturnType<typeof pairedHistory>
}
const digits=new Intl.NumberFormat('en-US',{maximumFractionDigits:2})
const num=(x:number)=>digits.format(x)
export const percent=(x:number)=>x!==0 && Math.abs(x)<.01?(x<0?'−':'')+'<0.01%':num(x)+'%'
const diff=(a:number,b:number)=>Number((a-b).toFixed(10))
const change=(r:Reading)=>r.prior===undefined?null:diff(r.value,r.prior)
const pp=(x:number,zh:boolean)=>{
  const n=Math.abs(x)
  return (n>0 && n<.01?(zh?'不足 0.01':'less than 0.01'):num(n))+
    (zh?' 个百分点':n===1?' percentage point':' percentage points')
}
function movement(x:number,zh:boolean){
  if(!x)return zh?'持平':'was unchanged'
  return (zh?x>0?'上升 ':'下降 ':x>0?'rose by ':'fell by ')+pp(x,zh)
}
function growthHeadline(g:Reading,zh:boolean){
  const d=change(g)
  if(g.value===0)return zh?'经济零增长':'Output flat'
  if(g.value<0){
    if(g.prior!==undefined && g.prior>0)return zh?'经济由增长转为收缩':'Growth turns to contraction'
    return zh?'经济收缩':'Output contracts'
  }
  if(g.prior!==undefined && g.prior<0)return zh?'经济恢复增长':'Growth resumes'
  if(d===null)return zh?'经济增长':'Output grows'
  if(Math.abs(d)<.01)return zh?'经济增速持稳':'Growth holds steady'
  return zh?d>0?'经济增长加快':'经济增长放缓':d>0?'Growth picks up':'Growth slows'
}

// Both the lead and the detailed angle use the same aligned, like-source pair.
// Only the detailed explanation additionally requires a nonnegative prior gap.
function laborFacts(g:Reading,u?:Reading,youth?:Reading){
  const y=u&&youth?.source===u.source?youth:undefined
  const d=change(g),jobs=u?change(u):null,yd=y?change(y):null
  const gap=u&&y&&y.value>u.value?diff(y.value,u.value):null
  const opposite=yd!==null&&jobs!==null&&yd*jobs<0
  const steady=d!==null&&Math.abs(d)<.01&&g.value>0&&g.prior!>0
  const pressure=steady&&!!gap&&jobs!==null&&jobs>0
  const jobTrend=jobs!==null&&Math.abs(jobs)>=.01
  return {g,u,y,d,jobs,yd,gap,opposite,steady,pressure,jobTrend}
}
type LaborFacts=ReturnType<typeof laborFacts>

function generalEmployment(g:Reading,u:Reading,d:number|null,zh:boolean):Angle{
  const ongoing=g.value>0
  const tension=d!==null && ((ongoing && d>0) || (g.value<0 && d<0))
  const first=zh?
    '实际 GDP 衡量整个经济的产出。企业可以靠增加工时或提高效率来扩大产出，也可以靠增聘员工。':
    'Firms can raise output by adding hours, improving productivity or hiring more people.'
  const watch=zh?'把新增岗位和劳动参与率放在一起看。如果失业率下降的同时，更多人进入劳动力市场，才更能说明就业机会在增加。':
    'Check hiring alongside participation. A fall in unemployment is more encouraging when more people are also entering the workforce.'
  return {
    label:zh?'就业':'Work',
    title:zh?tension?'为什么经济和就业会走向不同方向？':'工作机会跟上经济变化了吗？':
      tension?'Why can output and unemployment move together?':'How is the labour market keeping up?',
    observation:zh?`实际 GDP 增速为 ${percent(g.value)}，总体失业率为 ${percent(u.value)}${d===null?'':'，较上年'+movement(d,zh)}。`:
      `Real GDP growth was ${percent(g.value)}. Unemployment stood at ${percent(u.value)}${d===null?'':' and '+movement(d,zh)+' from a year earlier'}.`,
    meaning:zh?first+'对求职者而言，新增职位更直接地决定了可选机会。':first+' For a job seeker, the number of openings is the more immediate signal.',
    method:zh?'失业率还受求职人数影响。若更多人开始找工作，新增岗位与失业率上升可能同时出现。':
      'The unemployment rate depends on how many people are looking for work. Hiring and unemployment can both rise when more people start looking.',
    refs:[u,g],watch,
  }
}

function youthProspects(opposite:boolean,easing:boolean,ongoing:boolean,zh:boolean){
  const t=bilingual(zh)
  if(opposite&&easing)return t('总体失业率上升时，青年失业率反而下降。只看全国平均，容易错过年轻人求职处境的改善。',
    'Youth unemployment fell even as the overall rate rose. The national average misses that improvement for younger workers.')
  if(opposite)return t('总体失业率下降时，青年失业率反而上升。在职员工的稳定感和初次求职者的压力可能同时存在。',
    'Youth unemployment rose even as the overall rate fell. Established workers and first-time applicants may be having very different experiences.')
  if(easing)return t('年轻劳动者的失业率有所回落。但要判断毕业生是否更容易找到第一份工作，还要看有多少人留在劳动力市场。',
    'Youth unemployment eased. To judge whether first jobs are easier to find, check how many young people stayed in the workforce.')
  if(ongoing)return t('一家工厂接到更多订单，可以先让熟手加班，也可以招新人。两种做法都能增加产出，只有后者直接给求职者增加了机会。',
    'A factory can fill new orders with overtime or with new hires. Both raise output, but only the second creates openings for applicants.')
  return t('订单减少时，企业可能先减少招聘。对找第一份工作的人和已经在岗的人，同一次收缩的影响可能不同。',
    'A business facing fewer orders may pause recruitment first. New applicants and existing staff can experience the same slowdown differently.')
}

function employment(u:Reading,{g,y,jobs:d,yd,gap,opposite}:LaborFacts,zh:boolean):Angle{
  if(!y||!gap||(u.prior!==undefined&&y.prior!==undefined&&y.prior<u.prior))return generalEmployment(g,u,d,zh)
  const spread=yd!==null && d!==null?diff(yd,d):null
  const trend=spread===null?'':spread===0?(zh?'，与上年相同':', unchanged from last year'):
    zh?`，比上年${spread>0?'扩大':'缩小'}了 ${pp(spread,zh)}`:
      `, ${pp(spread,zh)} ${spread>0?'wider':'narrower'} than a year earlier`
  const series=pairedHistory(y,u)
  const record=series.length===6 && series.slice(0,-1).every(p=>diff(p.a,p.b)<gap)
  const finding=zh?
    `青年失业率为 ${percent(y.value)}，总体为 ${percent(u.value)}。两者相差 ${pp(gap,zh)}${trend}。`:
    `Unemployment was ${percent(y.value)} for young people and ${percent(u.value)} overall. The gap was ${pp(gap,zh)}${trend}.`
  const context=record?(zh?`这是 ${series[0].year} 年以来最大的差距。`:`This was the widest gap in the last six observations.`):''
  const meaning=youthProspects(opposite,yd!==null&&yd<0,g.value>0,zh)
  return {label:zh?'就业':'Work',refs:[y,u,g],inputs:series,
    title:zh?opposite?'谁的求职处境在改善？':'找第一份工作，平均失业率能说明多少？':
      opposite?'Whose job prospects are improving?':'What does the average miss about finding a first job?',
    observation:finding+(zh?'':' ')+context,meaning,
    method:(zh?'差距用青年失业率减去总体失业率，按未取整的原值计算。总体包含青年。青年失业率的分母是青年劳动力，不能据此推算所有青年或应届生的失业比例。':
      'Subtract the overall rate from the youth rate before rounding. The overall group includes young workers. The youth rate covers the young labour force, not all young people or just graduates.'),
    watch:zh?'看入门岗位和青年劳动参与率。若岗位增加、参与率没有下降，青年失业率也回落，求职压力缓解的判断就更有依据。':
      'Watch entry-level vacancies and youth participation. Rising vacancies and steady participation would make a fall in youth unemployment more convincing.',
  }
}

function prices(g:Reading,c:Reading,zh:boolean):Angle{
  const d=change(c)
  const down=c.value<0, flat=c.value===0, slowing=d!==null && d<0 && c.value>0
  const basket=num(100+c.value)
  const title=zh?down?'物价下跌，家庭就更宽裕了吗？':slowing?'涨价慢了，生活费也会减少吗？':'收入能跟上生活成本吗？':
    down?'Do lower prices leave households better off?':slowing?'Does slower inflation mean smaller bills?':'Is income keeping up with living costs?'
  const base=zh?
    `按全国平均物价计算，如果 ${g.year-1} 年买一篮子商品和服务要花 100 元，${g.year} 年买同样的东西约需 ${basket} 元。`:
    `At the national inflation rate, a basket that cost 100 in ${g.year-1} would cost about ${basket} in ${g.year}.`
  const pace=zh?slowing?'涨价放慢，账单仍比上年高。':flat?'平均价格没有变化。':
    down?'即使日常开支下降，收入也可能减少。':'收入涨幅如果落后于物价，同样的工资就买不到原来那么多东西。':
    slowing?'Prices rose more slowly, so the same basket still cost more.':flat?'Average prices were unchanged.':
      down?'Income can fall even as everyday purchases get cheaper.':'A pay rise below inflation buys less of the same basket.'
  const meaning=zh?
    (g.value>0?'全国生产的商品和服务增加了，收入却未必平均增长。':'实际 GDP 反映全社会的产出变化。')+
    '一个家庭能买多少东西，还要看工资、工时和房租、食品等支出各占多大比重。':
    'Real GDP tracks what the economy produces. What a family can afford also depends on wages, hours worked and how much of its budget goes to food and rent.'
  const method=(d===null?'':zh?`CPI 涨幅从 ${percent(c.prior!)} 变为 ${percent(c.value)}，${movement(d,zh)}。`:
    `Inflation moved from ${percent(c.prior!)} to ${percent(c.value)}. `)+
    (zh?'示例按 100 ×（1 + CPI 年变化率）计算。实际 GDP 已扣除价格影响，不能再减一次通胀率来估算收入增长。':
      'Basket cost equals 100 × (1 + annual CPI change as a fraction). Real GDP already adjusts for prices. Subtracting inflation again would give a misleading measure of income.')
  return {label:zh?'生活成本':'Household budgets',title,observation:base+pace,meaning,method,refs:[c,g],
    watch:zh?'比较居民可支配收入和物价。如果收入跑赢物价，且实际消费同步增加，增长就更可能体现在家庭的日常开支里。':
      'Compare disposable income with prices. If income outpaces prices and real consumption rises too, households are more likely to be sharing in the expansion.'}
}

function transition(y:Reading,n:Reading,zh:boolean):Angle{
  return {
    label:zh?'教育与工作':'School to work',
    title:zh?'没在工作的人，都在找工作吗？':'Is everyone without a job looking for work?',
    observation:zh?`青年失业率为 ${percent(y.value)}。换一个角度看，在全部青年中，有 ${percent(n.value)} 既没有工作，也没有接受教育或培训。`:
      `The youth unemployment rate was ${percent(y.value)}. Across all young people, ${percent(n.value)} were outside employment, education and training.`,
    meaning:zh?'一个人离校后如果暂时放弃求职，可能会从失业统计中消失，却仍然没有工作或培训机会。判断年轻人从学校走向职场是否顺利，要同时看这两组人。':
      'A school leaver who stops looking may disappear from unemployment figures while still having no job or training. Both measures matter for the transition into work.',
    method:zh?'青年失业率以青年劳动力为分母。未就业且未接受教育或培训的比例以全体青年为分母，包含部分没有求职的人。两者不能直接相减。':
      'Youth unemployment uses the young labour force as its denominator. The second measure covers all young people and includes some who are not job hunting. Subtracting the rates would be misleading.',
    watch:zh?'看离校后的去向。如果更多人就业或参加培训，且脱离两者的青年占比持续下降，学校到职场的衔接可能在改善。':
      'Track school leavers. More moves into jobs or training alongside a falling share outside both would suggest a smoother transition.',
    refs:[n,y],
  }
}

function inclusion(a:Reading,p:Reading,zh:boolean):Angle{
  return {
    label:zh?'金融服务':'Financial access',title:zh?'有账户就会用数字支付吗？':'Does having an account mean paying digitally?',
    observation:zh?`${a.year} 年，${percent(a.value)} 的成年人拥有金融或移动支付账户，${percent(p.value)} 的成年人在过去一年用过数字支付。`:
      `In ${a.year}, ${percent(a.value)} of adults had an account and ${percent(p.value)} made a digital payment in the past year.`,
    meaning:zh?'对一家准备取消现金收款的小店，顾客能否在柜台付款，比拥有账户的人数更重要。过去一年用过一次，也不代表每天都能用。':
      'A shop considering cashless checkout needs to know who can pay at the till. An account or a single digital payment last year cannot establish daily access.',
    method:zh?'两项都是成年人占比，缺少同一受访者的交叉记录，无法从差额得出有账户但未使用数字支付的比例。':
      'Both shares cover adults. Without individual responses we cannot infer how many account holders paid digitally.',
    watch:zh?'看日常支付频率和商户受理情况，才能判断数字支付在多大程度上替代了现金。':
      'Check payment frequency and merchant acceptance to gauge how far digital payments can replace cash.',refs:[a,p],
  }
}

// Compound consecutive annual rates. Never use a price index as a deflator
// for real output, and never chain the change in the inflation rate itself.
function business(g:Reading,c:Reading,zh:boolean):Angle|null{
  const rows=pairedHistory(g,c).slice(-3)
  if(rows.length!==3 || rows.some(p=>p.a<=-100 || p.b<=-100))return null
  const compound=(k:'a'|'b')=>diff(rows.reduce((v,p)=>v*(1+p[k]/100),100),100)
  const output=compound('a'),prices=compound('b')
  const period=(g.year-3)+'–'+g.year
  const grew=output>0
  const low=grew && prices>=0 && prices<1
  const title=zh?low?'卖得更多，利润也会变多吗？':grew?'生意变好，要看销量还是销售额？':'销售额能反映生意冷暖吗？':
    low?'Does selling more mean earning more?':grew?'More sales or higher prices?':'What can revenue tell us about demand?'
  const move=(v:number)=>zh?v===0?'持平':(v>0?'增长 ':'下降 ')+percent(Math.abs(v)):
    v===0?'was flat':(v>0?'rose ':'fell ')+percent(Math.abs(v))
  const observation=zh?`${period} 年，实际 GDP 累计${move(output)}，同期居民消费价格${low?'仅':''}${move(prices).replace('增长','上涨')}。`:
    `Over ${period}, real output ${move(output)} and consumer prices ${move(prices)} in total.`
  const meaning=zh?low?
    '产出增长与消费价格近乎持平可以同时发生。比如一家店靠打折吸引顾客，卖得更多，每件却赚得更少。判断生意好不好，还得看利润率。':
    prices>0?'把一家店的营业额拆成客流、每人买了多少和每件的售价。如果只是涨价，账面收入可以增加，卖出的东西却没有变多。':
      '同一家店如果下调售价，即使卖出更多商品，营业额也可能下滑。判断需求，得把售价和销量分开看。':
    low?'Output grew with little change in average consumer prices. A shop can serve more customers and still see little profit growth if it has to offer bigger discounts.':
    prices>0?'A shop can take in more money by raising prices alone. To see if demand is growing, separate the number of customers, items per customer and price per item.':
      'A shop cutting prices may see revenue fall even as it sells more. Separate prices and volumes to assess demand.'
  const method=zh?
    `将 ${rows[0].year} 至 ${g.year} 年的三期年变化率分别按（1 + 年变化率）连乘后减 1。CPI 反映居民消费价格，不能代替企业售价。供给增加和需求偏弱都可能压低价格涨幅，区分两者还要看订单、库存和出厂价。`:
    `For each series multiply the three annual factors (1 + rate) for ${rows[0].year}–${g.year}, then subtract one. CPI tracks consumer prices. Greater supply and weaker demand can both dampen price growth. Orders, inventories and producer prices help distinguish the two.`
  return {label:zh?'企业经营':'Business',title,observation,meaning,method,refs:[g,c],inputs:rows,
    watch:zh?'对照实际零售额和企业利润率。若销量增加、利润率却下滑，就要进一步区分降价促销和成本上涨的影响。':
      'Compare retail volumes with profit margins. Rising volumes and shrinking margins would warrant checking discounts and input costs.'}
}

function leadTitle({g,jobs,jobTrend,opposite,pressure}:LaborFacts,c:Reading|undefined,prices:number|null,zh:boolean){
  const t=bilingual(zh)
  if(opposite&&jobs!==null)return jobs<0?
    t('总体失业率回落，青年失业率却上升','Overall unemployment falls while youth unemployment rises'):
    t('总体失业率上升，青年失业率却回落','Youth unemployment falls despite a rise in the overall rate')
  if(pressure)return t('增长平稳，青年求职仍承压','Steady growth, a tougher job market for young people')
  const growth=growthHeadline(g,zh)
  const separator=t('，',', ')
  if(jobTrend&&jobs!==null)return growth+separator+(jobs>0?t('失业率上升','unemployment rises'):t('失业率下降','unemployment falls'))
  if(prices&&c&&c.value>0)return growth+separator+(prices>0?t('物价涨得更快','inflation picks up'):t('物价涨幅回落','inflation eases'))
  return growth
}

function priceSummary(g:Reading,c:Reading|undefined,prices:number|null,zh:boolean){
  if(!c||c.value<=0||prices===null)return ''
  const t=bilingual(zh)
  const history=pairedHistory(g,c)
  if(history.length===6&&history.slice(0,-1).every(p=>p.b>c.value))return t('消费价格涨幅降至近六年最低。','Inflation reached a six-year low. ')
  if(prices<0)return t('物价还在涨，但涨得比上年慢。','Prices kept rising, though more slowly. ')
  if(prices>0)return t('物价涨得比上年快。','Prices rose faster than a year earlier. ')
  return t('消费价格涨幅与上年相同。','Inflation was unchanged. ')
}

function laborSummary({g,u,y,jobs,jobTrend,opposite,gap,pressure,d}:LaborFacts,c:Reading|undefined,prices:number|null,zh:boolean){
  if(opposite && y && u){
    return zh?`总体失业率为 ${percent(u.value)}，青年失业率为 ${percent(y.value)}。两个比率朝相反的方向变动，单看全国平均数会误判年轻人的求职处境。`:
      `Unemployment was ${percent(u.value)} overall and ${percent(y.value)} for young workers. The rates moved in opposite directions, so the national average misses what younger applicants experienced.`
  }
  if(pressure && gap && c && c.value>=0 && c.value<1){
    return zh?`青年失业率却比总体高出 ${pp(gap,zh)}。对刚离校的年轻人，能否找到第一份工作，可能比物价变化更影响生活。`:
      `Youth unemployment stood ${pp(gap,zh)} above the overall rate. For school leavers, finding a first job may matter more to living standards than changing prices.`
  }
  if(jobTrend&&jobs!==null&&g.value>0){
    const t=bilingual(zh)
    if(jobs>0&&d!=null&&d<0)return t('经济依然在扩张，但增长放慢、失业率上升，求职者感受到的可能是就业市场降温。',
      'The economy is still expanding, but slower growth alongside rising unemployment suggests a cooling job market.')
    if(jobs>0)return t('经济扩张与失业率上升同时出现。对求职者来说，关键在于新增岗位能否跟上找工作的人数。',
      'Output rose alongside unemployment. For job seekers the question is whether new openings kept pace with people looking for work.')
    if(!zh)return 'Unemployment fell. The benefit to households depends on whether pay gains kept up with prices.'
    return prices!=null&&prices>0?'失业率下降是个好消息，但家庭能否过得更宽裕，还要看工资涨幅能否超过物价。':
      '失业率回落。若更多人找到了工作，且工资增幅跑赢物价，家庭购买力就可能改善。'
  }
  if(u && jobs!=null)return zh?`总体失业率为 ${percent(u.value)}，较上年${movement(jobs,zh).replace(' 不足','不足')}。`:
    `Unemployment stood at ${percent(u.value)} and ${movement(jobs,zh)} from a year earlier.`
  return ''
}

function lead(facts:LaborFacts,c:Reading|undefined,zh:boolean){
  const {g,d,steady}=facts
  const prices=c?change(c):null
  const output=zh?g.value===0?'实际 GDP 与上年持平':`实际 GDP ${g.value>0?'增长':'下降'} ${percent(Math.abs(g.value))}`:
    g.value===0?'Real GDP was flat':`Real GDP ${g.value>0?'grew':'fell'} by ${percent(Math.abs(g.value))}`
  const compare=steady?(zh?'，增速与上年基本相同':', almost the same pace as a year earlier'):
    d===null || !g.value?'':zh?`，上年增速为 ${percent(g.prior!)}`:`, compared with growth of ${percent(g.prior!)} a year earlier`
  const title=leadTitle(facts,c,prices,zh)
  const summary=output+compare+(zh?'。':'. ')+priceSummary(g,c,prices,zh)+laborSummary(facts,c,prices,zh)
  return {title,summary}
}

export function briefingStory(data:Readings,focus:Metric[],zh:boolean){
  const g=data.gdp_real_growth
  if(!g)return null
  const aligned=(r?:Reading)=>r?.year===g.year?r:undefined
  const c=aligned(data.cpi_inflation),u=aligned(data.unemployment_rate)
  const y=aligned(data.youth_unemployment_rate),n=aligned(data.neet_rate)
  if(!c && !u)return null
  const angles:Angle[]=[]
  const facts=laborFacts(g,u,y)
  if(u)angles.push(employment(u,facts,zh))
  if(c){
    angles.push(prices(g,c,zh))
    const firms=business(g,c,zh)
    if(firms)angles.push(firms)
  }
  if(y && n && (!c || focus.includes(n.key)))angles.push(transition(y,n,zh))
  const a=data.account_ownership_pct,p=data.digital_payments_made_pct
  if(a && p && a.year===p.year && (focus.includes(a.key) || focus.includes(p.key)))angles.push(inclusion(a,p,zh))
  // Order the sections by the model's focus, keeping the same evidence rules.
  const rank=(item:Angle)=>{
    const topic=item.refs[0].key
    const i=focus.findIndex(key=>key===topic ||
      (topic==='youth_unemployment_rate' && key==='unemployment_rate') ||
      (topic==='account_ownership_pct' && key==='digital_payments_made_pct'))
    return i===-1?Infinity:i
  }
  angles.sort((a,b)=>rank(a)-rank(b))
  const other=c??u!
  const pairs=pairedHistory(g,other)
  const gap=data.cpi_inflation && data.cpi_inflation.year<g.year?
    zh?`这批消费价格数据最近一期为 ${data.cpi_inflation.year} 年，无法判断 ${g.year} 年的生活成本变化。`:
      `Consumer price data end in ${data.cpi_inflation.year}, so they cannot tell us how living costs changed in ${g.year}.`:null
  return {...lead(facts,c,zh),year:g.year,angles,gap,chart:{g,other,pairs}}
}
export type BriefingStory=NonNullable<ReturnType<typeof briefingStory>>
