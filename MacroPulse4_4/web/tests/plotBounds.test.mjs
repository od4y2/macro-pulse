import test from 'node:test'
import assert from 'node:assert/strict'
import {magnify,nearest} from '../src/charts/plotBounds.ts'
import {chartRows} from '../src/charts/Freeze.ts'

test('chart zoom remains inside the previous window and keeps both endpoints reachable',()=>{
  assert.deepEqual(magnify([3,10],3),[3,7])
  assert.deepEqual(magnify([3,10],10),[6,10])
  assert.deepEqual(magnify([3,7],5),[4,6])
  assert.deepEqual(magnify([4,5],4),[4,5])
})

test('pointer inspection respects survey spacing, clipped endpoints and coincident x values',()=>{
  const x=i=>[0,11,18,55,56][i]
  assert.equal(nearest(1,3,x,56),3)
  assert.equal(nearest(1,3,x,26),2)
  assert.equal(nearest(0,2,()=>5,5,i=>[8,2,9][i],3),1)
})

test('zoomed index export keeps the original base outside the visible dates and counts only visible observations',()=>{
  const d={countries:['A','B'],periods:['2021','2022','2023','2024'],frequency:'annual',
    raw_unit:'constant_local_currency',base:'2021',cells:[[5,null,8,10],[2,0,3,4]].map(row=>row.map(value=>({
      value,indexed:value==null?null:value*100/row[0]
    })))}
  const [head,...rows]=chartRows({d,view:'Indexed',metric:'gdp_real_level',window:'All',from:'2022',to:'2023',
    cursor:'2022',highlight:'A'})
  const field=name=>rows.map(row=>row[head.indexOf(name)])
  assert.deepEqual(field('value'),[null,160,0,150])
  assert.deepEqual(field('base_value'),[5,5,2,2])
  assert.deepEqual(field('sample_n'),[1,1,2,2])
  assert.ok(rows.every(row=>row.length===head.length&&row.at(-2)==='2022'&&row.at(-1)==='2023'))
  assert.equal(d.cells[0].length,4)
})

import {plotPointers} from '../src/charts/plotPointer.ts'

test('touch inspection waits for a tap and restores a cancelled horizontal preview',()=>{
  const touch={current:null},moves=[]
  const p=plotPointers(touch,event=>moves.push(event.clientX),()=>moves.push('restore'))
  const at=x=>({pointerType:'touch',pointerId:8,isPrimary:true,clientX:x,clientY:20})
  p.onPointerDown(at(40))
  p.onPointerMove(at(41))
  assert.deepEqual(moves,[])
  p.onPointerUp(at(41))
  assert.deepEqual(moves,[41])
  assert.equal(touch.current,null)
  p.onPointerDown(at(50))
  p.onPointerMove(at(80))
  p.onPointerCancel(at(80))
  assert.deepEqual(moves,[41,80,'restore'])
  p.onPointerDown(at(20))
  p.onPointerUp(at(70))
  assert.equal(touch.current,'drag')
})
