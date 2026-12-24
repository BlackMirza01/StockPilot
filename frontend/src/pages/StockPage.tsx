import { useEffect, useState } from 'react'
import { api, getToken } from '../api'
import type { StockRow, Warehouse } from '../types'

export function StockPage() {
  const [rows, setRows] = useState<StockRow[]>([])
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [warehouseId, setWarehouseId] = useState('')
  const [q, setQ] = useState('')
  const [error, setError] = useState('')

  async function load() {
    try {
      const params = new URLSearchParams()
      if (warehouseId) params.set('warehouse_id', warehouseId)
      if (q) params.set('q', q)
      const qs = params.toString()
      const data = await api<StockRow[]>(`/api/stock${qs ? `?${qs}` : ''}`)
      setRows(data)
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'failed to load')
    }
  }

  useEffect(() => {
    api<Warehouse[]>('/api/warehouses').then(setWarehouses).catch(() => {})
  }, [])

  useEffect(() => {
    void load()
  }, [warehouseId])

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Stock levels</h2>
          <p>Cached balances — ledger is the source of truth.</p>
        </div>
        <div className="toolbar">
          <select value={warehouseId} onChange={(e) => setWarehouseId(e.target.value)}>
            <option value="">All warehouses</option>
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code}
              </option>
            ))}
          </select>
          <input
            placeholder="Search SKU / name"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && void load()}
          />
          <button type="button" onClick={() => void load()}>
            Refresh
          </button>
          <button
            type="button"
            className="btn ghost"
            onClick={() => {
              void (async () => {
                const qs = warehouseId ? `?warehouse_id=${warehouseId}` : ''
                const res = await fetch(`/api/stock/export.csv${qs}`, {
                  headers: { Authorization: `Bearer ${getToken()}` },
                })
                if (!res.ok) {
                  setError('export failed')
                  return
                }
                const blob = await res.blob()
                const url = URL.createObjectURL(blob)
                const a = document.createElement('a')
                a.href = url
                a.download = 'stock_levels.csv'
                a.click()
                URL.revokeObjectURL(url)
              })()
            }}
          >
            Export CSV
          </button>
        </div>
      </header>
      {error && <p className="error">{error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>Product</th>
              <th>WH</th>
              <th>On hand</th>
              <th>Reserved</th>
              <th>Available</th>
              <th>On order</th>
              <th>Value</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.product_sku}</td>
                <td>{r.product_name}</td>
                <td>{r.warehouse_code}</td>
                <td>{r.on_hand}</td>
                <td>{r.reserved}</td>
                <td>{r.available}</td>
                <td>{r.on_order}</td>
                <td>${Number(r.value).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
