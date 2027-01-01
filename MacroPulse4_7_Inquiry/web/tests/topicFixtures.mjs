export function card(id,observations,month='01'){
  const [provider,code,unit]={
    cpi_inflation:['world_bank','FP.CPI.TOTL.ZG','percent_per_year'],
    gdp_real_growth:['world_bank','NY.GDP.MKTP.KD.ZG','percent_per_year'],
    unemployment_rate:['world_bank','SL.UEM.TOTL.ZS','percent'],
    policy_rate_international:['bis','WS_CBPOL','percent_per_annum']
  }[id]
  const points=observations.map(([year,value])=>({period:year+'-'+month+'-01',value,code,provider,vintage:'2026-12-01'}))
  return {indicator_id:id,points,latest:{source:{system:provider,code},unit,frequency:month==='12'?'monthly':'annual',...points.at(-1)}}
}

export function paired(request,points){
  const id='b'.repeat(64)
  return {request,frequency:'annual',sampleId:id,
    points:points.map(p=>({...p,x_transform:request.x_transform,y_transform:request.y_transform})),
    downloads:{'manifest.json':JSON.stringify({sample_id:id,parameters:request})}}
}
