// Exercise the real React card with an in-memory adapter. No client route or model endpoint.
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
import {advisorPromptVersion as promptVersion,createAdvisor} from '../src/workspace/judgmentAdvisor.ts'
import {fromLabor,packetId} from '../src/workspace/judgmentEvidence.ts'

test('A01 A02 · simulated selection, invalid selection, refusal and timeout render distinct sources',async()=>{
  const server=await createServer({root:new URL('../',import.meta.url).pathname,configFile:false,
    optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,watch:null,hmr:false,ws:false}})
  try{
    const {AdviceCard}=await server.ssrLoadModule('/src/workspace/JudgmentCard.tsx')
    const d={batch_id:'example',revision:'fixture',retrieved:'2026-12-19T11:00:00Z',country:'CHN',year:2023,issues:[],
      method:'labor-v1',gaps:[7,7.5],changes:{headline:-1,youth:-.5,gap:.5},direction:'same',
      inputs:[5,4,12,11.5].map((value,i)=>({country_iso3:'CHN',indicator_id:i<2?'unemployment_rate':'youth_unemployment_rate',
        period:(2022+i%2)+'-01-01',value,unit:'percent',frequency:'annual',vintage:'2025-01-01',
        source:{system:'world_bank',code:i<2?'SL.UEM.TOTL.ZS':'SL.UEM.1524.ZS'}}))}
    const p=fromLabor(d,{...d,cached:false,economies:[{iso:'CHN',cards:[]}]})
    p.remoteEligible=true
    p.packet_id=packetId({...p,packet_id:''})
    const good={packet_id:p.packet_id,state:p.state,judgment:'J2',basis:'B2',challenge:null,limit:'L2',alternative:'H2',check:'N2'}
    let calls=0
    for(const output of [good,{...good,challenge:'E1'},{abstain:true},null]){
      const adapter=createAdvisor({source:'simulated',promptVersion,timeoutMs:10,reserve:()=>true,
        run:async()=>{calls++;return output?{promptVersion,output}:new Promise(()=>{})}})
      const advice=await adapter.request(p,{scope:'test',maxOutputTokens:120,packetId:p.packet_id,promptVersion})
      const html=renderToStaticMarkup(createElement(AdviceCard,{packet:p,advice}))
      assert.match(html,/总体下降，青年下降/)
      assert.match(html,/差距扩大/)
      assert.match(html,output===good?/模拟演练/:/本地规则/)
      assert.doesNotMatch(html,/青年上升|>AI</)
      assert.equal(renderToStaticMarkup(createElement(AdviceCard,{packet:{...p,packet_id:'changed'},advice})),'')
    }
    assert.equal(calls,4)
  }finally{await server.close()}
})
