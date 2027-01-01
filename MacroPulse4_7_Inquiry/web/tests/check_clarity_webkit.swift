// Input is the unmodified synthetic Chrome download for ten studies and both revisions.
// No browser profile, persistent website store, file picker or visible window.
import AppKit
@preconcurrency import WebKit

guard CommandLine.arguments.count == 2, let port = Int(CommandLine.arguments[1]),
      (1025...65535).contains(port), port != 5458 else {exit(1)}
let bytes=FileHandle.standardInput.readDataToEndOfFile()
guard !bytes.isEmpty, bytes.count<1024*1024 else {print("FAIL missing fixture");exit(1)}
let base=URL(string:"http://127.0.0.1:\(port)/")!
let app=NSApplication.shared
app.setActivationPolicy(.prohibited)
let config=WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
config.userContentController.addUserScript(WKUserScript(source:"""
  const originalFetch=window.fetch.bind(window)
  window.fetch=(input,options)=>{
    const url=new URL(input.url||input,location.href)
    if(url.origin!==location.origin||url.href.includes('LOCAL-ONLY-')){
      window.unsafe=true
      throw new Error('unexpected request')
    }
    return originalFetch(input,options)
  }
  """,injectionTime:.atDocumentStart,forMainFrameOnly:true))
let view=WKWebView(frame:NSRect(x:0,y:0,width:390,height:844),configuration:config)
final class Restore : NSObject, WKNavigationDelegate {
    var stage=0
    var deadline=Date().addingTimeInterval(30)
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,
                 decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url=action.request.url,url.scheme==base.scheme,url.host==base.host,
              url.port==base.port,action.request.httpMethod=="GET" else {
            decisionHandler(.cancel)
            fail("Unexpected navigation")
        }
        decisionHandler(.allow)
    }
    func fail(_ msg:String)->Never {
        print("FAIL WebKit",stage,msg)
        exit(1)
    }
    func tick(){
        if Date()>deadline{fail("Timed out")}
        let code = #"""
        (() => {
          const node=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s))
          const records=()=>JSON.parse(localStorage.getItem('macropulse.personal.findings.v1'))
          const trials=()=>JSON.parse(localStorage.getItem('macropulse.personal.contrasts.v1'))
          const raw=()=>Uint8Array.from(atob('\#(bytes.base64EncodedString())'),x=>x.charCodeAt(0))
          const parts=JSON.parse(new TextDecoder().decode(raw())).parts
          if(window.unsafe)return 'FAIL outbound request'
          switch(\#(stage)){
          case 0:
            if(!node('.localTransfer summary'))return ''
            const sheet=node('head style')
            if(!sheet||sheet.hasAttribute('data-sheet')||sheet.sheet.cssRules.length<1000||document.documentElement.scrollWidth>innerWidth+1)return 'FAIL workspace stylesheet'
            if(records()!==null||trials()!==null)return 'FAIL nonempty store'
            node('.localTransfer summary').click()
            return 'stylesheet loaded, no overflow, empty isolated store'
          case 1:{
            const input=node('.localTransfer input[type=file]')
            const data=new DataTransfer()
            data.items.add(new File([raw()],'transfer.json',{type:'application/json'}))
            input.files=data.files
            input.dispatchEvent(new Event('change',{bubbles:true}))
            return 'submitted Chrome file'
          }
          case 2:{
            if(node('.localTransfer [role=status]'))return 'FAIL preflight'
            const button=node('.transferPreview button')
            if(!button)return ''
            const counts=all('.transferPreview p').map(p=>p.textContent.split(' · ').at(-1))
            const valid=counts.join()==='1 / 0 / 0 / 0,1 / 0 / 0 / 0,8 / 0 / 0 / 0'
            if(button.disabled||!valid)return 'FAIL invalid records '+counts.join()
            if(records()!==null||trials()!==null)return 'FAIL premature write'
            button.click()
            return 'previewed ten valid studies'
          }
          case 3:{
            const result=node('.localTransfer [role=status]')
            if(!result)return ''
            if(result.textContent.includes('未完成'))return 'FAIL write or lock'
            if(!records())return 'FAIL storage'
            window.beforeReload=true
            return 'restored and read back'
          }
          default:{
            if(window.beforeReload)return ''
            for(const key of ['findings','contrasts','studies']){
              if(localStorage.getItem('macropulse.personal.'+key+'.v1')!==JSON.stringify(parts[key]))return 'FAIL changed history'
            }
            const phase=\#(stage)-4
            const entries=Object.values(parts).flat()
            if(entries.length!==10||entries.some(e=>e.versions.length!==2||e.versions[0].id!==e.versions[1].parent))return 'FAIL lineage'
            const cards=all('.savedFinding')
            if(phase===30)return cards.length===10?'returned to the 10 entries':''
            const e=entries[Math.floor(phase/3)],v=e.versions[1],d=v.evidence.data
            if(phase%3===0){
               if(cards.length!==10)return ''
               const card=cards.find(c=>c.id==='finding-'+e.id)
               if(!card||!card.querySelector('.findingHistory')||![v.view,v.question,v.condition,e.versions[0].view].every(t=>card.textContent.includes(t)))return 'FAIL identity, condition or words'
               const a=card.querySelector('a')
               if(!a||[v.view,e.id,v.question].some(x=>decodeURIComponent(a.href).includes(x)))return 'FAIL unsafe link'
               a.click()
               return 'matching 2 versions, opened public study'
            }
            if(phase%3===1){
              const btn=node(d.topic==='shares'?'.laborShares .studySave':d.topic?'.studySave':'.saveFinding')
              if(!btn)return ''
              const u=new URLSearchParams(location.search)
              if(d.topic){
                if(d.topic!=='shares'&&(u.get('country')!==d.country||u.get('year')!==String(d.year)||u.get('story')!==d.topic||(u.get('topicMode')==='1')!==d.alternate))return 'FAIL study filters'
                if(d.topic==='jobs'&&u.get('jobFollow')!=='1')return 'FAIL follow'
              }else if(u.get('mp_goal')!=='mean'||(u.get('mp_omit')||'')!==(d.omit||'')||u.has('mp_origin')!==!!d.origin)return 'FAIL annual filters'
              btn.click()
              return 'restored '+(d.topic||'annual')+' / '+d.rows.length
            }
            const body=node('.jCompose')
            if(!body)return ''
            const t=body.textContent,n=d.total?.n??d.rows.filter(r=>r.a!==null&&r.b!==null).length
            if(!t.includes('n = '+n)||!t.includes('c30d501ea409'))return 'FAIL sample or edition'
            for(const r of d.rows)for(const x of d.topic?r.inputs.filter(Boolean).map(v=>v.value):[r.a,r.b]){
              if(!t.includes(x+'%'))return 'FAIL input mismatch'
            }
            body.querySelector('form button[type=button]').click()
            history.back()
            return 'confirmed raw cells and n='+n
          }
          }
        })()
        """#
        view.evaluateJavaScript(code){[self] value,error in
            if error != nil {fail("script evaluation")}
            if let result=value as? String,!result.isEmpty{
                if result.hasPrefix("FAIL"){fail(result)}
                print("WebKit",stage,result)
                stage+=1
                deadline=Date().addingTimeInterval(20)
                if stage==4{view.reload()}
                if stage==35{print("PASS Chrome to nonpersistent macOS WebKit");exit(0)}
            }
            DispatchQueue.main.asyncAfter(deadline:.now()+0.12){self.tick()}
        }
    }
}
let test=Restore()
view.navigationDelegate=test
view.load(URLRequest(url:URL(string:"?page=research&journal=1",relativeTo:base)!))
test.tick()
app.run()
