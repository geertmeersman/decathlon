# Changelog

All notable changes to this project will be documented in this file.

## v0.1.7

### Breaking changes
- Authentication now requires the [auth-service](https://github.com/geertmeersman/auth-service) container with Playwright — username/password login flow removed
- Config flow redesigned: device picker + OTP verification via auth-service

### New sensors
- `loyalty_points` — loyalty points from `membership.decathlon.com`
- `last_purchase` — date, amount and product list of last purchase
- `purchase_count` — total number of purchases
- `vouchers_expiring_soon` — gift cards expiring within 30 days

### Lovelace card improvements
- Visual editor with HA device picker (`ha-selector`) and section toggles
- Separate sections for gift cards and loyalty vouchers
- Last purchase section with product images (clickable, links to Decathlon search by SKU)
- Loyalty card barcode via barcodeapi.org
- Gift card balance chip in header
- Loyalty points chip in header

### Other
- Cookie storage now path-aware (fixes SESSION cookie scoping)
- Membership API (`accounts.decathlon.com`) support for loyalty points
- Dashboard API (`/web-engage/ajax/dashboard`) for purchase history
- `_unrecorded_attributes` on sensors with large attribute payloads

## v0.1.0

- Initial release
- Decathlon Belgium (`decathlon.be`) OAuth 2.0 + PKCE web login flow
- Profile sensor (`loyaltyCardId` and member attributes)
- Voucher / gift card count and balance sensors
- Loyalty voucher count and balance sensors
- Manual refresh button
- Built-in Lovelace card (`custom:decathlon-card`) with `nl`, `en`, and `fr` translations
- Automatic session cookie persistence and re-authentication support
