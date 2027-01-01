import type { Snapshot } from './model.ts'

export type PublicBatches = { current: Snapshot | null, previous: Snapshot | null }

export function rememberPublicBatch(history: PublicBatches, snapshot: Snapshot): PublicBatches {
  if (snapshot.cached || snapshot.batch_id === history.current?.batch_id) return history
  return { current: snapshot, previous: history.current }
}
