workspace "ForgeCommerce" "B2B industrial procurement demo platform (synthetic data)" {
  model {
    buyer = person "Buyer"
    approver = person "Approver"
    cadmin = person "Company Administrator"
    operator = person "Platform Operator"
    erp = softwareSystem "ERP (simulated)" "Separate fault-injecting service" "External"
    forge = softwareSystem "ForgeCommerce" "Procurement platform" {
      storefront = container "Storefront" "Customer portal" "Next.js"
      admin = container "Admin Console" "Operator console" "Next.js"
      api = container "API" "Modular monolith" "FastAPI" {
        identity = component "identity"
        catalog = component "catalog"
        pricing = component "pricing"
        inventory = component "inventory"
        orders = component "orders"
        quotes = component "quotes"
        integration = component "integration (outbox)"
        audit = component "audit"
      }
      db = container "PostgreSQL" "Business data, outbox, audit" "PostgreSQL 16" "Database"
    }
    buyer -> storefront "Uses"
    approver -> storefront "Uses"
    cadmin -> storefront "Uses"
    operator -> admin "Uses"
    storefront -> api "JSON/HTTPS"
    admin -> api "JSON/HTTPS"
    api -> db "SQL"
    api -> erp "Orders, stock sync"
    erp -> api "Signed status events"
    catalog -> inventory
    pricing -> catalog
    orders -> pricing
    orders -> inventory
    quotes -> orders
    integration -> orders
  }
  views {
    systemContext forge { include * autolayout lr }
    container forge { include * autolayout lr }
    component api { include * autolayout lr }
    theme default
  }
}
