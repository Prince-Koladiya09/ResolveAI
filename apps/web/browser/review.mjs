import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'

loadEnvFile('../../.env')
const browser=await chromium.launch()
try {
  const page=await browser.newPage()
  page.setDefaultTimeout(15000)
  const button = name => page.getByRole('button',{name,exact:true})
  await page.goto('http://127.0.0.1:'+Number(process.env.DEMO_PORT || 5173))
  await page.getByLabel('Email address').fill('agent@resolveai.test')
  await page.getByLabel('Password').fill(process.env.DEMO_AGENT_PASSWORD)
  await button('Sign in').click()
  await button('+ New ticket').click()
  await page.getByLabel('Subject').fill('Review duplicate payment')
  await page.getByLabel('Customer message').fill('My card was charged twice. Both charges are posted.')
  await button('Create ticket').click()
  await button('Claim ticket').click()
  await button('Request draft').click()
  await button('Open source').first().click({timeout:165000})
  await page.getByRole('region',{name:'Evidence'}).getByText(/Card payments/).waitFor()
  await button('Close source').click()
  const approved='Please confirm whether the two posted amounts match.'
  await page.getByRole('textbox',{name:'Reply',exact:true}).fill(approved)
  if (await button('Approve locally').isEnabled()) throw Error('Unconfirmed approval')
  await page.getByLabel('I reviewed the reply and supporting evidence').check()
  await button('Approve locally').click()
  await page.getByText('Resolved',{exact:true}).waitFor()
  await page.reload()
  await page.getByText(approved,{exact:true}).waitFor()
  await button('Sign out').click()
  await page.getByLabel('Email address').waitFor()
  console.log('Confirmed edited approval with current evidence persisted')
} finally { await browser.close() }
