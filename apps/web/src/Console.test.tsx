import { expect, it, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { Console } from './Console'

it('recovers from a failed readiness check on request', async () => {
  vi.stubGlobal('fetch', vi.fn()
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({ ok: true, json: async () => ({status:'ready'}) }))
  render(<Console />)
  await screen.findByText('Service unavailable')
  fireEvent.click(screen.getByText('Check again'))
  expect(await screen.findByText('Connected')).toBeTruthy()
  vi.unstubAllGlobals()
})
