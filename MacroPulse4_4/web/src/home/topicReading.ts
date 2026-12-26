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
  if(prior!=null){
    const from=topicValue(prior,'%')
    start=zh?'通胀率从 '+from+bySign(rate-prior,' 降至 ',' 持平于 ',' 升至 '):
      'Inflation '+bySign(rate-prior,'fell','was flat','rose')+' from '+from+' to '
  }
  const text=start+topicValue(rate,'%')+(zh?'，平均物价较上年'+bySign(rate,'下降','持平','上涨')+'。':
    '. Average prices '+bySign(rate,'fell','were flat','rose')+' from the prior year.')
  const slowing=prior!=null&&rate>0&&rate<prior
  const conclusion=slowing?(zh?'通胀放缓，物价仍在上涨':'Inflation slowed as prices kept rising'):
    zh?bySign(rate,'年均物价低于上年','年均物价持平','年均物价高于上年'):
      bySign(rate,'Average prices fell','Average prices were flat','Average prices rose')
  return {text,conclusion}
}

export function topicReading(topic:Topic,{year,a,b}:TopicRow,previous:TopicRow|undefined,zh:boolean){
  if(topic==='prices')return inflation(a,previous?.a,zh)
  if(a==null||b==null)return {text:zh?'原值不足，无法比较这两项变化。':'Insufficient observations to compare these changes.',conclusion:null}
  const second=move(b,zh)
  if(topic==='rates'){
    const first=move(a,zh)
    return {
      text:zh?'12 月政策利率较上年同期'+first+'，'+(year+1)+' 年实际 GDP 增速'+second+'。':
        'The December policy rate '+first+' year over year. In '+(year+1)+', real GDP growth '+second+'.',
      conclusion:zh?'年末利率'+bySign(a,'下降','持平','上升')+'，次年经济增速'+bySign(b,'放缓','持平','加快'):
        'Year-end rates '+bySign(a,'fell','held steady','rose')+' and growth '+bySign(b,'slowed','held steady','accelerated')+' the next year',
    }
  }
  const growth=topicValue(a,'%')
  return {
    text:zh?'实际 GDP 增速为 '+growth+'，失业率较上年'+second+'。':
      'Real GDP growth was '+growth+'. Unemployment '+second+' year over year.',
    conclusion:zh?'实际产出'+bySign(a,'收缩','持平','增长')+'，失业率'+bySign(b,'下降','持平',a>0?'也上升':'上升'):
      'Output '+bySign(a,'shrank','was flat','grew')+' and unemployment '+bySign(b,'fell','held steady','rose'),
  }
}

export function topicCopy(topic:Topic,base:number,zh:boolean){
  if(topic==='rates')return {
    title:zh?'降息之后，经济增长就会加快吗？':'Does growth pick up after rate cuts?',
    labels:zh?['12 月政策利率同比变化','次年实际 GDP 增速变化']:['Dec. policy rate, annual change','Change in real GDP growth next year'],
    insight:zh?'年末利率下降后，次年增速也可能放缓。需求走弱可能同时引发降息和增长减速，年末差额还会抵消年内反向调整。':
      'Growth can slow after a net rate cut. Weak demand can lead to both easing and slower growth. December values can mask reversals during the year.',
    calc:zh?'第一项为当年 12 月政策利率减上年 12 月利率。第二项为下一年实际 GDP 增速减当年增速。按最近可配对的年份回看十年，缺测留空，不能据此确认因果。':
      'Subtract last December’s policy rate from this December’s. Subtract this year’s real GDP growth from next year’s. The ten years end at the latest paired cutoff. Gaps stay blank. This comparison cannot establish causality.',
    action:zh?'研究年度均值':'Study annual means',
  }
  if(topic==='growth')return {
    title:zh?'GDP 增长，居民生活改善了吗？':'Does GDP growth improve living standards?',
    labels:zh?['实际 GDP 增速','失业率较上年变化']:['Real GDP growth','Change in unemployment'],
    insight:zh?'产出增长时，失业率也可能上升。判断居民生活是否改善，还要看实际收入、物价和分配。':
      'Output and unemployment can rise together. Living standards also depend on real income, prices and distribution.',
    calc:zh?'实际 GDP 增速取当年年值。失业率变化为当年减上年，缺失不补。失业率以劳动力为分母，无法单独反映家庭购买力。':
      'Use annual real GDP growth and subtract the prior unemployment rate from the current rate. Leave gaps blank. The labour force is the denominator, so this rate alone cannot measure household purchasing power.',
    action:zh?'带入研究室':'Open in lab',
  }
  return {
    title:zh?'通胀回落，物价也降了吗？':'When inflation slows, do prices fall?',
    labels:zh?['CPI 年涨幅','价格指数 · '+base+' 年为 100']:['Annual CPI inflation','Price index · '+base+' = 100'],
    insight:zh?'涨幅放缓时，价格仍可能上涨。只有涨幅低于零，年度平均物价才下降。':'Prices can keep rising during disinflation. Average prices decline only when annual inflation turns negative.',
    calc:zh?'以 '+base+' 年为 100，按年累乘（1 + CPI 涨幅 ÷ 100）。这是由年涨幅推算的指数。任一年缺测后不再串接。':
      'Start at 100 in '+base+' and multiply each year by (1 + CPI inflation / 100). This derived index stops at the first missing year.',
    action:zh?'对照失业率':'Compare unemployment',
  }
}
