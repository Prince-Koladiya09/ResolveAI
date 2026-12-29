import { useEffect, useState } from 'react'
import { api, type Identity } from './api'
import type { components } from './schema'

type S = components['schemas']
type Props = {data:S['Detail'],user:Identity,refresh:()=>void}
export function Review({data,user,refresh}:Props) {
  const [draft,show] = useState<S['Draft']>()
  const [reply,edit] = useState('')
  const [manual,write] = useState(false)
  const [reason,explain] = useState('')
  const [confirmed,confirm] = useState(false)
  const [busy,pending] = useState(false)
  const [error,fail] = useState('')
  const [key,rotate] = useState(() => crypto.randomUUID())
  const [evidence,inspect] = useState<S['Evidence']>()
  const id = data.drafts[0]
  const ticket = data.ticket
  const path = {ticket_id:ticket.id}
  const headers = {'X-CSRF-Token':user.csrf_token}
  const running = data.jobs.some(j=>j.kind==='draft' && ['queued','running'].includes(j.state))
  const available = draft?.state==='proposed' && draft.id===id
  const mode = manual ? 'manual_approve' : reply===draft?.text ? 'approve' : 'edit_approve'
  function reset() { confirm(false); rotate(crypto.randomUUID()) }
  useEffect(() => {
    if (!id) return
    let active = true
    api.GET('/api/v1/drafts/{draft_id}',{params:{path:{draft_id:id}}}).then(({data})=>{
      if (!active) return
      if (!data) throw Error()
      show(data)
      if (!manual && !reply) edit(data.text ?? '')
      confirm(false)
    }).catch(()=>{ if (active) fail('Could not open draft.') })
    return () => { active=false }
  },[id,ticket.version])
  async function generate() {
    pending(true)
    fail('')
    try {
      const {data} = await api.POST('/api/v1/tickets/{ticket_id}/jobs',{
        params:{path,header:{'Idempotency-Key':key}},headers,
        body:{kind:'draft',input_revision:ticket.message_revision}
      })
      if (!data) throw Error()
      reset()
      refresh()
    } catch { fail('Draft service unavailable. You can write a manual reply.') }
    finally { pending(false) }
  }
  async function decide(decision:S['Decision']['decision']) {
    pending(true)
    fail('')
    try {
      const {response} = await api.POST('/api/v1/tickets/{ticket_id}/reviews',{
        params:{path,header:{'Idempotency-Key':key}},headers,
        body:{decision,expected_version:ticket.version,draft_id:manual?null:draft?.id,
              final_text:['edit_approve','manual_approve'].includes(decision)?reply:null,reason:reason||null}
      })
      if (response.status===409) {
        fail('This draft or ticket changed. Your edits are preserved. Request a new draft.')
        confirm(false)
        refresh()
        return
      }
      if (!response.ok) throw Error()
      edit('')
      explain('')
      write(false)
      reset()
      refresh()
    } catch { fail('Decision could not be saved. Verify your permissions and reply.') }
    finally { pending(false) }
  }
  async function open(chunk_id:string) {
    try {
      const {data}=await api.GET('/api/v1/chunks/{chunk_id}',{params:{path:{chunk_id}}})
      if (!data) throw Error()
      inspect(data)
    } catch { fail('Could not load the source.') }
  }
  const canReview=ticket.status==='in_review' && (ticket.assignee_id===user.user || user.role==='admin')
  return <>
    {canReview && <article className="panel">
      <h2>Reply review</h2>
      <button disabled={busy||running} onClick={generate}>{running?'Searching policies…':id?'Request new draft':'Request draft'}</button>
      {data.jobs.find(j=>j.kind==='draft')?.state==='failed' && <p role="alert">Draft failed. Retry or write your own reply.</p>}
      {error && <p role="alert">{error}</p>}
      {draft && <>
          {draft.mode==='generated' && <p role="note">AI suggestion. Check every claim against the cited policy before approving.</p>}
          {draft.mode==='extractive_fallback' && <p role="note">Generator unavailable. This is a verbatim policy excerpt.</p>}
        <p><strong>{draft.mode.replaceAll('_',' ')} · {draft.state}</strong></p>
        <aside>{draft.model_name} · {new Date(draft.created_at).toLocaleString()}</aside>
        {draft.abstention_reason && <p>{draft.abstention_reason}</p>}
        {draft.sources.map(s=><div key={s.chunk_id} className="message">
          <h3>{s.title} · v{s.revision}</h3>
          <small>{s.active?'POLICY EXCERPT':'RETIRED'} · {s.heading}</small>
          <p>{s.excerpt}</p>
          <button className="light" onClick={()=>open(s.chunk_id)}>Open source</button>
        </div>)}
        {evidence && <dialog className="drawer" aria-label="Policy source" onClose={()=>inspect(undefined)}
          ref={node=>{ if(node && !node.open) node.showModal() }}>
          <div role="region" aria-label="Evidence">
          <strong>{evidence.title} · v{evidence.revision} · {evidence.active?'Current':'Retired'}</strong>
          <p>{evidence.heading}</p><p>{evidence.excerpt}</p>
          <aside>Characters {evidence.start_offset}–{evidence.end_offset}</aside>
          <form method="dialog"><button>Close source</button></form>
          </div>
        </dialog>}
      </>}
      <label><span><input type="checkbox" checked={manual} onChange={e=>{write(e.target.checked);reset()}}/> Write a manual reply</span></label>
      {(available || manual || reply) && <>
        <label>Reply<textarea aria-label="Reply" rows={6} value={reply} maxLength={8000} onChange={e=>{edit(e.target.value);reset()}}/></label>
        <label>Reason for rejection or manual reply<input value={reason} onChange={e=>{explain(e.target.value);reset()}}/></label>
        <label><span><input type="checkbox" checked={confirmed} onChange={e=>confirm(e.target.checked)}/> I reviewed the reply and supporting evidence</span></label>
        <button disabled={busy||running||!confirmed||!reply.trim()||(manual?!reason.trim():!available)}
          onClick={()=>decide(mode)}>Approve locally</button>
        {!manual && <button className="light" disabled={busy||!available||!reason.trim()} onClick={()=>decide('reject')}>Reject</button>}
      </>}
    </article>}
    {data.reviews.map(r=><article className="panel" key={r.created_at}>
      <h2>{r.decision.replaceAll('_',' ')}</h2><p>{r.final_text}</p><p>{r.reason}</p>
      <aside>{new Date(r.created_at).toLocaleString()} · {r.actor_id}</aside>
    </article>)}
  </>
}
