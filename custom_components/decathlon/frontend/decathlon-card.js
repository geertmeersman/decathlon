const DECATHLON_I18N = {
  nl: {
    title: 'Decathlon',
    vouchers: 'Vouchers',
    loyalty: 'Loyalty',
    total_balance: 'Totaal saldo',
    gift_card: 'Cadeaubon',
    loyalty_voucher: 'Loyalty voucher',
    valid_until: 'Geldig tot',
    days_left: 'dagen resterend',
    no_vouchers: 'Geen actieve vouchers gevonden.',
    of: 'van',
    card: 'Klantenkaart',
  },
  en: {
    title: 'Decathlon',
    vouchers: 'Vouchers',
    loyalty: 'Loyalty',
    total_balance: 'Total balance',
    gift_card: 'Gift card',
    loyalty_voucher: 'Loyalty voucher',
    valid_until: 'Valid until',
    days_left: 'days remaining',
    no_vouchers: 'No active vouchers found.',
    of: 'of',
    card: 'Loyalty card',
  },
  fr: {
    title: 'Decathlon',
    vouchers: 'Bons',
    loyalty: 'Fidélité',
    total_balance: 'Solde total',
    gift_card: 'Carte cadeau',
    loyalty_voucher: 'Bon fidélité',
    valid_until: 'Valable jusqu’au',
    days_left: 'jours restants',
    no_vouchers: 'Aucun bon actif trouvé.',
    of: 'sur',
    card: 'Carte fidélité',
  },
};

function _esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function _t(hass, key) {
  const lang = (hass?.locale?.language || 'nl').slice(0, 2).toLowerCase();
  return (DECATHLON_I18N[lang] || DECATHLON_I18N.nl)[key] || key;
}

function _fmtDate(iso, hass) {
  if (!iso) return '';
  const lang = hass?.locale?.language || 'nl-BE';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(lang, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

function _fmtAmount(value, currency = 'EUR') {
  const num = Number(value ?? 0);
  if (currency === 'EUR') {
    return `€${num.toFixed(2).replace('.', ',')}`;
  }
  return `${num.toFixed(2)} ${currency}`;
}

class DecathlonCard extends HTMLElement {
  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!old || this._hasChanged(old, hass)) {
      this._render();
    }
  }

  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  _entities(hass) {
    const result = {};
    for (const id of Object.keys(hass.states || {})) {
      if (!id.startsWith('sensor.') || !id.includes('decathlon_')) continue;
      if (id.endsWith('_profile') || id.endsWith('_profiel')) result.profile = id;
      else if (id.endsWith('_vouchers_saldo') || id.endsWith('_voucher_balance') || id.endsWith('_solde_des_bons')) result.balance = id;
      else if (id.endsWith('_loyalty_vouchers_saldo') || id.endsWith('_loyalty_voucher_balance') || id.endsWith('_solde_des_bons_fidelite')) result.loyaltyBalance = id;
      else if (id.endsWith('_loyalty_vouchers') || id.endsWith('_bons_fidelite')) result.loyaltyCount = id;
      else if (id.endsWith('_vouchers') || id.endsWith('_bons')) result.count = id;
    }
    return result;
  }

  _hasChanged(oldHass, newHass) {
    const entities = this._entities(newHass);
    return Object.values(entities).some(
      (id) => oldHass.states[id] !== newHass.states[id]
    );
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });

    const entities = this._entities(this._hass);
    const profileState = entities.profile ? this._hass.states[entities.profile] : null;
    const balanceState = entities.balance ? this._hass.states[entities.balance] : null;
    const countState = entities.count ? this._hass.states[entities.count] : null;
    const loyaltyCountState = entities.loyaltyCount
      ? this._hass.states[entities.loyaltyCount]
      : null;

    const pAttr = profileState?.attributes || {};
    const fullName = `${pAttr.first_name || ''} ${pAttr.last_name || ''}`.trim();
    const cardNumber = profileState?.state || '';
    const cards = Array.isArray(balanceState?.attributes?.cards)
      ? balanceState.attributes.cards
      : [];
    const totalBalance = balanceState ? Number(balanceState.state || 0) : 0;
    const voucherCount = countState ? Number(countState.state || 0) : cards.length;
    const loyaltyCount = loyaltyCountState ? Number(loyaltyCountState.state || 0) : 0;

    const cardsHtml = cards.length
      ? cards
          .map((card) => {
            const days = card.days_until_expiration;
            const soon = card.expire_soon || (typeof days === 'number' && days < 30);
            const label = card.is_from_loyalty
              ? _t(this._hass, 'loyalty_voucher')
              : _t(this._hass, 'gift_card');
            return `
              <div class="voucher">
                ${
                  card.image
                    ? `<img class="thumb" src="${_esc(card.image)}" alt="" />`
                    : `<div class="thumb placeholder">🎁</div>`
                }
                <div class="info">
                  <div class="row">
                    <span class="badge ${card.is_from_loyalty ? 'loyalty' : ''}">${_esc(label)}</span>
                    <span class="token">${_esc(card.display_token || '')}</span>
                  </div>
                  <div class="expiry ${soon ? 'soon' : ''}">
                    ${_esc(_t(this._hass, 'valid_until'))}: ${_esc(_fmtDate(card.expiration_date, this._hass))}
                    ${typeof days === 'number' ? ` (${days} ${_esc(_t(this._hass, 'days_left'))})` : ''}
                  </div>
                </div>
                <div class="amounts">
                  <div class="remaining">${_esc(_fmtAmount(card.remaining_amount, card.currency))}</div>
                  <div class="base">${_esc(_t(this._hass, 'of'))} ${_esc(_fmtAmount(card.base_amount, card.currency))}</div>
                </div>
              </div>
            `;
          })
          .join('')
      : `<div class="empty">${_esc(_t(this._hass, 'no_vouchers'))}</div>`;

    this.shadowRoot.innerHTML = `
      <style>
        ha-card {
          padding: 16px;
        }
        .header {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 12px;
        }
        .logo {
          width: 40px;
          height: 40px;
          border-radius: 8px;
          flex-shrink: 0;
        }
        .brand {
          font-size: 1.15em;
          font-weight: 700;
          color: var(--primary-text-color);
        }
        .sub {
          font-size: 0.85em;
          color: var(--secondary-text-color);
        }
        .chips {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 14px;
        }
        .chip {
          background: var(--secondary-background-color);
          border-radius: 16px;
          padding: 4px 10px;
          font-size: 0.85em;
        }
        .vouchers {
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        .voucher {
          display: flex;
          align-items: center;
          gap: 12px;
          padding: 10px;
          border-radius: 10px;
          background: var(--secondary-background-color);
        }
        .thumb {
          width: 56px;
          height: 36px;
          object-fit: cover;
          border-radius: 6px;
          flex-shrink: 0;
        }
        .thumb.placeholder {
          display: flex;
          align-items: center;
          justify-content: center;
          background: var(--card-background-color);
        }
        .info {
          flex: 1;
          min-width: 0;
        }
        .row {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 4px;
          flex-wrap: wrap;
        }
        .badge {
          font-size: 0.72em;
          font-weight: 600;
          padding: 2px 6px;
          border-radius: 6px;
          background: #3643ba;
          color: #ffffff;
        }
        .badge.loyalty {
          background: #0082c3;
        }
        .token {
          font-size: 0.82em;
          color: var(--secondary-text-color);
          font-family: monospace;
        }
        .expiry {
          font-size: 0.8em;
          color: var(--secondary-text-color);
        }
        .expiry.soon {
          color: var(--error-color, #d32f2f);
          font-weight: 600;
        }
        .amounts {
          text-align: right;
          white-space: nowrap;
        }
        .remaining {
          font-weight: 700;
          font-size: 1.05em;
          color: var(--primary-text-color);
        }
        .base {
          font-size: 0.78em;
          color: var(--secondary-text-color);
        }
        .empty {
          text-align: center;
          color: var(--secondary-text-color);
          padding: 16px 0;
        }
      </style>
      <ha-card>
        <div class="header">
          <img class="logo" src="/decathlon/decathlon-icon.png" alt="Decathlon" />
          <div>
            <div class="brand">${_esc(_t(this._hass, 'title'))}${fullName ? ` · ${_esc(fullName)}` : ''}</div>
            ${cardNumber ? `<div class="sub">${_esc(_t(this._hass, 'card'))}: ${_esc(cardNumber)}</div>` : ''}
          </div>
        </div>
        <div class="chips">
          <span class="chip">${_esc(_t(this._hass, 'vouchers'))}: <strong>${voucherCount}</strong></span>
          <span class="chip">${_esc(_t(this._hass, 'total_balance'))}: <strong>${_esc(_fmtAmount(totalBalance))}</strong></span>
          ${loyaltyCount > 0 ? `<span class="chip">${_esc(_t(this._hass, 'loyalty'))}: <strong>${loyaltyCount}</strong></span>` : ''}
        </div>
        <div class="vouchers">
          ${cardsHtml}
        </div>
      </ha-card>
    `;
  }

  getCardSize() {
    return 3;
  }
}

customElements.define('decathlon-card', DecathlonCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: 'decathlon-card',
  name: 'Decathlon Card',
  description: 'Displays your Decathlon vouchers, gift cards, and loyalty balance.',
});
