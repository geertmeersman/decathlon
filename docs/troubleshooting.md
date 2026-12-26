# Troubleshooting

## Enable debug logging

Add the following to your `configuration.yaml` and restart Home Assistant:

```yaml
logger:
  default: info
  logs:
    custom_components.decathlon: debug
```

## Common issues

### Cloudflare challenge (`cloudflare_blocked`)

`www.decathlon.be` uses Cloudflare protection. If Decathlon responds with HTTP `403` / `503` and a Cloudflare challenge page (`cf-mitigated: challenge` or `Just a moment...`), Home Assistant's built-in `aiohttp` client cannot automatically solve JavaScript/Turnstile challenges.

Check:
- Whether the issue happens from your Home Assistant host network or only intermittently.
- If your IP was temporarily rate-limited after repeated login attempts.

### Invalid credentials (`invalid_auth`)

- Verify that you can sign in with the same email and password on `https://www.decathlon.be`.
- Confirm the selected language (`nl` / `fr`) matches your account region.

### No vouchers shown

- Only gift cards/vouchers that are not expired (`expired: false`) and have a `remainingAmount > 0` are counted as active.
- Expired or zero-balance cards are still inspected only for `expired_count`.
