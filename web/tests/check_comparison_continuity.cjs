// G01–G06. Compare a deliberate selection with the exact series after re-entry.
const assert=require('node:assert/strict')
const fs=require('node:fs/promises')
const {origin,run,shell,copied}=require('./continuity.cjs')
const paths=['viaCountryTab','viaOverviewRank','viaOverviewShell']
const initial=['JPN','DEU']
const cases=[
  {id:'G01',actions:[],group:initial},
  {id:'G02',actions:['+ZAF','-DEU'],group:['JPN','ZAF']},
  {id:'G03',actions:['+ZAF'],group:['JPN','DEU','ZAF']},
  {id:'G04',actions:['-DEU'],group:['JPN']},
  {id:'G05',actions:['clear'],group:[]},
  {id:'G06',actions:['+ZAF','-DEU','-JPN'],group:['ZAF']},
].map(test=>({...test,paths}))
const country='JPN',metric='cpi_inflation',range='5Y'
const selected='.cmp section:first-child .cmp-pills'
const peer='.countryLead select'
const compare='.dataModes [data-view=comparison]'

function assertRoute(link,group){
  const params=new URL(link).searchParams
  for(const [key,value] of Object.entries({page:'comparison',country,metric,range})){
    assert.deepEqual(params.getAll(key),[value])
  }
  if(group.length===2&&group[0]===country){
    assert.deepEqual(params.getAll('peer'),[group[1]])
    assert.ok(!params.has('opt_group'))
  }else{
    assert.deepEqual(params.getAll('opt_group').map(s=>JSON.parse(s)),[group])
    assert.ok(!params.has('peer'))
  }
  assert.ok(!params.has('opt_peer'))
}

async function csv(page,button,group){
  const [download]=await Promise.all([page.waitForEvent('download'),button.click()])
  const text=await fs.readFile(await download.path(),'utf8')
  const [header,...rows]=text.trimEnd().split(/\r?\n/)
  assert.match(header,/^"economy","indicator","period"/)
  const countries=rows.map(row=>{
    const match=/^"([A-Z]{3})","cpi_inflation","\d{4}-\d\d-\d\d",/.exec(row)
    assert.ok(match,'Unexpected comparison CSV row')
    return match[1]
  })
  assert.deepEqual([...new Set(countries)],group)
  const count=await page.locator('.cmp-grid tbody tr').count()
  assert.ok(count>0)
  for(const iso of group)assert.equal(countries.filter(c=>c===iso).length,count)
}

async function check({page,requests,test,path}){
  const at=s=>page.locator(s)
  const group=test.group
  const visited=[]
  const download=page.getByRole('button',{name:'序列 CSV',exact:true})
  const comparisons=()=>requests.filter(u=>u.pathname==='/api/comparison')
  async function expectGroup(expected,since){
    const toggle=at('.cmp-toggle[aria-controls=cmp-countries]')
    await toggle.waitFor()
    if(await toggle.getAttribute('aria-expanded')==='false'){
      assert.ok(expected.length>=2,'Leave incomplete groups open on entry')
      const before=page.url()
      await toggle.click()
      assert.equal(page.url(),before)
    }
    await at(selected).waitFor()
    const pressed=await at(selected+' [aria-pressed=true]').allTextContents()
    assert.deepEqual(pressed.map(s=>s.trim()).sort(),expected.toSorted(),'Selected economies')
    if(!expected.length){
      await at('.cmp > [role=status]').waitFor()
      assert.equal(await at('.cmp-chart,.cmp-grid,.cmp-legend').count(),0)
      assert.equal(await download.count(),0)
      assert.equal(comparisons().length,since,'Empty group should not request data')
    }else{
      await at('.cmp-legend').waitFor()
      const sent=comparisons().slice(since)
      assert.ok(sent.length,'No comparison query')
      for(const url of sent){
        for(const [k,v] of Object.entries({country,metric,range,countries:expected.join(',')})){
          assert.deepEqual(url.searchParams.getAll(k),[v],k)
        }
      }
      const legend=await at('.cmp-legend span').allTextContents()
      assert.deepEqual(legend.map(t=>t.trim().split(/\s/)[0]),expected)
      assert.deepEqual(await at('.cmp-grid thead th:not(:first-child)').allTextContents(),expected)
    }
    visited.push([page.url(),expected])
  }
  await page.goto(origin+'/?page=country&country=JPN&metric=cpi_inflation&range=5Y')
  await at(peer).selectOption('DEU')
  await at(compare).click()
  await expectGroup(initial,0)
  let previous=initial
  for(const action of test.actions){
    const start=comparisons().length
    if(action==='clear'){
      await page.getByRole('button',{name:'清空选择',exact:true}).click()
      previous=[]
    }else{
      const iso=action.slice(1),add=action.startsWith('+')
      const button=at(selected+' button').filter({hasText:iso})
      assert.equal(await button.getAttribute('aria-pressed'),String(!add))
      await button.click()
      previous=add?[...previous,iso]:previous.filter(id=>id!==iso)
    }
    await expectGroup(previous,start)
  }
  assert.deepEqual(previous,group)

  const viaCountry=path==='viaCountryTab'
  const middle=viaCountry?peer:'.rankActions .compareLink'
  await shell(page,viaCountry?'country':'overview')
  await at(middle).waitFor()
  const chooser=viaCountry?await at(peer).inputValue():null
  let start=comparisons().length
  if(path==='viaOverviewShell')await shell(page,'comparison')
  else await at(viaCountry?compare:middle).click()
  await expectGroup(group,start)
  if(viaCountry&&group.length===2)assert.equal(chooser,group[1])
  assertRoute(await copied(page),group)
  if(group.length)await csv(page,download,group)

  start=comparisons().length
  await page.reload()
  await expectGroup(group,start)
  await page.goBack()
  await at(middle).waitFor()
  start=comparisons().length
  await page.goForward()
  await expectGroup(group,start)
  for(const [link,selection] of visited)assertRoute(link,selection)
}

run(cases,check).catch(e=>{console.error(e);process.exitCode=1})
