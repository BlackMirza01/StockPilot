import { useEffect, useState, type FormEvent } from 'react'
import { api, getToken } from '../api'
import type { Product, Warehouse } from '../types'

export function ProductsPage() {
  const [products, setProducts] = useState<Product[]>([])
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    sku: '',
    name: '',
    unit: 'ea',
    unit_cost: '0',
    reorder_point: '0',
  })

  async function load() {
    const [p, w] = await Promise.all([
      api<Product[]>('/api/products'),
      api<Warehouse[]>('/api/warehouses'),
    ])
    setProducts(p)
    setWarehouses(w)
  }

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [])

  async function onCreate(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/products', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          unit_cost: form.unit_cost,
          reorder_point: Number(form.reorder_point),
        }),
      })
      setForm({ sku: '', name: '', unit: 'ea', unit_cost: '0', reorder_point: '0' })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  async function onCsv(file: File | null) {
    if (!file) return
    setError('')
    const body = new FormData()
    body.append('file', file)
    const headers: HeadersInit = {}
    const token = getToken()
    if (token) headers.Authorization = `Bearer ${token}`
    const res = await fetch('/api/products/import/csv', { method: 'POST', headers, body })
    if (!res.ok) {
      setError(await res.text())
      return
    }
    await load()
  }

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Products & warehouses</h2>
          <p>SKU master + warehouse list. CSV headers: sku,name,unit,unit_cost,reorder_point</p>
        </div>
        <label className="btn ghost file-btn">
          Import CSV
          <input
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(e) => void onCsv(e.target.files?.[0] || null)}
          />
        </label>
      </header>

      <form className="card-form" onSubmit={onCreate}>
        <label>
          SKU
          <input required value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} />
        </label>
        <label>
          Name
          <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Unit
          <input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} />
        </label>
        <label>
          Cost
          <input value={form.unit_cost} onChange={(e) => setForm({ ...form, unit_cost: e.target.value })} />
        </label>
        <label>
          ROP
          <input
            type="number"
            value={form.reorder_point}
            onChange={(e) => setForm({ ...form, reorder_point: e.target.value })}
          />
        </label>
        <button type="submit">Add product</button>
      </form>
      {error && <p className="error">{error}</p>}

      <div className="split">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>SKU</th>
                <th>Name</th>
                <th>Unit</th>
                <th>Cost</th>
                <th>ROP</th>
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.sku}</td>
                  <td>{p.name}</td>
                  <td>{p.unit}</td>
                  <td>${Number(p.unit_cost).toFixed(2)}</td>
                  <td>{p.reorder_point}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="detail">
          <h3>Warehouses</h3>
          <ul>
            {warehouses.map((w) => (
              <li key={w.id}>
                <strong className="mono">{w.code}</strong> — {w.name}
                <div className="muted">{w.location}</div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
