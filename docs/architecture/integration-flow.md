# ERP integration data flow

```mermaid
sequenceDiagram
  autonumber
  participant U as Buyer (storefront)
  participant A as API (orders)
  participant DB as PostgreSQL
  participant W as Outbox worker
  participant E as ERP simulator
  U->>A: POST /cart/checkout (Idempotency-Key)
  A->>DB: BEGIN; reserve stock (atomic UPDATE); INSERT order; INSERT outbox row; COMMIT
  A-->>U: 201 order (erp_sync_status=pending)
  loop until delivered or dead-lettered
    W->>DB: claim due rows (FOR UPDATE SKIP LOCKED, lease)
    W->>E: POST /erp/v1/purchase-orders (Idempotency-Key forge:ORDER_NUMBER)
    alt 2xx
      E-->>W: erp_reference
      W->>DB: outbox=delivered, order=synced
    else 5xx / timeout / unavailable
      W->>DB: attempts+1, next_attempt = bounded exponential backoff + jitter (order=retrying)
    end
  end
  Note over W,DB: after max attempts the row is dead-lettered (order=failed); an operator can re-queue it
  E->>A: POST /integration/erp/events (HMAC-SHA256, event_id)
  A->>DB: INSERT inbound_events(event_id) – duplicates ignored; apply status transition
```

Uncertain completion (`timeout_after_commit`): the ERP committed the order but the response was lost. The retry reuses
the same idempotency key, so the ERP returns the original result instead of creating a second order.
