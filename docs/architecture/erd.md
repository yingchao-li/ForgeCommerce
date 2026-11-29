# Entity-relationship diagram

Generated from the SQLAlchemy metadata (21 tables, 27 foreign keys) – not hand-drawn.
Regenerate with the snippet in `docs/architecture/README.md`.

```mermaid
erDiagram
  audit_log {
    CHAR id PK
    CHAR company_id FK
    CHAR actor_id
    VARCHAR actor_label
    VARCHAR action
    VARCHAR entity_type
    VARCHAR entity_id
    JSONB detail
    DATETIME created_at
  }
  cart_items {
    CHAR user_id PK
    CHAR product_id PK
    INTEGER quantity
  }
  categories {
    CHAR id PK
    CHAR parent_id FK
    VARCHAR name
    VARCHAR slug
    INTEGER sort_order
  }
  companies {
    CHAR id PK
    VARCHAR name
    VARCHAR slug
    VARCHAR country
    VARCHAR currency
    BOOLEAN is_operator
    BOOLEAN is_active
    DATETIME created_at
  }
  erp_sync_attempts {
    CHAR id PK
    CHAR outbox_id FK
    INTEGER attempt_no
    VARCHAR outcome
    INTEGER http_status
    TEXT error
    INTEGER duration_ms
    DATETIME created_at
  }
  inbound_events {
    VARCHAR event_id PK
    VARCHAR event_type
    VARCHAR outcome
    DATETIME received_at
  }
  integration_state {
    VARCHAR key PK
    VARCHAR value
  }
  inventory_adjustments {
    CHAR id PK
    CHAR product_id FK
    INTEGER delta
    VARCHAR reason
    VARCHAR source
    VARCHAR external_id
    CHAR created_by
    DATETIME created_at
  }
  inventory_items {
    CHAR product_id PK
    INTEGER on_hand
    INTEGER reserved
    INTEGER reorder_level
    DATETIME updated_at
  }
  order_events {
    CHAR id PK
    CHAR order_id FK
    VARCHAR event_type
    VARCHAR detail
    DATETIME created_at
  }
  order_lines {
    CHAR id PK
    CHAR order_id FK
    CHAR product_id FK
    INTEGER position
    VARCHAR sku
    VARCHAR name
    INTEGER quantity
    NUMERIC unit_price
    NUMERIC line_total
    VARCHAR price_source
  }
  orders {
    CHAR id PK
    VARCHAR number
    CHAR company_id FK
    CHAR placed_by FK
    CHAR quote_id
    VARCHAR status
    VARCHAR erp_sync_status
    VARCHAR erp_reference
    VARCHAR po_reference
    VARCHAR currency
    NUMERIC total
    JSONB shipping_address
    VARCHAR idempotency_key
    DATETIME created_at
  }
  outbox_events {
    CHAR id PK
    VARCHAR aggregate_type
    CHAR aggregate_id
    CHAR company_id
    VARCHAR event_type
    JSONB payload
    VARCHAR dedupe_key
    VARCHAR status
    INTEGER attempts
    DATETIME next_attempt_at
    DATETIME locked_until
    TEXT last_error
    DATETIME created_at
    DATETIME delivered_at
  }
  price_contracts {
    CHAR id PK
    CHAR company_id FK
    VARCHAR name
    VARCHAR status
    DATE valid_from
    DATE valid_to
    DATETIME created_at
  }
  price_tiers {
    CHAR id PK
    CHAR product_id FK
    CHAR contract_id FK
    INTEGER min_qty
    NUMERIC unit_price
  }
  products {
    CHAR id PK
    VARCHAR sku
    VARCHAR name
    VARCHAR brand
    TEXT description
    CHAR category_id FK
    NUMERIC base_price
    VARCHAR currency
    VARCHAR unit
    INTEGER lead_time_days
    JSONB specs
    VARCHAR image_key
    BOOLEAN is_active
    DATETIME created_at
  }
  quote_events {
    CHAR id PK
    CHAR quote_id FK
    CHAR actor_id FK
    VARCHAR from_status
    VARCHAR to_status
    TEXT comment
    DATETIME created_at
  }
  quote_lines {
    CHAR id PK
    CHAR quote_id FK
    CHAR product_id FK
    INTEGER position
    INTEGER quantity
    NUMERIC unit_price
    NUMERIC line_total
    VARCHAR price_source
  }
  quotes {
    CHAR id PK
    VARCHAR number
    CHAR company_id FK
    CHAR created_by FK
    VARCHAR status
    VARCHAR title
    TEXT note
    VARCHAR currency
    NUMERIC total
    TEXT rejection_reason
    DATETIME valid_until
    DATETIME submitted_at
    CHAR decided_by FK
    DATETIME decided_at
    CHAR order_id
    DATETIME created_at
  }
  reservations {
    CHAR id PK
    CHAR product_id FK
    CHAR company_id FK
    CHAR user_id FK
    CHAR order_id
    INTEGER quantity
    VARCHAR status
    DATETIME expires_at
    VARCHAR idempotency_key
    DATETIME created_at
    DATETIME updated_at
  }
  users {
    CHAR id PK
    CHAR company_id FK
    VARCHAR email
    VARCHAR full_name
    VARCHAR role
    VARCHAR password_hash
    BOOLEAN is_active
    BOOLEAN is_demo
    VARCHAR job_title
    DATETIME created_at
    DATETIME last_login_at
  }
  companies ||--o{ audit_log : "company_id"
  categories ||--o{ categories : "parent_id"
  categories ||--o{ products : "category_id"
  companies ||--o{ users : "company_id"
  products ||--o{ inventory_items : "product_id"
  products ||--o{ reservations : "product_id"
  companies ||--o{ reservations : "company_id"
  users ||--o{ reservations : "user_id"
  products ||--o{ inventory_adjustments : "product_id"
  users ||--o{ cart_items : "user_id"
  products ||--o{ cart_items : "product_id"
  companies ||--o{ orders : "company_id"
  users ||--o{ orders : "placed_by"
  orders ||--o{ order_lines : "order_id"
  products ||--o{ order_lines : "product_id"
  orders ||--o{ order_events : "order_id"
  companies ||--o{ price_contracts : "company_id"
  products ||--o{ price_tiers : "product_id"
  price_contracts ||--o{ price_tiers : "contract_id"
  companies ||--o{ quotes : "company_id"
  users ||--o{ quotes : "created_by"
  users ||--o{ quotes : "decided_by"
  quotes ||--o{ quote_lines : "quote_id"
  products ||--o{ quote_lines : "product_id"
  quotes ||--o{ quote_events : "quote_id"
  users ||--o{ quote_events : "actor_id"
  outbox_events ||--o{ erp_sync_attempts : "outbox_id"
```
