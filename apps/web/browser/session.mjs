import { chromium } from 'playwright'
import { loadEnvFile } from 'node:process'

loadEnvFile('../../.env')
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(10000)
  await page.goto('http://127.0.0.1:5173')
  for (const role of ['agent', 'admin']) {
    const email = role + '@resolveai.test'
    await page.getByLabel('Email address').fill(email)
    await page.getByLabel('Password').fill(process.env['DEMO_' + role.toUpperCase() + '_PASSWORD'])
    await page.getByRole('button', { name: 'Sign in' }).click()
    await page.getByText(email, {exact:false}).first().waitFor()
    await page.reload()
    await page.getByText(email, {exact:false}).first().waitFor()
    await page.getByRole('button', { name: 'Sign out' }).click()
    await page.getByLabel('Email address').waitFor()
    await page.reload()
    await page.getByRole('button', { name: 'Sign in' }).waitFor()
    console.log(role, 'session lifecycle passed')
  }
} finally {
  await browser.close()
}
