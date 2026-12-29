import { it, expect, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { Desk } from './Desk'

vi.mock('./api', () => ({api: {
  GET: async () => ({}),
  POST: async () => ({error: 'internal error details'})
}}))

it('keeps authentication failures generic', async () => {
  render(<Desk />)
  const button = await screen.findByRole('button', {name:'Sign in'})
  fireEvent.change(screen.getByLabelText('Email address'), {target:{value:'agent@resolveai.test'}})
  fireEvent.change(screen.getByLabelText('Password'), {target:{value:'example'}})
  fireEvent.click(button)
  expect((await screen.findByRole('alert')).textContent).toBe('Sign-in failed. Check your details and try again.')
})
