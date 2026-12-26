<img src="https://github.com/geertmeersman/decathlon/raw/main/custom_components/decathlon/brand/logo.png"
     alt="Decathlon"
     align="right"
     width="220" />

# Decathlon for Home Assistant

A Home Assistant integration to monitor your **Decathlon** loyalty account, vouchers, and gift cards.

---

[![Maintainer](https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github)](https://github.com/geertmeersman)
[![Buy me an Omer](https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee)](https://www.buymeacoffee.com/geertmeersman)

[![MIT License](https://img.shields.io/github/license/geertmeersman/decathlon?style=flat-square)](https://github.com/geertmeersman/decathlon/blob/main/LICENSE)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg?style=flat-square)](https://my.home-assistant.io/redirect/hacs_repository/?owner=geertmeersman&repository=decathlon&category=integration)

[![Validation Status](https://github.com/geertmeersman/decathlon/actions/workflows/validate.yml/badge.svg)](https://github.com/geertmeersman/decathlon/actions/workflows/validate.yml)
[![Python](https://img.shields.io/badge/Python-FFD43B?logo=python)](https://github.com/geertmeersman/decathlon/search?l=python)

---

## Features

- 👤 Profile info (name, loyalty card number, birth date, gender, email)
- 🎟️ Voucher / gift card count & total remaining balance
- ⭐ Loyalty voucher count & total remaining balance (`isFromLoyalty`)
- 📅 Expiration dates, days remaining & expiring-soon indicators
- 🃏 Built-in Lovelace card (`custom:decathlon-card`, auto-registered, `nl`/`en`/`fr`)
- 🔄 Automatic session persistence and re-login fallback
- 🔐 Re-authentication flow when credentials or session require attention

## Sensors

| Sensor | Description | Attributes |
|--------|-------------|------------|
| `profile` | Loyalty card ID | `first_name`, `last_name`, `birth_date`, `gender`, `email`, `member_id`, `is_business` |
| `vouchers` | Active voucher / gift card count | `expired_count` |
| `voucher_balance` | Total active balance (€) | `cards` (list with `id`, `display_token`, `remaining_amount`, `base_amount`, `currency`, `expiration_date`, `days_until_expiration`, `is_from_loyalty`, `expire_soon`, `expired`, `barcode`, `image`), `means_of_payment_count` |
| `loyalty_vouchers` | Active loyalty voucher count | — |
| `loyalty_voucher_balance` | Total active loyalty voucher balance (€) | `cards` (filtered to `is_from_loyalty`) |

## Lovelace Card

The integration includes a built-in Lovelace card (`custom:decathlon-card`) that is automatically registered as a resource on setup.

```yaml
type: custom:decathlon-card
```

Supports **nl**, **en**, and **fr** based on your Home Assistant language setting.

## Installation

### Using HACS (custom repository)

1. Open HACS → **Integrations** → menu (`⋮`) → **Custom repositories**.
2. Add `https://github.com/geertmeersman/decathlon` with category **Integration**.
3. Install **Decathlon** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Integrations** and add **Decathlon**.

### Manual Installation

1. Copy `custom_components/decathlon` to `config/custom_components/decathlon`.
2. Restart Home Assistant.
3. Add **Decathlon** under **Settings → Devices & Services → Integrations**.

## Authentication

The integration currently targets **Decathlon Belgium (`www.decathlon.be`)** using the web OAuth 2.0 + PKCE login flow:

```
www.decathlon.be/api/auth/signin/dkt-login
        │
        ▼
api-eu.decathlon.net/connect/oauth/authorize
        │
        ▼
login.decathlon.net (/connect/lookup → /connect/login → /connect/redirect)
        │
        ▼
api-global.decathlon.net/connect/oauth/authorize?...&continue
        │
        ▼
www.decathlon.be/api/auth/callback/dkt-login → post-login
        │
        ▼
/api/profile/me & /web-engage/ajax/wallet
```

> **Note about Cloudflare:** `www.decathlon.be` sits behind Cloudflare bot protection (`cf_clearance`, `__cf_bm`). Depending on your IP and TLS fingerprint, direct `aiohttp` requests may be challenged by Cloudflare. See [docs/troubleshooting.md](docs/troubleshooting.md) for details.

## Brand Assets

Add your own brand images (not bundled in the initial scaffold):
- `custom_components/decathlon/brand/icon.png`
- `custom_components/decathlon/brand/logo.png`
- `custom_components/decathlon/frontend/decathlon-icon.png` (optional, used by the Lovelace card)

## Troubleshooting

→ See [docs/troubleshooting.md](docs/troubleshooting.md)

## Disclaimer

🚨 This project is not affiliated with Decathlon. It was developed by analyzing the Decathlon web application. Use at your own risk.
