import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { Product, PurchaseOrder, Supplier, Warehouse } from '../types'

const NEXT: Record<string, string[]> = {
  draft: ['approved', 'cancelled'],
  approved: ['sent', 'cancelled'],
  sent: ['cancelled'],
  partially_received: ['closed', 'cancelled'],
  received: ['closed'],
}

export function PurchaseOrdersPage() {
  const [rows, setRows] = useState<PurchaseOrder[]>([])
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [selected, setSelected] = useState<PurchaseOrder | null>(null)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    supplier_id: '',
    warehouse_id: '',
    product_id: '',
    quantity_ordered: '10',
    unit_price: '1.00',
  })
  const [recvQty, setRecvQty] = useState('1')

  async function load() {
    const data = await api<PurchaseOrder[]>('/api/purchase-orders')
    setRows(data)
    if (selected) {
      const fresh = data.find((p) => p.id === selected.id) || null
      setSelected(fresh)
    }
  }

  useEffect(() => {
    Promise.all([
      api<PurchaseOrder[]>('/api/purchase-orders'),
      api<Supplier[]>('/api/suppliers'),
      api<Warehouse[]>('/api/warehouses'),
      api<Product[]>('/api/products'),
    ])
      .then(([po, s, w, p]) => {
        setRows(po)
        setSuppliers(s)
        setWarehouses(w)
        setProducts(p)
        setForm((f) => ({
          ...f,
          supplier_id: s[0] ? String(s[0].id) : '',
          warehouse_id: w[0] ? String(w[0].id) : '',
          product_id: p[0] ? String(p[0].id) : '',
          unit_price: p[0] ? String(p[0].unit_cost) : '1',
        }))
      })
      .catch((e) => setError(e.message))
  }, [])

  async function createPo(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/purchase-orders', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: Number(form.supplier_id),
          warehouse_id: Number(form.warehouse_id),
          lines: [
            {
              product_id: Number(form.product_id),
              quantity_ordered: Number(form.quantity_ordered),
              unit_price: form.unit_price,
            },
          ],
        }),
      })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  async function setStatus(poId: number, status: string) {
    setError('')
    try {
      await api(`/api/purchase-orders/${poId}/status`, {
        method: 'POST',
        body: JSON.stringify({ status }),
      })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'failed')
    }
  }

  async function receive(po: PurchaseOrder) {
    setError('')
    const line = po.lines[0]
    if (!line) return
    try {
      await api(`/api/purchase-orders/${po.id}/receive`, {
        method: 'POST',
        body: JSON.stringify({
          lines: [{ line_id: line.id, quantity: Number(recvQty) }],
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
          <h2>Purchase orders</h2>
          <p>draft → approved → sent → receive → closed</p>
        </div>
      </header>

      <form className="card-form" onSubmit={createPo}>
        <label>
          Supplier
          <select
            value={form.supplier_id}
            onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}
          >
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Warehouse
          <select
            value={form.warehouse_id}
            onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}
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
            onChange={(e) => {
              const p = products.find((x) => x.id === Number(e.target.value))
              setForm({
                ...form,
                product_id: e.target.value,
                unit_price: p ? String(p.unit_cost) : form.unit_price,
              })
            }}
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
            value={form.quantity_ordered}
            onChange={(e) => setForm({ ...form, quantity_ordered: e.target.value })}
          />
        </label>
        <label>
          Price
          <input
            value={form.unit_price}
            onChange={(e) => setForm({ ...form, unit_price: e.target.value })}
          />
        </label>
        <button type="submit">Create draft</button>
      </form>
      {error && <p className="error">{error}</p>}

      <div className="split">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>PO</th>
                <th>Supplier</th>
                <th>WH</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((po) => (
                <tr
                  key={po.id}
                  className={selected?.id === po.id ? 'selected' : ''}
                  onClick={() => setSelected(po)}
                >
                  <td className="mono">{po.po_number}</td>
                  <td>{po.supplier_name}</td>
                  <td>{po.warehouse_code}</td>
                  <td>
                    <span className={`pill ${po.status}`}>{po.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selected && (
          <div className="detail">
            <h3>{selected.po_number}</h3>
            <p>
              {selected.supplier_name} → {selected.warehouse_code}
            </p>
            <ul>
              {selected.lines.map((l) => (
                <li key={l.id}>
                  {l.product_sku}: {l.quantity_received}/{l.quantity_ordered} @ ${l.unit_price}
                </li>
              ))}
            </ul>
            <div className="toolbar">
              {(NEXT[selected.status] || []).map((st) => (
                <button key={st} type="button" className="btn small" onClick={() => void setStatus(selected.id, st)}>
                  Mark {st}
                </button>
              ))}
            </div>
            {['sent', 'partially_received'].includes(selected.status) && (
              <div className="toolbar" style={{ marginTop: '0.75rem' }}>
                <input
                  type="number"
                  min={1}
                  value={recvQty}
                  onChange={(e) => setRecvQty(e.target.value)}
                  style={{ width: '5rem' }}
                />
                <button type="button" onClick={() => void receive(selected)}>
                  Receive qty
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
