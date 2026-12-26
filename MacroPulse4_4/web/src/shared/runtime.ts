import type { Snapshot } from './model.ts'

// Presentation only. The server validates the origin and authorizes every request.
export const hosted = typeof location !== 'undefined' && !['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)

export function published(s:Snapshot){
  return hosted && s.frozen===true
}

export function localFrozen(s:Snapshot){
  return !hosted && s.frozen && !s.cached
}

export function snapshotLabel(s:Snapshot){
  if(s.cached)return 'Saved snapshot'
  if(published(s))return 'Data edition'
  return s.frozen?'Frozen snapshot':'Local snapshot'
}

// Only a live read can time out. A dated edition changes when a new one is published.
export function readExpiry(s:Snapshot){
  return s.frozen?Infinity:Date.parse(s.retrieved)+900_000
}
