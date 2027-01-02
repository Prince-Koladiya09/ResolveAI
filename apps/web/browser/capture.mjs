import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'
import { mkdir } from 'node:fs/promises'

loadEnvFile('../../.env')
const directory='../../docs/demo'
await mkdir(directory,{recursive:true})
const browser=await chromium.launch()
try {
  const p=await browser.newPage({viewport:{width:1440,height:980},deviceScaleFactor:1})
  p.setDefaultTimeout(30000)
  const click=name=>p.getByRole('button',{name,exact:true}).click()
  await p.goto('http://127.0.0.1:5173')
  await p.getByLabel('Email address').fill('agent@resolveai.test')
  await p.getByLabel('Password').fill(process.env.DEMO_AGENT_PASSWORD)
  await click('Sign in')
  await click('+ New ticket')
  await p.getByLabel('Subject').fill('Duplicate card payment')
  await p.getByLabel('Customer message').fill('My card was charged twice. Both charges are posted.')
  await click('Create ticket')
  await click('Claim ticket')
  await click('Request draft')
  await p.getByText(/AI suggestion/).waitFor({timeout:180000})
  await p.screenshot({path:directory+'/review.png',fullPage:true})
  await p.getByRole('button',{name:'Open source'}).first().click()
  await p.getByRole('region',{name:'Evidence'}).getByText(/Card payments/).waitFor()
  const message=await p.getByText('My card was charged twice. Both charges are posted.',{exact:true}).boundingBox()
  if (!message || message.y<0 || message.y+message.height>980) throw Error('Request scrolled out of view')
  await p.screenshot({path:directory+'/evidence.png'})
  await click('Close source')
  await click('Sign out')
  await p.getByLabel('Email address').waitFor()
  console.log('Synthetic generated draft and evidence captured, pending human decision')
} finally {await browser.close()}
