import { useEffect, useState } from 'react'

export function Console() {
  const [attempt, retry] = useState(0)
  const [state, setState] = useState('Checking connection…')
  useEffect(() => {
    const request = new AbortController()
    const timeout = setTimeout(() => request.abort(), 6000)
    let active = true
    setState('Checking connection…')
    fetch('/health/ready', { signal: request.signal, cache: 'no-store' })
      .then(async response => {
        if (!response.ok || (await response.json()).status !== 'ready') throw Error()
        if (active) setState('Connected')
      })
      .catch(() => { if (active) setState('Service unavailable') })
      .finally(() => clearTimeout(timeout))
    return () => {
      active = false
      clearTimeout(timeout)
      request.abort()
    }
  }, [attempt])
  return <main>
    <header><b>R</b> ResolveAI</header>
    <section>
      <small>SUPPORT DESK</small>
      <h1>System status</h1>
      <div className="row">API and database <strong role="status">{state}</strong></div>
      <button onClick={() => retry(attempt + 1)}>Check again</button>
    </section>
  </main>
}
