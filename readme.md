# Monk Commerce - Coupons Management API (starter)

## Overview
This is a starter implementation of a Coupons Management API for an e-commerce platform. Built with FastAPI and an in-memory store (Python dict) for quick testing. The design favors extensibility: coupon types are stored with `type` and `details` objects so new coupon types can be added easily.

## Implemented features
- Coupon CRUD:
  - `POST /coupons`
  - `GET /coupons`
  - `GET /coupons/{id}`
  - `PUT /coupons/{id}`
  - `DELETE /coupons/{id}`
- Coupon types:
  - `cart-wise` — percentage discount on entire cart if `subtotal >= threshold`.
  - `product-wise` — percentage discount on a specific product.
  - `bxgy` — Buy X (across a set) get Y (from a set) free with repetition limit.
- Applicability:
  - `POST /applicable-coupons` returns coupons that apply to a cart, with discount amounts.
  - `POST /apply-coupon/{id}` applies a coupon to a cart and returns per-item discounts and final prices.
- Optional coupon expiration (`expires_at`).
- Basic error handling (coupon not found, invalid input).

## Example usage
(see code comments / examples in repository main.py)

## Cases considered (not exhaustive)
### Cart-wise variants
- percent off if cart > threshold (implemented).
- fixed amount off (not implemented, but easy to add).
- minimum number of items in cart (not implemented).

### Product-wise variants
- percent off product X (implemented).
- buy N of product X get discount on same product (not implemented).
- discount only for specified SKUs / categories (current impl supports specific product_id only).

### BxGy variants
- Buy across multiple SKUs, get from a set (implemented basic).
- Free items added to cart if not present (NOT implemented — limitation).
- Prioritize cheapest/free expensive get items first (implemented: frees most expensive eligible items present in cart first).
- Repetition limits supported.

### Coupon lifecycle / constraints
- expiration (implemented).
- per-user redemption limits (not implemented).
- stacking rules (not implemented — coupons are evaluated individually).
- coupon applicability by user, cart attributes, geolocation etc. (not implemented).

## Assumptions
- Price in cart is authoritative (no product catalog lookup).
- Product IDs are integers.
- Discounts are applied to items present in the cart; coupons do not add a free product that wasn't already in the cart.
- No concurrency or inventory adjustments.

## Limitations & improvements
- Persistence: currently an in-memory dict. Replace with Postgres/MySQL/Mongo for production.
- Concurrency & atomic apply: applying coupons should be transactional.
- Stacking/priority rules: currently not supported. Add rule engine to define stacking behaviour.
- Performance: heavy logic (e.g., scanning thousands of items) could be optimized by indexing cart items by product_id.
- More coupon types (fixed amount discounts, category-based, user-specific) can be added as additional handlers.

## How to run
1. `pip install fastapi uvicorn pydantic`
2. `uvicorn main:app --reload`
3. Use swagger at `http://127.0.0.1:8000/docs`.

## Tests
`pytest` with `fastapi.testclient` included in the `tests` folder. Example tests are in `test_main.py`.

## Notes for reviewers
- Focus was to provide an extensible structure and to document tradeoffs clearly.
- If you want, I can add:
  - DB persistence (SQLite or Postgres),
  - stacking rules,
  - per-coupon usage counts and per-user limits,
  - more unit tests and CI config.

