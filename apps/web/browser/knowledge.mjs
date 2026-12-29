import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'
loadEnvFile('../../.env')

const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(14000)
  const click = name => page.getByRole('button',{name,exact:true}).click()
  await page.goto('http://127.0.0.1:5173')
  await page.getByLabel('Email address').fill('admin@resolveai.test')
  await page.getByLabel('Password').fill(process.env.DEMO_ADMIN_PASSWORD)
  await click('Sign in')
  await click('Knowledge')
  await page.getByText('Upload policy revision').click()
  await page.getByLabel('Document slug').fill('demo-'+crypto.randomUUID())
  await page.getByLabel('Title',{exact:true}).fill('Browser test policy')
  await page.locator('input[type=file]').setInputFiles({
    name:'demo.md',mimeType:'text/markdown',buffer:Buffer.from('# Gift boxes\nGift boxes include a blank card.')
  })
  await click('Stage revision')
  await page.getByText('Gift boxes include a blank card.').waitFor()
  await click('Activate revision')
  await click('Retire revision')
  await page.getByText('REVISION 1 · RETIRED').waitFor()
  await click('Sign out')
  await page.getByLabel('Email address').waitFor()
  console.log('Admin upload, preview, activation and retirement passed')
} finally { await browser.close() }
