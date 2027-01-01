import test from 'node:test'
import assert from 'node:assert/strict'
import {parseCsv,project,inferColumns} from '../src/research/localCsv.ts'

test('maps reordered, quoted and private columns without sending unused fields',()=>{
  const raw='\uFEFF"note,extra",工资,Year,iso\r\n"one\n""two""",5,2023,JPN\r\n'
  const {head,body}=parseCsv(raw)
  assert.equal(body[0][0],'one\n"two"')
  const cols=inferColumns(head)
  assert.throws(()=>project(raw,cols,'USA'))
  assert.deepEqual(project(raw,[3,2,-1,-1,1,-3,-1],'USA'),{
    csv:'iso,year,frequency,unit,wage,cpi,jobs\nJPN,2023,annual,%,5,,',official:['cpi']
  })
  assert.throws(()=>project(raw,[3,2,-1,-1,1,1,-1],'USA'))
  assert.throws(()=>project(raw,[3,2,-1,-1,0,-3,-1],'USA'))
  assert.equal(parseCsv('a,b\n1'),null)
  assert.equal(parseCsv('a,b\n1,"bad'),null)
})

test('strict quoting, empty records and numeric text survive the browser parser',()=>{
  assert.deepEqual(parseCsv('\n\nkey,name\r\n\r\n0003," a\r\n\r\nb ""c"" "'),{
    head:['key','name'],body:[['0003','a\n\nb "c"']]
  })
  assert.deepEqual(parseCsv('x\n""'),{head:['x'],body:[['']]})
  for(const raw of ['\n\n','a,b\n""','x\n"','x\na"b"','x\n"closed"extra','x\n"open""',','.repeat(128)]){
    assert.equal(parseCsv(raw),null,raw)
  }
  assert.equal(parseCsv(','.repeat(127)).head.length,128)
})

test('only a true canonical header can reuse the original fingerprint',()=>{
  const columns=[0,1,2,3,4,5,6]
  const raw='\uFEFF"iso",year,frequency,unit,wage,cpi,jobs\r\nSYN,2000,annual,%,1,2,\r\n'
  assert.equal(project(raw,columns,'SYN').csv,raw)
  const collapsed='"iso,year",frequency,unit,wage,cpi,jobs\nprivate,annual,%,1,2,'
  assert.throws(()=>project(collapsed,columns,'SYN'))
})
