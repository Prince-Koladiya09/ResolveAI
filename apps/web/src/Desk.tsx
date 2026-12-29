import { useEffect, useState, type FormEvent } from 'react'
import { api, type Identity } from './api'
import { Inbox } from './Inbox'
import { Knowledge } from './Knowledge'
import { Evaluation } from './Evaluation'

export function Desk() {
  const [user, setUser] = useState<Identity>()
  const [knowledge, setKnowledge] = useState(false)
  const [evaluation, setEvaluation] = useState(false)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api.GET('/api/v1/me').then(({data}) => {
      if (active) setUser(data)
    }).catch(() => setError('Service unavailable. Try again.'))
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [])

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const { data } = await api.POST('/api/v1/sessions', {
        body: { email: String(form.get('email')), password: String(form.get('password')) }
      })
      if (!data) throw Error()
      setUser(data)
    } catch {
      setError('Sign-in failed. Check your details and try again.')
    } finally { setBusy(false) }
  }

  async function signOut() {
    if (!user) return
    setBusy(true)
    setError('')
    try {
      const { response } = await api.DELETE('/api/v1/sessions/current', {
        headers: { 'X-CSRF-Token': user.csrf_token }
      })
      if (!response.ok && response.status !== 401) throw Error()
      setUser(undefined)
      setKnowledge(false)
      setEvaluation(false)
      location.hash = ''
    } catch {
      setError('Could not sign out. Retry before leaving this device.')
    } finally { setBusy(false) }
  }

  return <>
    <header><b>R</b> ResolveAI
      {user && <button className="exit" disabled={busy} onClick={signOut}>Sign out</button>}
    </header>
    {error && <p className="error" role="alert">{error}</p>}
    {user ? <>
      <p className="identity">{user.email} · {user.role}</p>
      {user.role === 'admin' && <nav className="identity">
        <button onClick={() => {setEvaluation(false);setKnowledge(!knowledge)}}>{knowledge ? 'Back to tickets' : 'Knowledge'}</button>
        <button onClick={() => {setKnowledge(false);setEvaluation(!evaluation)}}>{evaluation ? 'Back to tickets' : 'Evaluation'}</button>
      </nav>}
      {evaluation && user.role === 'admin' ? <Evaluation/> : knowledge && user.role === 'admin' ? <Knowledge user={user}/> : <Inbox user={user} />}
    </> : <main className="login">
      <section>
        <small>SUPPORT DESK</small>
        <h1>Sign in</h1>
        <form onSubmit={signIn}>
          <label>Email address<input type="email" name="email" required autoComplete="username" /></label>
          <label>Password<input type="password" name="password" required autoComplete="current-password" /></label>
          <button disabled={busy}>{busy ? 'Please wait…' : 'Sign in'}</button>
        </form>
      </section>
    </main>}
  </>
}
