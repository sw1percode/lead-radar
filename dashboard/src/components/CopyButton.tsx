import { useEffect, useState } from 'react'

type CopyState = 'idle' | 'copied' | 'failed'

const labels: Record<CopyState, string> = { idle: 'Copy', copied: 'Copied', failed: 'Copy failed' }

export function CopyButton({ text }: { text: string }) {
  const [state, setState] = useState<CopyState>('idle')

  useEffect(() => {
    if (state === 'idle') return
    const timer = setTimeout(() => setState('idle'), 2000)
    return () => clearTimeout(timer)
  }, [state])

  const copy = async () => {
    try {
      // navigator.clipboard is undefined outside a secure context, which lands here too.
      await navigator.clipboard.writeText(text)
      setState('copied')
    } catch {
      setState('failed')
    }
  }

  return (
    <button type="button" className="button" onClick={copy} aria-live="polite">
      {labels[state]}
    </button>
  )
}
