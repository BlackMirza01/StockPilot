import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Supplier, SupplierTerm } from '../types'

export function SuppliersPage() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [terms, setTerms] = useState<SupplierTerm[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api<Supplier[]>('/api/suppliers'), api<SupplierTerm[]>('/api/supplier-terms')])
      .then(([s, t]) => {
        setSuppliers(s)
        setTerms(t)
      })
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>Suppliers</h2>
          <p>Vendor list and product price / lead-time / MOQ terms.</p>
        </div>
      </header>
      {error && <p className="error">{error}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Name</th>
              <th>Email</th>
              <th>Phone</th>
            </tr>
          </thead>
          <tbody>
            {suppliers.map((s) => (
              <tr key={s.id}>
                <td className="mono">{s.code}</td>
                <td>{s.name}</td>
                <td>{s.email}</td>
                <td>{s.phone}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3 className="subhead">Product terms</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>Supplier</th>
              <th>Price</th>
              <th>Lead days</th>
              <th>MOQ</th>
              <th>Preferred</th>
            </tr>
          </thead>
          <tbody>
            {terms.slice(0, 80).map((t) => (
              <tr key={t.id}>
                <td className="mono">{t.product_sku}</td>
                <td>{t.supplier_name}</td>
                <td>${Number(t.unit_price).toFixed(2)}</td>
                <td>{t.lead_time_days}</td>
                <td>{t.moq}</td>
                <td>{t.is_preferred ? 'yes' : ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
