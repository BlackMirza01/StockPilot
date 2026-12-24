import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { Movement, Product, Warehouse } from '../types'

export function MovementsPage() {
  const [rows, setRows] = useState<Movement[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    product_id: '',
    warehouse_id: '',
    movement_type: 'receipt',
    quantity: '1',
    reference: '',
    notes: '',
  })

  async function load() {
    const data = await api<Movement[]>('/api/movements?limit=50')
    setRows(data)
  }

  useEffect(() => {
    Promise.all([
      api<Product[]>('/api/products'),
      api<Warehouse[]>('/api/warehouses'),
      api<Movement[]>('/api/movements?limit=50'),
    ])
      .then(([p, w, m]) => {
        setProducts(p)
        setWarehouses(w)
        setRows(m)
        if (p[0]) setForm((f) => ({ ...f, product_id: String(p[0].id) }))
        if (w[0]) setForm((f) => ({ ...f, warehouse_id: String(w[0].id) }))
      })
      .catch((e) => setError(e.message))
  }, [])

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/movements', {
        method: 'POST',
        idempotencyKey: crypto.randomUUID(),
        body: JSON.stringify({
          product_id: Number(form.product_id),
          warehouse_id: Number(form.warehouse_id),
          movement_type: form.movement_type,
          quantity: Number(form.quantity),
          reference: form.reference,
          notes: form.notes,
        }),
      })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Movements</h2>
          <p>Receipt / issue / adjustment. Negative stock gets a 409.</p>
        </div>
      </header>

      <form className="card-form" onSubmit={onSubmit}>
        <label>
          Product
          <select
            value={form.product_id}
            onChange={(e) => setForm({ ...form, product_id: e.target.value })}
            required
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.sku} — {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Warehouse
          <select
            value={form.warehouse_id}
            onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}
            required
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code}
              </option>
            ))}
          </select>
        </label>
        <label>
          Type
          <select
            value={form.movement_type}
            onChange={(e) => setForm({ ...form, movement_type: e.target.value })}
          >
            <option value="receipt">receipt</option>
            <option value="issue">issue</option>
            <option value="adjustment">adjustment (±)</option>
          </select>
        </label>
        <label>
          Qty
          <input
            type="number"
            value={form.quantity}
            onChange={(e) => setForm({ ...form, quantity: e.target.value })}
            required
          />
        </label>
        <label>
          Reference
          <input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} />
        </label>
        <button type="submit">Post movement</button>
      </form>
      {error && <p className="error">{error}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>Type</th>
              <th>SKU</th>
              <th>WH</th>
              <th>Qty</th>
              <th>Balance</th>
              <th>Ref</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.id}>
                <td>{new Date(m.created_at).toLocaleString()}</td>
                <td>{m.movement_type}</td>
                <td className="mono">{m.product_sku}</td>
                <td>{m.warehouse_code}</td>
                <td>{m.quantity}</td>
                <td>{m.balance_after}</td>
                <td>{m.reference}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
