import { useEffect, useState, type FormEvent } from 'react'
import { api, type Identity } from './api'
import type { components, operations } from './schema'
import { TicketView } from './TicketView'

type Filters = NonNullable<operations['inbox_api_v1_tickets_get']['parameters']['query']>
const choices = {
  status: ['open','in_review','escalated','resolved'],
  intent: ['billing','refund','delivery','technical','account','other'],
  priority: ['low','medium','high','critical']
}
export const label = (s: string) => s.replace('_',' ').replace(/^./, c => c.toUpperCase())
export const time = (s: string) => new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})

function Composer({user,close}: {user: Identity, close: () => void}) {
  const [key, setKey] = useState(() => crypto.randomUUID())
  const [busy, pending] = useState(false)
  const [error, fail] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    pending(true)
    fail(false)
    try {
      const {data} = await api.POST('/api/v1/tickets', {
        params: {header: {'Idempotency-Key': key}},
        headers: {'X-CSRF-Token':user.csrf_token},
        body: {subject:String(form.get('subject')), message:String(form.get('message'))}
      })
      if (!data) throw Error()
      location.hash = data.ticket.id
      close()
    } catch { fail(true) } finally { pending(false) }
  }
  return <form className="panel compose" onSubmit={submit} onChange={() => setKey(crypto.randomUUID())}>
    <h2>New ticket</h2>
    <label>Subject<input name="subject" required maxLength={160}/></label>
    <label>Customer message<textarea name="message" required rows={5} maxLength={8000}/></label>
    {error && <p role="alert">Could not save. Check the fields and retry.</p>}
    <div><button disabled={busy}>Create ticket</button>
    <button type="button" className="light" onClick={close}>Cancel</button></div>
  </form>
}

export function Inbox({user}: {user: Identity}) {
  const [id, navigate] = useState(location.hash.slice(1))
  const [filters, filter] = useState<Filters>({})
  const [page, show] = useState<components['schemas']['Page']>()
  const [failed, fail] = useState(false)
  const [creating, create] = useState(false)
  useEffect(() => {
    const sync = () => navigate(location.hash.slice(1))
    window.addEventListener('hashchange',sync)
    return () => window.removeEventListener('hashchange',sync)
  },[])
  useEffect(() => {
    if (id) return
    const controller = new AbortController()
    show(undefined)
    fail(false)
    const timer = setTimeout(async () => {
      try {
        const {data} = await api.GET('/api/v1/tickets',{params:{query:filters},signal:controller.signal})
        if (!data) throw Error()
        if (!controller.signal.aborted) show(data)
      } catch { if (!controller.signal.aborted) fail(true) }
    },180)
    return () => { clearTimeout(timer); controller.abort() }
  },[id,filters])
  if (id) return <TicketView key={id} user={user} id={id}/>
  return <main className="workspace">
    <div className="bar"><h1>Inbox</h1><button onClick={() => create(true)}>+ New ticket</button></div>
    {creating && <Composer user={user} close={() => create(false)}/>}
    <div className="filters">
      <input aria-label="Search tickets" placeholder="Search tickets" value={filters.q ?? ''}
        onChange={e => filter({...filters,q:e.target.value,cursor:undefined})}/>
      {(Object.keys(choices) as (keyof typeof choices)[]).map(key =>
        <select key={key} aria-label={label(key)} value={filters[key] ?? ''}
          onChange={e => filter({...filters,[key]:e.target.value || undefined,cursor:undefined})}>
          <option value="">{label(key)}</option>
          {choices[key].map(option => <option key={option} value={option}>{label(option)}</option>)}
        </select>)}
      <select aria-label="Assignee" value={filters.assignee ?? ''}
        onChange={e => filter({...filters,assignee:e.target.value || undefined,cursor:undefined})}>
        <option value="">All agents</option><option value={user.user}>Assigned to me</option>
      </select>
    </div>
    <div className="panel queue">
      {failed ? <p role="alert">Could not load tickets. <button onClick={() => filter({...filters})}>Retry</button></p>
      : !page ? <p role="status">Loading tickets…</p>
      : !page.items.length ? <p>No tickets match this view.</p>
      : page.items.map(t => <a className="entry" href={'#'+t.id} key={t.id}>
        <div><strong>{t.subject_redacted}</strong><aside>{time(t.created_at)} · {t.assignee_id === user.user ? 'You' : t.assignee_id ? 'Assigned' : 'Unassigned'}</aside></div>
        <span className={t.status}>{label(t.status)}</span>
      </a>)}
    </div>
    {filters.cursor && <button onClick={() => filter({...filters,cursor:undefined})}>Newest</button>}
    {page?.next_cursor && <button onClick={() => filter({...filters,cursor:page.next_cursor})}>Older tickets</button>}
  </main>
}
