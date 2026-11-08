import { useEffect, useState } from 'react'
import { getHealth } from '../api/client'

// @feature F6.1  Home - displays backend health and system status
// @tests   frontend/tests/Home.test.jsx
// @demo    npm run dev
export function Home() {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let mounted = true
    getHealth()
      .then((data) => {
        if (mounted) {
          setHealth(data)
          setLoading(false)
        }
      })
      .catch((err) => {
        if (mounted) {
          setError(err.message)
          setLoading(false)
        }
      })
    return () => {
      mounted = false
    }
  }, [])

  return (
    <main className="min-h-screen bg-slate-50 text-slate-800 flex flex-col items-center justify-center p-6">
      <div className="max-w-md w-full bg-white rounded-lg shadow-md border border-slate-200 p-6">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 mb-2">
          Jurideazor
        </h1>
        <p className="text-sm text-slate-600 mb-6">
          Answer engine for Algerian labour law
        </p>

        <section className="rounded-md border border-slate-200 bg-slate-50 p-4">
          <h2 className="text-sm font-semibold uppercase text-slate-500 tracking-wider mb-3">
            Backend Health
          </h2>

          {loading && (
            <p className="text-sm text-slate-500">Checking backend status...</p>
          )}

          {error && (
            <div className="text-sm text-red-600">
              <p className="font-medium">Connection Error</p>
              <p className="text-xs text-red-500 mt-1">{error}</p>
            </div>
          )}

          {health && (
            <dl className="grid grid-cols-2 gap-2 text-sm">
              <dt className="text-slate-500">Status:</dt>
              <dd className="font-semibold text-emerald-600">{health.status}</dd>

              <dt className="text-slate-500">Version:</dt>
              <dd className="text-slate-700">{health.version}</dd>

              <dt className="text-slate-500">Database:</dt>
              <dd className="text-slate-700">
                {health.db_exists ? 'Available' : 'Not initialized'}
              </dd>
            </dl>
          )}
        </section>
      </div>
    </main>
  )
}

export default Home
