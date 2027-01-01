import type { Metric } from '../shared/model.ts'
import type { Subject } from './researchSubjects.ts'

// Label complete utterances. Nearest neighbours can share parts of different
// examples, so neither a technical term nor a fixed sentence frame is required.
const examples={
  recovery:'经济恢复得好吗|经济复苏得怎么样|经济有没有好转|整体经济怎么样|经济表现如何|经济形势|整个国家缓过气了吗|整体情况好些了吗|再度繁荣了吗|经济有没有起色|经济回到原来的水平了吗|有没有恢复到以前|是不是已经缓过来了|缓过劲来了吗|走出低谷了吗|走出衰退的阴影|从冲击中恢复过来了吗|元气恢复了没|有没有回到疫情前的水平|景气回来了没有|生意好起来了吗|最困难的时候过去了吗',
  unemployment_rate:'失业率|就业形势|工作好找吗|找工作容易吗|工作机会变多了|就业|招工单位变少了吗|找活儿容易吗|没工作的人多还是少|饭碗稳定吗|上班机会减少|有活可干|饭碗丢了怎么办|没活干的人多不多|找不到工作的人|面试比以前更难|容易找到饭碗吗|丢了饭碗|有多少人失去了工作|大家都能上班吗|企业还在招人吗|岗位够不够|裁员严重吗|没班上|求职难不难|还有多少人待业|能找到活儿干吗|有更多人找到工作吗|大家都有活干了吗',
  youth_unemployment_rate:'青年失业率|年轻人就业|应届生好找工作吗|大学生毕业能找到工作吗|刚出校门找不到工作|年轻人找活难|毕业生就业形势|年轻人有没有班上|刚毕业就失业|出了学校找工作费劲吗|找到第一份工作|刚进社会找不到工作|刚毕业的孩子找份差事难吗',
  cpi_inflation:'通胀|通货膨胀|CPI|物价涨得快吗|涨价了|东西变贵了|日用品越来越贵|钱不够花|同样的钱买到的东西变少了|钱不经花了|钱越来越毛了|兜里的钱不值钱了|钱包缩水|超市的东西贵不贵|去超市要花更多钱|菜篮子的花销|物价|生活成本|买东西越来越贵|同样的钱以前能买更多|手里的钱越来越不值钱|钱越来越不耐花|购买力缩水|生活成本上升|日常开销大了|吃穿用度便宜了吗|东西还在涨吗|东西涨得厉害吗|买菜更贵了吗|超市结账要花更多钱|以前一百块能买更多东西|生活费比以前高|物价稳定下来了吗|柴米油盐都涨了',
  gdp_real_growth:'GDP增速|GDP增长|经济增长快慢|经济发展得快吗|发展速度放慢|经济在加速吗|经济跑得快不快|经济还在增长吗|国家经济有没有倒退|生产的东西比去年多吗|增长速度|经济扩张还是萎缩|经济踩刹车|经济提速|发展得怎么样|经济发展放缓|经济有没有变慢',
  gdp_real_level:'实际GDP|经济总量|GDP|GDP水平|家底有多厚|经济规模有多大|这个国家一年能生产多少东西|全国产出|一年创造多少财富|整个国家的产值|生产总值|经济体量变大了吗',
  health_expenditure_pct_gdp:'医疗支出|医疗投入|国家花多少钱看病|社会在医疗上花了多少|看病花的钱占经济多大比例|医药开销有多大|卫生经费|医疗费用|看病是不是越来越贵|医疗负担加重|国家在医院上花的钱',
  internet_users_pct:'上网率|互联网普及率|用得上互联网吗|能上网的人多吗|有多少人在上网|网络覆盖怎么样|大家能连上网吗|多少人还不上网|网络普及了吗|用上网络|有网吗|用网的人多了没|有网可用吗',
  account_ownership_pct:'账户拥有率|大家有银行账户吗|有银行卡的人多吗|多少人开了户|在银行开户的人|多少人没有银行账号|用得上银行服务吗|银行卡|银行户头|有自己的银行户头|金融账户普及',
  digital_payments_made_pct:'数字支付|电子支付|用手机付钱的人多吗|扫码买东西|大家刷卡还是用现金|手机付款|出门不用带现金了吗|用手机结账|网上支付|手机付账|无现金支付普及了吗|买东西都扫二维码吗',
  mobile_subscriptions_per100:'移动电话普及|每人有几张手机卡|移动通信订阅|有多少手机号码|手机普及率|有手机的人多吗|手机用户数量',
  tertiary_enrollment:'大学入学率|有多少人能上大学|接受高等教育|读大学的人多吗|念大学容易吗|有多少孩子进了高校|上大学的比例',
  neet_rate:'不工作也不上学|没上学也没上班|既不读书也不工作|没在读书也没有参加培训|年轻人不读书不干活|青年脱离教育和就业|NEET',
  policy_rate:'政策利率|央行加息|降息了吗|美联储最近有降息吗|借钱成本高不高|央行放水了吗|货币政策宽松了吗|借钱变贵了吗|利息高不高|资金成本|利率涨了吗',
  living:'生活过得好吗|日子比之前好|过得好不好|生活是不是变难了|老百姓生活负担|大家的日子好过了吗|老百姓过得怎么样|日子有没有变好|生活水平改善了吗|普通人生活压力大不大|生活变轻松了吗|老百姓手头宽裕了吗|大家过得比以前好了吗',
  unavailable:'工资涨了多少|挣的钱多了没|收入提高了吗|房价涨跌|股市表现|股票涨了吗|房租上涨|生育率|人口增长了多少|汇率|油价|黄金涨了吗|明天天气怎么样|今天吃什么|旅游好玩吗|生活满意吗|小动物生病后能恢复吗|身体恢复了没|猫咪康复|手机恢复出厂设置|数据恢复|病后恢复情况|北京天气|今天心情|考试成绩好不好|股市复苏|眼睛恢复|房价变贵|比赛恢复了|公司业绩|油价变贵',
}
// These examples compete with the original ones, including negative examples.
// A subject can still win when the current extract has no data for it.
const everyday={
  revenue:'政府一年能收上来多少钱|国库收到的钱变少了|国家收上来的钱比以前少了吗|政府从企业和居民手里收的钱|政府从大家口袋里拿走的钱少了吗|国家从大家那里收来的钱|国库的进项少了|政府征到的钱多了吗',
  burden:'每个月交给国家的钱变少了|交给政府的钱更多了吗|工资里被扣走的钱多吗|发工资扣得比以前少了吗|挣一样多到手却变少了|同样的工资到手多了没|普通人上交给国家的钱少了吗',
  births:'最近生的小孩多不多|新出生的小宝宝是不是少了|一年有多少小孩来到世上|最近有没有更多宝宝降生|新添的小宝宝越来越少了吗',
  fertility:'一个女人一辈子平均生几个孩子|每个女性平均养育几个小孩|平均每个妇女生几个娃',
  population:'全国还剩多少人|全国的人变多了吗|这个国家的人越来越少了|全国一共多少人|整个国家住了多少人',
  homes:'买一套房要多少钱|一套房比以前便宜吗|买套房更贵了吗|房子现在卖多少钱',
  rents:'租个地方住越来越贵了|每月交给房东的钱多了吗|租一间房要多少钱',
  debt:'政府背了多少债|政府欠的钱多不多|国家欠的钱越来越多了吗|政府借的钱占经济总量多少',
  wages:'上班挣得比以前多吗|一月能挣多少|每个月拿到多少钱|打工赚得多吗|老板给的钱多了吗',
  exports:'卖给外国人的东西多了吗|销往海外的东西在增加吗|往国外卖的货多了没',
  imports:'从外国买回来的东西多吗|买进来的外国货少了吗|从国外买回来的货少了',
} satisfies Partial<Record<Subject,string>>
const allExamples={...examples,...everyday}
type Intent=keyof typeof allExamples
export type SuggestedMetric=Extract<Intent,Metric>

// Definition checks must run before approximate subject matching. A similar
// measure may be proposed explicitly, never treated as the requested one.
export function definitionGap(text:string):[string,string]|undefined{
  if(!/CPI|通胀|通货膨胀|物价|失业|GDP|国内生产总值|经济增长/.test(text))return
  if(/核心|CORE/.test(text))return ['未收录核心通胀。这里的 CPI 涨幅使用总体口径。','Core inflation is unavailable. CPI inflation here is headline inflation.']
  if(/月度|季度|按月|每月|季调|第?[一二三四1-4]季|\d{1,2}月|环比|MONTHLY|QUARTERLY/.test(text))
    return ['所问频率或调整方式未收录。请确认是否需要年度数据。','That frequency or adjustment is unavailable. Check whether annual readings would answer your question.']
  if(/CPI指数|物价水平|价格水平/.test(text))
    return ['未收录价格水平。CPI 涨幅衡量价格变化率。','Price levels are unavailable. CPI inflation measures the rate of price change.']
}

// Use document frequency across subjects so common question words carry little
// weight. Singles tolerate insertions and word order, pairs preserve context.
function features(text:string){
  const chars=Array.from(text.replace(/请问|我想知道|能不能|帮我|最近|这些年|这几年|这两年|现在|普通人|老百姓|是不是|怎么样|有没有|多少|大家|以前|越来越|比起|[的了吗呢啊呀还得在有没不这那会个变更比都很多一是和与或跟又也想看]/g,''))
  return new Set([...chars,...chars.slice(1).map((c,i)=>chars[i]+c)])
}
const subjects=Object.keys(allExamples) as Intent[]
const corpus=subjects.map(intent=>({intent,queries:allExamples[intent].split('|').map(features)}))
const frequency=new Map<string,number>()
for(const {queries} of corpus){
  const distinct=new Set(queries.flatMap(q=>[...q]))
  for(const key of distinct)frequency.set(key,(frequency.get(key)??0)+1)
}
function weight(key:string){
  const count=frequency.get(key)??1
  return (key.length===1?1:2)*Math.log(1+subjects.length/count)
}
function mass(keys:Set<string>){
  let sum=0
  for(const key of keys)sum+=weight(key)
  return sum
}
const index=corpus.flatMap(({intent,queries})=>queries.map(keys=>({intent,keys,total:mass(keys)})))

function closestIntent(text:string){
  const query=features(text),total=mass(query)
  const scores=new Map<Intent,number>()
  for(const sample of index){
    let shared=0,hits=0
    for(const key of sample.keys)if(query.has(key)){shared+=weight(key);hits++}
    if(hits<2)continue
    const score=shared/Math.sqrt(total*sample.total)
    scores.set(sample.intent,Math.max(score,scores.get(sample.intent)??0))
  }
  const [best,second]=[...scores].sort((a,b)=>b[1]-a[1])
  if(!best || best[1]<.31)return
  const jobs=['unemployment_rate','youth_unemployment_rate']
  if(jobs.includes(best[0]) && /青年|年轻|毕业|应届|校门|出校园/.test(text))return 'youth_unemployment_rate'
  if(second && best[1]-second[1]<.035)return
  return best[0]
}

function isSubject(intent:Intent):intent is keyof typeof everyday{
  return Object.hasOwn(everyday,intent)
}
export function inferSubject(question:string):Subject|undefined{
  const text=question.replace(/\d{4}年?|[?,。!]/g,'')
  const result=closestIntent(text)
  if(result && isSubject(result))return result
}

// The closest example represents one intent. Collect distinct measurements
// in reading order first, even when both occur in a single clause.
function clauseIntents(text:string):Intent[]{
  if(/^(?:和|与)?(?:哪个指标|什么|哪些因素)?(?:之间|有没?有?|的|是|有何)*(?:关系|关联|联系|相关|有关|同步)(?:吗|呢)?$/.test(text))return []
  const hits:{index:number,metric:SuggestedMetric}[]=[]
  function pick(pattern:RegExp,metric:SuggestedMetric){
    const index=text.search(pattern)
    if(index>=0)hits.push({index,metric})
  }
  pick(/通货膨胀|通胀|CPI|物价|消费(?:者|品)价格|(?:商品|日用品|东西|价格|价钱).{0,7}(?:涨|上升|攀升|增长|变贵|越贵|下跌|回落|降价)|涨价|涨幅有多快/,'cpi_inflation')
  if(!/不上学|不读书|培训|NEET/.test(text)){
    const youth=/青年|年轻|毕业|应届|校门|出校园/.test(text)
    pick(/失业|就业|找(?:到)?(?:工作|活儿?|差事)|工作.{0,4}(?:难|好找|好不好找|机会)|没(?:有)?工作|找不到工作|找份工作|求职|丢了饭碗/,
      youth?'youth_unemployment_rate':'unemployment_rate')
  }
  if(/GDP|国内生产总值|经济(?:增长|增速)/.test(text) && !/医疗|卫生|占GDP/.test(text)){
    pick(/GDP|国内生产总值|经济(?:增长|增速)/,/增速|增长|放缓|增幅/.test(text)?'gdp_real_growth':'gdp_real_level')
  }
  pick(/政策利率|联邦基金|加息|降息|利率/,'policy_rate')
  pick(/卫生支出占GDP比重/,'health_expenditure_pct_gdp')
  if(hits.length)return hits.sort((a,b)=>a.index-b.index).map(h=>h.metric)
  const nearest=closestIntent(text)
  return nearest?[nearest]:[]
}

export function inferInterests(question:string){
  const parts=question.split(/[,?。!、;]|以及|同时|的时候|还是说|另外|但是?|而且|跟(?!着)|与|和|及其/).filter(Boolean)
  const intents=new Set(parts.flatMap(clauseIntents))
  if(intents.has('unavailable') || [...intents].some(isSubject))return
  if(intents.has('recovery') && intents.size===1)return {kind:'recovery'} as const
  const interests=new Set<SuggestedMetric>()
  for(const intent of intents){
    if(intent==='living'||intent==='recovery'){
      interests.add('unemployment_rate')
      interests.add('cpi_inflation')
      interests.add('gdp_real_growth')
    }else if(intent!=='unavailable' && !isSubject(intent))interests.add(intent)
  }
  if(!interests.size || interests.size>4)return
  return {kind:'indicators' as const,metrics:[...interests],broad:intents.has('living')}
}
