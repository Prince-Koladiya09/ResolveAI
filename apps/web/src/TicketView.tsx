import { useEffect, useState } from 'react'
import { api, type Identity } from './api'
import type { components } from './schema'
import { label, time } from './Inbox'
import { Review } from './Review'
import { Correction } from './Correction'

type Action = components['schemas']['Transition']['action']
export function TicketView({user,id}:{user:Identity,id:string}) {
  const [data, show] = useState<components['schemas']['Detail']>()
  const [error, fail] = useState('')
  const [revision, reload] = useState(0)
  const [busy, pending] = useState(false)
  const [key, newKey] = useState(() => crypto.randomUUID())
  const [message, edit] = useState('')
  const [reason, explain] = useState('')
  const path = {ticket_id:id}
  const headers = {'X-CSRF-Token':user.csrf_token}
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    let delay = 2000
    async function read() {
      try {
        const {data} = await api.GET('/api/v1/tickets/{ticket_id}', {
          params:{path:{ticket_id:id}}, signal:controller.signal
        })
        if (!data) throw Error()
        if (controller.signal.aborted) return
        show(data)
        if (data.jobs.some(j => ['queued','running'].includes(j.state))) {
          timer = setTimeout(read,delay)
          delay = Math.min(delay*2,10000)
        }
      } catch { if (!controller.signal.aborted) fail('Cannot load this ticket.') }
    }
    read()
    return () => { clearTimeout(timer); controller.abort() }
  },[id,revision])
  async function change(action:Action|'message') {
    if (!data) return
    const expected_version = data.ticket.version
    pending(true)
    fail('')
    try {
      const {response} = action === 'message'
        ? await api.POST('/api/v1/tickets/{ticket_id}/messages', {
            params:{path,header:{'Idempotency-Key':key}},headers,body:{message,expected_version}
          })
        : await api.PATCH('/api/v1/tickets/{ticket_id}', {
            params:{path},headers,body:{action,expected_version,reason}
          })
      if (response.status === 409) return fail('This ticket changed. Reload to review the latest version.')
      if (response.status === 403) return fail('This action requires permission.')
      if (!response.ok) throw Error()
      if (action === 'message') { edit(''); newKey(crypto.randomUUID()) }
      if (action === 'escalate') explain('')
      reload(n => n+1)
    } catch { fail('Could not save. Check your connection and retry.') }
    finally { pending(false) }
  }
  const status = data?.ticket.status
  const job = data?.jobs.find(j => j.kind === 'analyze')
  return <main className="workspace">
    <a href="#">← Inbox</a>
    {error && <p role="alert">{error} <button onClick={() => { fail(''); reload(n => n+1) }}>Reload</button></p>}
    {!data && !error && <p>Loading…</p>}
    {data && <>
      <div className="bar"><h1>{data.ticket.subject_redacted}</h1><span className={status}>{label(data.ticket.status)}</span></div>
      <div className="columns">
        <article className="panel conversation">
          <h2>Conversation</h2>
          {data.messages.map(m => <div className="message" key={m.id}>
            <aside>{label(m.author_kind)} · {time(m.created_at)}</aside>
            <p>{m.body_redacted}</p>
          </div>)}
          <label>New customer message<textarea rows={4} maxLength={8000} value={message}
            onChange={e => { edit(e.target.value); newKey(crypto.randomUUID()) }}/></label>
          <button disabled={busy || !message.trim()} onClick={() => change('message')}>Add message</button>
        </article>
        <div>
          <article className="panel"><h2>Analysis</h2>
            <div role="status">
              {job && job.state !== 'succeeded' ? 'Analysis ' + job.state :
                data.predictions.map(p => <div key={p.task}><strong>{label(p.task)} · {p.label}</strong>
                  {p.corrected_label && <p>Agent correction · <strong>{p.corrected_label}</strong></p>}
                  <p>{p.reasons_json.join(' · ')}</p><aside>{p.model_name} · {p.run_id.slice(0,8)} · {time(p.created_at)}</aside></div>)}
            </div>
            <p>Escalation likelihood · {data.escalation_probability == null ? 'Unavailable' : (data.escalation_probability*100).toFixed(1)+'%'}</p>
            {data.escalation_probability == null && <aside>Priority follows service rules. No calibrated escalation model is active.</aside>}
            {status==='in_review' && <Correction ticket={data.ticket} user={user} refresh={()=>reload(n=>n+1)}/>}
          </article>
          <Review data={data} user={user} refresh={()=>reload(n=>n+1)}/>
          <article className="panel"><h2>Ticket actions</h2>
            {status === 'open' && <button disabled={busy} onClick={() => change('claim')}>Claim ticket</button>}
            {status === 'escalated' && <button disabled={busy} onClick={() => change('resume')}>Resume review</button>}
            {(status === 'open' || status === 'in_review') && <>
              <label>Escalation reason<input value={reason} maxLength={1000} onChange={e => explain(e.target.value)}/></label>
              <button className="light" disabled={busy || !reason.trim()} onClick={() => change('escalate')}>Escalate</button>
            </>}
          </article>
        </div>
      </div>
    </>}
  </main>
}
