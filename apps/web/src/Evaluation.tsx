import { useEffect, useState } from 'react'
import { api } from './api'
import type { components } from './schema'

type Report = components['schemas']['Report']
type Runs = components['schemas']['Runs']
const number = (n:unknown) => typeof n === 'number' ? n.toFixed(3) : 'Unavailable'

export function Evaluation() {
  const [page,list] = useState<Runs>()
  const [cursor,turn] = useState<string>()
  const [report,display] = useState<Report>()
  const [error,fail] = useState(false)
  const [attempt,retry] = useState(0)
  useEffect(()=>{
    const controller = new AbortController()
    api.GET('/api/v1/runs',{params:{query:{cursor}},signal:controller.signal})
      .then(({data})=>{if (!data) throw Error(); list(data)})
      .catch(()=>{if (!controller.signal.aborted) fail(true)})
    return ()=>controller.abort()
  },[cursor,attempt])
  async function open(run_id:string) {
    try {
      const {data}=await api.GET('/api/v1/runs/{run_id}',{params:{path:{run_id}}})
      if (!data) throw Error()
      display(data)
    } catch { fail(true) }
  }
  const decisions=Object.entries(page?.decisions ?? {})
  const total=decisions.reduce((sum,[,n])=>sum+n,0)
  const candidates=report?.metrics_json.candidates as Record<string,{macro_f1:number,cv:number}> | undefined
  return <main className="workspace">
    <h1>Evaluation</h1>
    {error && <p role="alert">Failed to load report. <button onClick={()=>{fail(false);retry(attempt+1)}}>Retry</button></p>}
    {page ? <>
      <article className="panel">
        <h2>Local reviews</h2>
        <p>{page.drafts} drafts · {page.abstentions} abstentions · {total} decisions</p>
        {decisions.map(([key,n])=><p key={key}>{key.replaceAll('_',' ')} · {n} ({(100*n/total).toFixed(1)}%)</p>)}
        {!total && <p>Decision rates unavailable</p>}
        <aside>Includes synthetic checks. Manual reviews are counted separately.</aside>
      </article>
      <div className="columns">
        <article className="panel">
          <h2>Model runs</h2>
          {!page.items.length && <p>No registered runs.</p>}
          {page.items.map(run=><div className="message" key={run.id}>
            <button className="light" onClick={()=>open(run.id)}>{run.task} · {run.model_name}</button>
            <aside>{run.stage} · {new Date(run.created_at).toLocaleString()}</aside>
          </div>)}
          {cursor && <button onClick={()=>turn(undefined)}>Newest</button>}
          {page.next_cursor && <button onClick={()=>turn(page.next_cursor!)}>Older</button>}
        </article>
        <article className="panel">
          {!report ? 'Select a run to inspect validation results.' : <>
            <h2>{report.model_name}</h2>
            <p>Run {report.id}</p><aside>Dataset {report.dataset_hash ?? 'Unavailable'}</aside>
            <h3>Validation</h3>
            <p>Rows · {String(report.metrics_json.validation_size ?? 'Unavailable')}</p>
            {candidates ? Object.entries(candidates).map(([model,score])=><p key={model}>
              <strong>{model}</strong><br/>Macro F1 {number(score.macro_f1)} · CV {number(score.cv)}
            </p>) : <p>Comparison unavailable</p>}
            {!report.evaluations.length && <p>Latency and examples unavailable</p>}
            {report.evaluations.map(e=><div className="message" key={e.id}>
              <strong>{e.split} · {e.release ?? 'development'}</strong>
              <p>{String(e.metrics.n)} rows · p95 {number(e.metrics.p95_ms)} ms</p>
              <p>Macro F1 {number(e.metrics.macro_f1)} · coverage {number(e.metrics.coverage)}</p>
              <details><summary>Errors and confusion matrix</summary>
                <pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(e.metrics,null,2)}</pre>
              </details>
            </div>)}
          </>}
        </article>
      </div>
    </> : !error && <p>Loading results…</p>}
  </main>
}
