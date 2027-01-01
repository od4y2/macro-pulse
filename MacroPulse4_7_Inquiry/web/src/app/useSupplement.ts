import { useMemo } from 'react'
import { useQuery } from '../shared/api.ts'
import { queryId, type Metric, type Snapshot } from '../shared/model.ts'
import { snapshotCatalog } from './snapshotCatalog.ts'

// A deferred series can only supplement the batch already on screen.
export function useSupplement(snapshot:Snapshot,metric:Metric|null,attempt=0){
  const batch=queryId(snapshot)
  const {data,loading}=useQuery<unknown>(metric?'/api/overview?metric='+metric:null,batch,attempt)
  const catalog=useMemo(()=>snapshotCatalog(data,batch),[data,batch])
  return {data:catalog,loading}
}
