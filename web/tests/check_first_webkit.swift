// Optional macOS smoke test. No persisted data, user profile, key events or visible windows.
import AppKit
@preconcurrency import WebKit

guard CommandLine.arguments.count == 3, let port = Int(CommandLine.arguments[1]),
      (1...65535).contains(port), let requestedWidth = Int(CommandLine.arguments[2]), [1440,390].contains(requestedWidth)
  else { fatalError("Pass the local test port and a width of 1440 or 390.") }
let width = requestedWidth
let base = URL(string:"http://127.0.0.1:\(port)/")!
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
let size = NSRect(x:0,y:0,width:width,height:width == 390 ? 844 : 900)
let web = WKWebView(frame:size,configuration:config)
let window = NSWindow(contentRect:size,styleMask:.borderless,backing:.buffered,defer:false)
window.contentView = web

final class Test : NSObject, WKNavigationDelegate {
    var stage = 0
    var deadline = Date().addingTimeInterval(45)
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,
                 decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url, url.scheme == base.scheme, url.host == base.host,
              url.port == base.port, action.request.httpMethod == "GET" else {
            decisionHandler(.cancel)
            fail("Unexpected navigation")
        }
        decisionHandler(.allow)
    }
    func fail(_ reason:String) -> Never {
        print("FAIL",width,stage,reason)
        exit(1)
    }
    func tick(){
        if Date() > deadline {fail("Timed out")}
        let code = #"""
        (() => {
          const node=s=>document.querySelector(s)
          const text=s=>node(s)?.textContent||''
          const exists=s=>!!node(s)
          const visible=s=>{const r=node(s)?.getBoundingClientRect();return r&&r.width>0&&r.top>=0&&r.bottom<=innerHeight}
          const input=(q)=>{
            const el=node('dialog.search input')
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,q)
            el.dispatchEvent(new Event('input',{bubbles:true}))
          }
          if(document.documentElement?.scrollWidth>innerWidth+1)return 'FAIL overflow'
          switch(\#(stage)){
          case 0:
            if(!exists('.storyEvidence'))return ''
            if(!visible('.storyCatalog')||!text('.storyCatalog').includes('GDP'))return 'FAIL GDP'
            if(!visible('.storyMeta')||!text('.storyMeta').includes('历史案例'))return 'FAIL historical context'
            if(!text('.storyWindow').includes('相反')||!text('.storyAnswer').includes('15–24'))return 'FAIL explanation'
            if(document.querySelectorAll('.laborFigureTrack').length!==2)return 'FAIL chart'
            node('.storyAction').click()
            return 'home and original chart'
          case 1:
            if(!exists('.readingMain'))return ''
            if(!text('.readingMain').includes('1.199'))return 'FAIL labor gap'
            node('header .search').click()
            return '1.199 pp verification'
          case 2:
            if(!exists('dialog.search[open] input'))return ''
            input('中国最新失业率')
            return 'search'
          case 3:
            if(!exists('[data-choice=youth_unemployment_rate]'))return ''
            for(const [id,title] of [['unemployment_rate','总体失业率'],['youth_unemployment_rate','青年失业率']]){
              const result=text('[data-choice="'+id+'"]')
              if(!result.includes(title)||!result.includes('2025')||!result.includes('%'))return 'FAIL indicator names'
            }
            input('中国和日本的通胀率谁更高')
            return 'two 2025 rates'
          case 4:
            if(!exists('[data-search=pair]'))return ''
            node('[data-search=pair]').click()
            return 'comparison'
          case 5:
            if(!exists('.cmp-date'))return ''
            const values=Array.from(document.querySelectorAll('.cmp-value'),e=>e.textContent).join('')
            if(!text('.cmp-date').includes('2025')||!values.includes('0.06%')||!values.includes('3.17%')||
               !text('.cmp-gap').includes('3.11'))return 'FAIL CPI values'
            return '2025 CPI difference 3.11 pp'
          case 6:
            if(!exists('.studyHome input'))return ''
            if(!visible('.studyHome input')||!text('.studyPrompts').includes('示例')||exists('.researchLab'))return 'FAIL lab'
            node('[data-question=prices]').click()
            return 'research question visible'
          case 7:
            if(!node('.studyHome input')?.value)return ''
            node('.guideAsk button').click()
            return 'example'
          case 8:
            if(!exists('.economyOffer a'))return ''
            if(!/中国.*日本.*(?:CPI|通胀)/.test(text('.economyOffer h2')))return 'FAIL offer'
            return 'confirmation required'
          }
        })()
        """#
        web.evaluateJavaScript(code){[self] value, error in
            if let error = error {fail(error.localizedDescription)}
            if let result=value as? String,!result.isEmpty {
                if result.hasPrefix("FAIL"){fail(result)}
                print(width,stage,result)
                stage+=1
                if stage==9 {print("PASS",width);exit(0)}
                if stage==6 {web.load(URLRequest(url:URL(string:"?page=research",relativeTo:base)!))}
                deadline=Date().addingTimeInterval(30)
            }
            DispatchQueue.main.asyncAfter(deadline:.now()+0.3){self.tick()}
        }
    }
}
let test=Test()
web.navigationDelegate=test
web.load(URLRequest(url:base))
test.tick()
app.run()
