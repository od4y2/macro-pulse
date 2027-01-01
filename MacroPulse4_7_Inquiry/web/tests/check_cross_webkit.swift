// Input is the unmodified synthetic Chrome download for the comparison-only archive and all historical revisions.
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
          const records=()=>JSON.parse(localStorage.getItem('macropulse.personal.cross.v1'))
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
            const valid=counts.join()==='2 / 0 / 0 / 0'
            if(button.disabled||!valid)return 'FAIL invalid records '+counts.join()
            if(records()!==null||trials()!==null)return 'FAIL premature write'
            button.click()
            return 'previewed two comparisons'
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
            const cards=all('.savedFinding')
            if(JSON.stringify(records())!==JSON.stringify(parts.cross))return 'FAIL archive modified'
            const entries=records()
            if(entries.length!==2||entries[0].versions.length!==2||entries[1].versions.length!==4)return 'FAIL lineage'
            const phase=\#(stage)-4
            if(phase===6)return cards.length===2?'returned to both entries':''
            const e=entries[Math.floor(phase/3)],v=e.versions.at(-1),d=v.evidence.data
            if(phase%3===0){
              if(cards.length!==2)return ''
              const card=cards.find(c=>c.id==='finding-'+e.id)
              if(!card||!card.querySelector('.findingHistory')||!e.versions.every(x=>card.textContent.includes(x.view)&&card.textContent.includes(x.condition)))return 'FAIL histories'
              const a=card.querySelector('a')
              if(!a||[e.id,'LOCAL-ONLY'].some(x=>decodeURIComponent(a.href).includes(x)))return 'FAIL private link'
              a.click()
              return 'opened public filters'
            }
            if(phase%3===1){
              const btn=node('.crossStudy .studySave')
              if(!btn)return ''
              const u=new URLSearchParams(location.search)
              if(u.get('year')!==String(d.year)||u.get('country')!==d.country||u.get('target')!==d.target||u.get('match')!==d.mode||u.get('xb')!==d.batch_id)return 'FAIL filters'
              for(const row of d.rows)if(node('#cross-'+row.iso)?.dataset.match!==String(row.match))return 'FAIL match'
              btn.click()
              return 'filters and all matches verified'
            }
            const body=node('.jCompose')
            if(!body)return ''
            if(!body.textContent.includes('c30d501ea409')||!body.textContent.includes(d.hits.length+'/'+d.n))return 'FAIL sample'
            for(const r of d.rows)for(const c of r.cells)if(!body.textContent.includes(c.value+'%')||!body.textContent.includes(c.vintage))return 'FAIL input mismatch'
            body.querySelector('form button[type=button]').click()
            history.back()
            return 'full comparison '+d.mode+' and 40 inputs'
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
                if stage==11{print("PASS WebKit comparison archive");exit(0)}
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
