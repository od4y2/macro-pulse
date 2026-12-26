// Only the local verifier feeds this process. Never navigate to a supplied URL.
const {chromium} = require('playwright-core')
const {readFileSync, existsSync} = require('node:fs')

async function render(html) {
  const browser = await chromium.launch({
    channel: existsSync(chromium.executablePath()) ? 'chromium' : 'chrome',
    headless: true, timeout: 12000, chromiumSandbox: true,
    args: ['--disable-background-networking'],
  })
  const deadline = setTimeout(() => browser.close(), 18000)
  try {
    const page = await browser.newPage({
      offline: true, javaScriptEnabled: false, serviceWorkers: 'block', locale: 'zh-CN',
    })
    await page.route('**/*', route => route.abort())
    page.setDefaultTimeout(12000)
    await page.emulateMedia({media: 'print'})
    await page.setContent(html)
    // Turn disclosures into printable appendices after the provenance section.
    await page.evaluate(() => {
      for (const element of document.querySelectorAll('details')) {
        const heading = document.createElement('h2')
        const summary = element.querySelector('summary')
        heading.textContent = element.classList.contains('records') ? '全部配对值' : summary.textContent
        summary.remove()
        const block = document.createElement('section')
        block.className = element.className
        block.append(heading, ...element.childNodes)
        document.querySelector('main').append(block)
        element.remove()
      }
    })
    await page.evaluate(css => {
      const style = document.createElement('style')
      style.textContent = css
      document.head.append(style)
    }, `
      @page {
        size: A4; margin: 14mm 16mm 16mm;
        @bottom-left {content: "MacroPulse   /   研究札记"; color:#496765; font: 9pt sans-serif}
        @bottom-right {content: counter(page) "  /  " counter(pages); color:#496765; font: 9pt sans-serif}
      }
      body {font: 10pt/1.52 "PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif}
      header {border-top: 4px solid #09685c; padding-top: 12px}
      h1 {font-size: 21pt; margin: 20px 0 8px}
      h2 {font-size: 13pt; margin: 16px 0 6px}
      .stats {margin: 16px 0; padding: 12px 0}
      .stats b {font-size: 18pt}
      small, figcaption, aside {font-size: 9.5pt}
      code {font: 8.5pt Menlo,monospace}
      svg {max-height: 88mm}
      p {margin: 5px 0}
      table {font-size: 9pt}
      thead {display:table-header-group; background:#eff6f4}
      th,td {padding: 5px 6px}
      .records {break-inside: auto}
      .records table {font: 8.75pt/1.22 "PingFang SC",sans-serif; font-variant-numeric:tabular-nums}
      .records th, .records td {padding: .95px 6px}
      .records tr:nth-child(even) {background:#f7faf9}
    `)
    return await page.pdf({preferCSSPageSize:true, printBackground:true, tagged:true})
  } finally {
    clearTimeout(deadline)
    await browser.close()
  }
}

render(readFileSync(0,'utf8')).then(pdf => process.stdout.write(pdf)).catch(() => {
  process.exitCode = 1
})
