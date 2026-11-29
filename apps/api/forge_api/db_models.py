"""Imports every model so Alembic / metadata see the whole schema."""
from forge_api.modules.audit.models import AuditLog  # noqa: F401
from forge_api.modules.catalog.models import Category, Product  # noqa: F401
from forge_api.modules.identity.models import Company, User  # noqa: F401
from forge_api.modules.inventory.models import InventoryAdjustment, InventoryItem, Reservation  # noqa: F401
from forge_api.modules.orders.models import CartItem, Order, OrderEvent, OrderLine  # noqa: F401
from forge_api.modules.pricing.models import PriceContract, PriceTier  # noqa: F401
from forge_api.modules.quotes.models import Quote, QuoteEvent, QuoteLine  # noqa: F401
from forge_api.platform.outbox import ErpSyncAttempt, InboundEvent, IntegrationState, OutboxEvent  # noqa: F401
