"""Deterministic synthetic demo data. All companies, people and products are fictional.

    python -m forge_api.seed            # seed an empty database
    python -m forge_api.seed --reset    # wipe all business data and re-seed (demo mode only)
"""
from __future__ import annotations

import random
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

import forge_api.db_models  # noqa: F401
from forge_api.core.config import get_settings
from forge_api.core.db import Base, get_sessionmaker
from forge_api.core.money import q
from forge_api.core.security import hash_password
from forge_api.core.types import utcnow
from forge_api.modules.catalog.models import Category, Product
from forge_api.modules.identity.models import Company, Role, User
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.orders import service as orders
from forge_api.modules.orders.models import ErpSyncStatus, OrderStatus
from forge_api.modules.pricing.models import PriceContract, PriceTier
from forge_api.modules.quotes import service as quotes
from forge_api.platform.outbox import OutboxEvent, OutboxStatus

# (parent, [(sub, slug)]) -- generic industrial taxonomy
TAXONOMY = [
    ("Drives & Motion", "drives-motion", [("Frequency Converters", "frequency-converters"), ("Servo Motors", "servo-motors"), ("Gearboxes", "gearboxes")]),
    ("Automation & Control", "automation-control", [("PLC Controllers", "plc-controllers"), ("I/O Modules", "io-modules"), ("HMI Panels", "hmi-panels")]),
    ("Power Supplies", "power-supplies", [("DIN-Rail Power Supplies", "din-rail-power"), ("Buffer & UPS Modules", "ups-modules")]),
    ("Sensors & Detection", "sensors-detection", [("Inductive Sensors", "inductive-sensors"), ("Photoelectric Sensors", "photoelectric-sensors"), ("Pressure Transmitters", "pressure-transmitters")]),
    ("Circuit Protection & Switching", "protection-switching", [("Miniature Circuit Breakers", "mcbs"), ("Contactors", "contactors"), ("Interface Relays", "relays")]),
    ("Industrial Networking", "industrial-networking", [("Managed Switches", "managed-switches"), ("Gateways & Routers", "gateways-routers")]),
    ("Enclosures & Cabling", "enclosures-cabling", [("Control Cabinets", "control-cabinets"), ("Industrial Cables", "industrial-cables")]),
]

BRANDS = {"drives": "Kestrel Drives", "control": "Norland Automation", "power": "Aurex Power", "sensor": "Brightline Sensors",
          "protect": "Voltara Electric", "network": "Tessel Networks", "enclosure": "Ferrum Industrial"}


def _p(sku: str, name: str, cat: str, price: float, brand: str, image: str, specs: dict, desc: str, lead: int = 3) -> dict:
    return dict(sku=sku, name=name, cat=cat, price=Decimal(str(price)), brand=brand, image=image, specs=specs, desc=desc, lead=lead)


def catalogue() -> list[dict]:
    out: list[dict] = []
    for kw, price in [(0.75, 189), (1.5, 245), (2.2, 312), (4, 468), (7.5, 689), (11, 912), (15, 1190), (22, 1595)]:
        out.append(_p(f"KD-FC-{int(kw * 100):04d}", f"Frequency Converter {kw} kW 400 V", "frequency-converters", price, BRANDS["drives"], "drive",
                      {"Rated power": f"{kw} kW", "Supply voltage": "3 AC 380-480 V", "Output frequency": "0-400 Hz", "Protection": "IP20", "Fieldbus": "Modbus RTU / Ethernet"},
                      "Compact vector frequency converter for pumps, fans and conveyors with integrated EMC filter and safe torque off.", 5))
    for nm, price in [(0.5, 640), (1.3, 780), (2.4, 990), (4.8, 1380), (8, 1890), (12, 2460)]:
        out.append(_p(f"KD-SM-{int(nm * 10):03d}", f"Servo Motor {nm} Nm 3000 rpm", "servo-motors", price, BRANDS["drives"], "motor",
                      {"Rated torque": f"{nm} Nm", "Rated speed": "3000 rpm", "Encoder": "Absolute 20-bit", "Protection": "IP65", "Brake": "Optional"},
                      "Low-inertia synchronous servo motor with absolute multi-turn encoder for precise positioning axes.", 8))
    for ratio, price in [(5, 410), (10, 445), (20, 498), (50, 560)]:
        out.append(_p(f"KD-GB-{ratio:03d}", f"Planetary Gearbox 1:{ratio}", "gearboxes", price, BRANDS["drives"], "gear",
                      {"Ratio": f"1:{ratio}", "Backlash": "< 8 arcmin", "Efficiency": "97 %", "Protection": "IP65"},
                      "Low-backlash planetary gearbox for servo applications, lifetime lubricated.", 6))
    for name, io, mem, price in [("Compact", "14 DI / 10 DO", "150 KB", 389), ("Standard", "32 DI / 32 DO", "1 MB", 1290), ("Advanced", "64 DI / 64 DO", "4 MB", 2890), ("Safety", "24 DI / 16 DO", "2 MB", 3490)]:
        out.append(_p(f"NA-PLC-{name[:3].upper()}", f"{name} PLC Controller CPU", "plc-controllers", price, BRANDS["control"], "plc",
                      {"Onboard I/O": io, "Work memory": mem, "Interfaces": "2x Ethernet, 1x RS485", "Supply": "24 V DC", "Programming": "IEC 61131-3"},
                      "Modular logic controller with integrated web server, OPC UA server and motion control functions.", 4))
    for name, ch, price in [("Digital Input 16 x 24 V DC", "16 DI", 118), ("Digital Output 16 x 24 V DC 0.5 A", "16 DO", 132), ("Analog Input 8 x 0-10 V / 4-20 mA", "8 AI", 214),
                            ("Analog Output 4 x 0-10 V / 4-20 mA", "4 AO", 226), ("Temperature Input 8 x RTD/TC", "8 TI", 268), ("Relay Output 8 x 230 V AC", "8 RO", 189)]:
        out.append(_p(f"NA-IO-{ch.replace(' ', '')}", f"I/O Module {name}", "io-modules", price, BRANDS["control"], "io",
                      {"Channels": ch, "Bus": "Backplane", "Diagnostics": "Channel-level", "Mounting": "DIN rail"},
                      "Hot-swappable remote I/O module with channel diagnostics.", 3))
    for size, price in [("4.3", 349), ("7", 612), ("10.1", 898), ("15.6", 1480)]:
        out.append(_p(f"NA-HMI-{size.replace('.', '')}", f'HMI Touch Panel {size}"', "hmi-panels", price, BRANDS["control"], "hmi",
                      {"Display": f'{size}" TFT', "Resolution": {"4.3": "480x272", "7": "800x480", "10.1": "1280x800", "15.6": "1920x1080"}[size], "Interfaces": "Ethernet, USB", "Front protection": "IP65"},
                      "Capacitive touch operator panel with recipe management and alarm logging.", 4))
    for amp, price in [(2.5, 58), (5, 79), (10, 126), (20, 214), (40, 389)]:
        out.append(_p(f"AP-PSU-24-{int(amp * 10):03d}", f"Power Supply 24 V DC {amp} A", "din-rail-power", price, BRANDS["power"], "psu",
                      {"Output": f"24 V DC / {amp} A", "Input": "1/3 AC 100-240/400-500 V", "Efficiency": "94 %", "Mounting": "DIN rail"},
                      "Primary-switched DIN-rail power supply with power boost and wide-range input.", 2))
    for amp, price in [(10, 420), (20, 695)]:
        out.append(_p(f"AP-UPS-{amp:02d}", f"Buffer Module 24 V DC {amp} A", "ups-modules", price, BRANDS["power"], "ups",
                      {"Output": f"24 V DC / {amp} A", "Buffer time": "up to 5 min", "Type": "Capacitor buffer"},
                      "Maintenance-free buffer module bridging short mains interruptions.", 5))
    for size, rng, price in [("M12", "4 mm", 22.5), ("M18", "8 mm", 27.9), ("M30", "15 mm", 41.5), ("M12 flush", "2 mm", 24.9), ("M18 long", "12 mm", 33.8)]:
        out.append(_p(f"BS-IND-{size.split()[0]}-{rng.split()[0]}", f"Inductive Sensor {size} {rng} PNP", "inductive-sensors", price, BRANDS["sensor"], "sensor",
                      {"Thread": size.split()[0], "Sensing range": rng, "Output": "PNP NO", "Protection": "IP67"},
                      "Cylindrical inductive proximity sensor with M12 connector.", 2))
    for kind, rng, price in [("Diffuse", "300 mm", 38), ("Retro-reflective", "5 m", 46), ("Through-beam (pair)", "20 m", 79), ("Laser diffuse", "600 mm", 112)]:
        out.append(_p(f"BS-PHO-{kind.split()[0][:3].upper()}-{rng.split()[0]}", f"Photoelectric Sensor {kind} {rng}", "photoelectric-sensors", price, BRANDS["sensor"], "photo",
                      {"Principle": kind, "Range": rng, "Output": "PNP/NPN switchable", "Protection": "IP67"},
                      "Compact photoelectric sensor with teach-in and visible LED.", 3))
    for bar, price in [(6, 168), (16, 172), (40, 184), (100, 205)]:
        out.append(_p(f"BS-PT-{bar:03d}", f"Pressure Transmitter 0-{bar} bar 4-20 mA", "pressure-transmitters", price, BRANDS["sensor"], "pressure",
                      {"Range": f"0-{bar} bar", "Output": "4-20 mA", "Accuracy": "0.5 % FS", "Process connection": "G1/4"},
                      "Stainless-steel pressure transmitter for hydraulics and process lines.", 4))
    for pole, curve, amp, price in [(1, "B", 10, 6.4), (1, "B", 16, 6.7), (1, "C", 16, 6.9), (1, "C", 25, 7.4), (3, "B", 16, 21.5), (3, "C", 16, 22.4), (3, "C", 25, 24.8), (3, "C", 32, 27.9)]:
        out.append(_p(f"VE-MCB-{pole}P{curve}{amp}", f"Miniature Circuit Breaker {pole}P {curve}-curve {amp} A", "mcbs", price, BRANDS["protect"], "mcb",
                      {"Poles": f"{pole}P", "Tripping curve": curve, "Rated current": f"{amp} A", "Breaking capacity": "10 kA", "Standard": "IEC 60898-1"},
                      "DIN-rail miniature circuit breaker with finger-safe terminals.", 2))
    for amp, price in [(9, 24.5), (12, 29.9), (18, 38.5), (25, 59), (32, 86), (40, 118)]:
        out.append(_p(f"VE-CON-{amp:02d}", f"Contactor {amp} A 3-pole 24 V DC coil", "contactors", price, BRANDS["protect"], "contactor",
                      {"Rated current (AC-3)": f"{amp} A", "Coil": "24 V DC", "Poles": "3", "Auxiliary": "1 NO"},
                      "Compact 3-pole power contactor for motor switching.", 3))
    for kind, price in [("1 CO 6 A", 11.8), ("2 CO 8 A", 14.9), ("4 CO 6 A", 21.5), ("Solid-state 2 A", 33)]:
        out.append(_p(f"VE-REL-{kind.split()[0]}{kind.split()[1][:2]}", f"Interface Relay {kind} 24 V DC", "relays", price, BRANDS["protect"], "relay",
                      {"Contacts": kind, "Coil": "24 V DC", "Width": "6.2 mm"}, "Slim interface relay with socket and LED indication.", 2))
    for ports, poe, price in [(8, False, 189), (8, True, 329), (16, False, 389), (16, True, 612), (24, True, 948)]:
        out.append(_p(f"TN-SW-{ports}{'P' if poe else 'N'}", f"Managed Industrial Switch {ports} ports{' PoE+' if poe else ''}", "managed-switches", price, BRANDS["network"], "switch",
                      {"Ports": f"{ports} x 10/100/1000", "PoE": "PoE+" if poe else "No", "Redundancy": "RSTP / MRP", "Temperature": "-40..+70 C"},
                      "Fanless managed Ethernet switch with ring redundancy and web management.", 4))
    for nm, price in [("Protocol Gateway Modbus TCP / OPC UA", 540), ("4G Industrial Router with VPN", 389), ("Serial Device Server 4-port", 215)]:
        out.append(_p(f"TN-GW-{nm.split()[0][:3].upper()}{len(nm)}", nm, "gateways-routers", price, BRANDS["network"], "gateway",
                      {"Interfaces": "2x Ethernet, serial", "Security": "TLS, firewall", "Mounting": "DIN rail"}, "Industrial gateway for connecting field devices to IT networks.", 5))
    for dims, price in [("600 x 800 x 300 mm", 289), ("800 x 1000 x 300 mm", 398), ("1000 x 1200 x 400 mm", 615), ("1200 x 2000 x 500 mm", 1280)]:
        out.append(_p(f"FI-CAB-{dims.split()[0]}{dims.split()[2]}", f"Control Cabinet {dims}", "control-cabinets", price, BRANDS["enclosure"], "cabinet",
                      {"Dimensions (WxHxD)": dims, "Material": "Sheet steel, RAL 7035", "Protection": "IP66", "Mounting plate": "Included"},
                      "Single-door wall or floor-standing control cabinet with galvanised mounting plate.", 10))
    for nm, price in [("Industrial Ethernet Cable Cat6A 100 m", 189), ("Control Cable 7 x 1.5 mm2 100 m", 238), ("Servo Motor Cable 4G1.5 shielded 10 m", 96), ("Fieldbus Cable PUR 100 m", 164)]:
        out.append(_p(f"FI-CBL-{abs(hash_stable(nm)) % 9000 + 1000}", nm, "industrial-cables", price, BRANDS["enclosure"], "cable",
                      {"Length": nm.split()[-2] + " " + nm.split()[-1] if nm.split()[-1] in ("m",) else "per drum", "Jacket": "PUR / halogen-free", "Shield": "Braided"},
                      "Flexible industrial cable suitable for drag chains.", 3))
    out.append(_p("FC-DEMO-LAST-UNIT", "Compact Safety Relay (demo: only 1 unit left)", "relays", 149, BRANDS["protect"], "relay",
                  {"Safety category": "SIL 3 / PL e", "Contacts": "3 NO + 1 NC", "Coil": "24 V DC"},
                  "Demonstration product with exactly one unit in stock, used for the concurrent-reservation scenario.", 1))
    return out


def hash_stable(s: str) -> int:
    return sum((i + 1) * ord(c) for i, c in enumerate(s))


def _wipe(db: Session) -> None:
    tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
    db.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    db.execute(text("ALTER SEQUENCE order_number_seq RESTART WITH 1000"))
    db.execute(text("ALTER SEQUENCE quote_number_seq RESTART WITH 1000"))


def seed_all(db: Session) -> dict[str, int]:
    rng = random.Random(20261128)
    s = get_settings()
    pw = hash_password(s.seed_user_password) if s.seed_user_password else None
    today = utcnow().date()

    ops = Company(name="ForgeCommerce Demo Operations", slug="forge-ops", country="DE", is_operator=True)
    alpha = Company(name="Alpha Automation GmbH", slug="alpha", country="DE")
    beta = Company(name="Beta Industrial Supply S.A.", slug="beta", country="FR")
    gamma = Company(name="Gamma Plant Engineering AG", slug="gamma", country="CH")
    db.add_all([ops, alpha, beta, gamma])
    db.flush()

    def mk(company: Company, email: str, name: str, role: Role, title: str) -> User:
        u = User(company_id=company.id, email=email, full_name=name, role=role.value, job_title=title, is_demo=True, password_hash=pw)
        db.add(u)
        return u
    mk(ops, "ops@forgecommerce-demo.example", "Operations Console", Role.PLATFORM_ADMIN, "Platform operator")
    lena = mk(alpha, "lena.hoffmann@alpha-automation.example", "Lena Hoffmann", Role.BUYER, "Purchasing Specialist")
    tobias = mk(alpha, "tobias.richter@alpha-automation.example", "Tobias Richter", Role.BUYER, "Maintenance Buyer")
    markus = mk(alpha, "markus.weber@alpha-automation.example", "Markus Weber", Role.APPROVER, "Head of Procurement")
    mk(alpha, "sofia.keller@alpha-automation.example", "Sofia Keller", Role.COMPANY_ADMIN, "Operations Manager")
    jan = mk(beta, "jan.devries@beta-industrial.example", "Jan de Vries", Role.BUYER, "Buyer")
    camille = mk(beta, "camille.laurent@beta-industrial.example", "Camille Laurent", Role.APPROVER, "Purchasing Director")
    mk(gamma, "nina.baumann@gamma-engineering.example", "Nina Baumann", Role.BUYER, "Project Buyer")
    db.flush()

    # categories
    cat_by_slug: dict[str, Category] = {}
    for i, (parent, pslug, subs) in enumerate(TAXONOMY):
        pc = Category(name=parent, slug=pslug, sort_order=i)
        db.add(pc)
        db.flush()
        for j, (sub, sslug) in enumerate(subs):
            c = Category(name=sub, slug=sslug, parent_id=pc.id, sort_order=j)
            db.add(c)
            cat_by_slug[sslug] = c
    db.flush()

    # products + inventory + list-price tiers
    products: list[Product] = []
    for d in catalogue():
        p = Product(sku=d["sku"], name=d["name"], brand=d["brand"], description=d["desc"], category_id=cat_by_slug[d["cat"]].id,
                    base_price=q(d["price"]), unit="pc", lead_time_days=d["lead"], specs=d["specs"], image_key=d["image"])
        db.add(p)
        products.append(p)
    db.flush()
    for p in products:
        if p.sku == "FC-DEMO-LAST-UNIT":
            on_hand, reorder = 1, 2
        elif p.sku in {"KD-FC-2200", "NA-PLC-SAF"}:
            on_hand, reorder = 3, 5            # deliberately low
        elif p.sku == "TN-SW-24P":
            on_hand, reorder = 0, 4            # deliberately out of stock
        else:
            on_hand, reorder = rng.randint(18, 420), rng.choice([5, 8, 10, 15])
        db.add(InventoryItem(product_id=p.id, on_hand=on_hand, reserved=0, reorder_level=reorder))
        if p.base_price < Decimal("500"):  # public volume breaks on cheaper SKUs
            db.add(PriceTier(product_id=p.id, contract_id=None, min_qty=10, unit_price=q(p.base_price * Decimal("0.97"))))
            db.add(PriceTier(product_id=p.id, contract_id=None, min_qty=50, unit_price=q(p.base_price * Decimal("0.94"))))
    db.flush()

    # negotiated contracts: different tenants, different prices for the same SKUs
    def contract(company: Company, name: str, discounts: list[tuple[int, str]], cover: float) -> PriceContract:
        c = PriceContract(company_id=company.id, name=name, status="active", valid_from=today - timedelta(days=120), valid_to=today + timedelta(days=245))
        db.add(c)
        db.flush()
        for p in products:
            if p.sku == "FC-DEMO-LAST-UNIT" or rng.random() > cover:
                continue
            for mq, disc in discounts:
                db.add(PriceTier(product_id=p.id, contract_id=c.id, min_qty=mq, unit_price=q(p.base_price * (Decimal(1) - Decimal(disc)))))
        return c
    contract(alpha, "Alpha Automation Framework Agreement 2026", [(1, "0.14"), (10, "0.18"), (50, "0.22")], 0.85)
    contract(beta, "Beta Regional Distribution Agreement", [(1, "0.07"), (25, "0.10")], 0.6)
    contract(gamma, "Gamma Project Pricing Q4", [(1, "0.05")], 0.4)
    db.flush()
    # guarantee overlapping coverage + clearly different prices for the scenario-C hero product
    hero = next(p for p in products if p.sku == "KD-FC-0750")
    for ctr in db.execute(select(PriceContract).where(PriceContract.company_id.in_([alpha.id, beta.id]))).scalars():
        db.execute(text("delete from price_tiers where contract_id=:c and product_id=:p"), {"c": ctr.id, "p": hero.id})
        disc = [(1, "0.14"), (10, "0.18")] if ctr.company_id == alpha.id else [(1, "0.07"), (25, "0.10")]
        for mq, pct in disc:
            db.add(PriceTier(product_id=hero.id, contract_id=ctr.id, min_qty=mq, unit_price=q(hero.base_price * (Decimal(1) - Decimal(pct)))))
    db.flush()

    _seed_transactions(db, rng, products, lena, tobias, markus, jan, camille, alpha, beta)
    return {"companies": 4, "products": len(products)}


def _seed_transactions(db: Session, rng: random.Random, products: list[Product], lena: User, tobias: User, markus: User,
                       jan: User, camille: User, alpha: Company, beta: Company) -> None:
    ship_a = {"company": "Alpha Automation GmbH", "street": "Fürther Straße 100", "postal_code": "90429", "city": "Nürnberg", "country": "DE"}
    ship_b = {"company": "Beta Industrial Supply S.A.", "street": "12 Rue de l'Industrie", "postal_code": "67000", "city": "Strasbourg", "country": "FR"}
    stock_ok = [p for p in products if p.sku not in {"FC-DEMO-LAST-UNIT", "TN-SW-24P", "KD-FC-2200", "NA-PLC-SAF"}]
    now = utcnow()

    plan = [(26, lena, ship_a), (24, tobias, ship_a), (21, lena, ship_a), (19, jan, ship_b), (17, tobias, ship_a), (15, lena, ship_a),
            (13, jan, ship_b), (11, tobias, ship_a), (9, lena, ship_a), (8, camille, ship_b), (6, lena, ship_a), (5, tobias, ship_a),
            (3, jan, ship_b), (2, lena, ship_a), (1, tobias, ship_a)]
    for n, (age, user, ship) in enumerate(plan):
        items = [orders.LineInput(p.id, rng.choice([1, 2, 5, 10, 12, 20, 25])) for p in rng.sample(stock_ok, rng.randint(1, 4))]
        order, _ = orders.place_order(db, actor=user, items=items, po_reference=f"PO-{user.company_id.hex[:2].upper()}-{4100 + n}",
                                      shipping_address=ship, idempotency_key=f"seed-order-{n}")
        db.flush()
        when = now - timedelta(days=age, hours=rng.randint(0, 8))
        order.created_at = when
        if age >= 2:  # history is already known to the ERP and progressed; the newest orders flow through the live outbox
            db.execute(update(OutboxEvent).where(OutboxEvent.aggregate_id == order.id).values(status=OutboxStatus.DELIVERED.value, delivered_at=when + timedelta(minutes=2), attempts=1))
            order.erp_sync_status, order.erp_reference = ErpSyncStatus.SYNCED.value, f"ERP-SEED-{4100 + n}"
            order.status = (OrderStatus.DELIVERED if age >= 11 else OrderStatus.SHIPPED if age >= 5 else OrderStatus.PROCESSING).value
    db.flush()

    # quotes in every workflow state (Alpha) + one for Beta
    def lines(k: int) -> list[quotes.QuoteLineInput]:
        return [quotes.QuoteLineInput(p.id, rng.choice([5, 10, 20, 30])) for p in rng.sample(stock_ok, k)]
    quotes.create_quote(db, lena, lines(2), "Line 4 retrofit: drives", "Draft, still collecting requirements.")
    q_sub = quotes.create_quote(db, lena, lines(3), "Packaging line spare parts", "Needed before the January shutdown.")
    quotes.submit(db, lena, q_sub.id)
    q_rev = quotes.create_quote(db, tobias, lines(2), "Cabinet refurbishment, hall B", "")
    quotes.submit(db, tobias, q_rev.id)
    quotes.start_review(db, markus, q_rev.id)
    q_app = quotes.create_quote(db, lena, lines(3), "Conveyor modernisation package", "Framework pricing applies.")
    quotes.submit(db, lena, q_app.id)
    quotes.start_review(db, markus, q_app.id)
    quotes.approve(db, markus, q_app.id, "Within budget. Approved.")
    q_rej = quotes.create_quote(db, tobias, lines(2), "Spare servo motors", "")
    quotes.submit(db, tobias, q_rej.id)
    quotes.start_review(db, markus, q_rej.id)
    quotes.reject(db, markus, q_rej.id, "Budget for this cost centre is exhausted until Q1; please resubmit in January.")
    q_conv = quotes.create_quote(db, lena, lines(2), "Sensor replacement, line 2", "")
    quotes.submit(db, lena, q_conv.id)
    quotes.start_review(db, markus, q_conv.id)
    quotes.approve(db, markus, q_conv.id, None)
    quotes.convert(db, lena, q_conv.id, po_reference="PO-AL-5001", shipping_address=ship_a, idempotency_key="seed-quote-convert")
    q_beta = quotes.create_quote(db, jan, lines(2), "Quarterly stock replenishment", "")
    quotes.submit(db, jan, q_beta.id)
    db.flush()


def seed_if_empty() -> bool:
    sf = get_sessionmaker()
    with sf() as db, db.begin():
        if db.execute(select(Company.id).limit(1)).first():
            return False
        seed_all(db)
    return True


def reset_demo() -> None:
    if not get_settings().demo_mode:
        raise RuntimeError("Refusing to reset data outside demo mode")
    with get_sessionmaker()() as db, db.begin():
        _wipe(db)
        seed_all(db)


if __name__ == "__main__":
    if "--reset" in sys.argv:
        reset_demo()
        print("demo data reset")
    else:
        print("seeded" if seed_if_empty() else "database already contains data; use --reset (demo mode) to rebuild")
