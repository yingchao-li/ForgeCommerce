"""Live smoke test against a RUNNING stack (see infrastructure/scripts/local-stack.sh).

Drives the real HTTP API + ERP simulator: demo login, tenant-priced catalog, cart -> RFQ -> approval ->
order, the concurrent last-unit race, ERP fault injection + recovery, and the cross-tenant check.
Usage: python tests/smoke/live_smoke.py [API_BASE]
"""
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

API = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000") + "/api/v1"
ok = True


def check(name: str, cond: bool, extra: str = "") -> None:
    global ok
    ok &= bool(cond)
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {extra}")


def login(persona: str) -> httpx.Client:
    c = httpx.Client(base_url=API, timeout=15)
    r = c.post("/auth/demo-login", json={"persona": persona})
    r.raise_for_status()
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    c.me = r.json()["me"]  # type: ignore[attr-defined]
    return c


def product(c: httpx.Client, q: str) -> dict:
    return next(p for p in c.get("/catalog/products", params={"q": q}).json()["items"] if p["sku"] == q)


ADDR = {"company": "Smoke GmbH", "street": "Teststr. 1", "postal_code": "90402", "city": "Nürnberg", "country": "DE"}
personas = httpx.get(f"{API}/auth/personas").json()
check("personas listed", len(personas) >= 4, str([p["key"] for p in personas]))
buyer_a, approver_a, buyer_b, ops = (login(k) for k in ("alpha-buyer", "alpha-approver", "beta-buyer", "platform-operator"))
ops.post("/admin/demo/reset").raise_for_status()  # repeatable: start from the seeded state
buyer_a, approver_a, buyer_b, ops = (login(k) for k in ("alpha-buyer", "alpha-approver", "beta-buyer", "platform-operator"))  # reset re-creates users: log in again
check("buyer cannot reach operator API", buyer_a.get("/admin/integration/erp/faults").status_code == 403)

# C: tenant pricing
pa, pb = product(buyer_a, "KD-FC-0750"), product(buyer_b, "KD-FC-0750")
check("C: same SKU, each tenant sees its own server-computed price", pa["your_price"] != pb["your_price"] and pa["price_source"] == "contract", f"Alpha {pa['your_price']} ({pa['price_source']}, {pa['contract_name']}) vs Beta {pb['your_price']} ({pb['price_source']}, {pb['contract_name']})")
r = buyer_b.get(f"/companies/{buyer_a.me['company']['id']}/contracts")
check("C: foreign company_id -> 403", r.status_code == 403 and r.json()["error"]["code"] == "CROSS_TENANT_FORBIDDEN")

# RFQ -> approval -> order
buyer_a.delete("/cart")
buyer_a.put("/cart/items", json={"product_id": pa["id"], "quantity": 5}).raise_for_status()
q = buyer_a.post("/cart/request-quote", params={"title": "Smoke RFQ"}).json()
check("RFQ created as draft", q["status"] == "draft")
check("author cannot approve own quote", "approve" not in buyer_a.get(f"/quotes/{q['id']}").json()["allowed_actions"])
buyer_a.post(f"/quotes/{q['id']}/submit").raise_for_status()
check("buyer forbidden to start review", buyer_a.post(f"/quotes/{q['id']}/start-review").status_code == 403)
approver_a.post(f"/quotes/{q['id']}/start-review").raise_for_status()
approver_a.post(f"/quotes/{q['id']}/approve", json={"comment": "ok"}).raise_for_status()
key = str(uuid.uuid4())
body = {"po_reference": "PO-SMOKE", "shipping_address": ADDR}
o1 = buyer_a.post(f"/quotes/{q['id']}/convert", json=body, headers={"Idempotency-Key": key})
o2 = buyer_a.post(f"/quotes/{q['id']}/convert", json=body, headers={"Idempotency-Key": key})
check("convert idempotent (201 then 200, same order)", (o1.status_code, o2.status_code) == (201, 200) and o1.json()["id"] == o2.json()["id"])
check("cross-tenant order -> 404", buyer_b.get(f"/orders/{o1.json()['id']}").status_code == 404)

# A: concurrent last unit
last = product(buyer_a, "FC-DEMO-LAST-UNIT")
check("A: last unit available == 1", last["availability"]["available"] == 1, str(last["availability"]))
clients = [buyer_a, buyer_b]


def race(i: int) -> int:
    c = clients[i % 2]
    c.put("/cart/items", json={"product_id": last["id"], "quantity": 1})
    return c.post("/cart/checkout", json={"shipping_address": ADDR}, headers={"Idempotency-Key": str(uuid.uuid4())}).status_code


buyer_a.delete("/cart"); buyer_b.delete("/cart")
with ThreadPoolExecutor(2) as ex:
    codes = sorted(ex.map(race, range(2)))
check("A: exactly one of two concurrent checkouts wins", codes == [201, 409], str(codes))

# B: ERP failure + recovery (real simulator over HTTP)
def sync_status(order_id: str) -> str:
    return buyer_a.get(f"/orders/{order_id}").json()["erp_sync_status"]


ops.put("/admin/integration/erp/faults", json={"mode": "http_500"}).raise_for_status()
buyer_a.delete("/cart")
widget = product(buyer_a, "KD-FC-0750")
buyer_a.put("/cart/items", json={"product_id": widget["id"], "quantity": 1}).raise_for_status()
ordr = buyer_a.post("/cart/checkout", json={"shipping_address": ADDR}, headers={"Idempotency-Key": str(uuid.uuid4())}).json()
check("B: order accepted while ERP is failing", ordr["status"] == "confirmed")
for _ in range(3):
    ops.post("/admin/integration/process")
    time.sleep(0.3)
st = sync_status(ordr["id"])
check("B: order is NOT lost and is not synced yet (retrying/pending/failed)", st in ("pending", "retrying", "failed"), st)
ops.put("/admin/integration/erp/faults", json={"mode": "none"}).raise_for_status()
for _ in range(40):
    ops.post("/admin/integration/process")
    if sync_status(ordr["id"]) == "synced":
        break
    time.sleep(1.5)
final = buyer_a.get(f"/orders/{ordr['id']}").json()
check("B: after recovery the order syncs, with an ERP reference", final["erp_sync_status"] == "synced" and bool(final["erp_reference"]), str(final["erp_sync_status"]))
ops.put("/admin/integration/erp/faults", json={"mode": "none"})

print("\nRESULT:", "ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
