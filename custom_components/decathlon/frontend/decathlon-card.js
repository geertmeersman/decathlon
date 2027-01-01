const DECATHLON_I18N = {
  nl: {
    title: 'Decathlon',
    gift_cards: 'Cadeaubonnen',
    loyalty_vouchers: 'Loyalty vouchers',
    gift_card: 'Cadeaubon',
    loyalty_voucher: 'Loyalty voucher',
    valid_until: 'Geldig tot',
    days_left: 'dagen resterend',
    no_vouchers: 'Geen actieve cadeaubonnen.',
    no_loyalty: 'Geen actieve loyalty vouchers.',
    of: 'van',
    card: 'Klantenkaart',
    last_purchase: 'Laatste aankoop',
    purchases: 'aankopen',
    loyalty_points: 'punten',
    loyalty_card: 'Klantenkaart',
  },
  en: {
    title: 'Decathlon',
    gift_cards: 'Gift cards',
    loyalty_vouchers: 'Loyalty vouchers',
    gift_card: 'Gift card',
    loyalty_voucher: 'Loyalty voucher',
    valid_until: 'Valid until',
    days_left: 'days remaining',
    no_vouchers: 'No active gift cards.',
    no_loyalty: 'No active loyalty vouchers.',
    of: 'of',
    card: 'Loyalty card',
    last_purchase: 'Last purchase',
    purchases: 'purchases',
    loyalty_points: 'points',
    loyalty_card: 'Loyalty card',
  },
  fr: {
    title: 'Decathlon',
    gift_cards: 'Cartes cadeaux',
    loyalty_vouchers: 'Bons fid\u00e9lit\u00e9',
    gift_card: 'Carte cadeau',
    loyalty_voucher: 'Bon fid\u00e9lit\u00e9',
    valid_until: 'Valable jusqu\u0027au',
    days_left: 'jours restants',
    no_vouchers: 'Aucune carte cadeau active.',
    no_loyalty: 'Aucun bon fid\u00e9lit\u00e9 actif.',
    of: 'sur',
    card: 'Carte fid\u00e9lit\u00e9',
    last_purchase: 'Dernier achat',
    purchases: 'achats',
    loyalty_points: 'points',
    loyalty_card: 'Carte fid\u00e9lit\u00e9',
  },
};

function _esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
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
  return d.toLocaleDateString(lang, { day: '2-digit', month: '2-digit', year: 'numeric' });
}

function _fmtAmount(value, currency = 'EUR') {
  const num = Number(value ?? 0);
  return currency === 'EUR'
    ? `\u20ac${num.toFixed(2).replace('.', ',')}`
    : `${num.toFixed(2)} ${currency}`;
}

function _cardHtml(card, hass) {
  const days = card.days_until_expiration;
  const soon = card.expire_soon || (typeof days === 'number' && days < 30);
  const label = card.is_from_loyalty ? _t(hass, 'loyalty_voucher') : _t(hass, 'gift_card');
  return `
    <div class="voucher">
      ${card.image ? `<img class="thumb" src="${_esc(card.image)}" alt="" />` : `<div class="thumb placeholder">🎁</div>`}
      <div class="info">
        <div class="row">
          <span class="badge ${card.is_from_loyalty ? 'loyalty' : ''}">${_esc(label)}</span>
          <span class="token">${_esc(card.display_token || '')}</span>
        </div>
        <div class="expiry ${soon ? 'soon' : ''}">
          ${_esc(_t(hass, 'valid_until'))}: ${_esc(_fmtDate(card.expiration_date, hass))}
          ${typeof days === 'number' ? ` (${days} ${_esc(_t(hass, 'days_left'))})` : ''}
        </div>
      </div>
      <div class="amounts">
        <div class="remaining">${_esc(_fmtAmount(card.remaining_amount, card.currency))}</div>
        <div class="base">${_esc(_t(hass, 'of'))} ${_esc(_fmtAmount(card.base_amount, card.currency))}</div>
      </div>
    </div>`;
}

// --- Visual Editor ---
class DecathlonCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this.querySelectorAll('ha-selector').forEach(s => { s.hass = hass; });
  }

  _fire(config) {
    this.dispatchEvent(new CustomEvent('config-changed', { detail: { config }, bubbles: true, composed: true }));
  }

  _render() {
    const cfg = this._config || {};
    const secs = cfg.sections || {};
    const sectionDefs = [
      { key: 'loyalty_card', label: 'Klantenkaart barcode' },
      { key: 'last_purchase', label: 'Laatste aankoop' },
      { key: 'gift_cards', label: 'Cadeaubonnen' },
      { key: 'loyalty_vouchers', label: 'Loyalty vouchers' },
    ];

    this.innerHTML = `
      <div style="padding:16px;display:flex;flex-direction:column;gap:16px">
        <div>
          <div style="font-size:12px;font-weight:600;color:var(--secondary-text-color);margin-bottom:4px">Decathlon device</div>
          <ha-selector id="sel-device"></ha-selector>
        </div>
        <div>
          <div style="font-size:12px;font-weight:600;color:var(--secondary-text-color);margin-bottom:8px">Secties</div>
          ${sectionDefs.map(s => `
            <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0">
              <span style="font-size:0.9em">${s.label}</span>
              <ha-selector id="sel-${s.key}"></ha-selector>
            </div>`).join('')}
        </div>
      </div>`;

    const deviceSel = this.querySelector('#sel-device');
    deviceSel.hass = this._hass;
    deviceSel.selector = { device: { integration: 'decathlon' } };
    deviceSel.value = cfg.device_id || '';
    deviceSel.addEventListener('value-changed', e => {
      this._fire({ ...this._config, device_id: e.detail.value || undefined });
    });

    sectionDefs.forEach(s => {
      const sel = this.querySelector(`#sel-${s.key}`);
      sel.hass = this._hass;
      sel.selector = { boolean: {} };
      sel.value = secs[s.key] !== false;
      sel.addEventListener('value-changed', e => {
        const newSecs = { ...(this._config.sections || {}), [s.key]: e.detail.value };
        this._fire({ ...this._config, sections: newSecs });
      });
    });
  }
}

customElements.define('decathlon-card-editor', DecathlonCardEditor);

// --- Card ---
class DecathlonCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement('decathlon-card-editor');
  }

  static getStubConfig() {
    return { device_id: '', sections: { loyalty_card: true, last_purchase: true, gift_cards: true, loyalty_vouchers: true } };
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!old || this._hasChanged(old, hass)) this._render();
  }

  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  _entities(hass) {
    const deviceId = this._config?.device_id;
    const result = {};
    for (const id of Object.keys(hass.states || {})) {
      if (!id.startsWith('sensor.') || !id.includes('decathlon_')) continue;
      // Filter by device_id if set
      if (deviceId) {
        const entityEntry = hass.entities?.[id];
        if (entityEntry?.device_id !== deviceId) continue;
      }
      if (id.endsWith('_profile')) result.profile = id;
      else if (id.endsWith('_loyalty_voucher_balance')) result.loyaltyBalance = id;
      else if (id.endsWith('_voucher_balance')) result.balance = id;
      else if (id.endsWith('_loyalty_vouchers')) result.loyaltyCount = id;
      else if (id.endsWith('_vouchers')) result.count = id;
      else if (id.endsWith('_last_purchase')) result.lastPurchase = id;
      else if (id.endsWith('_purchase_count')) result.purchaseCount = id;
      else if (id.endsWith('_loyalty_points')) result.loyaltyPoints = id;
    }
    return result;
  }

  _hasChanged(oldHass, newHass) {
    return Object.values(this._entities(newHass)).some(id => oldHass.states[id] !== newHass.states[id]);
  }


  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });

    const cfg = this._config || {};
    const sections = cfg.sections || { loyalty_card: true, last_purchase: true, gift_cards: true, loyalty_vouchers: true };
    const e = this._entities(this._hass);

    const profileState = e.profile ? this._hass.states[e.profile] : null;
    const balanceState = e.balance ? this._hass.states[e.balance] : null;
    const loyaltyBalanceState = e.loyaltyBalance ? this._hass.states[e.loyaltyBalance] : null;
    const lastPurchaseState = e.lastPurchase ? this._hass.states[e.lastPurchase] : null;
    const purchaseCountState = e.purchaseCount ? this._hass.states[e.purchaseCount] : null;
    const loyaltyPointsState = e.loyaltyPoints ? this._hass.states[e.loyaltyPoints] : null;

    const pAttr = profileState?.attributes || {};
    const fullName = `${pAttr.first_name || ''} ${pAttr.last_name || ''}`.trim();
    const cardNumber = profileState?.state || '';

    const allCards = Array.isArray(balanceState?.attributes?.cards) ? balanceState.attributes.cards : [];
    const giftCards = allCards.filter(c => !c.is_from_loyalty);
    const loyaltyCards = allCards.filter(c => c.is_from_loyalty);

    const giftBalance = balanceState ? Number(balanceState.state || 0) : 0;
    const loyaltyBalance = loyaltyBalanceState ? Number(loyaltyBalanceState.state || 0) : 0;
    const loyaltyPoints = loyaltyPointsState ? Number(loyaltyPointsState.state || 0) : null;
    const purchaseCount = purchaseCountState ? Number(purchaseCountState.state || 0) : null;

    const lpAttr = lastPurchaseState?.attributes || {};
    const lastPurchaseDate = lastPurchaseState?.state || null;
    const lastPurchaseItems = Array.isArray(lpAttr.items) ? lpAttr.items : [];
    const lastPurchaseTotal = lpAttr.total_price || null;
    const lastPurchaseCurrency = lpAttr.currency || 'EUR';

    const loyaltyCardHtml = sections.loyalty_card !== false && cardNumber ? `
      <div class="section-title">${_esc(_t(this._hass, 'loyalty_card'))}</div>
      <div class="barcode-wrap">
        <img class="barcode-img" src="https://barcodeapi.org/api/auto/${_esc(cardNumber)}" alt="${_esc(cardNumber)}" />
        <div class="barcode-num">${_esc(cardNumber)}</div>
      </div>` : '';

    const lastPurchaseHtml = sections.last_purchase !== false && lastPurchaseDate ? `
      <div class="section-title">${_esc(_t(this._hass, 'last_purchase'))}
        <span class="section-meta">
          ${_esc(_fmtDate(lastPurchaseDate, this._hass))}
          ${lastPurchaseTotal ? ` \u00b7 ${_esc(_fmtAmount(lastPurchaseTotal, lastPurchaseCurrency))}` : ''}
        </span>
      </div>
      <div class="purchase-items">
        ${lastPurchaseItems.map(item => `
          <a class="purchase-item" title="${_esc(item.name || '')}" ${item.sku ? `href="https://www.decathlon.be/nl/search?Ntt=${_esc(item.sku)}" target="_blank" rel="noopener noreferrer"` : ''}>
            ${item.image ? `<img class="product-img" src="${_esc(item.image)}/k$1" alt="${_esc(item.name || '')}" />` : `<div class="product-img placeholder">🛍️</div>`}
            <div class="product-price">${item.price != null ? _esc(_fmtAmount(item.price)) : ''}</div>
          </a>`).join('')}
      </div>` : '';

    const giftCardsHtml = sections.gift_cards !== false ? `
      <div class="section-title">${_esc(_t(this._hass, 'gift_cards'))}
        <span class="section-meta">${giftCards.length} \u00b7 ${_esc(_fmtAmount(giftBalance))}</span>
      </div>
      <div class="vouchers">
        ${giftCards.length ? giftCards.map(c => _cardHtml(c, this._hass)).join('') : `<div class="empty">${_esc(_t(this._hass, 'no_vouchers'))}</div>`}
      </div>` : '';

    const loyaltyVouchersHtml = sections.loyalty_vouchers !== false && loyaltyCards.length > 0 ? `
      <div class="section-title">${_esc(_t(this._hass, 'loyalty_vouchers'))}
        <span class="section-meta">${loyaltyCards.length} \u00b7 ${_esc(_fmtAmount(loyaltyBalance))}</span>
      </div>
      <div class="vouchers">
        ${loyaltyCards.map(c => _cardHtml(c, this._hass)).join('')}
      </div>` : '';

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 16px; }
        .header { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
        .logo { width: 40px; height: 40px; border-radius: 8px; flex-shrink: 0; }
        .brand { font-size: 1.15em; font-weight: 700; color: var(--primary-text-color); }
        .sub { font-size: 0.85em; color: var(--secondary-text-color); }
        .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
        .chip { background: var(--secondary-background-color); border-radius: 16px; padding: 4px 10px; font-size: 0.85em; }
        .section-title { font-size: 0.82em; font-weight: 600; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: 0.05em; margin: 16px 0 8px; display: flex; align-items: baseline; gap: 8px; }
        .section-meta { font-weight: 400; text-transform: none; letter-spacing: 0; font-size: 0.95em; }
        .barcode-wrap { display: flex; flex-direction: column; align-items: center; gap: 6px; margin-bottom: 4px; background: #fff; border-radius: 10px; padding: 12px; }
        .barcode-img { max-width: 100%; height: 70px; object-fit: contain; }
        .barcode-num { font-family: monospace; font-size: 0.85em; color: #333; letter-spacing: 0.1em; }
        .purchase-items { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 4px; }
        .purchase-item { display: flex; flex-direction: column; align-items: center; gap: 4px; text-decoration: none; color: inherit; }
        .purchase-item:hover .product-img { opacity: 0.8; }
        .product-img { width: 56px; height: 56px; object-fit: cover; border-radius: 8px; background: var(--secondary-background-color); }
        .product-img.placeholder { display: flex; align-items: center; justify-content: center; font-size: 1.4em; }
        .product-price { font-size: 0.75em; color: var(--secondary-text-color); font-weight: 600; }
        .vouchers { display: flex; flex-direction: column; gap: 10px; }
        .voucher { display: flex; align-items: center; gap: 12px; padding: 10px; border-radius: 10px; background: var(--secondary-background-color); }
        .thumb { width: 56px; height: 36px; object-fit: cover; border-radius: 6px; flex-shrink: 0; }
        .thumb.placeholder { display: flex; align-items: center; justify-content: center; background: var(--card-background-color); }
        .info { flex: 1; min-width: 0; }
        .row { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; flex-wrap: wrap; }
        .badge { font-size: 0.72em; font-weight: 600; padding: 2px 6px; border-radius: 6px; background: #3643ba; color: #fff; }
        .badge.loyalty { background: #0082c3; }
        .token { font-size: 0.82em; color: var(--secondary-text-color); font-family: monospace; }
        .expiry { font-size: 0.8em; color: var(--secondary-text-color); }
        .expiry.soon { color: var(--error-color, #d32f2f); font-weight: 600; }
        .amounts { text-align: right; white-space: nowrap; }
        .remaining { font-weight: 700; font-size: 1.05em; color: var(--primary-text-color); }
        .base { font-size: 0.78em; color: var(--secondary-text-color); }
        .empty { text-align: center; color: var(--secondary-text-color); padding: 12px 0; font-size: 0.9em; }
      </style>
      <ha-card>
        <div class="header">
          <img class="logo" src="/decathlon/decathlon-icon.png" alt="Decathlon" />
          <div>
            <div class="brand">${_esc(_t(this._hass, 'title'))}${fullName ? ` \u00b7 ${_esc(fullName)}` : ''}</div>
            ${cardNumber ? `<div class="sub">${_esc(_t(this._hass, 'card'))}: ${_esc(cardNumber)}</div>` : ''}
          </div>
        </div>
        <div class="chips">
          ${loyaltyPoints !== null ? `<span class="chip">\u2b50 <strong>${loyaltyPoints}</strong> ${_esc(_t(this._hass, 'loyalty_points'))}</span>` : ''}
          <span class="chip">\uD83C\uDF81 <strong>${_esc(_fmtAmount(giftBalance))}</strong></span>
          ${purchaseCount ? `<span class="chip">\uD83D\uDED2 <strong>${purchaseCount}</strong> ${_esc(_t(this._hass, 'purchases'))}</span>` : ''}
        </div>
        ${loyaltyCardHtml}
        ${lastPurchaseHtml}
        ${giftCardsHtml}
        ${loyaltyVouchersHtml}
      </ha-card>`;

  }

  getCardSize() { return 5; }
}

customElements.define('decathlon-card', DecathlonCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: 'decathlon-card',
  name: 'Decathlon Card',
  description: 'Displays your Decathlon gift cards, loyalty vouchers and last purchase.',
});
