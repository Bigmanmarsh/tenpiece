// Every currency the browser knows, plus two dollar coins people get paid in. Nothing here converts money.
const COINS = { USDT: 'Tether (dollar coin)', USDC: 'USD Coin (dollar coin)' };
const COMMON = ['NGN', 'USD', 'EUR', 'GBP', 'USDT', 'USDC', 'GHS', 'KES', 'ZAR', 'INR', 'CAD', 'AUD'];
const REGION = { NG: 'NGN', US: 'USD', GB: 'GBP', GH: 'GHS', KE: 'KES', ZA: 'ZAR', IN: 'INR', CA: 'CAD', AU: 'AUD', NZ: 'NZD', JP: 'JPY', CN: 'CNY', BR: 'BRL', MX: 'MXN', ID: 'IDR', PH: 'PHP', PK: 'PKR', BD: 'BDT', EG: 'EGP', MA: 'MAD', UG: 'UGX', TZ: 'TZS', RW: 'RWF', ET: 'ETB', ZM: 'ZMW', CM: 'XAF', SN: 'XOF', CI: 'XOF', BJ: 'XOF', TG: 'XOF', AE: 'AED', SA: 'SAR', TR: 'TRY', VN: 'VND', TH: 'THB', MY: 'MYR', SG: 'SGD', HK: 'HKD', KR: 'KRW', CH: 'CHF', SE: 'SEK', NO: 'NOK', DK: 'DKK', PL: 'PLN', CZ: 'CZK', HU: 'HUF', RO: 'RON', UA: 'UAH', IL: 'ILS', AR: 'ARS', CO: 'COP', CL: 'CLP', PE: 'PEN', DE: 'EUR', FR: 'EUR', ES: 'EUR', IT: 'EUR', NL: 'EUR', IE: 'EUR', PT: 'EUR', BE: 'EUR', AT: 'EUR', FI: 'EUR', GR: 'EUR' };
const ZONE = { 'Africa/Lagos': 'NGN', 'Africa/Accra': 'GHS', 'Africa/Nairobi': 'KES', 'Africa/Johannesburg': 'ZAR', 'Africa/Cairo': 'EGP', 'Africa/Kampala': 'UGX', 'Africa/Kigali': 'RWF', 'Europe/London': 'GBP', 'Asia/Kolkata': 'INR', 'Asia/Calcutta': 'INR' };
const names = new Intl.DisplayNames(['en'], { type: 'currency' });
const all = () => { try { return Intl.supportedValuesOf('currency').filter(c => !/^X(?!AF|OF|PF|CD)/.test(c)); } catch { return Object.values(REGION); } };
const name = c => COINS[c] || names.of(c) || c;

export function sign(code) { // what goes in front of the number
  if (COINS[code]) return code + ' ';
  try { const s = new Intl.NumberFormat('en', { style: 'currency', currency: code, currencyDisplay: 'narrowSymbol' }).formatToParts(1).find(p => p.type === 'currency').value; return /[a-z.]$/i.test(s) ? s + ' ' : s; } catch { return code + ' '; }
}
export const guess = () => ZONE[Intl.DateTimeFormat().resolvedOptions().timeZone] || REGION[(navigator.language.split('-').at(-1) || '').toUpperCase()] || 'USD';
export function fill(select, chosen, short) { // short: the code comes first, for narrow boxes
  const today = new Date().getFullYear(), group = (label, codes) => { const g = document.createElement('optgroup'); g.label = label; for (const c of codes) { const s = sign(c).trim(); g.append(new Option(short ? `${c} ${name(c)}` : `${name(c)} (${s === c ? c : `${c}, ${s}`})`, c)); } return g; };
  const live = [...new Set(all())].filter(c => !COMMON.includes(c) && !/\(\d{4}|\d{4}\)/.test(name(c)) && name(c) !== c).sort((a, b) => name(a).localeCompare(name(b)));
  select.replaceChildren(group('Used most', COMMON), group('All currencies', live)); select.value = chosen; if (!select.value) select.value = 'USD';
}
// "1,500", "1 500.75" and "1.500,75" all mean what the person meant
export function amount(text) {
  const k = /[\d.,]\s*(k|thousand|grand|m|mil|million|b|bn|billion)\b/i.exec(String(text)); if (k) return Math.round(+(String(text).replace(/[^\d.,]/g, '').replace(/,(?=\d{3})/g, '').replace(',', '.')) * { k: 1e3, t: 1e3, g: 1e3, m: 1e6, b: 1e9 }[k[1][0].toLowerCase()] * 100) / 100 || 0;   // 4.5m, 400k
  let s = String(text).replace(/[^\d.,]/g, ''); const last = Math.max(s.lastIndexOf('.'), s.lastIndexOf(',')), tail = s.length - last - 1;
  if (last >= 0 && tail > 0 && tail < 3) return +(s.slice(0, last).replace(/\D/g, '') + '.' + s.slice(last + 1)) || 0;
  return +s.replace(/\D/g, '') || 0;
}
export const pretty = n => n.toLocaleString('en', { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 });
export const short = n => n >= 1e9 ? (n / 1e9).toFixed(1).replace(/\.0$/, '') + 'b' : n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, '') + 'm' : n >= 1e4 ? Math.round(n / 1e3) + 'k' : pretty(Math.round(n));
