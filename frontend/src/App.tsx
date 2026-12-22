import { useEffect, useState } from 'react'

type HealthResponse = {
  status: string
  service: string
  phase: string
  environment: string
  timestamp: string
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  async function fetchHealth() {
    const response = await fetch(`${API_BASE_URL}/api/health`)
    if (!response.ok) {
      throw new Error(`HTTP ${response.status} ${response.statusText}`)
    }
    const data: HealthResponse = await response.json()
    return data
  }

  async function checkHealth() {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchHealth()
      setHealth(data)
    } catch (err) {
      setHealth(null)
      setError(err instanceof Error ? err.message : 'Unable to reach backend')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    fetchHealth()
      .then((data) => {
        if (active) {
          setHealth(data)
          setError(null)
        }
      })
      .catch((err) => {
        if (active) {
          setHealth(null)
          setError(err instanceof Error ? err.message : 'Unable to reach backend')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
      <section className="w-full max-w-xl rounded-2xl border border-slate-800 bg-slate-900/80 p-8 shadow-2xl">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-amber-400">
              Phase 1 Scaffold
            </p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-white">
              Twiggy Genie
            </h1>
          </div>
          <span
            className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-semibold ${
              loading
                ? 'bg-slate-800 text-slate-300'
                : health
                  ? 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30'
                  : 'bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/30'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                loading
                  ? 'bg-slate-400 animate-pulse'
                  : health
                    ? 'bg-emerald-400'
                    : 'bg-rose-400'
              }`}
            />
            {loading ? 'Checking…' : health ? 'Backend Healthy' : 'Backend Unreachable'}
          </span>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-slate-300">
          Minimal frontend health-check page confirming React, Vite, TypeScript,
          Tailwind CSS, and connectivity to the FastAPI backend. Ordering, MCP tools,
          and Genie chat will be implemented in later phases.
        </p>

        <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-sm">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-3">
            <span>GET {API_BASE_URL || '(vite proxy)'}/api/health</span>
            <button
              type="button"
              onClick={() => void checkHealth()}
              className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 font-medium text-slate-200 hover:bg-slate-700 transition-colors cursor-pointer"
            >
              Recheck
            </button>
          </div>

          {loading && <p className="text-slate-400">Contacting backend health endpoint…</p>}

          {error && (
            <p className="text-rose-300">
              Connection failed: <span className="font-mono">{error}</span>
            </p>
          )}

          {health && (
            <dl className="grid grid-cols-2 gap-y-2 gap-x-4 font-mono text-xs">
              <dt className="text-slate-400">status</dt>
              <dd className="text-emerald-300">{health.status}</dd>
              <dt className="text-slate-400">service</dt>
              <dd className="text-slate-200">{health.service}</dd>
              <dt className="text-slate-400">phase</dt>
              <dd className="text-slate-200">{health.phase}</dd>
              <dt className="text-slate-400">environment</dt>
              <dd className="text-slate-200">{health.environment}</dd>
              <dt className="text-slate-400">timestamp</dt>
              <dd className="text-slate-200 truncate" title={health.timestamp}>
                {health.timestamp}
              </dd>
            </dl>
          )}
        </div>

        <footer className="mt-6 text-xs text-slate-500">
          Frontend stack: React · Vite · TypeScript · Tailwind CSS
        </footer>
      </section>
    </main>
  )
}

export default App
