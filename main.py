# main.py
from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, Field, Json, validator
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from uuid import uuid4
from fastapi.responses import JSONResponse

app = FastAPI(title="Monk Commerce - Coupons API (starter)")

# In-memory DB
COUPONS: Dict[str, Dict[str, Any]] = {}

# ---- Data models ----

class CartItem(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0)
    price: float = Field(..., ge=0)
    # total_discount and other fields added when applying coupon

class Cart(BaseModel):
    items: List[CartItem]

class CouponCreate(BaseModel):
    type: str  # 'cart-wise' | 'product-wise' | 'bxgy'
    details: Dict[str, Any]
    name: Optional[str] = None
    expires_at: Optional[datetime] = None  # optional expiration

    @validator('type')
    def type_must_be_supported(cls, v):
        if v not in {'cart-wise', 'product-wise', 'bxgy'}:
            raise ValueError("type must be one of 'cart-wise', 'product-wise', 'bxgy'")
        return v

class CouponOut(CouponCreate):
    id: str

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def coupon_is_expired(coupon: Dict[str, Any]) -> bool:
    exp = coupon.get("expires_at")
    if exp is None:
        return False
    if isinstance(exp, str):
        exp = datetime.fromisoformat(exp)
    return exp <= now_utc()

def cart_subtotal(cart: Cart) -> float:
    return sum(item.quantity * item.price for item in cart.items)

def calc_cart_wise_discount(coupon: Dict[str, Any], cart: Cart) -> float:
    details = coupon['details']
    threshold = details.get('threshold', 0)
    discount_percent = details.get('discount')  # percent numeric
    if discount_percent is None:
        return 0.0
    subtotal = cart_subtotal(cart)
    if subtotal < threshold:
        return 0.0
    return round(subtotal * (float(discount_percent) / 100.0), 2)

def calc_product_wise_discount(coupon: Dict[str, Any], cart: Cart) -> float:
    details = coupon['details']
    target_pid = details.get('product_id')
    discount_percent = details.get('discount')
    if target_pid is None or discount_percent is None:
        return 0.0
    total = 0.0
    for item in cart.items:
        if item.product_id == int(target_pid):
            total += item.quantity * item.price * (float(discount_percent) / 100.0)
    return round(total, 2)

def calc_bxgy_discount(coupon: Dict[str, Any], cart: Cart) -> float:
    details = coupon['details']
    buy_products = details.get('buy_products', [])  # list of {product_id, quantity}
    get_products = details.get('get_products', [])
    repetition_limit = int(details.get('repetition_limit', 1))

    # total buy-eligible quantity across buy_products
    buy_map = {}
    for b in buy_products:
        buy_map[int(b['product_id'])] = int(b.get('quantity', 1))
    total_available_buy_units = 0
    for item in cart.items:
        if item.product_id in buy_map:
            total_available_buy_units += item.quantity
    base_buy_req = sum(buy_map.values()) if buy_map else 0
    if base_buy_req <= 0 or total_available_buy_units < base_buy_req:
        return 0.0
    # number of times base requirement satisfied
    times = total_available_buy_units // base_buy_req
    times = min(times, repetition_limit)

    # determine how many free items are allowed (sum of quantities in get_products each time)
    get_map = {}
    for g in get_products:
        get_map[int(g['product_id'])] = int(g.get('quantity', 1))
    total_get_per_time = sum(get_map.values()) if get_map else 0
    allowed_free_qty = times * total_get_per_time

    # Now, free value = min(allowed_free_qty, qty_of_get_products_present_in_cart) * price (choose best match)
    present_eligible = []
    for item in cart.items:
        if item.product_id in get_map:
            present_eligible.append({'product_id': item.product_id, 'price': item.price, 'quantity': item.quantity})
    if not present_eligible:
        return 0.0
    # sort descending by price
    present_eligible.sort(key=lambda x: x['price'], reverse=True)
    remaining_free = allowed_free_qty
    discount = 0.0
    for p in present_eligible:
        if remaining_free <= 0:
            break
        free_here = min(p['quantity'], remaining_free)
        discount += free_here * p['price']
        remaining_free -= free_here
    return round(discount, 2)


def calc_coupon_discount(coupon: Dict[str, Any], cart: Cart) -> float:
    if coupon_is_expired(coupon):
        return 0.0
    t = coupon['type']
    if t == 'cart-wise':
        return calc_cart_wise_discount(coupon, cart)
    if t == 'product-wise':
        return calc_product_wise_discount(coupon, cart)
    if t == 'bxgy':
        return calc_bxgy_discount(coupon, cart)
    return 0.0


@app.post("/coupons", response_model=CouponOut)
def create_coupon(payload: CouponCreate):
    cid = str(uuid4())
    obj = payload.dict()
    obj['id'] = cid
    # store ISOformat for expires_at if provided
    if obj.get('expires_at'):
        obj['expires_at'] = obj['expires_at'].isoformat()
    COUPONS[cid] = obj
    return obj

@app.get("/coupons", response_model=List[CouponOut])
def list_coupons():
    return list(COUPONS.values())

@app.get("/coupons/{coupon_id}", response_model=CouponOut)
def get_coupon(coupon_id: str = Path(...)):
    c = COUPONS.get(coupon_id)
    if not c:
        raise HTTPException(status_code=404, detail="coupon not found")
    return c

@app.put("/coupons/{coupon_id}", response_model=CouponOut)
def update_coupon(coupon_id: str, payload: CouponCreate):
    if coupon_id not in COUPONS:
        raise HTTPException(status_code=404, detail="coupon not found")
    obj = payload.dict()
    obj['id'] = coupon_id
    if obj.get('expires_at'):
        obj['expires_at'] = obj['expires_at'].isoformat()
    COUPONS[coupon_id] = obj
    return obj

@app.delete("/coupons/{coupon_id}")
def delete_coupon(coupon_id: str):
    if coupon_id not in COUPONS:
        raise HTTPException(status_code=404, detail="coupon not found")
    del COUPONS[coupon_id]
    return JSONResponse(status_code=204, content=None)

class ApplicableResponseItem(BaseModel):
    coupon_id: str
    type: str
    discount: float

class ApplicableResponse(BaseModel):
    applicable_coupons: List[ApplicableResponseItem]

@app.post("/applicable-coupons", response_model=ApplicableResponse)
def applicable_coupons(payload: Cart):
    res = []
    for cid, coupon in COUPONS.items():
        discount = calc_coupon_discount(coupon, payload)
        if discount > 0:
            res.append(ApplicableResponseItem(coupon_id=cid, type=coupon['type'], discount=discount))
    return ApplicableResponse(applicable_coupons=res)

@app.post("/apply-coupon/{coupon_id}")
def apply_coupon(coupon_id: str, payload: Cart):
    coupon = COUPONS.get(coupon_id)
    if not coupon:
        raise HTTPException(status_code=404, detail="coupon not found")
    # compute discount and produce updated cart structure
    discount = calc_coupon_discount(coupon, payload)
    # Build updated cart with per-item total_discount if applicable
    updated_items = []
    remaining_total_discount = discount

    # For cart-wise & product-wise, we allocate discount to items proportionally or to matching items.
    if coupon['type'] == 'cart-wise' and discount > 0:
        subtotal = cart_subtotal(payload)
        for item in payload.items:
            item_total = item.quantity * item.price
            # proportional allocation
            if subtotal > 0:
                alloc = round((item_total / subtotal) * discount, 2)
            else:
                alloc = 0.0
            updated_items.append({**item.dict(), "total_discount": alloc})
        total_discount = sum(i["total_discount"] for i in updated_items)
    elif coupon['type'] == 'product-wise' and discount > 0:
        total_discount = 0.0
        for item in payload.items:
            if item.product_id == int(coupon['details'].get('product_id')):
                # compute per item discount
                per_item_disc = round(item.price * (float(coupon['details'].get('discount')) / 100.0), 2)
                alloc = round(per_item_disc * item.quantity, 2)
            else:
                alloc = 0.0
            updated_items.append({**item.dict(), "total_discount": alloc})
            total_discount += alloc
    elif coupon['type'] == 'bxgy' and discount > 0:
        # For BXGY we try to mark get_items as free (most expensive eligible first)
        details = coupon['details']
        buy_products = details.get('buy_products', [])
        get_products = details.get('get_products', [])
        repetition_limit = int(details.get('repetition_limit', 1))
        buy_map = {int(b['product_id']): int(b.get('quantity', 1)) for b in buy_products}
        total_available_buy_units = sum(item.quantity for item in payload.items if item.product_id in buy_map)
        base_buy_req = sum(buy_map.values()) if buy_map else 0
        times = 0
        if base_buy_req > 0:
            times = min(total_available_buy_units // base_buy_req, repetition_limit)
        get_map = {int(g['product_id']): int(g.get('quantity', 1)) for g in get_products}
        total_get_per_time = sum(get_map.values()) if get_map else 0
        allowed_free_qty = times * total_get_per_time
        # Gather present eligible get products sorted by price desc
        present = []
        for item in payload.items:
            if item.product_id in get_map:
                present.append(item)
        present.sort(key=lambda x: x.price, reverse=True)
        remaining = allowed_free_qty
        total_discount = 0.0
        for item in payload.items:
            td = 0.0
            # if this is an eligible get item and remaining > 0
            if item.product_id in get_map and remaining > 0:
                free_here = min(item.quantity, remaining)
                td = round(free_here * item.price, 2)
                remaining -= free_here
            updated_items.append({**item.dict(), "total_discount": td})
            total_discount += td
    else:
        # coupon not applicable or zero discount
        for item in payload.items:
            updated_items.append({**item.dict(), "total_discount": 0.0})
        total_discount = 0.0

    total_price = sum(item['quantity'] * item['price'] for item in updated_items)
    final_price = round(total_price - total_discount, 2)
    response = {
        "updated_cart": {
            "items": updated_items,
            "total_price": round(total_price, 2),
            "total_discount": round(total_discount, 2),
            "final_price": final_price
        }
    }
    return response
