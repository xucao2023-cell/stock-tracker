
// scripts/update_prices.mjs
// Daily price updater for xucao2023-cell/stock-tracker.
//
// Sources:
//   - Tencent qt.gtimg.cn  → batch fetch A-share / HK / US (one HTTP call covers 20+ symbols)
//   - Yahoo v8/finance/chart → European tickers (3 sequential calls with 1500ms throttle)
//
// Usage:
//   node scripts/update_prices.mjs           # update + commit + push
//   node scripts/update_prices.mjs --dry-run # fetch + report only, no writes
//
// Runs in GitHub Actions on cron (see .github/workflows/update-prices.yml).

import { readFileSync, writeFileSync } from 'node:fs';
import { execSync } from 'node:child_process';
import iconv from 'iconv-lite';
import { fetchBmwQuote } from './bmw_tradegate_quote.mjs';
import { isUsStock, parseEtTimestamp, fetchLatestUsQuote, canReplaceQuote } from './latest_us_quote.mjs';
import { readTencentHkQuote, canReplaceHkQuote } from './tencent_hk_quote.mjs';
import { readTencentAQuote, canReplaceAQuote } from './tencent_a_quote.mjs';

const DRY_RUN = process.argv.includes('--dry-run');
const DATA_PATH = new URL('../data.json', import.meta.url);
const TENCENT_URL = 'https://qt.gtimg.cn/q=';
const YAHOO_URL = (sym) => `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&range=5d`;
const YAHOO_UA = 'Mozilla/5.0';
const YAHOO_THROTTLE_MS = 1500;
const SANITY_THRESHOLD = 0.5; // skip price if |new-old|/old > 50%

// FX (Frankfurter.app — ECB-backed, free, no key, no CORS).
// Cached for the duration of a single script run.
const FRANKFURTER_URL = (from, to) => `https://api.frankfurter.app/latest?from=${from}&to=${to}`;
const fxCache = new Map(); // key: `${from}->${to}` → { value, fetchedAt }
const FX_TTL_MS = 60_000;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- helpers ----------

// Map a stock's `code` field → Tencent symbol.
//   600036.SH  → sh600036      000858.SZ  → sz000858
//   00700.HK   → hk00700
//   AAPL.US    → usAAPL        (BRK.B.US → usBRKB)
//   AAPL       → usAAPL        (no-suffix US also accepted)
function toTencentCode(code) {
  const c = code.trim();
  if (/^\d{6}\.SH$/.test(c)) return 'sh' + c.slice(0, 6);
  if (/^\d{6}\.SZ$/.test(c)) return 'sz' + c.slice(0, 6);
  if (/^\d{5}\.HK$/.test(c)) return 'hk' + c.slice(0, 5);
  // bare Chinese A-share code (no suffix) — guess by leading digit
  if (/^\d{6}$/.test(c)) return (c.startsWith('6') ? 'sh' : 'sz') + c;
  // .US suffix (e.g. AAPL.US) — strip suffix + any dots (BRK.B.US → usBRKB)
  if (/^[A-Za-z.]+\.US$/.test(c)) return 'us' + c.replace(/\.US$/i, '').replace(/\./g, '').toUpperCase();
  // bare US ticker (AAPL, BRK.B) — just strip dots
  if (/^[A-Za-z.]+$/.test(c)) return 'us' + c.replace(/\./g, '').toUpperCase();
  return null; // not coverable by Tencent (e.g. .DE, .PA)
}

// Yahoo code — strip leading zero for HK (0700.HK not 00700.HK) and drop .US suffix.
// A-share / EU pass through unchanged.
function toYahooCode(code) {
  if (/^\d{5}\.HK$/.test(code)) {
    return code.replace(/^0+/, '') + '.HK'; // 00700.HK → 700.HK
  }
  if (/^[A-Za-z.]+\.US$/.test(code)) {
    return code.replace(/\.US$/i, '');
  }
  return code === 'AMS.AS' ? 'ASML.AS' : code;
}

function classifyMarket(code) {
  // Tencent covers: A-share (6-digit), HK (5-digit .HK), US (letters or .US).
  // Yahoo covers: everything else (.DE, .PA, etc.).
  const c = code.trim();
  // Validate the actual USD listing for SKHY ADS and MRVL/LITE ordinary shares.
  if (['SKHY.US', 'SKHY', 'MRVL.US', 'MRVL', 'LITE.US', 'LITE'].includes(c)) return 'yahoo';
  const isA = /^\d{6}(\.SH|\.SZ)?$/.test(c);
  const isHK = /^\d{5}\.HK$/.test(c);
  const isUS = /^[A-Za-z.]+(\.US)?$/.test(c) && !/\.(DE|PA|L|AS|NL|IT|ES|CH)$/i.test(c);
  if (isA || isHK || isUS) return 'tencent';
  return 'yahoo';
}

// FX rate cache: fetch once per (from,to) pair, reuse within a run.
async function getFxRate(from, to) {
  if (from === to) return 1;
  const key = `${from}->${to}`;
  const cached = fxCache.get(key);
  if (cached && Date.now() - cached.fetchedAt < FX_TTL_MS) return cached.value;
  const res = await fetch(FRANKFURTER_URL(from, to));
  if (!res.ok) throw new Error(`Frankfurter ${from}→${to} HTTP ${res.status}`);
  const j = await res.json();
  const rate = j?.rates?.[to];
  if (!Number.isFinite(rate)) throw new Error(`Frankfurter no ${to} rate in ${from}→${to} response`);
  fxCache.set(key, { value: rate, date: j.date, fetchedAt: Date.now() });
  return rate;
}

// Convert upstream quote currency to the stock's configured display currency.
//   - LSE-listed (.L) codes: Yahoo returns GBP → EUR
//   - HK codes (.HK) in Trade Republic: Tencent returns HKD → EUR
//   - US codes (.US) in Trade Republic: Tencent returns USD → EUR
//   - Korean ordinary shares (.KS) displayed in USD: KRW → USD
function needsFxConversion(stock) {
  if (stock.code.endsWith('.KS') && stock.currency === '$') return { from: 'KRW', to: 'USD' };
  if (stock.currency !== '€') return null; // not targeted to EUR
  // Groups that should report in EUR (regardless of native quote currency)
  const EUR_TARGET_GROUPS = new Set(['Trade Republic', 'watch_TR']);
  if (!EUR_TARGET_GROUPS.has(stock.group)) return null;
  if (stock.code.endsWith('.L')) return { from: 'GBP', to: 'EUR' };
  if (stock.code.endsWith('.HK')) return { from: 'HKD', to: 'EUR' };
  if (stock.code.endsWith('.US')) return { from: 'USD', to: 'EUR' };
  return null; // already EUR (e.g. .DE, .PA, .AS codes already trade in EUR)
}

// ---------- API fetchers ----------

async function fetchTencentBatch(tencentSymbols) {
  if (tencentSymbols.length === 0) return {};
  const url = TENCENT_URL + tencentSymbols.join(',');
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Tencent HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  const text = iconv.decode(buf, 'gbk'); // names are GBK; prices are ASCII so unaffected
  const out = {};
  // Response format: v_sh600036="1~name~code~price~...";v_sz000858="...";v_usAAPL="200~...";
  // Symbol can be lowercase prefix + mixed-case letters (usAAPL, usBRKB).
  const re = /v_([A-Za-z][\w]*)="([^"]*)"/g;
  let m;
  while ((m = re.exec(text)) !== null) {
    const sym = m[1];
    const fields = m[2].split('~');
    if (fields.length < 4) continue;
    const price = parseFloat(fields[3]);
    if (!Number.isFinite(price) || price <= 0) continue;
    if (/^hk\d{5}$/.test(sym)) {
      const quote = readTencentHkQuote(sym, fields);
      if (quote) out[sym] = quote;
    } else if (/^(sh|sz)\d{6}$/.test(sym)) {
      const quote = readTencentAQuote(sym, fields);
      if (quote) out[sym] = quote;
    } else {
      out[sym] = { price, name: fields[1], marketTime:/^us/.test(sym) ? parseEtTimestamp(fields[30]) : null };
    }
  }
  return out;
}

async function fetchYahooOne(symbol, attempt = 0) {
  // Alternate query1 / query2 for load balancing; retry once on 429.
  const host = (attempt + symbol.charCodeAt(0)) % 2 === 0 ? 'query1' : 'query2';
  const url = `https://${host}.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(toYahooCode(symbol))}?interval=1d&range=5d`;
  const res = await fetch(url, { headers: { 'User-Agent': YAHOO_UA } });
  if (res.status === 429 && attempt < 2) {
    await sleep(2000 * (attempt + 1));
    return fetchYahooOne(symbol, attempt + 1);
  }
  if (!res.ok) throw new Error(`Yahoo ${symbol} HTTP ${res.status}`);
  const j = await res.json();
  const r = j?.chart?.result?.[0];
  const rawPrice = r?.meta?.regularMarketPrice;
  const price = r?.meta?.currency === 'GBp' ? rawPrice / 100 : rawPrice;
  const prev  = r?.meta?.chartPreviousClose;
  const currency = r?.meta?.currency === 'GBp' ? 'GBP' : r?.meta?.currency;
  if (!Number.isFinite(price)) throw new Error(`Yahoo ${symbol} no price in response`);
  return { price, prev, currency, symbol: r.meta.symbol, marketTime: r.meta.regularMarketTime };
}

// ---------- main ----------

async function main() {
  const t0 = Date.now();
  const raw = readFileSync(DATA_PATH, 'utf8');
  const data = JSON.parse(raw);
  const stocks = data.stocks;
  console.log(`[update_prices] ${stocks.length} stocks, dry-run=${DRY_RUN}`);

  // Build batches
  const tencentByStock = []; // [{stock, tencentSym}]
  const yahooSymbols = [];    // [{stock, code}]
  const usSymbols = [];
  for (const s of stocks) {
    if (isUsStock(s.code)) {
      usSymbols.push(s.code);
      tencentByStock.push({stock:s,tencentSym:toTencentCode(s.code)});
      continue;
    }
    const market = classifyMarket(s.code);
    if (market === 'tencent') {
      const ts = toTencentCode(s.code);
      if (ts) tencentByStock.push({ stock: s, tencentSym: ts });
      else yahooSymbols.push({ stock: s, code: s.code });
    } else {
      yahooSymbols.push({ stock: s, code: s.code });
    }
  }
  console.log(`[update_prices] ${tencentByStock.length} via Tencent (batch), ${yahooSymbols.length} via Yahoo`);

  // Tencent: batch into chunks of 60 (server limit, generous)
  const TENCENT_CHUNK = 60;
  const tencentPrices = {};
  for (let i = 0; i < tencentByStock.length; i += TENCENT_CHUNK) {
    const chunk = tencentByStock.slice(i, i + TENCENT_CHUNK);
    const syms = chunk.map((c) => c.tencentSym);
    try {
      const got = await fetchTencentBatch(syms);
      Object.assign(tencentPrices, got);
    } catch (e) {
      console.warn(`[tencent] batch failed: ${e.message}`);
    }
  }

  // Yahoo: sequential with throttle
  const yahooPrices = {};
  for (let i = 0; i < yahooSymbols.length; i++) {
    const { code } = yahooSymbols[i];
    if (i > 0) await sleep(YAHOO_THROTTLE_MS);
    try {
      yahooPrices[code] = code === 'BMW.DE' ? await fetchBmwQuote() : await fetchYahooOne(code);
    } catch (e) {
      console.warn(`[yahoo] ${code} failed: ${e.message}`);
    }
  }

  // Compare actual reported timestamps across regular, pre-market and post-market.
  // Tencent remains a timestamped regular-session fallback for source outages.
  const usPrices = {};
  for (const [i,code] of usSymbols.entries()) {
    if (i > 0) await sleep(YAHOO_THROTTLE_MS);
    const regular = tencentPrices[toTencentCode(code)];
    const fallback = regular?.marketTime ? {
      symbol:toYahooCode(code),currency:'USD',price:regular.price,marketTime:regular.marketTime,
      session:'regular',source:'Tencent regular quote',sourceUrl:TENCENT_URL+toTencentCode(code),
      timestampType:'Regular-session last-trade time, America/New_York',timestampPrecision:'second',priority:40
    } : null;
    try {
      const quote = await fetchLatestUsQuote(code,{fallback,log:message=>console.warn('[latest-us] '+message)});
      usPrices[code] = quote;
      console.log(`[latest-us] ${code} ${quote.session} ${quote.price} USD asof=${new Date(quote.marketTime*1000).toISOString()} source=${quote.source}`);
    } catch (error) {
      console.warn(`[latest-us] ${code} failed: ${error.message}`);
    }
  }

  // FX: pre-fetch rates for any stock needing conversion.
  const fxStocks = stocks.map((s) => ({ stock: s, pair: needsFxConversion(s) })).filter((x) => x.pair);
  const fxRates = new Map(); // `${from}->${to}` → conversion rate
  if (fxStocks.length > 0) {
    const pairs = new Map(fxStocks.map(({pair}) => [`${pair.from}->${pair.to}`, pair]));
    for (const [key, {from, to}] of pairs) {
      try {
        const rate = await getFxRate(from, to);
        fxRates.set(key, rate);
      } catch (e) {
        console.warn(`[fx] FX fetch failed for ${from}→${to}: ${e.message}`);
      }
    }
    for (const [key, rate] of fxRates) {
      const codes = fxStocks.filter(({pair}) => `${pair.from}->${pair.to}` === key).map((x) => x.stock.code).join(', ');
      console.log(`[fx] ${key} = ${rate} (will convert: ${codes})`);
    }
    const missing = fxStocks.filter(({pair}) => !fxRates.has(`${pair.from}->${pair.to}`)).map((x) => x.stock.code);
    if (missing.length > 0) console.warn(`[fx] SKIP (no FX): ${missing.join(', ')}`);
  }

  // Apply updates
  let updated = 0, skipped = 0, failed = 0;
  const report = [];
  for (const s of stocks) {
    let newPrice = null;
    let src = null;

    const market = classifyMarket(s.code);
    const usStock = isUsStock(s.code);
    if (usStock) {
      const quote = usPrices[s.code];
      if (quote && !canReplaceQuote(s,quote)) {
        report.push(`${s.code} SKIP (upstream quote is older than stored quote timestamp)`);
        skipped++;
        continue;
      }
      if (quote) {
        const pair = needsFxConversion(s), key = pair && `${pair.from}->${pair.to}`;
        if (s.currency === '$') newPrice = quote.price;
        else if (s.currency === '€' && pair && fxRates.has(key)) newPrice = quote.price * fxRates.get(key);
        src = quote.source + ':' + quote.session + (pair ? '+fx' : '');
      }
    } else if (market === 'tencent') {
      const ts = toTencentCode(s.code);
      const got = tencentPrices[ts];
      if (got) {
        if (s.code.endsWith('.HK') && !canReplaceHkQuote(s, got)) {
          report.push(`${s.code} SKIP (wrong HK security/currency or older quote timestamp)`);
          skipped++;
          continue;
        }
        if (/^\d{6}\.(SH|SZ)$/.test(s.code) && !canReplaceAQuote(s, got)) {
          report.push(`${s.code} SKIP (wrong A-share security/currency or older quote timestamp)`);
          skipped++;
          continue;
        }
        newPrice = got.price;
        src = 'tencent';
        // FX: Tencent reports in source currency (HKD for .HK, USD for .US,
        // CNY for .SH/.SZ, etc.). For TR group stocks targeting EUR, convert.
        const fxSrc = needsFxConversion(s);
        const fxKey = fxSrc && `${fxSrc.from}->${fxSrc.to}`;
        if (fxSrc && fxRates.has(fxKey)) {
          newPrice = newPrice * fxRates.get(fxKey);
          src = 'tencent+fx';
        } else if (fxSrc) {
          newPrice = null; // FX unavailable → SKIP
        }
      }
    } else {
      const got = yahooPrices[s.code];
      if (got) {
        const previousQuote = Date.parse(s.priceAsOf || '');
        if (!(got.marketTime > 0) || got.marketTime * 1000 > Date.now() + 300000 ||
            (Number.isFinite(previousQuote) && got.marketTime * 1000 < previousQuote)) {
          report.push(`${s.code} SKIP (missing, future or older Yahoo quote timestamp)`);
          skipped++;
          continue;
        }
        if (s.code !== 'BMW.DE' && got.symbol !== toYahooCode(s.code)) {
          report.push(`${s.code} SKIP (Yahoo security mismatch)`);
          failed++;
          continue;
        }
        const expectedCurrency = needsFxConversion(s)?.from || ({'€':'EUR','$':'USD','¥':'CNY','HK$':'HKD'}[s.currency]);
        if (got.currency !== expectedCurrency) {
          report.push(`${s.code} SKIP (Yahoo currency mismatch)`);
          failed++;
          continue;
        }
        if (s.code === 'WAF.DE') {
          const previousTime = Date.parse(s.priceAsOf || '');
          if (got.symbol !== 'WAF.DE' || got.currency !== 'EUR' || s.currency !== '€' ||
              !Number.isFinite(got.marketTime) ||
              (Number.isFinite(previousTime) && got.marketTime * 1000 < previousTime)) {
            report.push('WAF.DE SKIP (wrong security/currency or older quote timestamp)');
            skipped++;
            continue;
          }
        }
        if (s.code === 'BMW.DE') {
          const previousTime = Date.parse(s.priceAsOf || '');
          if (got.symbol !== 'BMW.DE' || got.currency !== 'EUR' || got.isin !== 'DE0005190003' ||
              s.currency !== '€' || !Number.isFinite(got.marketTime) ||
              (Number.isFinite(previousTime) && got.marketTime * 1000 < previousTime)) {
            report.push('BMW.DE SKIP (wrong security/currency or older quote-page timestamp)');
            skipped++;
            continue;
          }
        }
        if (['SKHY.US', 'SKHY', 'MRVL.US', 'MRVL', 'LITE.US', 'LITE'].includes(s.code) &&
            (got.currency !== 'USD' || got.symbol !== toYahooCode(s.code))) {
          report.push(`${s.code} SKIP (expected actual ${toYahooCode(s.code)} quote in USD)`);
          failed++;
          continue;
        }
        if (['MRVL.US', 'MRVL', 'LITE.US', 'LITE'].includes(s.code)) {
          const previousTime = Date.parse(s.priceAsOf || '');
          if (!Number.isFinite(got.marketTime) ||
              (Number.isFinite(previousTime) && got.marketTime * 1000 < previousTime)) {
            report.push(`${s.code} SKIP (missing or older quote timestamp)`);
            skipped++;
            continue;
          }
        }
        newPrice = got.price;
        src = s.code === 'BMW.DE' ? 'Tradegate BSX EUR ordinary share' : 'yahoo';
        // FX: Yahoo reports in source currency (GBP for .L, EUR for .DE/.PA/.AS).
        // For TR group .L stocks targeting EUR, convert.
        const fxSrc = needsFxConversion(s);
        const fxKey = fxSrc && `${fxSrc.from}->${fxSrc.to}`;
        if (fxSrc && fxRates.has(fxKey)) {
          newPrice = newPrice * fxRates.get(fxKey);
          src = 'yahoo+fx';
        } else if (fxSrc) {
          newPrice = null; // FX unavailable → SKIP
        }
      }
    }

    if (newPrice == null) {
      report.push(`${s.code.padEnd(10)} ${s.name.padEnd(10)} SKIP (no quote)`);
      failed++;
      continue;
    }

    const oldPrice = s.price;
    if (oldPrice > 0) {
      const diff = Math.abs(newPrice - oldPrice) / oldPrice;
      if (diff > SANITY_THRESHOLD) {
        report.push(
          `${s.code.padEnd(10)} ${s.name.padEnd(10)} SKIP (sanity: ${oldPrice} → ${newPrice}, Δ ${(diff * 100).toFixed(1)}%)`
        );
        skipped++;
        continue;
      }
    }

    const parsedFormatted = Math.round(newPrice * 100) / 100;
    const formatted = String(parsedFormatted);
    report.push(
      `${s.code.padEnd(10)} ${s.name.padEnd(10)} ${String(oldPrice).padEnd(10)} → ${formatted.padEnd(10)} (${src})`
    );
    if (!DRY_RUN) {
      s.price = parsedFormatted;
      if (/^\d{6}\.(SH|SZ)$/.test(s.code)) {
        const q = tencentPrices[toTencentCode(s.code)];
        s.priceSource = q.source;
        s.priceSourceUrl = q.sourceUrl;
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceObservedAt = new Date().toISOString();
        s.priceSession = q.session;
        s.priceTimestampType = q.timestampType;
        s.priceTimestampPrecision = q.timestampPrecision;
        s.priceNative = {symbol:q.symbol,currency:'CNY',price:q.price};
        s.priceFx = {from:'CNY',to:'CNY',rate:1,date:null,source:'Same currency; no conversion'};
        console.log(`[${s.code === '603195.SH' ? 'gongniu-quote' : s.code === '600900.SH' ? 'cypc-quote' : 'a-quote'}] symbol=${q.symbol} currency=CNY price=${s.price} asof=${s.priceAsOf} source=${q.source}`);
      }
      if (s.code.endsWith('.HK')) {
        const q = tencentPrices[toTencentCode(s.code)], pair = needsFxConversion(s);
        const fx = pair && fxCache.get(`${pair.from}->${pair.to}`);
        s.priceSource = q.source + (pair ? '; Frankfurter/ECB conversion to EUR' : '');
        s.priceSourceUrl = q.sourceUrl;
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceObservedAt = new Date().toISOString();
        s.priceSession = q.session;
        s.priceTimestampType = q.timestampType;
        s.priceTimestampPrecision = q.timestampPrecision;
        s.priceNative = {symbol:q.symbol,currency:q.currency,price:q.price};
        if (s.security?.isin) s.priceNative.isin = s.security.isin;
        s.priceFx = pair && fx ? {from:pair.from,to:pair.to,rate:fx.value,date:fx.date,
          source:FRANKFURTER_URL(pair.from,pair.to)} : {from:'HKD',to:'HKD',rate:1,date:null,source:'Same currency; no conversion'};
        console.log(`[hk-quote] symbol=${q.symbol} currency=HKD native=${q.price} display=${s.price} ${s.currency} asof=${s.priceAsOf} fx=${fx?.value} fxDate=${fx?.date}`);
      }
      if (usStock) {
        const q = usPrices[s.code], pair = needsFxConversion(s);
        const fx = pair && fxCache.get(`${pair.from}->${pair.to}`);
        s.priceSource = q.source + (pair ? '; Frankfurter/ECB conversion to EUR' : '');
        s.priceSourceUrl = q.sourceUrl;
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceObservedAt = new Date().toISOString();
        s.priceSession = q.session;
        s.priceTimestampType = q.timestampType;
        s.priceTimestampPrecision = q.timestampPrecision;
        s.priceNative = {symbol:q.symbol,currency:'USD',price:q.price};
        s.priceFx = pair && fx ? {from:pair.from,to:pair.to,rate:fx.value,date:fx.date,
          source:FRANKFURTER_URL(pair.from,pair.to)} : {from:'USD',to:'USD',rate:1,date:null,source:'Same currency; no conversion'};
        if (q.regularQuote?.price > 0 && q.regularQuote?.marketTime > 0) {
          s.priceRegularQuote = {price:q.regularQuote.price,currency:'USD',asOf:new Date(q.regularQuote.marketTime * 1000).toISOString()};
        }
      }
      if (s.code === 'WAF.DE') {
        const q = yahooPrices[s.code];
        s.priceSource = 'Yahoo WAF.DE Xetra ordinary share quote (EUR)';
        s.priceSourceUrl = YAHOO_URL('WAF.DE');
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceTimestampType = 'Exchange regular-market quote time';
        s.priceObservedAt = new Date().toISOString();
        s.priceNative = {symbol:'WAF.DE', isin:'DE000WAF3001', currency:'EUR', price:q.price};
        s.priceFx = {from:'EUR', to:'EUR', rate:1, date:null, source:'Same currency; no conversion'};
        console.log(`[waf-quote] symbol=WAF.DE currency=EUR price=${s.price} asof=${s.priceAsOf}`);
      }
      if (s.code === 'BMW.DE') {
        const q = yahooPrices[s.code];
        s.priceSource = q.source;
        s.priceSourceUrl = q.sourceUrl;
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceTimestampType = q.timestampType;
        s.priceObservedAt = new Date().toISOString();
        s.priceNative = {symbol:q.symbol, isin:q.isin, currency:q.currency, price:q.price};
        s.priceFx = {from:'EUR', to:'EUR', rate:1, date:null, source:'Same currency; no conversion'};
      }
      if (!usStock && market === 'yahoo' && !['BMW.DE', 'WAF.DE'].includes(s.code)) {
        const q = yahooPrices[s.code], pair = needsFxConversion(s);
        const fx = pair && fxCache.get(`${pair.from}->${pair.to}`);
        s.priceSource = `Yahoo ${q.symbol} quote` + (pair ? '; Frankfurter/ECB conversion to EUR' : '');
        s.priceSourceUrl = YAHOO_URL(toYahooCode(s.code));
        s.priceAsOf = new Date(q.marketTime * 1000).toISOString();
        s.priceObservedAt = new Date().toISOString();
        s.priceTimestampType = 'Exchange regular-market quote time';
        s.priceTimestampPrecision = 'second';
        s.priceSession = 'regular';
        s.priceNative = {symbol:q.symbol, currency:q.currency, price:q.price};
        s.priceFx = pair && fx ? {from:pair.from,to:pair.to,rate:fx.value,date:fx.date,source:FRANKFURTER_URL(pair.from,pair.to)}
          : {from:q.currency,to:q.currency,rate:1,date:null,source:'Same currency; no conversion'};
      }
      if (!usStock && ['SKHY.US', 'SKHY', 'MRVL.US', 'MRVL', 'LITE.US', 'LITE'].includes(s.code)) {
        const quote = yahooPrices[s.code];
        const pair = needsFxConversion(s);
        const fx = pair && fxCache.get(`${pair.from}->${pair.to}`);
        s.priceSource = `Yahoo ${quote.symbol} actual ${quote.symbol === 'SKHY' ? 'ADS ' : ''}quote (USD)${pair ? '; Frankfurter/ECB conversion to EUR' : ''}`;
        if (Number.isFinite(quote?.marketTime)) {
          s.priceAsOf = new Date(quote.marketTime * 1000).toISOString();
        }
        if (['MRVL.US', 'MRVL', 'LITE.US', 'LITE'].includes(s.code)) {
          s.priceNative = {symbol: quote.symbol, currency: quote.currency, price: quote.price};
          if (pair && fx) {
            s.priceFx = {from: pair.from, to: pair.to, rate: fx.value, date: fx.date,
              source: FRANKFURTER_URL(pair.from, pair.to)};
          }
          if (s.code === 'LITE.US' || s.code === 'LITE') {
            s.priceSourceUrl = YAHOO_URL(quote.symbol);
            s.priceTimestampType = 'Exchange regular-market quote time';
            console.log(`[lite-quote] symbol=${quote.symbol} currency=${quote.currency} native=${quote.price} EUR=${s.price} asof=${s.priceAsOf} fx=${fx?.value} fxDate=${fx?.date}`);
          }
        }
      }
    }
    updated++;
  }

  console.log('\n=== update report ===');
  for (const line of report) console.log(line);
  console.log(
    `\n=== summary: updated=${updated} skipped=${skipped} failed=${failed} (${((Date.now() - t0) / 1000).toFixed(1)}s) ===`
  );

  if (DRY_RUN) {
    console.log('\n[dry-run] not writing data.json');
    return;
  }
  if (updated === 0) {
    console.log('\n[abort] no updates — skipping commit');
    return;
  }

  // Bump updatedAt to ISO 8601 UTC with ms precision (matches existing format).
  data.updatedAt = new Date().toISOString();

  // Pretty-print with 2-space indent + trailing newline to match existing style.
  writeFileSync(DATA_PATH, JSON.stringify(data, null, 2) + '\n');

  // Commit & push
  try {
    execSync('git config user.name "github-actions[bot]"', { cwd: new URL('..', import.meta.url), stdio: 'inherit' });
    execSync('git config user.email "41898282+github-actions[bot]@users.noreply.github.com"', { cwd: new URL('..', import.meta.url), stdio: 'inherit' });
    execSync('git add data.json', { cwd: new URL('..', import.meta.url), stdio: 'inherit' });
    execSync(
      `git commit -m "sync: 自动更新最新行情 @ ${data.updatedAt}"`,
      { cwd: new URL('..', import.meta.url), stdio: 'inherit' }
    );
    execSync('git push origin main', { cwd: new URL('..', import.meta.url), stdio: 'inherit' });
  } catch (e) {
    console.error('[git] push failed:', e.message);
    process.exit(2);
  }

  // Purge jsDelivr CDN cache (HANDOFF 第九节踩坑：path 必须是数组)
  try {
    const purgeRes = await fetch('https://purge.jsdelivr.net/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: ['/gh/xucao2023-cell/stock-tracker/data.json'] }),
    });
    const purgeText = await purgeRes.text();
    console.log(`[jsdelivr-purge] status=${purgeRes.status} body=${purgeText.slice(0, 200)}`);
  } catch (e) {
    console.warn('[jsdelivr-purge] failed (non-fatal):', e.message);
  }
}

main().catch((e) => {
  console.error('[fatal]', e);
  process.exit(1);
});
