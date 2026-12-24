export type Warehouse = {
  id: number
  code: string
  name: string
  location: string
  is_active: boolean
}

export type Product = {
  id: number
  sku: string
  name: string
  unit: string
  unit_cost: string
  reorder_point: number
  is_active: boolean
}

export type StockRow = {
  id: number
  product_id: number
  warehouse_id: number
  on_hand: number
  reserved: number
  available: number
  on_order: number
  value: string
  product_sku: string | null
  product_name: string | null
  warehouse_code: string | null
  unit_cost: string | null
}

export type Movement = {
  id: number
  product_id: number
  warehouse_id: number
  movement_type: string
  quantity: number
  balance_after: number
  reference: string
  notes: string
  created_at: string
  product_sku: string | null
  warehouse_code: string | null
}

export type Transfer = {
  id: number
  from_warehouse_id: number
  to_warehouse_id: number
  status: string
  notes: string
  created_at: string
  completed_at: string | null
  from_warehouse_code: string | null
  to_warehouse_code: string | null
  lines: { id: number; product_id: number; quantity: number; product_sku: string | null }[]
}

export type Supplier = {
  id: number
  code: string
  name: string
  email: string
  phone: string
  is_active: boolean
}

export type SupplierTerm = {
  id: number
  product_id: number
  supplier_id: number
  unit_price: string
  lead_time_days: number
  moq: number
  is_preferred: boolean
  product_sku: string | null
  supplier_name: string | null
}

export type PurchaseOrder = {
  id: number
  po_number: string
  supplier_id: number
  warehouse_id: number
  status: string
  notes: string
  created_at: string
  supplier_name: string | null
  warehouse_code: string | null
  lines: {
    id: number
    product_id: number
    quantity_ordered: number
    quantity_received: number
    unit_price: string
    product_sku: string | null
  }[]
}

export type ReorderSuggestion = {
  product_id: number
  product_sku: string
  product_name: string
  warehouse_id: number
  warehouse_code: string
  on_hand: number
  available: number
  on_order: number
  reorder_point: number
  avg_weekly_usage: number
  suggested_qty: number
  preferred_supplier_name: string | null
  unit_price: string | null
}
