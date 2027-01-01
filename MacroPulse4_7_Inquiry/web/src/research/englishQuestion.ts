// Convert only recognized phrases to the vocabulary of the shared study planner.
// Never put the normalized text in the input, browser storage or a request.
const amounts=['ZERO','ONE','TWO','THREE','FOUR','FIVE','SIX','SEVEN','EIGHT','NINE','TEN','ELEVEN','TWELVE']
function dates(text:string){
  return text
    .replace(/\bBETWEEN (\d{4}) AND (\d{4})\b/g,'$1–$2')
    .replace(/\b(\d{4}) (?:TO|THROUGH|UNTIL) (\d{4})\b/g,'$1–$2')
    .replace(/\b(?:SINCE|FROM) (\d{4})(?: (?:ONWARDS?|TO (?:DATE|NOW|PRESENT)))?\b(?!\s*[-–—])/g,'$1年以来')
    .replace(/\bAFTER (\d{4})\b/g,'$1年后')
    .replace(/\b(?:POST[- ]|AFTER (?:THE )?)(?:COVID(?:[- ]?19)?(?: PANDEMIC)?|PANDEMIC)\b/g,'疫情后')
    .replace(/\bSINCE (?:THE )?(?:COVID(?:[- ]?19)?(?: PANDEMIC)?|PANDEMIC)\b/g,'疫情以来')
    .replace(/\b(?:LAST|PAST|PREVIOUS) DECADE\b/g,'过去10年')
    .replace(/\b(PAST|LAST|PREVIOUS|RECENT|LATEST) (\d{1,2}|[A-Z]+) YEARS?\b/g,(s,when,n)=>{
      const count=Number(n)||amounts.indexOf(n)
      return count>0?(/RECENT|LATEST/.test(when)?'最近':'过去')+count+'年':s
    })
    .replace(/\b(?:LAST|PREVIOUS) YEAR\b/g,'去年').replace(/\bTHIS YEAR\b/g,'今年')
}

// Longer phrases come first. Keep definitions and exclusions distinct from
// indicators, especially employment vs unemployment and levels vs growth.
const vocabulary:[RegExp,string][]=[
  [/\bEMPLOYMENT RATES?\b/g,'就业率'],
  [/\bLABOU?R FORCE PARTICIPATION(?: RATE)?\b/g,'劳动参与率'],
  [/\bEMPLOYMENT[- ]TO[- ]POPULATION(?: RATIO)?\b/g,'就业人口比'],
  [/\b(?:FORECAST\w*|PREDICT\w*|TOMORROW|NEXT (?:YEAR|MONTH|QUARTER)|FUTURE|WILL)\b/g,'预测'],
  [/\b(?:CAUS(?:E[DS]?|ING|AL\w*|ATION)|PROVE|SIGNIFICAN\w*|IMPACT|EFFECTS?)\b/g,'因果'],
  [/\b(?:TREASURY|BOND YIELDS?|MORTGAGE RATES?|LENDING RATES?|DEPOSIT RATES?|TARGET RATE)\b/g,'国债利率'],
  [/\bCORE\b/g,'核心'],[/\bQUARTERLY\b/g,'季度'],[/\bMONTHLY\b/g,'月度'],
  [/\bSEASONALLY ADJUSTED\b/g,'季调'],[/\bMONTH[- ]ON[- ]MONTH\b/g,'环比'],
  [/\b(?:NOMINAL|CURRENT PRICES?)\b/g,'名义'],[/\b(?:URBAN|RURAL|REGISTERED)\b/g,'城镇'],
  [/\b(?:PRICE LEVELS?|CPI (?:INDEX|LEVEL)|CONSUMER PRICE INDEX(?! (?:GROWTH|INFLATION|CHANGE)))\b/g,'物价水平'],
  [/\b(?:HOUSE|HOUSING|HOME) PRICES?\b/g,'房价'],[/\bRENTS?\b/g,'房租'],
  [/\bEXCHANGE RATES?\b/g,'汇率'],[/\bSTOCK PRICES?\b/g,'股票'],[/\bOIL PRICES?\b/g,'油价'],
  [/\b(?:WAGES?|SALAR(?:Y|IES)|HOUSEHOLD INCOME)\b/g,'工资'],
  [/\b(?:YOUTH|YOUNG PEOPLE|AGES? 15[–-]24|15[–-]24 YEAR OLDS?)\b/g,'青年'],
  [/\b(?:HEADLINE|OVERALL|TOTAL)(?= (?:UNEMPLOYMENT|AND 青年))\b/g,'总体'],
  [/\b(?:UNEMPLOYMENT|JOBLESS(?:NESS)?)(?: RATES?)?\b/g,'失业率'],
  [/\b(?:(?:EASY|HARD|EASIER|HARDER|DIFFICULT) TO FIND (?:WORK|A JOB|JOBS)|JOBS? (?:EASIER|HARDER) TO FIND)\b/g,'工作好找吗'],
  [/\b(?:JOBS? (?:MARKET|OPPORTUNITIES)|FIND (?:A )?JOB|JOBS?|EMPLOYMENT)\b/g,'就业形势'],
  [/\b(?:CPI INFLATION|INFLATION|CPI|CONSUMER PRICE INDEX)(?: RATES?| GROWTH| CHANGE)?\b/g,'CPI'],
  [/\b(?:COST OF LIVING|(?:CONSUMER )?PRICES?)\b/g,'物价'],
  [/\b(?:ECONOMIC RECOVERY|ECONOM(?:Y|IES) RECOVER(?:ED|ING)?|RECOVERY|RECOVER(?:ED|ING)?)\b/g,'经济复苏'],
  [/\b(?:REAL )?(?:GDP|GROSS DOMESTIC PRODUCT|ECONOMIC|ECONOMY) (?:GROWTH(?: RATES?)?|GROW|GREW|GROWN|GROWING|EXPAND(?:ED)?|INCREASE[D]?)\b/g,'GDP增速'],
  [/\bGROWTH SLOWS?\b/g,'增速放缓'],
  [/\bWHICH (?:COUNTRY )?GREW (?:FASTER|SLOWER)\b/g,'GDP增速'],
  [/\bECONOMY(?: (?:DOING|PERFORM(?:ED|ING)?))?\b/g,'经济'],
  [/\bGROWTH(?: RATE)? (?:OF|IN) (?:REAL )?GDP\b/g,'GDP增速'],
  [/\b(?:GDP PER (?:CAPITA|PERSON)|PER CAPITA GDP)\b/g,'人均GDP'],
  [/\b(?:REAL )?(?:GDP|GROSS DOMESTIC PRODUCT)\b(?: LEVEL)?(?: \(CONSTANT LCU\))?/g,'GDP'],
  [/\b(?:INTERNATIONAL POLICY RATE|POLICY RATE \(INTERNATIONAL\))/g,'国际政策利率'],
  [/\b(?:POLICY|INTEREST|(?:EFFECTIVE )?FED(?:ERAL)? FUNDS?|FED) RATES?\b/g,'政策利率'],
  [/\b(?:INTERNET (?:USERS?|USE|USAGE|ACCESS|PENETRATION)|PEOPLE (?:USING THE INTERNET|ONLINE))\b/g,'上网率'],
  [/\b(?:BANK )?ACCOUNT OWNERSHIP\b/g,'账户拥有率'],
  [/\bDIGITAL PAYMENTS?(?: RATE| USAGE)?\b/g,'数字支付'],[/\bMOBILE (?:CELLULAR )?SUBSCRIPTIONS?(?: PER 100 PEOPLE)?\b/g,'移动通信订阅'],
  [/\b(?:HEALTH(?:CARE)? (?:EXPENDITURE|SPENDING))(?: \(?(?:%|AS A SHARE) OF GDP\)?)?/g,'卫生支出占GDP比重'],
  [/\b(?:TERTIARY|COLLEGE|UNIVERSITY) (?:EDUCATION )?ENROLL?MENT(?: RATE)?\b/g,'高等教育入学率'],
  [/\bNEET\b(?: RATES?)?(?: \(青年\))?/g,'NEET'],
  [/\b(?:TAX REVENUE|TAX RECEIPTS)(?: (?:AS A SHARE|%) OF GDP)\b/g,'税收收入占GDP比重'],
  [/\bCORPORATE (?:INCOME )?TAX (?:REVENUE|RECEIPTS)\b/g,'企业所得税收入'],
  [/\b(?:PERSONAL )?INCOME TAX (?:REVENUE|RECEIPTS)\b/g,'个人所得税收入'],
  [/\bCONSUMPTION TAX (?:REVENUE|RECEIPTS)\b/g,'消费税收入'],
  [/\b(?:GOVERNMENT )?TAX (?:REVENUE|RECEIPTS)\b/g,'税收收入'],[/\bTAX RATES?\b/g,'税率'],
  [/\b(?:CENTRAL )?GOVERNMENT DEBT(?: (?:AS A SHARE|%) OF GDP)?\b/g,'政府债务'],[/\b(?:TOTAL )?POPULATION\b/g,'总人口'],
  [/\b(?:TOTAL )?FERTILITY RATE\b/g,'生育率'],[/\bBIRTH RATES?\b/g,'出生率'],
  [/\b(?:REAL )?EXPORTS?(?: GROWTH)?\b/g,'出口'],[/\b(?:REAL )?IMPORTS?(?: GROWTH)?\b/g,'进口'],
  [/\bACROSS (?:DIFFERENT )?(?:COUNTRIES|ECONOMIES)\b/g,'跨国'],
  [/\b(?:CORRELAT(?:ION|ED?|ES?)|RELATED?|RELATION(?:SHIP)?|ASSOCIATION|LINK(?:ED)?|MOVE TOGETHER)\b/g,'相关'],
  [/\b(?:AND|OR|VERSUS|VS|WITH)\b\.?/g,'和'],
  [/\b(?:COMPAR(?:E|ED|ING|ISON)|GAP|DIFFERENCES?|DIFFERENT|DIFFER)\b/g,'比较'],
  [/\b(?:WHO|WHICH|WHAT|WHEN|WHERE|HOW|MUCH|HIGH(?:ER|EST)?|LOW(?:ER|EST)?|MORE|FAST(?:ER)?|SLOW(?:ER)?|COUNTRY|BOTH|TWO)\b/g,''],
  [/\b(?:DID|DO|DOES|WAS|WERE|IS|ARE|HAS|HAVE|HAD|BEEN|BE|THERE|IT|HAPPENED|PLEASE|SHOW|TELL|ME|GIVE|FIND|LOOK UP|GET|LIST|PLOT|CHART|TRACK|STUDY|ANALY[ZS]E)\b/g,''],
  [/\b(?:LATEST|CURRENT|TODAY|NOW|STILL|AVERAGE|ANNUAL|YEARLY|TRENDS?|CHANG(?:E|ED|ES)|EVOLVED?|RISE|RISEN|RISING|ROSE|FALL|FALLING|FELL|INCREASED?|DECREASED?|LIKE|DATA)\b/g,''],
  [/\b(?:THE|A|AN|OF|ON|IN|FOR|BY|AT|FROM|BETWEEN|OVER|DURING|TO|THAN|AROUND|AS)\b/g,''],
]

export function englishTerms(text:string){
  if(!/[A-Z]/.test(text))return text
  // Preserve the quarter and the unit before ordinary filler words disappear.
  let q=dates(text.replace(/\b(?:MORE YEARS|MOST YEARS|HOW MANY YEARS|FINAL YEAR|LATEST (?:OBSERVATION|VALUE|READING)|MEAN|WIDEN(?:ED)?|NARROW(?:ED)?)\b/g,''))
    .replace(/(?<![A-Z])Q([1-4])(?![A-Z0-9])/g,'第$1季')
    .replace(/\b(FIRST|SECOND|THIRD|FOURTH) QUARTER\b/g,(_,n)=>'第'+(['FIRST','SECOND','THIRD','FOURTH'].indexOf(n)+1)+'季')
    .replace(/\b(?:EXCLUDING|OMITTING|DROPPING|WITHOUT|EXCLUDE|OMIT|DROP) (?:THE YEAR )?(\d{4})\b/g,'去掉$1年')
  if(/\bPERCENTAGE[ -]POINTS?\b|去掉\d{4}年/.test(q)){
    q=q.replace(/\b(?:ONE|1)[ -]PERCENTAGE[ -]POINTS?\b/g,'1个百分点')
      .replace(/\bPERCENTAGE[ -]POINTS?\b/g,'个百分点')
      .replace(/\b(?:IN A|OVER ONE|EACH|PER) YEAR\b/g,'一年')
      .replace(/\b(?:EACH|EVERY|PER|MANY|INCREASES|DECLINE|DECREASES|FALLS|DROPS?|ASSOCIATED|WHEN|IF|HOLD|HOLDS|THAT|THIS|RESULT)\b/g,'')
  }
  for(const [pattern,value] of vocabulary)q=q.replace(pattern,value)
  return q.replace(/\.(?!\d)/g,'')
}
