// Input is the unmodified synthetic Chrome download for either Okun or the annual trial.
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
            const valid=parts.contrasts?counts.join()==='1 / 0 / 0 / 0,1 / 0 / 0 / 0':counts.includes('2 / 0 / 0 / 0')
            if(button.disabled||!valid)return 'FAIL invalid records '+counts.join()
            if(records()!==null||trials()!==null)return 'FAIL premature write'
            button.click()
            return 'previewed two valid studies'
          }
          case 3:{
            const result=node('.localTransfer [role=status]')
            if(!result)return ''
            if(result.textContent.includes('未完成'))return 'FAIL write or lock'
            if(!records())return 'FAIL storage'
            window.beforeReload=true
            return 'restored and read back'
          }
          case 4:{
            if(window.beforeReload||all('.findingCheck').length!==2)return ''
            if(JSON.stringify(records())!==JSON.stringify(parts.findings))return 'FAIL history changed'
            if(parts.contrasts){
              if(JSON.stringify(trials())!==JSON.stringify(parts.contrasts))return 'FAIL trial history changed'
              const links=all('.savedFinding a[href*="page=comparison"]').map(a=>new URL(a.href).searchParams)
              if(!links.some(q=>q.get('mp_v')==='2'&&q.get('mp_omit')==='2016'&&q.get('mp_sample').split(',').length===10)||
                !links.some(q=>q.get('mp_v')==='1'&&!q.has('mp_omit')))return 'FAIL filter mismatch'
              if(!node('.savedFinding').textContent.includes('独立对照'))return 'FAIL no trial label'
            }
            const text=all('.findingCheck').map(el=>el.textContent)
            if(text.some(s=>s.includes('待复查')||s.includes('暂时无法核对')))return 'FAIL false alert'
            if(!text.every(s=>s.includes('原窗内没有观测值变化')))return ''
            if(!node('.findingHistory'))return 'FAIL version history'
            return 'after reload all rows, estimates, actions and history match with no false alerts'
          }
          }
        })()
        """#
        view.evaluateJavaScript(code){[self] value,error in
            if let error=error{fail(error.localizedDescription)}
            if let result=value as? String,!result.isEmpty{
                if result.hasPrefix("FAIL"){fail(result)}
                print("WebKit",stage,result)
                stage+=1
                deadline=Date().addingTimeInterval(20)
                if stage==4{view.reload()}
                if stage==5{print("PASS Chrome to nonpersistent macOS WebKit");exit(0)}
            }
            DispatchQueue.main.asyncAfter(deadline:.now()+0.25){self.tick()}
        }
    }
}
let test=Restore()
view.navigationDelegate=test
view.load(URLRequest(url:URL(string:"?page=research&journal=1",relativeTo:base)!))
test.tick()
app.run()
