import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'

loadEnvFile('../../.env')
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  const click = name => page.getByRole('button',{name,exact:true}).click()
  await page.goto('http://127.0.0.1:5173')
  await page.getByLabel('Email address').fill('admin@resolveai.test')
  await page.getByLabel('Password').fill(process.env.DEMO_ADMIN_PASSWORD)
  await click('Sign in')
  await click('Evaluation')
  await page.getByRole('heading',{name:'Local reviews'}).waitFor()
  await click('priority · rules-v1')
  await page.getByText('Comparison unavailable').waitFor()
  if (process.env.EXPECT_TRAINED==='true') {
    await page.getByRole('button',{name:'intent · LogisticRegression'}).first().click()
    await page.getByText('Rows · 4031').waitFor()
    await page.getByText('Errors and confusion matrix').first().click()
    await page.getByText(/"confusion"/).first().waitFor()
  }
  await click('Sign out')
  await page.getByLabel('Email address').waitFor()
  console.log('Admin comparison and missing-metric display passed')
} finally { await browser.close() }
