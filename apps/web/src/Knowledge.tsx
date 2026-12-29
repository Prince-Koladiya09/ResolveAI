import { useState, useEffect, type FormEvent } from 'react'
import { api, type Identity } from './api'
import type { components } from './schema'

type Schema = components['schemas']
export function Knowledge({user}: {user:Identity}) {
  const [list,show] = useState<Schema['Documents']>()
  const [cursor,turn] = useState<string>()
  const [rid,select] = useState('')
  const [page,flip] = useState(1)
  const [version,preview] = useState<Schema['Preview']>()
  const [error,fail] = useState('')
  const [reload,refresh] = useState(0)
  const [busy,pending] = useState(false)
  const [key,newKey] = useState(() => crypto.randomUUID())
  const headers = {'X-CSRF-Token':user.csrf_token}

  function open(id:string) {
    flip(1)
    preview(undefined)
    select(id)
    refresh(n=>n+1)
  }
  useEffect(() => {
    const controller = new AbortController()
    const {signal} = controller
    let timer:ReturnType<typeof setTimeout>
    async function read() {
      try {
        const {data} = await api.GET('/api/v1/documents',{params:{query:{cursor}},signal})
        if (!data) throw Error()
        if (!signal.aborted) show(data)
        if (!rid) return
        const result = await api.GET('/api/v1/revisions/{rid}',{params:{path:{rid},query:{page}},signal})
        if (!result.data) throw Error()
        if (signal.aborted) return
        preview(result.data)
        if (result.data.state === 'staged' && result.data.job_state !== 'failed')
          timer = setTimeout(read,2000)
      } catch { if (!signal.aborted) fail('Could not load the knowledge base.') }
    }
    read()
    return () => { controller.abort(); clearTimeout(timer) }
  },[cursor,rid,page,reload])

  async function upload(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    pending(true)
    fail('')
    try {
      const result = await api.POST('/api/v1/documents',{
        params:{header:{'Idempotency-Key':key}},headers,
        body:{slug:String(fields.get('slug')),title:String(fields.get('title')),file:(fields.get('file') as File).name},
        bodySerializer:() => fields
      })
      if (!result.data) throw Error()
      form.reset()
      newKey(crypto.randomUUID())
      turn(undefined)
      open(result.data.revision_id)
    } catch { fail('Upload failed. Check the slug, matching title, file format and 2 MiB limit.') }
    finally { pending(false) }
  }
  async function change(action:Schema['Action']['action']) {
    pending(true)
    fail('')
    try {
      const {response} = await api.POST('/api/v1/revisions/{rid}/actions',{
        params:{path:{rid}},headers,body:{action}
      })
      if (!response.ok) throw Error()
      open(rid)
    } catch { fail('Action failed. Reload and verify the index state.') }
    finally { pending(false) }
  }
  return <main className="workspace">
    <div className="bar"><h1>Knowledge</h1></div>
    {error && <p role="alert">{error} <button onClick={() => { fail(''); refresh(n=>n+1) }}>Reload</button></p>}
    <details className="panel"><summary>Upload policy revision</summary>
      <form onSubmit={upload} onChange={() => newKey(crypto.randomUUID())}>
        <label>Document slug<input name="slug" pattern="[a-z0-9\-]+" required maxLength={80}/></label>
        <label>Title<input name="title" required maxLength={160}/></label>
        <label>UTF-8 text or Markdown · 2 MiB maximum<input type="file" name="file" accept=".txt,.md,.markdown" required/></label>
        <button disabled={busy}>Stage revision</button>
      </form>
    </details>
    <div className="columns">
      <div className="panel">
        {!list ? 'Loading policies…' : !list.items.length ? 'No policies yet.' :
          list.items.map(doc => <div className="message" key={doc.id}>
            <strong>{doc.title}</strong><aside>{doc.slug}</aside>
            {doc.revisions.map(r => <button style={{margin:'8px 6px 0 0'}} className={rid===r.id?'':'light'} key={r.id}
              onClick={() => open(r.id)}>v{r.number} · {r.state}</button>)}
          </div>)}
        {cursor && <button onClick={() => turn(undefined)}>First page</button>}
        {list?.next_cursor && <button onClick={() => turn(list.next_cursor!)}>Next page</button>}
      </div>
      <article className="panel">
        {!version ? rid ? 'Loading revision…' : 'Select a revision to inspect its passages.' : <>
          <small>REVISION {version.number} · {version.state.toUpperCase()}</small>
          <h2>{version.title}</h2>
          {version.error_code && <p role="alert">Indexing failed · {version.error_code}</p>}
          {version.state==='indexed' && <button disabled={busy} onClick={() => change('activate')}>Activate revision</button>}
          {version.state==='active' && <button disabled={busy} onClick={() => change('retire')}>Retire revision</button>}
          {version.job_state==='failed' && <button disabled={busy} onClick={() => change('retry')}>Retry indexing</button>}
          {version.chunks.map(c => <div key={c.start_offset}>
            <h3>{c.heading}</h3><p>{c.text}</p><aside>Characters {c.start_offset}–{c.end_offset}</aside>
          </div>)}
          {page>1 && <button onClick={() => flip(page-1)}>Previous</button>}
          {version.more && <button onClick={() => flip(page+1)}>Next</button>}
        </>}
      </article>
    </div>
  </main>
}
