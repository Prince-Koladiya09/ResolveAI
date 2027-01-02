import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'
import assert from 'node:assert/strict'

loadEnvFile('../../.env')
const origin = 'http://127.0.0.1:'+Number(process.env.DEMO_PORT || 5173)
const browser=await chromium.launch()
const button=(p,name)=>p.getByRole('button',{name,exact:true})
const click=(p,name)=>button(p,name).click()
async function login(role='agent') {
  const page=await browser.newPage()
  page.setDefaultTimeout(30000)
  await page.goto(origin)
  await page.getByLabel('Email address').fill(role+'@resolveai.test')
  await page.getByLabel('Password').fill(process.env['DEMO_'+role.toUpperCase()+'_PASSWORD'])
  await click(page,'Sign in')
  return page
}
async function start(message) {
  const p=await login()
  await click(p,'+ New ticket')
  await p.getByLabel('Subject').fill('Synthetic acceptance case')
  await p.getByLabel('Customer message').fill(message)
  await click(p,'Create ticket')
  await click(p,'Claim ticket')
  await click(p,'Request draft')
  return p
}

async function unsupported(){
  const p=await start('Do you offer a lifetime guarantee?')
  await p.getByText(/abstained$/).waitFor({timeout:165000})
  assert.equal(await p.getByLabel('Reply',{exact:true}).count(),0)
  await p.getByLabel('Escalation reason').fill('No warranty policy available')
  await click(p,'Escalate')
  await button(p,'Resume review').waitFor()
  await p.reload()
  await button(p,'Resume review').waitFor()
  console.log('A2 abstention and escalation persisted')
}

async function revision(){
  const admin=await login('admin')
  const slug='cobalt-'+crypto.randomUUID()
  await click(admin,'Knowledge')
  await admin.getByText('Upload policy revision').click()
  async function publish(term){
    await admin.getByLabel('Document slug').fill(slug)
    await admin.getByLabel('Title',{exact:true}).fill('Cobalt returns')
    const text='Cobalt parcels qualify for returns within '+term+' days.'
    await admin.locator('input[type=file]').setInputFiles({
      name:'returns.md',mimeType:'text/markdown',buffer:Buffer.from('# Cobalt parcels\n'+text)
    })
    await click(admin,'Stage revision')
    await admin.getByText(text,{exact:true}).waitFor()
    await click(admin,'Activate revision')
    await button(admin,'Retire revision').waitFor()
  }
  await publish('seven')
  try {
    const p=await start('Cobalt parcels qualify for returns within how many days?')
    await p.getByText(/seven days/).first().waitFor({timeout:165000})
    await publish('ten')
    await p.getByLabel('I reviewed the reply and supporting evidence').check()
    const receipt=p.waitForResponse(r=>r.url().endsWith('/reviews'))
    await click(p,'Approve locally')
    assert.equal((await receipt).status(),409)
    await p.reload()
    await button(p,'Open source').first().click()
    await p.getByRole('region',{name:'Evidence'}).getByText(/Retired/).waitFor()
    await click(p,'Close source')
    await click(p,'Request new draft')
    await p.getByText(/ten days/).first().waitFor({timeout:165000})
    await p.reload()
    await p.getByText(/ten days/).first().waitFor()
    assert.equal(await p.getByText(/seven days/).count(),0)
    console.log('A3 stale approval blocked, history readable, new evidence persisted')
  } finally {
    await click(admin,'Retire revision')
    await admin.getByText(/REVISION .*RETIRED/).waitFor()
  }
}

const billing='My card was charged twice. Both charges are posted.'
const confirm=p=>p.getByLabel('I reviewed the reply and supporting evidence').check()
async function outage(){
  const p=await start(billing)
  await p.getByText(/Generator unavailable/).waitFor({timeout:165000})
  await button(p,'Open source').first().click()
  await p.getByRole('region',{name:'Evidence'}).getByText(/Card payments/).waitFor()
  await click(p,'Close source')
  await p.getByLabel('Write a manual reply').check()
  await p.getByLabel('Reply',{exact:true}).fill('Please confirm the amounts on both posted charges.')
  const reason='Verified manually during the outage'
  await p.getByLabel('Reason for rejection or manual reply').fill(reason)
  await confirm(p)
  await click(p,'Approve locally')
  await p.getByText('Resolved',{exact:true}).waitFor()
  await p.reload()
  await p.getByText(reason,{exact:true}).waitFor()
  console.log('A4 lexical evidence and manual resolution persisted')
}

async function conflict(){
  const p=await start(billing)
  await button(p,'Open source').first().waitFor({timeout:165000})
  const other=await login('admin')
  await button(other,'+ New ticket').waitFor()
  await other.goto(p.url())
  await other.getByLabel('Reason for rejection or manual reply').fill('Needs additional review')
  await confirm(p)
  const receipt=page=>page.waitForResponse(r=>r.url().endsWith('/reviews'))
  const accepted=receipt(p)
  await click(p,'Approve locally')
  const response=await accepted
  assert.equal(response.status(),201)
  const rejected=receipt(other)
  await click(other,'Reject')
  assert.equal((await rejected).status(),409)
  const replay=await p.request.fetch(response.request())
  assert.equal(replay.status(),201)
  assert.deepEqual(await replay.json(),await response.json())
  await p.reload()
  await p.getByText('Resolved',{exact:true}).waitFor()
  const detail=await p.request.get(origin+'/api/v1/tickets/'+new URL(p.url()).hash.slice(1))
  assert.equal((await detail.json()).reviews.length,1)
  console.log('A5 conflicting reviewer blocked, replay returned original receipt')
}
try {
  if(process.env.EXPECT_OUTAGE==='true') await outage()
  else { await unsupported(); await revision(); await conflict() }
} finally { await browser.close() }
