import { profileValue } from '../comparison/profileModel.ts'
import type { Topic, TopicRow } from './topicModel.ts'

export function topicValue(n:number|null,unit:string){
  return n==null?'—':profileValue(n,'percent',false).number+unit
}

function bySign(n:number,down:string,flat:string,up:string){
  return n<0?down:n>0?up:flat
}

function move(n:number,zh:boolean){
  if(n===0)return zh?'持平':'was flat'
  const verb=n>0?(zh?'上升 ':'rose '):(zh?'下降 ':'fell ')
  return verb+topicValue(Math.abs(n),zh?' 个百分点':' pp')
}

// A missing earlier rate breaks the index but not the current inflation reading.
function inflation(rate:number|null,prior:number|undefined|null,zh:boolean){
  if(rate===null)return {text:zh?'缺少当年通胀率。':'Inflation is missing for this year.',conclusion:null}
  let start=zh?'通胀率为 ':'Inflation was '
  let to=topicValue(rate,'%')
  if(prior!=null){
    let from=topicValue(prior,'%')
    if(from===to&&rate!==prior){from=prior+'%';to=rate+'%'}
    start=zh?'通胀率从 '+from+bySign(rate-prior,' 降至 ',' 持平于 ',' 升至 '):
      'Inflation '+bySign(rate-prior,'fell','was flat','rose')+' from '+from+' to '
  }
  const text=start+to+(zh?'，平均物价较上年'+bySign(rate,'下降','持平','上涨')+'。':
    '. Average prices '+bySign(rate,'fell','were flat','rose')+' from the prior year.')
  const slowing=prior!=null&&rate>0&&rate<prior
  const conclusion=slowing?(zh?'通胀放缓，物价仍在上涨':'Inflation slowed as prices kept rising'):
    zh?bySign(rate,'年均物价低于上年','年均物价持平','年均物价高于上年'):
      bySign(rate,'Average prices fell','Average prices were flat','Average prices rose')
  return {text,conclusion}
}

export function topicReading(topic:Topic,{year,a,b}:TopicRow,previous:TopicRow|undefined,zh:boolean,alternate=false){
  if(topic==='prices')return inflation(a,previous?.a,zh)
  if(a==null||b==null)return {text:zh?'原值不足，无法比较。':'Insufficient observations for comparison.',conclusion:null}
  const second=topic==='growth'&&alternate?topicValue(b,'%'):move(b,zh)
  if(topic==='rates'){
    const first=move(a,zh)
    const lag=alternate?2:1
    return {
      text:zh?'12 月政策利率较上年同期'+first+'，'+(year+lag)+' 年实际 GDP 增速'+second+'。':
        'The December policy rate '+first+' year over year. In '+(year+lag)+', real GDP growth '+second+'.',
      conclusion:zh?'年末利率'+bySign(a,'下降','持平','上升')+(alternate?'，两年后':'，一年后')+'增速'+bySign(b,'放缓','持平','加快'):
        'Year-end rates '+bySign(a,'fell','held steady','rose')+' and growth '+bySign(b,'slowed','held steady','accelerated')+(alternate?' two years later':' the next year'),
    }
  }
  const growth=topicValue(a,'%')
  const output=zh?'实际产出'+bySign(a,'收缩','持平','增长'):'Output '+bySign(a,'shrank','was flat','grew')
  if(alternate)return {
    text:zh?'实际 GDP 增速 '+growth+'，同期失业率 '+second+'。':
      'Real GDP growth '+growth+' · unemployment '+second,
    conclusion:zh?output+'，失业率为 '+second:
      output+' · unemployment '+second,
  }
  return {
    text:zh?'实际 GDP 增速为 '+growth+'，失业率较上年'+second+'。':
      'Real GDP growth was '+growth+'. Unemployment '+second+' year over year.',
    conclusion:zh?output+'，失业率'+bySign(b,'下降','持平',a>0?'也上升':'上升'):
      output+' and unemployment '+bySign(b,'fell','held steady','rose'),
  }
}

export function topicCopy(topic:Topic,base:number,zh:boolean,alternate=false){
  const lag=alternate?(zh?'两年后':'two years later'):(zh?'次年':'next year')
  if(topic==='rates')return {
    title:zh?'加息后一定放缓，降息后一定加快吗？':'Does growth always slow after hikes and pick up after cuts?',
    labels:zh?['12 月政策利率同比变化',lag+'实际 GDP 增速变化']:['Dec. policy rate, annual change','Change in real GDP growth '+lag],
    insight:zh?'融资成本变化可能影响需求。央行也可能在需求转弱前降息，外部冲击又可能抵消政策影响。':
      'Borrowing costs may affect demand. Central banks may also react to expected weakness, and external shocks can offset policy changes.',
    calc:zh?'以政策年 t 为准，12 月利率减上年 12 月利率。'+lag+'实际 GDP 增速减其上年增速。缺测留空，不能据此确认因果。':
      'Subtract last December’s rate from this December’s (t). Compare real GDP growth '+lag+' with its preceding year. Gaps stay blank. No causal inference.',
    test:zh?'年末净降息 → '+lag+'增速放缓':'Net cuts → slower growth '+lag,
    check:zh?'需另查信贷和订单。年末净差掩盖年内路径，无法确认生效时间和因果。':
      'Check credit and orders separately. December endpoints obscure reversals, timing and causality.',
    action:zh?'另题 · 年均利率与当年增速':'New question · annual mean rate and same-year growth',
  }
  if(topic==='growth')return {
    title:alternate?(zh?'增长时，失业率会高于样本均值吗？':'Is unemployment above its sample average in growth years?'):
      zh?'经济增长时，失业率一定下降吗？':'Does unemployment always fall when output grows?',
    labels:zh?['实际 GDP 增速',alternate?'失业率水平':'失业率较上年变化']:['Real GDP growth',alternate?'Unemployment rate':'Change in unemployment'],
    insight:zh?'招聘可能滞后于产出。失业率水平还受往年影响，年差只看当年升降。':
      'Hiring can lag output. Levels reflect past years, while changes capture one year’s movement.',
    calc:alternate?(zh?'取同年两项年值。失业率以劳动力为分母。':'Use both annual rates in the same year. Unemployment uses the labour force.'):
      zh?base+' 年仅作差分基期。失业率为当年减上年，缺失不补，分母为劳动力。':
      base+' is a baseline only. Subtract the prior year’s unemployment rate from this year’s. No gap filling. The denominator is the labour force.',
    test:alternate?(zh?'正增长 → 失业率高于配对均值':'Positive growth → above-mean unemployment'):
      zh?'正增长 → 失业率未降':'Positive growth → unemployment did not fall',
    check:zh?'生产率、工时或参与率也会改变两者关系。需另查就业人数、工时和参与率。小样本易受个别年份影响，相关不证明因果或预测能力。':
      'Productivity, hours or participation may also matter. Check jobs, hours and participation separately. Outliers can sway small samples. Correlation cannot prove causality or predict outcomes.',
    action:zh?'分析这两项指标':'Analyze this pair',
  }
  return {
    title:zh?'通胀回落，物价也降了吗？':'When inflation slows, do prices fall?',
    labels:zh?['CPI 年涨幅','价格指数 · '+base+' 年为 100']:['Annual CPI inflation','Price index · '+base+' = 100'],
    insight:zh?'涨幅放缓时，价格仍可能上涨。只有涨幅低于零，年度平均物价才下降。':'Prices can keep rising during disinflation. Average prices decline only when annual inflation turns negative.',
    calc:zh?'以 '+base+' 年为 100，按年累乘（1 + CPI 涨幅 ÷ 100）。这是由年涨幅推算的指数。任一年缺测后不再串接。':
      'Start at 100 in '+base+' and multiply each year by (1 + CPI inflation / 100). This derived index stops at the first missing year.',
    test:zh?'通胀放缓 → 物价仍涨':'Slower inflation → prices still rose',
    check:zh?'高基数或需求转弱都可能拉低涨幅，需另查消费量。个人负担还看家庭消费篮子与工资收入变化，不能只凭 CPI 判断。':
      'A high base or weaker demand can slow inflation. Check consumption separately. Household costs also depend on the basket and wage income.',
    action:zh?'另题 · 通胀率与失业率':'New question · inflation and unemployment',
  }
}
