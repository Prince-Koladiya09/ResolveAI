import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'

loadEnvFile('../../.env')
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(12000)
  const button = name => page.getByRole('button',{name,exact:true}).click()
  await page.goto('http://127.0.0.1:5173')
  await page.getByLabel('Email address').fill('agent@resolveai.test')
  await page.getByLabel('Password').fill(process.env.DEMO_AGENT_PASSWORD)
  await button('Sign in')
  // Exercise subject redaction explicitly. Keep the unique search key alphabetic.
  const key = crypto.randomUUID().slice(0,8).replace(/\d/g, d => 'ghijklmnop'[Number(d)])
  const subject = 'Order inquiry ' + key
  await button('+ New ticket')
  await page.getByLabel('Subject').fill(subject + ' 15104619')
  await page.getByLabel('Customer message').fill('Where is my order? Notify test@example.org')
  await button('Create ticket')
  await page.getByRole('heading',{name:subject + ' [phone]',exact:true}).waitFor()
  await page.reload()
  await page.getByText('Where is my order? Notify [email]',{exact:true}).waitFor()
  await page.getByText(/^(Analysis · unavailable|Intent · [a-z]+)$/).waitFor()
  await page.getByText('Priority · medium',{exact:true}).waitFor()
  await page.getByText('Escalation likelihood · Unavailable').waitFor()
  await page.getByText('Priority follows service rules. No calibrated escalation model is active.').waitFor()
  await button('Claim ticket')
  await page.getByText('In review',{exact:true}).waitFor()
  await page.getByLabel('New customer message').fill('The tracking link expired.')
  await button('Add message')
  await page.getByText('The tracking link expired.',{exact:true}).waitFor()
  await page.getByRole('link',{name:'← Inbox'}).click()
  await page.getByLabel('Search tickets').fill(subject)
  await page.getByRole('link',{name:new RegExp(subject)}).click()
  await page.reload()
  await page.getByText('The tracking link expired.',{exact:true}).waitFor()
  await button('Sign out')
  await page.getByLabel('Email address').waitFor()
  console.log('Ticket creation, redaction, analysis, claim, message and refresh passed')
} finally {
  await browser.close()
}
