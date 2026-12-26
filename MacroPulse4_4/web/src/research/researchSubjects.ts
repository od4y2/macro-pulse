// Identify what is being measured before searching the available series. A
// recognizable but unavailable subject must not become a similar-sounding one.
export const subjects={
  revenue:['政府税收收入','Government tax revenue'],
  taxShare:['税收收入占 GDP 的比重','Tax revenue as a share of GDP'],
  incomeTax:['个人所得税收入','Personal income tax receipts'],
  corporateTax:['企业所得税收入','Corporate tax receipts'],
  consumptionTax:['消费税收入','Consumption tax receipts'],
  taxRate:['税率与减税政策','Tax rates and tax policy'],
  burden:['个人实际税负','Household tax burden'],
  taxQuestion:['请选择税收口径','Choose a tax measure'],
  otherTax:['指定税种或地方税收','Specific or local taxes'],
  fiscal:['政府财政收入','Government revenue'],
  debt:['中央政府债务占 GDP 的比重','Central government debt as a share of GDP'],
  fertility:['总和生育率','Total fertility rate'],
  births:['出生率','Birth rate'],
  population:['总人口','Population'],
  perCapita:['人均实际 GDP','Real GDP per person'],
  exports:['商品与服务出口实际增速','Real export growth, goods and services'],
  imports:['商品与服务进口实际增速','Real import growth, goods and services'],
  homes:['住房价格','House prices'],
  rents:['住房租金','Housing rents'],
  wages:['工资与居民收入','Wages and household income'],
  exchange:['汇率','Exchange rates'],
  stocks:['股票价格','Share prices'],
  energy:['石油价格','Oil prices'],
} as const
export type Subject=keyof typeof subjects
export type WindowKind='latest'|'annual'|'month'|'cumulative'|'unavailable'
export type Reference={topic:'reference',subject:Subject,window:WindowKind,month?:number}

function taxSubject(q:string):Subject{
  if(/宏观税负|(?:税收|税款|税负).{0,9}(?:占|相当于).{0,8}(?:GDP|国内生产总值|经济总量)|(?:GDP|经济总量).{0,8}税收.{0,4}(?:占|比重|比例)/.test(q))return 'taxShare'
  if(/税率|减税|降税|增税|加税|起征点|税制|税改|免税|税收政策|税点|税档|税收优惠/.test(q))return 'taxRate'
  if(/税负|税后|交.{0,5}税|缴.{0,5}税|扣.{0,5}税|税.{0,4}(?:重|轻|少交|多交)|纳税人|个人负担|到手|(?:老百姓|普通人|家庭|居民|我的).{0,5}税/.test(q))return 'burden'
  if(/关税|地方税|地方政府|增值税|遗产税|房产税|印花税|住民税|资本利得税|燃油税|税收占比|税.{0,8}占/.test(q))return 'otherTax'
  if(/所得税|公司税|法人税|消费税|个税/.test(q) && !/收入|进账|征收额|入库|收了|收的|收到|收取|收上来|税收/.test(q))return 'taxRate'
  if(/企业所得税|公司税|法人税/.test(q))return 'corporateTax'
  if(/消费税/.test(q))return 'consumptionTax'
  if(/所得税|个税/.test(q))return 'incomeTax'
  if(!/税收|税款|税金|税入|税额|征税|收.{0,5}税|政府|国库/.test(q))return 'taxQuestion'
  return 'revenue'
}

export function identifySubject(q:string):Subject|undefined{
  if(/税|政府.{0,6}(?:收上来|收的钱|收了多少|收得|少收|多收)|国库.{0,4}进账/.test(q))return taxSubject(q)
  if(/财政收入|财政进账|政府收入|政府的钱|政府.{0,5}进账/.test(q))return 'fiscal'
  if(/政府债务|政府.{0,6}(?:欠|负债|借了)|国债余额|国债占/.test(q))return 'debt'
  if(/生育率|每.{0,3}(?:女性|妇女).{0,6}生|平均生几个/.test(q))return 'fertility'
  if(/出生|新生儿|生的?(?:孩子|小孩|娃|宝宝)|宝宝.{0,4}多/.test(q))return 'births'
  if(/人均.{0,4}(?:GDP|国内生产总值|产出)|GDP.{0,3}人均/.test(q))return 'perCapita'
  if(/总人口|人口总数|人口.{0,5}(?:下降|增加|减少|增长|少|多|变|萎缩)|全国有多少人|多少人口/.test(q))return 'population'
  if(/房租|租金|租房|租房子/.test(q))return 'rents'
  if(/房价|买房|房子|住房价格|楼市/.test(q))return 'homes'
  if(/(?:工资|薪水).{0,8}(?:到手|被扣)|发工资扣/.test(q))return 'burden'
  if(/工资|薪水|薪资|(?:个人|百姓|家庭|居民|人均)收入|挣的钱|赚的钱|薪酬/.test(q))return 'wages'
  if(/汇率|升值|贬值|换汇|换.{0,6}(?:日元|美元|欧元|人民币)|日元.{0,5}美元/.test(q))return 'exchange'
  if(/股票|股市|股价|美股|日经指数/.test(q))return 'stocks'
  if(/油价|汽油价格|原油价格/.test(q))return 'energy'
  if(/出口|卖到国外|卖给国外|卖到海外/.test(q))return 'exports'
  if(/进口|从国外买|从海外买/.test(q))return 'imports'
}

export function referenceWindow(q:string,latest:boolean):WindowKind {
  if(/环比|季度|上个月|本月|这个月|上月|每月|上半年|下半年|年初至今|自然年/.test(q))return 'unavailable'
  if(/累计|财年迄今|4月?(?:至|到|[-–—~])\d{1,2}月/.test(q))return 'cumulative'
  if(/单月|当月|月度|\d+月/.test(q))return 'month'
  if(/全年|完整财年|历年|年度|每年|决算/.test(q))return 'annual'
  return latest?'latest':'annual'
}
