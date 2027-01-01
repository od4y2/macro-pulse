import {test} from 'node:test'
import assert from 'node:assert/strict'
import {snapshotStatus} from '../src/app/snapshotStatus.ts'
import {translate} from '../src/shared/messages.ts'

test('offline or cached readings never advertise a frozen reload',()=>{
  const status=(flags,zh=false)=>snapshotStatus(flags,zh,zh?translate.zh:translate.en)
  const local=status({frozen:true})
  assert.equal(local.state,'frozen')
  assert.equal(local.reload,'Reload frozen snapshot')
  assert.equal(status({frozen:true},true).progress,'正在重读冻结快照…')
  const cached=status({cached:true,frozen:true,revision:'v2'})
  assert.equal(cached.state,'saved')
  assert.equal(cached.status,'Saved snapshot')
  assert.equal(cached.local,false)
  assert.equal(cached.version,'Pinned revision')
  assert.equal(status({}).state,'unpinned')
  assert.equal(status({revision:'v1'}).state,'pinned')
})
