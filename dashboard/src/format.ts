import type { Source } from './api/types'

const usdWhole = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})
const usdCents = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
})
const integer = new Intl.NumberFormat('en-US')
const dateTime = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})
const regions = new Intl.DisplayNames(['en'], { type: 'region' })

const sourceLabels: Record<Source, string> = {
  dou: 'DOU',
  jobtech: 'JobTech',
  work_ua: 'work.ua',
  robota_ua: 'robota.ua',
}

export const formatUsd = (value: number) => usdWhole.format(value)
export const formatCost = (value: number) => usdCents.format(value)
export const formatCount = (value: number) => integer.format(value)
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso))
export const sourceLabel = (source: Source) => sourceLabels[source]

export function countryName(code: string): string {
  try {
    return regions.of(code) ?? code
  } catch {
    return code
  }
}

export function formatDuration(startIso: string, endIso: string): string {
  const seconds = Math.max(0, Math.round((Date.parse(endIso) - Date.parse(startIso)) / 1000))
  const minutes = Math.floor(seconds / 60)
  return minutes ? `${minutes}m ${seconds % 60}s` : `${seconds}s`
}

/** `info@acme.se` → `i***@acme.se`. Phones and form URLs are company contacts and stay as they are. */
export function maskContact(contact: string): string {
  const at = contact.indexOf('@')
  if (at < 1 || contact.includes('://')) return contact
  return `${contact[0]}***${contact.slice(at)}`
}
