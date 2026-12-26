import type { Snapshot } from '../shared/model.ts'
import { localFrozen, published, snapshotLabel } from '../shared/runtime.ts'

// The sidebar, status bar, footer and missing-economy action describe the same read.
export function snapshotStatus(snapshot:Snapshot,zh:boolean,tr:(s:string)=>string){
  const {cached,frozen,revision}=snapshot
  const local=localFrozen(snapshot),edition=published(snapshot)
  const label=snapshotLabel(snapshot)
  const version=tr(revision?'Pinned revision':'Unpinned revision')
  const state=cached?'saved':edition?'published':local?'frozen':revision?'pinned':'unpinned'
  const reload=local?(zh?'重读冻结快照':'Reload frozen snapshot'):tr(edition?'Retry':'Refresh data')
  const progress=local?(zh?'正在重读冻结快照…':'Reloading frozen snapshot…'):tr('Refreshing…')
  return {state,local,edition,label,version,reload,progress,status:cached||frozen?tr(label):version}
}
