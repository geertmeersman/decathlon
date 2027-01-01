<img src="https://github.com/geertmeersman/decathlon/raw/main/custom_components/decathlon/brand/logo.png"
     alt="Decathlon"
     align="right"
     width="220" />

# Decathlon for Home Assistant

A Home Assistant integration to monitor your **Decathlon** loyalty account, vouchers, gift cards and purchase history.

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
- 🎟️ Gift card count, total balance & expiring-soon indicator
- ⭐ Loyalty voucher count & balance, loyalty points
- 🛒 Last purchase details (date, amount, product images with SKU links)
- 📊 Total purchase count
- 🃏 Built-in Lovelace card (`custom:decathlon-card`) with visual editor, `nl`/`en`/`fr` translations
- 🔄 Automatic session persistence
- 🔐 Re-authentication flow via auth-service

## Prerequisites: auth-service

This integration uses **[auth-service](https://github.com/geertmeersman/auth-service)** — a self-hosted container that performs the Decathlon login via a headless Chromium browser (Playwright). This is required because Decathlon's login flow requires JavaScript execution and OTP verification that cannot be replicated with plain HTTP requests.

### Setting up auth-service

1. Deploy the [auth-service](https://github.com/geertmeersman/auth-service) container (Docker):

```yaml
services:
  auth-service:
    image: ghcr.io/geertmeersman/auth-service:latest
    ports:
      - "8099:8080"
    environment:
      - API_KEY=your-secret-api-key
```

2. Verify it's running:

```bash
curl http://your-ha-host:8099/health
```

### Login flow

When adding the integration, the config flow will:

1. Send your credentials to the auth-service → Decathlon sends an **OTP code to your email**
2. You enter the OTP code in the next step
3. The auth-service returns session cookies which are stored in the config entry
4. On session expiry, re-authentication triggers the same flow again

## Sensors

| Sensor | Description | Recorded |
|--------|-------------|----------|
| `profile` | Loyalty card ID + profile attributes | ✗ |
| `vouchers` | Active gift card count | ✗ |
| `voucher_balance` | Total active gift card balance (€) | ✓ |
| `vouchers_expiring_soon` | Gift cards expiring within 30 days | ✓ |
| `loyalty_vouchers` | Active loyalty voucher count | ✗ |
| `loyalty_voucher_balance` | Total active loyalty voucher balance (€) | ✓ |
| `loyalty_points` | Total loyalty points | ✓ |
| `last_purchase` | Date of last purchase + product list | ✗ |
| `purchase_count` | Total number of purchases | ✓ |

## Lovelace Card

The integration includes a built-in Lovelace card (`custom:decathlon-card`) that is automatically registered as a resource on setup.

```yaml
type: custom:decathlon-card
device_id: <your-decathlon-device-id>
sections:
  loyalty_card: true
  last_purchase: true
  gift_cards: true
  loyalty_vouchers: true
```

The card includes a **visual editor** — click the pencil icon to configure:
- **Device**: select your Decathlon account via the HA device picker
- **Sections**: toggle loyalty card barcode, last purchase, gift cards and loyalty vouchers

Supports **nl**, **en**, and **fr** based on your Home Assistant language setting.

## Installation

### Using the [Home Assistant Marketplace](https://www.home-assistant.io/integrations/marketplace/) (recommended)

**Click on this button:**

[![Open your Home Assistant instance and open the repository inside the Home Assistant Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=geertmeersman&repository=decathlon&category=integration)

**or follow these steps:**

1. Open HACS → **Integrations** → menu (`⋮`) → **Custom repositories**.
2. Add `https://github.com/geertmeersman/decathlon` with category **Integration**.
3. Install **Decathlon** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Integrations** and add **Decathlon**.

### Manual Installation

1. Copy `custom_components/decathlon` to `config/custom_components/decathlon`.
2. Restart Home Assistant.
3. Add **Decathlon** under **Settings → Devices & Services → Integrations**.

## Troubleshooting

→ See [docs/troubleshooting.md](docs/troubleshooting.md)

## Disclaimer

🚨 This project is not affiliated with Decathlon. It was developed by analyzing the Decathlon web application. Use at your own risk.
