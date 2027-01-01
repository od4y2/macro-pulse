import { deltaValue } from '../comparison/comparisonModel.ts'
import { shareLabels } from '../explore/laborShares.ts'
import { exceptions, growthPlot } from '../home/topicModel.ts'
import { topicCopy, topicReading } from '../home/topicReading.ts'
import { researchNumber as number } from '../research/researchFormat.ts'
import type { StudyData } from './studyEvidence.ts'

export function studyTitle({topic,country,year,start,alternate,swapped,sample}:StudyData,zh:boolean){
  const c=topic==='jobs'||topic==='shares'?null:topicCopy(topic,start-1,zh,alternate)
  const name=c?c.title+(topic==='growth'?'':' · '+c.labels[topic==='rates'?1:+alternate]):
    topic==='shares'?shareLabels.check[zh?0:1]:zh?'总体与青年失业率如何变化？':'How did overall and youth unemployment change?'
  return country+' · '+(sample?(zh?'样本末年 ':'Last sample year '):'')+year+' · '+name+(swapped?' (Y ↔ X)':'')
}

export function studyAnswer(d:StudyData,zh:boolean){
  const {topic,year,rows,alternate}=d
  const i=year-d.start,r=rows[i]
  const pp=zh?' 个百分点':' pp'
  if(topic==='jobs')return (zh?'总体 / 青年变化 ':'Overall / youth change ')+number(r.a,4)+' / '+number(r.b,4)+pp+
    (zh?' · 差值变化（青年年差 − 总体年差）':' · change in gap (youth Δ − overall Δ) ')+number(deltaValue(r.b!,r.a!),4)+pp
  if(topic==='shares')return (zh?'失业率 / 参与率 / 就业人口占比 ':'Unemployment / participation / employment ')+
    rows.map(v=>v.inputs.map(p=>p!.value+'%').join(' / ')).join(' → ')
  const text=topicReading(topic,r,rows[i-1],zh,alternate).text
  if(topic==='growth')return text+' · Pearson r = '+number(growthPlot(rows,d.country).r,3)
  return text+(topic==='prices'?(zh?' · 指数 ':' · index ')+number(r.b):'')
}

export function studyDetails({rows,topic,follow,originalYear,alternate,start,swapped}:StudyData,zh:boolean){
  const n=rows.filter(r=>r.a!=null&&r.b!=null).length
  const hits=(label:string,years:{year:number}[],total:number)=>label+' · '+(total?years.length+'/'+total:zh?'无符合条件的样本':'No qualifying observations')+
    (years.length?' ('+years.map(r=>r.year).join(', ')+')':'')
  if(topic==='jobs'){
    const same=rows.filter(({a,b})=>a!=null&&b!=null&&a*b>0)
    return [
      (zh?'总体 15+ / 青年 15–24 岁。分别用当年失业率减上年，单位为百分点。':'Overall 15+ / youth 15–24. Current minus prior unemployment rate in pp.')+
        (originalYear?(zh?' 原选 ':' Initially ')+originalYear:'')+
        (follow?(zh?' 恢复时跟随最新。':' Follow latest on return.'):''),
      ...rows.length>1?[
        hits(zh?'同向中青年变化幅度更大':'Larger youth moves when directions match',same.filter(r=>Math.abs(r.b!)>Math.abs(r.a!)),same.length),
        hits(zh?'反向 / 可比年':'Opposite moves / comparable years',rows.filter(({a,b})=>a!=null&&b!=null&&a*b<0),n),
      ]:[],
      zh?'各自劳动力为分母。差异不能说明就业人数或原因。':'Each rate uses its own labour force. No headcount or cause can be inferred.'
    ]
  }
  if(topic==='shares')return [
    zh?'失业率以劳动力为分母。参与率、就业人口占比以 15 岁及以上人口为分母。':'Unemployment uses the labour force as its denominator. The other two rates use the population aged 15+.',
    (zh?'推算就业人口占比 = 参与率 × (1 − 失业率 / 100)。残差为公布值减推算值。':'Implied employment share = participation × (1 − unemployment / 100). Residual = published − implied.'),
    rows[1].inputs[0]!.value<rows[0].inputs[0]!.value&&rows[1].inputs[2]!.value<=rows[0].inputs[2]!.value?
      (zh?'反例 · 失业率下降，就业人口占比未升。':'Exception · unemployment fell without a higher employment share.'):
      zh?'这对年份未见反例。':'No exception in this pair.'
  ]
  const c=topicCopy(topic,start-1,zh,alternate)
  const results=exceptions(topic,rows,topic==='growth'&&alternate)
  const hikes=topic==='rates'&&exceptions(topic,rows,false,true)
  return [
    (topic==='prices'?c.labels[+alternate]:(topic==='growth'?(swapped?'Y / X · ':'X / Y · '):'')+c.labels.join(' / '))+' · '+c.calc,
    hits(c.test,results.hits,results.count)+(hikes?' · '+hits(zh?'加息后增速未放缓':'No slowdown after hikes',hikes.hits,hikes.count):''),
    c.check
  ]
}

export function changedInputs(old:StudyData,current:StudyData,zh:boolean){
  const notes=new Set<string>()
  for(const [i,row] of current.rows.entries())for(const [j,p] of row.inputs.entries()){
    const prior=old.rows[i].inputs[j]
    if(!p||p.value===prior?.value)continue
    const fields=[...Object.values(shareLabels),[ '青年失业率','Youth unemployment','SL.UEM.1524.ZS'],
      ['实际 GDP 增速','Real GDP growth','NY.GDP.MKTP.KD.ZG'],['CPI 涨幅','CPI inflation','FP.CPI.TOTL.ZG'],['政策利率','Policy rate','WS_CBPOL']]
    const name=fields.find(f=>f[2]===p.code)?.[zh?0:1]
    const digits=old.topic==='prices'?2:3
    const format=(v:number)=>prior&&number(prior.value,digits)===number(p.value,digits)?v:+number(v,digits)
    notes.add(p.period.slice(0,p.code==='WS_CBPOL'?7:4)+' '+name+(prior?(zh?' 修订 ':' revised '):(zh?' 补录 ':' added '))+
      (prior?format(prior.value)+'%':'—')+' → '+format(p.value)+'%')
  }
  return [...notes]
}
