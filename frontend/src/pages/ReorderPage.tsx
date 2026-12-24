import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ReorderSuggestion } from '../types'

export function ReorderPage() {
  const [rows, setRows] = useState<ReorderSuggestion[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    api<ReorderSuggestion[]>('/api/forecast/reorder-suggestions')
      .then(setRows)
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Reorder suggestions</h2>
          <p>4-week moving average of outbound movements. Rough, but useful.</p>
        </div>
      </header>
      {error && <p className="error">{error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>WH</th>
              <th>Avail</th>
              <th>On order</th>
              <th>ROP</th>
              <th>Avg/wk</th>
              <th>Suggest</th>
              <th>Supplier</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.product_id}-${r.warehouse_id}`}>
                <td className="mono">{r.product_sku}</td>
                <td>{r.warehouse_code}</td>
                <td>{r.available}</td>
                <td>{r.on_order}</td>
                <td>{r.reorder_point}</td>
                <td>{r.avg_weekly_usage}</td>
                <td>
                  <strong>{r.suggested_qty}</strong>
                </td>
                <td>
                  {r.preferred_supplier_name || '—'}
                  {r.unit_price != null ? ` @ $${Number(r.unit_price).toFixed(2)}` : ''}
                </td>
              </tr>
            ))}
            {rows.length === 0 && !error && (
              <tr>
                <td colSpan={8}>Nothing below reorder cover right now.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
