import createClient from 'openapi-fetch'
import type { paths, components } from './schema'

export const api = createClient<paths>({ credentials: 'same-origin' })
export type Identity = components['schemas']['Identity']
