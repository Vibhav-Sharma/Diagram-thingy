import { useEffect, useState } from 'react'
import { getHealth } from '../services/api.js'

/**
 * BackendStatus — shows backend health and version
 */
export default function BackendStatus() {
  const [status, setStatus] = useState({ up: false, version: '', services: {} })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let mounted = true

    const check = async () => {
      try {
        const res = await getHealth()
        if (!mounted) return
        setStatus({ up: res?.status === 'ok', version: res?.version || '', services: res?.services || {} })
      } catch (e) {
        if (!mounted) return
        setStatus({ up: false, version: '', services: {} })
      } finally {
        if (mounted) setLoading(false)
      }
    }

    check()
    const id = setInterval(check, 10000)
    return () => {
      mounted = false
      clearInterval(id)
    }
  }, [])

  const color = status.up ? 'var(--accent-green)' : 'var(--accent-red)'

  return (
    <div className="flex items-center gap-2">
      <span
        className="inline-block w-2 h-2 rounded-full"
        style={{ background: color }}
      />
      <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
        {loading ? 'Checking backend...' : (status.up ? `Backend OK ${status.version ? `(${status.version})` : ''}` : 'Backend offline')}
      </span>
    </div>
  )
}
