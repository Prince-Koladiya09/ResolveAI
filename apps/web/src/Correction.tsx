import { useState } from 'react'
import { api, type Identity } from './api'
import type { components } from './schema'

const labels = {
  intent:['billing','refund','delivery','account','technical','other'],
  priority:['low','medium','high','critical'],
  sentiment:['negative','neutral','positive']
}
export function Correction({ticket,user,refresh}:{ticket:components['schemas']['Ticket'],user:Identity,refresh:()=>void}) {
  const [task,choose] = useState<keyof typeof labels>('intent')
  const [result,report] = useState('')
  return <details>
    <summary>Correct a prediction</summary>
    <form onSubmit={async event=>{
      event.preventDefault()
      const fields = new FormData(event.currentTarget)
      try {
        const {response}=await api.POST('/api/v1/tickets/{ticket_id}/corrections',{
          params:{path:{ticket_id:ticket.id}},headers:{'X-CSRF-Token':user.csrf_token},
          body:{task,input_revision:ticket.message_revision,corrected_label:String(fields.get('label')),rationale:String(fields.get('reason'))}
        })
        if (!response.ok) throw Error()
        report('Correction recorded for review.')
        refresh()
      } catch { report('Could not save this correction.') }
    }}>
      <label>Prediction<select value={task} onChange={e=>choose(e.target.value as keyof typeof labels)}>
        {Object.keys(labels).map(value=><option key={value}>{value}</option>)}
      </select></label>
      <label>Correct label<select name="label">
        {labels[task].map(value=><option key={value}>{value}</option>)}
      </select></label>
      <label>Rationale<input required name="reason" maxLength={1000}/></label>
      <button>Record correction</button><p role="status">{result}</p>
    </form>
  </details>
}
