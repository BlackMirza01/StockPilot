import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { Product, Transfer, Warehouse } from '../types'

export function TransfersPage() {
  const [rows, setRows] = useState<Transfer[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    from_warehouse_id: '',
    to_warehouse_id: '',
    product_id: '',
    quantity: '1',
  })

  async function load() {
    setRows(await api<Transfer[]>('/api/transfers'))
  }

  useEffect(() => {
    Promise.all([
      api<Product[]>('/api/products'),
      api<Warehouse[]>('/api/warehouses'),
      api<Transfer[]>('/api/transfers'),
    ])
      .then(([p, w, t]) => {
        setProducts(p)
        setWarehouses(w)
        setRows(t)
        if (p[0]) setForm((f) => ({ ...f, product_id: String(p[0].id) }))
        if (w[0] && w[1]) {
          setForm((f) => ({
            ...f,
            from_warehouse_id: String(w[0].id),
            to_warehouse_id: String(w[1].id),
          }))
        }
      })
      .catch((e) => setError(e.message))
  }, [])

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/transfers', {
        method: 'POST',
        body: JSON.stringify({
          from_warehouse_id: Number(form.from_warehouse_id),
          to_warehouse_id: Number(form.to_warehouse_id),
          lines: [{ product_id: Number(form.product_id), quantity: Number(form.quantity) }],
        }),
      })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  async function confirm(id: number) {
    setError('')
    try {
      await api(`/api/transfers/${id}/confirm`, { method: 'POST' })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Transfers</h2>
          <p>Out → in-transit → confirm in at destination.</p>
        </div>
      </header>

      <form className="card-form" onSubmit={onSubmit}>
        <label>
          From
          <select
            value={form.from_warehouse_id}
            onChange={(e) => setForm({ ...form, from_warehouse_id: e.target.value })}
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code}
              </option>
            ))}
          </select>
        </label>
        <label>
          To
          <select
            value={form.to_warehouse_id}
            onChange={(e) => setForm({ ...form, to_warehouse_id: e.target.value })}
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code}
              </option>
            ))}
          </select>
        </label>
        <label>
          Product
          <select
            value={form.product_id}
            onChange={(e) => setForm({ ...form, product_id: e.target.value })}
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.sku}
              </option>
            ))}
          </select>
        </label>
        <label>
          Qty
          <input
            type="number"
            min={1}
            value={form.quantity}
            onChange={(e) => setForm({ ...form, quantity: e.target.value })}
          />
        </label>
        <button type="submit">Start transfer</button>
      </form>
      {error && <p className="error">{error}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>From</th>
              <th>To</th>
              <th>Status</th>
              <th>Lines</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td>{t.id}</td>
                <td>{t.from_warehouse_code}</td>
                <td>{t.to_warehouse_code}</td>
                <td>
                  <span className={`pill ${t.status}`}>{t.status}</span>
                </td>
                <td>
                  {t.lines.map((l) => `${l.product_sku}×${l.quantity}`).join(', ')}
                </td>
                <td>
                  {t.status === 'in_transit' && (
                    <button type="button" className="btn small" onClick={() => void confirm(t.id)}>
                      Confirm in
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
