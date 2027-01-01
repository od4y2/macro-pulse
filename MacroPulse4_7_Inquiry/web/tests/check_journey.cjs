// Run against a loopback preview with fresh Chrome contexts and real local fixtures.
const assert = require('node:assert/strict')
const {performance} = require('node:perf_hooks')
const {chromium} = require('playwright-core')

const port = process.argv[2]
assert.ok(process.argv.length === 3 && /^\d{1,5}$/.test(port) && +port >= 1 && +port <= 65535,
  'Usage: node tests/check_journey.cjs <local-port>')
const origin = 'http://127.0.0.1:' + Number(port)
const edition = '2026-12-19-122714-40c8d6'
const idea = 'us-funding'
const journal = origin + '/?page=research&journal=1'

async function journey(browser, width, height) {
  const context = await browser.newContext({
    serviceWorkers: 'block',
    viewport: {width, height},
    hasTouch: width === 390,
  })
  const blocked = []
  const pageErrors = []
  const timingsMs = {}
  const note = 'JOURNEY-LOCAL-ONLY-' + width
  let offline = false
  try {
    await context.route('**/*', route => {
      const request = route.request()
      const url = new URL(request.url())
      if (request.method() !== 'GET' || url.origin !== origin ||
          url.search.includes(note) || Object.values(request.headers()).some(value => value.includes(note))) {
        blocked.push({method:request.method(), origin:url.origin})
        return route.abort()
      }
      if (offline) return route.abort('internetdisconnected')
      return route.continue()
    })
    const page = await context.newPage()
    page.on('pageerror', error => pageErrors.push(error.message))
    page.setDefaultTimeout(25000)
    const at = selector => page.locator(selector)
    const button = name => page.getByRole('button', {name, exact:true})
    const chart = at('.lead .plot svg').first()
    const entry = at('.jEntry')
    const menu = at('header button.mobile')
    const measure = async (name, action) => {
      const start = performance.now()
      await action()
      timingsMs[name] = Math.round(performance.now() - start)
    }
    const navigate = async name => {
      if (await menu.isVisible()) {
        await menu.click()
        await at('dialog.nav nav').getByRole('button', {name, exact:true}).click()
      } else {
        await at('.app aside nav').getByRole('button', {name, exact:true}).click()
      }
    }
    const checkWidth = async step => {
      const widthDelta = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(widthDelta <= 1, step + ' overflows the ' + width + 'px viewport by ' + widthDelta + 'px')
    }
    const query = () => new URL(page.url()).searchParams
    const saved = async () => {
      await entry.waitFor()
      assert.equal(await entry.count(), 1)
      assert.equal(await entry.locator('.jCompare blockquote').first().innerText(), note)
    }

    await measure('coldOverviewChart', async () => {
      await page.goto(origin + '/?page=overview', {waitUntil:'domcontentloaded'})
      await chart.waitFor()
      await at('.batchSummary time').waitFor()
    })
    const userAgent = await page.evaluate(() => navigator.userAgent)
    assert.equal(await page.getByRole('button',{name:'刷新数据',exact:true}).count(),1)
    await checkWidth('Overview')

    await measure('countryProfile', async () => {
      await at('.dataModes').getByRole('button',{name:'国家概况',exact:true}).click()
      await at('.profileTable').waitFor()
      assert.ok(await at('.profileRow').count() > 0)
    })
    await checkWidth('Country profile')

    await measure('researchResult', async () => {
      await navigate('提问与分析')
      await at('.studyHome input').waitFor()
      await at('.labMenu [data-lab=pair]').click()
      await button('写下判断').waitFor()
    })
    // A compact settings link supplements the persistent review link.
    for(const section of ['.planLinks','.reviewLink']){
      assert.equal(await at('main '+section+' a[href="?page=research&review=1"]').count(),1)
    }
    await measure('composeJudgment', async () => {
      await button('写下判断').click()
      await at('dialog.judgment [name=judgment]').fill(note)
    })
    const myJudgments=at('dialog.judgment').getByRole('link', {name:'我的判断', exact:true})
    assert.equal(await myJudgments.count(),1)
    await measure('saveJudgment', async () => {
      await button('确认保存').click()
      await at('dialog.judgment').getByRole('status').filter({hasText:'已保存到我的判断'}).waitFor()
    })
    await myJudgments.click()
    await saved()
    await checkWidth('Judgment journal')
    await measure('reopenSavedJudgment', async () => {
      await page.reload({waitUntil:'domcontentloaded'})
      await saved()
      assert.equal(page.url(), journal)
    })

    await measure('dailyArchive', async () => {
      const params = new URLSearchParams({daily:'1', edition, idea})
      await page.goto(origin + '/?' + params, {waitUntil:'domcontentloaded'})
      await at('.researchDaily').waitFor()
      assert.equal(await at('.issuePicker select').inputValue(), edition)
    })
    await measure('researchArchivedIdea', async () => {
      await at('.researchDaily').click()
      await at('.evidenceStudy .evidenceTop').waitFor()
      assert.equal(query().get('edition'), edition)
      assert.equal(query().get('idea'), idea)
    })
    await checkWidth('Archived idea')
    await measure('returnToDailyArchive', async () => {
      await at('.evidenceStudy .evidenceTop').getByRole('link', {name:'回到原猜想', exact:true}).click()
      await at('.researchDaily').waitFor()
      assert.equal(query().get('daily'), '1')
      assert.equal(query().get('edition'), edition)
      assert.equal(query().get('idea'), idea)
    })

    await page.goto(journal, {waitUntil:'domcontentloaded'})
    await saved()
    offline = true
    await context.setOffline(true)
    try {
      await measure('offlineJournalSearch', async () => {
        const search = at('.jSearch input')
        await search.fill('not present in this temporary profile')
        await at('.jEmpty').waitFor()
        await search.fill(note)
        await saved()
      })
      await measure('offlineRefreshFeedback', async () => {
        await navigate('数据探索')
        await chart.waitFor()
        await Promise.all([
          page.waitForRequest(request => {
            const url = new URL(request.url())
            return url.pathname === '/api/overview' && url.searchParams.get('refresh') === '1'
          }),
          at('.batchTools button').click(),
        ])
        const retryNotice = at('.notice[role=alert]').filter({hasText:'上次读取于'})
        await retryNotice.waitFor()
        const retry=at('.batchTools').getByRole('button', {name:'重试', exact:true})
        await retry.waitFor()
        assert.equal(await retry.getAttribute('aria-describedby'),await retryNotice.getAttribute('id'))
        assert.equal(await page.getByRole('button',{name:/^(重试|刷新数据|重新读取)$/}).count(),1)
        assert.ok(await chart.isVisible(), 'the loaded chart stays visible after refresh fails')
        await checkWidth('Offline retry')
      })
    } finally {
      offline = false
      await context.setOffline(false)
    }
    await button('重试').click()
    await button('刷新数据').waitFor()
    assert.equal(await at('#batchError').count(),0)

    await measure('storyFirstRead',async()=>{
      await page.goto(origin+'/',{waitUntil:'domcontentloaded'})
      await at('.storyAnswer').waitFor()
      await at('[data-series=youth] .laborFigureValue').first().waitFor()
      await checkWidth('Story')
    })
    assert.deepEqual(blocked, [], 'unexpected network egress or a non-GET request')
    assert.deepEqual(pageErrors, [], 'browser page errors')
    console.log(JSON.stringify({
      viewport: {width, height},
      browser: {channel:'chrome', version:browser.version(), userAgent},
      timingsMs,
      offline: {savedJudgmentSearchable:true, chartRetained:true, refreshRetryVisible:true},
    }))
  } finally {
    await context.close()
  }
}

;(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true, args:['--disable-background-networking']})
  try {
    await journey(browser, 1440, 900)
    await journey(browser, 390, 844)
  } finally {
    await browser.close()
  }
})().catch(error => {
  console.error(error)
  process.exitCode = 1
})
