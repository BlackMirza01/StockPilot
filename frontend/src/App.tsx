import { useMemo, useState, type FormEvent } from 'react'
import { api, getSession, setSession, type Session } from './api'
import { MovementsPage } from './pages/MovementsPage'
import { ProductsPage } from './pages/ProductsPage'
import { PurchaseOrdersPage } from './pages/PurchaseOrdersPage'
import { ReorderPage } from './pages/ReorderPage'
import { StockPage } from './pages/StockPage'
import { SuppliersPage } from './pages/SuppliersPage'
import { TransfersPage } from './pages/TransfersPage'

type Page =
  | 'stock'
  | 'movements'
  | 'transfers'
  | 'pos'
  | 'suppliers'
  | 'products'
  | 'reorder'

const NAV: { id: Page; label: string }[] = [
  { id: 'stock', label: 'Stock' },
  { id: 'movements', label: 'Movements' },
  { id: 'transfers', label: 'Transfers' },
  { id: 'pos', label: 'POs' },
  { id: 'suppliers', label: 'Suppliers' },
  { id: 'products', label: 'Products' },
  { id: 'reorder', label: 'Reorder' },
]

function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const [email, setEmail] = useState('admin@stockpilot.local')
  const [password, setPassword] = useState('password123')
  const [error, setError] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      const session = await api<Session>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      setSession(session)
      onLogin(session)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'login failed')
    }
  }

  return (
    <div className="login-shell">
      <form className="login-card" onSubmit={submit}>
        <p className="brand">StockPilot</p>
        <h1>Sign in</h1>
        <p className="muted">Multi-warehouse inventory & purchasing</p>
        <label>
          Email
          <input value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button type="submit">Enter</button>
      </form>
    </div>
  )
}

export default function App() {
  const [session, setSessionState] = useState<Session | null>(() => getSession())
  const [page, setPage] = useState<Page>('stock')

  const body = useMemo(() => {
    switch (page) {
      case 'stock':
        return <StockPage />
      case 'movements':
        return <MovementsPage />
      case 'transfers':
        return <TransfersPage />
      case 'pos':
        return <PurchaseOrdersPage />
      case 'suppliers':
        return <SuppliersPage />
      case 'products':
        return <ProductsPage />
      case 'reorder':
        return <ReorderPage />
    }
  }, [page])

  if (!session) {
    return <Login onLogin={setSessionState} />
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <p className="brand">StockPilot</p>
          <p className="muted tiny">
            {session.full_name} · {session.role}
          </p>
        </div>
        <nav>
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={page === item.id ? 'nav-item active' : 'nav-item'}
              onClick={() => setPage(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <button
          type="button"
          className="nav-item logout"
          onClick={() => {
            setSession(null)
            setSessionState(null)
          }}
        >
          Sign out
        </button>
      </aside>
      <main>{body}</main>
    </div>
  )
}
