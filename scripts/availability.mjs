#!/usr/bin/env node
/* =============================================================================
   Availability from Rent Manager: what each building has open, and its rent.

     node scripts/availability.mjs              update data/properties.json
     node scripts/availability.mjs --dry-run    say what would change, write nothing

   Signs in to Rent Manager's Web API as the website's read-only user, reads
   each building's units with their type, status, occupancy and market rent,
   and rewrites each building's "units" in data/properties.json, with
   "units_as_of" set to today. python3 scripts/build.py then turns that into
   pages; .github/workflows/availability.yml does both several times a day and
   publishes the result.

   How a unit's state is read is Charlotte Square's (50CharlotteSquare,
   functions/_lib/rentmanager.js), which learned this company's Rent Manager on
   its live data: the embeds it accepts, that an embed comes back only when it
   is named in fields too, and how its occupancy records say vacant, on notice,
   or being made ready. Keep the two in step.

   Settings, from the environment (GitHub: Settings → Secrets and variables → Actions):
     RM_USERNAME, RM_PASSWORD   the website's Rent Manager user (read-only)
     RM_COMPANY                 optional: the company code, "evolution" if not set
     RM_LOCATION_ID             optional: only for a company with several locations
     RM_BASE_URL                only for the local tests, which point it at a stub

   What it keeps and what it changes:
     - Only buildings with a Rent Manager ID ("pid") and no outside leasing site
       ("external") are touched; Charlotte Square keeps its own facts.
     - A unit is matched by its Rent Manager ID ("uid"); what was typed on a unit
       by hand, such as "note", stays with it. A unit whose Rent Manager name ends
       in "-F" is furnished: the site shows it without the "-F", noted Furnished.
     - A building's "hide_units" (unit numbers) keeps those off the site, for a
       home already spoken for before its lease is in Rent Manager.
     - Open means vacant, being made ready, or on notice with a move-out date
       still to come; those last two carry "available": the date.
     - A home whose "Show On Web" (a user-defined field on the unit in Rent
       Manager) says No is left off and named, whatever its status: the team
       turns it off when a home is rented, often before the lease is entered.
       Only while the field is in use (some unit says Yes); blank is not No.
       If it cannot be read, nothing is written.
     - A unit with no market rent is left off and named in the report.
     - Only homes: a garage, parking space, storage unit or the like (by its name
       or unit type) is never listed, and anything open at under $300 a month is
       left off and named, in case it is one under another name.
     - A home free more than 90 days from now is left off, and named, until it
       comes within 90 days: "Available now" should mean soon.
     - Nothing is written when the answer looks wrong: no open units anywhere
       while the site has some, or more open than a quarter of all units (and
       more than ten). Either is far likelier a permissions problem or a misread
       than real; --allow-empty and --allow-many override them.
   It only reads, and never prints the password, the token, or anything about
   a person. Its report names units only.
   ============================================================================= */
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const DATA = join(ROOT, 'data', 'properties.json');
export const SHEET = join(ROOT, 'data', 'vacancy-sheet.json');
/* The leasing team's LEASE WORKSHEETS, read by scripts/vacancy_sheet.py: for each building with a
   tab, the units it marks vacant and the rent to advertise (its Total Amount Due), which the team
   updates before Rent Manager. While it is at most STALE_DAYS old it decides which units a
   building lists and at what rent (Rent Manager gives size and bedrooms, and the rent where the
   worksheet has none); older than that, or for a building it does not name, Rent Manager's
   statuses, rents and Show On Web decide, as before. */
const STALE_DAYS = 3;

const PAGE = 1000;
const MAX_WAIT_S = 90;
const TRIES = 3;

// What this company's Rent Manager accepted on Charlotte Square's live checks
// (it refused MarketRents). An embed only comes back when named in fields too.
const BASE_FIELDS = ['UnitID', 'PropertyID', 'Name', 'SortOrder'];
const PLAIN_FIELDS = ['UnitTypeID', 'SquareFootage', 'Bedrooms', 'Bathrooms'];
const KNOWN_EMBEDS = ['UnitType', 'UnitStatuses', 'CurrentOccupancyStatus', 'CurrentUnitStatus', 'CurrentMarketRent'];
const FURNISHED = /\s*-\s*F$/i;

export class RMError extends Error {
  constructor(message, status = 0) { super(message); this.status = status; }
}

/* ---- Talking to Rent Manager ------------------------------------------------ */
export function client(env) {
  const companyCode = String(env.RM_COMPANY || 'evolution').trim().toLowerCase();
  if (!/^[a-z0-9-]+$/.test(companyCode)) throw new RMError('RM_COMPANY should be the company code alone, such as evolution.');
  if (!env.RM_USERNAME || !env.RM_PASSWORD) throw new RMError('RM_USERNAME and RM_PASSWORD are not set.');
  const base = String(env.RM_BASE_URL || `https://${companyCode}.api.rentmanager.com`).replace(/\/+$/, '');
  const state = { token: null, requests: 0, remaining: null, resetAt: null };
  const scrub = (s) => [env.RM_PASSWORD, state.token].filter((x) => x && String(x).length >= 4)
    .reduce((out, secret) => out.split(String(secret)).join('•••'), String(s));
  const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));

  async function send(method, path, body, token) {
    for (let attempt = 1; ; attempt++) {
      if (state.remaining !== null && state.remaining <= 0) {
        const left = state.resetAt === null ? null : (state.resetAt - Date.now()) / 1000;
        if (left === null || left > MAX_WAIT_S) throw new RMError('Rent Manager’s hourly request limit is used up; the next run carries on.', 429);
        await sleep(Math.max(0, left) + 1);
        state.remaining = null;
      }
      const headers = { Accept: 'application/json' };
      if (body !== undefined) headers['Content-Type'] = 'application/json';
      if (token) headers['X-RM12Api-ApiToken'] = token;
      let res;
      try {
        res = await fetch(base + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(60000) });
      } catch (err) {
        if (attempt < TRIES) { await sleep(2 * attempt); continue; }
        throw new RMError(`Rent Manager could not be reached (${scrub(err.message).slice(0, 200)}).`);
      }
      state.requests++;
      const n = (h) => { const v = res.headers.get(h); return v === null || v === '' || !Number.isFinite(Number(v)) ? null : Number(v); };
      if (n('X-RateRemaining') !== null) state.remaining = n('X-RateRemaining');
      if (n('X-RateTimeLeft') !== null) state.resetAt = Date.now() + n('X-RateTimeLeft') * 1000;
      const text = await res.text();
      if (res.status === 429 && attempt < TRIES && n('X-RateTimeLeft') !== null && n('X-RateTimeLeft') <= MAX_WAIT_S) {
        await sleep(n('X-RateTimeLeft') + 1); continue;
      }
      if (res.status >= 500 && attempt < TRIES) { await sleep(2 * attempt); continue; }
      let data = null;
      try { data = text ? JSON.parse(text) : null; } catch { data = text; }
      return { status: res.status, ok: res.ok, data, total: n('X-Total-Results') };
    }
  }

  function explain(r, what) {
    const said = r.data && typeof r.data === 'object' ? (r.data.UserMessage || r.data.Message || r.data.DeveloperMessage || '') : '';
    const tail = said ? ` Rent Manager said: "${scrub(String(said)).slice(0, 200)}"` : '';
    if (r.status === 401) return `Rent Manager did not accept the login. Check RM_USERNAME and RM_PASSWORD, that the user has Web API access, and, if the company has more than one location, RM_LOCATION_ID.${tail}`;
    if (r.status === 403) return `The website's Rent Manager user is not allowed to read ${what}. Give it read access to properties and units.${tail}`;
    if (r.status === 429) return 'Rent Manager’s hourly limit on API calls is used up. The next run will try again.';
    if (r.status >= 500) return `Rent Manager had a problem answering (${r.status}). The next run will try again.${tail}`;
    return `Rent Manager answered ${r.status} when asked for ${what}.${tail}`;
  }

  async function signIn() {
    // A secret pasted into GitHub or Vercel often brings a line break with it, which Rent
    // Manager refuses; no username or password ends in one.
    const body = { Username: String(env.RM_USERNAME).trim(), Password: String(env.RM_PASSWORD).replace(/^[\r\n]+|[\r\n]+$/g, '') };
    if (env.RM_LOCATION_ID) body.LocationID = Number(env.RM_LOCATION_ID);
    const r = await send('POST', '/Authentication/AuthorizeUser', body);
    if (!r.ok) throw new RMError(explain(r, 'a login'), r.status);
    const token = typeof r.data === 'string' ? r.data : r.data && (r.data.Token || r.data.ApiToken || r.data.APIToken || r.data.token);
    if (!token) throw new RMError('Rent Manager accepted the login but sent back no token.', r.status);
    state.token = String(token).replace(/^"+|"+$/g, '').trim();
  }

  async function get(path) {
    if (!state.token) await signIn();
    let r = await send('GET', path, undefined, state.token);
    if (r.status === 401) { await signIn(); r = await send('GET', path, undefined, state.token); }
    return r;
  }

  return { get, explain, state, scrub };
}

const asList = (data) => (Array.isArray(data) ? data
  : data && Array.isArray(data.Items) ? data.Items
  : data && typeof data === 'object' ? [data] : []);
const unique = (a) => [...new Set(a)];

/** A building's units with the fields and embeds asked for, all pages; through
 *  the property when this Rent Manager will not filter units by property. */
async function unitsOf(rm, pid, embeds) {
  const qs = `fields=${unique([...BASE_FIELDS, ...PLAIN_FIELDS, ...embeds]).join(',')}${embeds.length ? `&embeds=${embeds.join(',')}` : ''}`;
  const rows = [];
  for (let page = 1; page <= 50; page++) {
    let r = await rm.get(`/Units?filters=PropertyID,eq,${pid}&${qs}&pagesize=${PAGE}&pagenumber=${page}`);
    if (r.status === 400 && page === 1) {
      const alt = await rm.get(`/Properties/${pid}/Units?${qs}&pagesize=${PAGE}&pagenumber=${page}`);
      if (!alt.ok) return { error: r };     // not the filter, then: the fields or embeds were refused
      r = alt;
    }
    if (r.status === 404) return rows;
    if (!r.ok) return { error: r };
    const batch = asList(r.data);
    rows.push(...batch);
    if (batch.length < PAGE || (r.total !== null && rows.length >= r.total)) return rows;
  }
  return rows;
}

/** The embeds this Rent Manager accepts: all of them if it takes them together,
 *  otherwise each one it takes on its own (asked once, on the first building). */
async function acceptedEmbeds(rm, pid) {
  const all = await unitsOf(rm, pid, KNOWN_EMBEDS);
  if (Array.isArray(all)) return { embeds: KNOWN_EMBEDS, first: all };
  if (all.error.status !== 400) throw new RMError(rm.explain(all.error, 'units'), all.error.status);
  const ok = [];
  for (const e of KNOWN_EMBEDS) {
    const one = await unitsOf(rm, pid, [e]);
    if (Array.isArray(one)) ok.push(e);
  }
  return { embeds: ok, first: null };
}

/* ---- Reading a unit (Charlotte Square's normalize, kept in step) ------------ */
const pick = (...vals) => vals.find((v) => v !== undefined && v !== null && v !== '');
const toNum = (v) => {
  if (v === undefined || v === null || v === '') return null;
  const n = Number(String(v).replace(/[$,]/g, ''));
  return Number.isFinite(n) ? n : null;
};
const pos = (v) => { const n = toNum(v); return n && n > 0 ? n : null; };
const toDay = (v) => {
  if (!v) return null;
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(String(v));
  return m && !m[1].startsWith('0001') && !m[1].startsWith('1900') ? m[1] : null;
};
const nameOf = (o) => {
  if (!o || typeof o !== 'object') return o;
  const inner = [o.UnitStatusType, o.StatusType, o.OccupancyStatusType, o.Type].find((t) => t && typeof t === 'object');
  return pick(o.Name, o.StatusName, o.Description, typeof o.Status === 'string' ? o.Status : undefined, inner && pick(inner.Name, inner.Description));
};
function currentOf(list, today) {
  if (!Array.isArray(list) || !list.length) return null;
  const live = list.filter((x) => x && typeof x === 'object')
    .map((x) => ({ x, from: toDay(pick(x.StartDate, x.DateFrom, x.EffectiveDate)) || '0000', to: toDay(pick(x.EndDate, x.DateTo)) }))
    .filter((r) => r.from <= today && (!r.to || r.to >= today))
    .sort((a, b) => (a.from < b.from ? 1 : -1));
  return live.length ? live[0].x : null;
}
function currentRent(u, today) {
  const direct = pick(pos(typeof u.MarketRent === 'object' ? undefined : u.MarketRent), pos(u.Rent), pos(u.AskingRent), pos(u.AdvertisedRent), pos(u.DefaultRent));
  if (direct) return direct;
  const cur = [u.CurrentMarketRent, u.MarketRent].find((o) => o && typeof o === 'object' && !Array.isArray(o));
  if (cur) {
    const a = toNum(pick(cur.Amount, cur.MarketRent, cur.Rent));
    if (a) return a;
  }
  const list = pick(u.MarketRents, u.UnitMarketRents);
  if (Array.isArray(list) && list.length) {
    const live = list
      .map((r) => ({ amount: toNum(pick(r.Amount, r.MarketRent, r.Rent)), from: toDay(pick(r.DateFrom, r.FromDate, r.StartDate, r.EffectiveDate)) || '0000' }))
      .filter((r) => r.amount && r.from <= today)
      .sort((a, b) => (a.from < b.from ? 1 : -1));
    if (live.length) return live[0].amount;
  }
  const type = u.UnitType || {};
  return toNum(pick(type.MarketRent, type.Rent, type.DefaultRent));
}
function occupancyOf(u) {
  const o = u.CurrentOccupancyStatus;
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  return {
    hasType: 'OccupancyType' in o,
    type: typeof o.OccupancyType === 'string' ? o.OccupancyType.toLowerCase() : '',
    empty: !Object.keys(o).some((k) => o[k] !== null && o[k] !== '' && k !== 'MetaTag'),
    moveOut: toDay(pick(o.ExpectedMoveOutDate, o.MoveOutDate)),
    ended: toDay(o.EndDate),
  };
}
function fromTypeName(type, part) {
  const m = /(\d+)\s*(?:B|BR|BD|Bed(?:room)?s?)\s*\/\s*(\d+(?:\.\d+)?)\s*(?:B|BA|Bath(?:room)?s?)\b/i.exec(String(type && type.Name || ''));
  return m ? Number(m[part]) : undefined;
}
const NOT_FOR_RENT = /model|\bdown\b|offline|admin|employee|unavailable|not available|hold/;
const NOT_A_HOME = /garage|parking|carport|storage|locker|\bshed\b|\bspace\b|\bstall\b|commercial|retail/i;
const MIN_RENT = 300;          // a month; under it, parking or storage by another name
const SOON_DAYS = 90;
const RENTED = /rented|leased/;

/** One Rent Manager unit, read: its number, rooms, size, rent, and whether and when it is open. */
export function normalize(u, today) {
  const type = u.UnitType && typeof u.UnitType === 'object' ? u.UnitType : {};
  const id = pick(u.UnitID, u.Id, u.ID);
  if (id === undefined) return null;
  const fromList = currentOf(u.UnitStatuses, today) || currentOf(u.OccupancyStatuses, today);
  const t = String(pick(
    nameOf(u.CurrentOccupancyStatus), nameOf(u.OccupancyStatus), nameOf(u.CurrentUnitStatus),
    nameOf(u.UnitStatus), nameOf(u.VacancyStatus), nameOf(u.Vacancy), nameOf(fromList),
    typeof u.Status === 'string' ? u.Status : nameOf(u.Status), '',
  )).toLowerCase();
  const vacantFlag = pick(u.IsVacant, u.Vacant);
  // Order matters. "Vacant-Rented" and "Notice-Rented" are already leased; a
  // model, a down unit or an office is never for rent; "not ready" is empty
  // but being prepared, so it is open soon, not now. One step stricter than
  // Charlotte Square: a unit Rent Manager calls rented or leased is taken even
  // when its occupancy record still says vacant or on notice.
  let status = 'unknown';
  let occDate = null;
  const occ = occupancyOf(u);
  const rented = RENTED.test(t.replace(/un(rented|leased)/g, ''));
  if (rented) status = 'taken';
  else if (occ && (occ.hasType || occ.empty) && !NOT_FOR_RENT.test(t)) {
    if (/vacant/.test(occ.type) || occ.empty) status = 'vacant';
    else if (/future|pending|pre/.test(occ.type)) status = 'taken';
    else if (occ.ended && occ.ended < today) status = 'vacant';
    else if (occ.moveOut && occ.moveOut >= today) { status = 'notice'; occDate = occ.moveOut; }
    else status = 'taken';
    if (status === 'vacant' && /not ready|make[- ]?ready|unready/.test(t)) status = 'making-ready';
  }
  if (status !== 'unknown') { /* settled by the occupancy record */ }
  else if (NOT_FOR_RENT.test(t)) status = 'taken';
  else if (/occupied/.test(t)) status = 'taken';
  else if (/not ready|make[- ]?ready|unready/.test(t)) status = 'making-ready';
  else if (vacantFlag === true || /vacant|available|ready/.test(t)) status = 'vacant';
  else if (/notice|vacating|move[- ]?out/.test(t)) status = 'notice';
  else if (vacantFlag === false) status = 'taken';
  const statusObj = [u.CurrentOccupancyStatus, u.OccupancyStatus, u.CurrentUnitStatus, u.UnitStatus, u.Vacancy, fromList]
    .find((o) => o && typeof o === 'object' && !Array.isArray(o)) || {};
  const available = occDate || toDay(pick(u.AvailableDate, u.ReadyDate, u.DateAvailable, u.VacateDate, u.ExpectedMoveOutDate,
    statusObj.AvailableDate, statusObj.ReadyDate, statusObj === u.CurrentOccupancyStatus ? undefined : statusObj.EndDate, statusObj.Date));
  const name = String(pick(u.Name, u.UnitName, u.Number, id)).trim();
  return {
    id,
    unit: name,
    home: !NOT_A_HOME.test(`${name} ${type.Name || ''} ${type.Description || ''}`),
    beds: pick(pos(u.Bedrooms), pos(u.Beds), pos(type.Bedrooms), fromTypeName(type, 1)) ?? 0,
    baths: pick(pos(u.Bathrooms), pos(u.Baths), pos(type.Bathrooms), fromTypeName(type, 2)) ?? null,
    sqft: pick(pos(u.SquareFootage), pos(u.SqFt), pos(type.SquareFootage)) ?? null,
    rent: currentRent(u, today),
    status,
    available,
  };
}

export const isOpen = (n, today) => n.status === 'vacant' || n.status === 'making-ready'
  || (n.status === 'notice' && Boolean(n.available) && n.available > today);

/** A unit as data/properties.json lists it, keeping what was typed on it by hand. */
export function siteUnit(n, kept, today) {
  const furnished = FURNISHED.test(n.unit);
  const unit = { uid: n.id, unit: n.unit.replace(FURNISHED, ''), beds: Math.round(n.beds || 0) };
  if (n.baths) unit.baths = Number.isInteger(n.baths) ? n.baths : Math.round(n.baths * 2) / 2;
  if (n.sqft) unit.sqft = Math.round(n.sqft);
  else if (kept && kept.sqft) unit.sqft = kept.sqft;      // Rent Manager has no size for it: keep ours
  unit.rent = Math.round(n.rent);
  if (n.available && n.available > today) unit.available = n.available;
  for (const [k, v] of Object.entries(kept || {})) {
    if (!['uid', 'unit', 'beds', 'baths', 'sqft', 'rent', 'available'].includes(k)) unit[k] = v;
  }
  if (furnished && !unit.note) unit.note = 'Furnished';
  return unit;
}

/** A unit's name as both sides can agree on it: "4-F" and "4" are one, "1-1F" and "1-1", and the
 *  worksheet's "203" is Rent Manager's "203RV" at Water Street. */
export const unitKey = (s) => String(s).toUpperCase().replace(/\s+/g, '').replace(/(\d)-?F$/, '$1').replace(/(\d)RV$/, '$1');

/** The worksheet's list, when it is recent enough to trust; else null. */
export function sheetFor(sheet, today) {
  if (!sheet || !sheet.as_of || !sheet.buildings) return null;
  const age = (Date.parse(`${today}T12:00:00Z`) - Date.parse(`${sheet.as_of}T12:00:00Z`)) / 86400000;
  return age <= STALE_DAYS && age >= -1 ? sheet : null;
}

const natural = (s) => String(s).split(/(\d+)/).map((t) => (/^\d+$/.test(t) ? t.padStart(8, '0') : t)).join('');
const kind = (u) => (u.beds ? `${u.beds} bed` : 'studio');
const money = (n) => `$${Math.round(n).toLocaleString('en-US')}`;

/* ---- "Show On Web": the leasing team's switch for what goes on the website ------------
   A user-defined field on each unit in Rent Manager (beside "Show on Zillow?"). The team
   turns it to No when a home is rented, often before the lease or move-in is entered, so a
   No keeps a home off the site whatever its status says. Only once the field is in use: if
   no unit anywhere says Yes, it has not been set up and is ignored, rather than emptying
   the site. Blank is not No. */
const SHOW_ON_WEB = /^show\s*on\s*(the\s*)?web(site)?\??$/i;

/** UnitID → 'yes' | 'no' | null for one building, from its units' user-defined values. */
async function webSwitches(rm, pid) {
  const qs = `pagesize=${PAGE}&fields=UnitID,UserDefinedValues&embeds=UserDefinedValues`;
  let r = await rm.get(`/Units?filters=PropertyID,eq,${pid}&${qs}`);
  if (r.status === 404) return new Map();          // a building with no units
  if (r.status === 400) {                          // the filter, or the embed, refused: try through the property
    const alt = await rm.get(`/Properties/${pid}/Units?${qs}`);
    if (alt.ok) r = alt;
  }
  if (!r.ok) throw new RMError(`${rm.explain(r, `the "Show On Web" field of property ${pid}'s units`)} Nothing written, so a home switched off there cannot reappear.`, r.status);
  const out = new Map();
  for (const u of asList(r.data)) {
    const v = (Array.isArray(u.UserDefinedValues) ? u.UserDefinedValues : [])
      .find((x) => x && SHOW_ON_WEB.test(String(x.Name || x.FieldName || '').trim()));
    const said = v ? String(v.Value ?? '').trim().toLowerCase() : '';
    out.set(u.UnitID, /^(yes|y|true|1)$/.test(said) ? 'yes' : /^(no|n|false|0)$/.test(said) ? 'no' : null);
  }
  return out;
}

/** data, updated in place from each building's units as read. Returns the report.
 *  web: UnitID → 'yes' | 'no' | null, Show On Web for every building read; omitted, it is not used. */
export function apply(data, unitsByPid, today, web = null, sheet = null) {
  const webOn = Boolean(web && [...web.values()].includes('yes'));
  const report = [];
  const skipped = [];
  let total = 0;
  let open = 0;
  const soon = new Date(Date.parse(`${today}T12:00:00Z`) + SOON_DAYS * 86400000).toISOString().slice(0, 10);
  for (const p of data.properties) {
    // Charlotte Square leases from its own site: only its price range is ours to keep, from the
    // worksheet's vacant homes there (their Total Amount Due), dated as the worksheet is.
    if (p.external && sheet && Array.isArray(sheet.buildings[p.slug])) {
      const rents = sheet.buildings[p.slug].filter((e) => e && !e.commercial && Number(e.rent) >= MIN_RENT).map((e) => Math.round(Number(e.rent)));
      if (rents.length) {
        const range = [Math.min(...rents), Math.max(...rents)];
        if (JSON.stringify(range) !== JSON.stringify(p.rent_range)) {
          report.push(`${p.name}: rents ${money(range[0])} – ${money(range[1])} (${rents.length} open in the lease worksheet)`
            + (p.rent_range ? `, were ${money(p.rent_range[0])} – ${money(p.rent_range[1])}` : ''));
        }
        p.rent_range = range;
        p.rent_as_of = sheet.as_of;
      }
      continue;
    }
    if (p.external || !p.pid || !unitsByPid.has(p.pid)) continue;
    const readAll = unitsByPid.get(p.pid).map((u) => normalize(u, today)).filter(Boolean);
    const read = readAll.filter((n) => n.home);
    total += read.length;
    const hidden = new Set((p.hide_units || []).map(String));
    const kept = new Map((p.units || []).map((u) => [u.uid, u]));
    const units = [];
    // unit key → what the worksheet says of it ({rent, beds, baths, sqft, furnished}, any of them
    // missing); entries are those objects, or bare unit numbers in an older file.
    const has = (v) => v !== null && v !== undefined && Number.isFinite(Number(v));
    const entries = sheet && Array.isArray(sheet.buildings[p.slug]) ? sheet.buildings[p.slug] : null;
    const listed = entries
      ? new Map(entries.filter((e) => !(e && e.commercial)).map((e) => (typeof e === 'object' && e ? [unitKey(e.unit), e] : [unitKey(e), {}])))
      : null;
    // Commercial space the worksheet marks vacant: listed apart from the homes, at its rent; its
    // size from the worksheet, or Rent Manager's unit by that number (a non-home there).
    if (entries) {
      const before = JSON.stringify(p.commercial || []);
      const byKey = new Map(readAll.map((n) => [unitKey(n.unit), n]));
      const shops = entries.filter((e) => e && e.commercial && Number(e.rent) > 0).map((e) => {
        const rm = byKey.get(unitKey(e.unit));
        const sqft = has(e.sqft) ? Number(e.sqft) : rm && rm.sqft ? Math.round(rm.sqft) : null;
        // A listing price set by hand (properties.json "commercial_rent", e.g. "$2,550 + taxes")
        // stands over the worksheet's Total Amount Due, which can include the tax.
        const fixed = (p.commercial_rent || {})[String(e.unit)];
        const rent = fixed && Number(fixed.rent) > 0 ? Math.round(Number(fixed.rent)) : Math.round(Number(e.rent));
        return { unit: String(e.unit), ...(sqft ? { sqft } : {}), rent, ...(fixed && fixed.plus ? { plus: String(fixed.plus) } : {}), note: 'Commercial space' };
      });
      if (shops.length) p.commercial = shops; else delete p.commercial;
      if (JSON.stringify(p.commercial || []) !== before) {
        report.push(`${p.name}: commercial space ${shops.map((c) => `${c.unit} ${money(c.rent)}`).join(', ') || 'none open'}`);
      }
    }

    if (listed) {
      const known = new Set(read.map((n) => unitKey(n.unit)));
      for (const k of listed.keys()) if (!known.has(k)) skipped.push(`${p.name} unit ${k}: vacant in the lease worksheet, but Rent Manager has no home by that number`);
    }
    // The worksheet's units when it names this building (as vacant now: no "from" date); else Rent Manager's open ones.
    // The worksheet's rent, bedrooms, baths and size where it has them (it is updated first); Rent Manager's where not.
    const candidates = listed ? read.filter((x) => listed.has(unitKey(x.unit))).map((x) => {
      const w = listed.get(unitKey(x.unit));
      return { ...x, available: null, rent: Number(w.rent) > 0 ? Number(w.rent) : x.rent, beds: has(w.beds) ? Number(w.beds) : x.beds,
        baths: has(w.baths) ? Number(w.baths) : x.baths, sqft: has(w.sqft) ? Number(w.sqft) : x.sqft, furnished: w.furnished };
    })
      : read.filter((x) => isOpen(x, today));
    for (const n of candidates) {
      if (hidden.has(n.unit.replace(FURNISHED, ''))) continue;
      const label = `${p.name} unit ${n.unit.replace(FURNISHED, '')}`;
      if (!listed && webOn && web.get(n.id) === 'no') { skipped.push(`${label}: open by its status, but Show On Web is No in Rent Manager`); continue; }
      if (!n.rent) { skipped.push(`${label}: open, but no market rent in Rent Manager`); continue; }
      if (n.rent < MIN_RENT) { skipped.push(`${label}: open at ${money(n.rent)} a month, too little for a home (parking or storage?)`); continue; }
      if (n.available && n.available > soon) { skipped.push(`${label}: free from ${n.available}, more than ${SOON_DAYS} days off; listed once it is nearer`); continue; }
      const unit = siteUnit(n, kept.get(n.id), today);
      // Furnished, by the worksheet's "-F", when it names the building: on, or off again if it says unfurnished.
      if (n.furnished === true && !unit.note) unit.note = 'Furnished';
      if (n.furnished === false && unit.note === 'Furnished') delete unit.note;
      units.push(unit);
    }
    units.sort((a, b) => (natural(a.unit) < natural(b.unit) ? -1 : 1));
    open += units.length;
    const lines = [];
    const ids = new Set(units.map((u) => u.uid));
    for (const u of units) {
      const was = kept.get(u.uid);
      const when = u.available ? `, from ${u.available}` : '';
      if (!was) lines.push(`  + ${u.unit}: ${kind(u)}, ${money(u.rent)}${when}`);
      else if (was.rent !== u.rent) lines.push(`  ~ ${u.unit}: ${money(was.rent)} → ${money(u.rent)}`);
      else if (JSON.stringify(was) !== JSON.stringify(u)) lines.push(`  ~ ${u.unit}: details updated${when}`);
    }
    for (const [uid, was] of kept) if (!ids.has(uid)) lines.push(`  − ${was.unit}: no longer open`);
    if (lines.length) report.push(`${p.name} (${units.length} open)`, ...lines);
    p.units = units;
  }
  return { report, skipped, total, open, webOn };
}

export function todayInRochester(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
}

/* ---- What Rent Manager calls things: `node scripts/availability.mjs --inspect` -------
   Read-only, and safe for the Actions log. Rent Manager sends only the fields asked for by
   name and ignores names it does not know, so this asks for every likely name of its
   "post to web" switch and says which came back, with each unit's value; lists every field
   it sends for one unit, by name and kind; and tries the likely embeds one at a time.
   Values are shown only for fields whose names are about the web, posting or marketing,
   and never for anything about a person. It names unit numbers only and writes nothing. */
const WEB_FIELDS = ['PostToWeb', 'IsPostToWeb', 'PostedToWeb', 'IsPostedToWeb', 'PostUnitToWeb', 'IsPostUnitToWeb',
  'WebPost', 'IsWebPost', 'WebPosting', 'IsWebPosting', 'WebPosted', 'IsWebPosted', 'PostOnWeb', 'IsPostOnWeb',
  'ShowOnWeb', 'IsShowOnWeb', 'DisplayOnWeb', 'IsDisplayOnWeb', 'ShowOnWebsite', 'IsShowOnWebsite', 'PostToWebsite',
  'IsPostToWebsite', 'PostToInternet', 'IsPostToInternet', 'InternetPost', 'IsInternetPost', 'PostToILS', 'IsPostToILS',
  'IsAdvertised', 'Advertise', 'IsMarketed', 'IsListed', 'IsAvailableOnWeb', 'AvailableOnWeb', 'IsWebAvailable',
  'IsOnWeb', 'IsWebVisible', 'WebVisible', 'IsWeb', 'ExcludeFromWeb', 'IsExcludedFromWeb', 'HideFromWeb', 'IsHiddenFromWeb',
  'DoNotPostToWeb', 'PostingStatus', 'WebStatus', 'IsAvailableForWeb', 'AvailableForWeb', 'IsPostedOnline', 'IsOnline',
  'IsSyndicated', 'IsPosted', 'Posted', 'IsPost', 'PostDate', 'PostingDate', 'WebPostingDate', 'PostStartDate',
  'PostEndDate', 'PostingStartDate', 'PostingEndDate', 'IsVacancyListed', 'ShowOnVacancyList', 'IsShownOnVacancyList',
  'IsMarketingEnabled', 'MarketingStatus', 'IsActive', 'IsDown', 'IsModel', 'IsReady'];
const WEB_EMBEDS = ['UnitMarketing', 'Marketing', 'MarketingInformation', 'MarketingInfo', 'WebPosting', 'WebPostings', 'Postings',
  'UnitPostings', 'Posting', 'Listing', 'Listings', 'ILSListings', 'Advertising', 'UserDefinedValues', 'UnitUserDefinedValues',
  'Features', 'Amenities'];
const WEBBY = /web|post|internet|ils\b|advert|market|listing|listed|show|display|online|syndic|vacanc|publish|visible|hid|exclude|active|down|model|ready/i;
const PERSON = /tenant|lease|contact|owner|resident|person|user(?!defined)|phone|email|address|note|comment|ssn|birth|bank|account|history|first|last|full|middle|signer|agent|guarantor|occupant|emergency|vendor|employer|description|text/i;
const kindOf = (v) => (v === null ? 'null' : Array.isArray(v) ? `list of ${v.length}` : typeof v);
const shown = (k, v) => (v !== null && typeof v !== 'object' && WEBBY.test(k) && !PERSON.test(k) ? ` = ${String(v).slice(0, 40)}` : '');

async function inspect({ rm, data, log }) {
  const props = data.properties.filter((p) => p.pid && !p.external);
  // 1. The likely names of the switch, asked for all at once, for every building's units.
  const found = new Map();
  for (const p of props) {
    const r = await rm.get(`/Units?filters=PropertyID,eq,${p.pid}&fields=${[...BASE_FIELDS, ...WEB_FIELDS].join(',')}&pagesize=${PAGE}`);
    if (!r.ok) { log(`${p.name}: Rent Manager answered ${r.status} to the likely field names.`); continue; }
    for (const u of asList(r.data)) {
      for (const f of WEB_FIELDS) {
        if (!(f in u)) continue;
        if (!found.has(f)) found.set(f, []);
        found.get(f).push(`${p.name} ${String(u.Name || u.UnitID).trim()}=${kindOf(u[f]) === 'object' ? 'object' : String(u[f]).slice(0, 30)}`);
      }
    }
  }
  log(found.size ? `Of ${WEB_FIELDS.length} likely names, Rent Manager sent: ${[...found.keys()].join(', ')}` : `None of ${WEB_FIELDS.length} likely names came back.`);
  for (const [f, vals] of found) log(`  ${f}: ${vals.join('; ')}`);

  // 2. Every field it sends for one unit asked for on its own, by name and kind.
  const first = await rm.get(`/Units?filters=PropertyID,eq,${props[0].pid}&pagesize=1`);
  const id = asList(first.data)[0] && asList(first.data)[0].UnitID;
  if (id) {
    const one = await rm.get(`/Units/${id}`);
    const u = asList(one.data)[0] || {};
    log(`One unit on its own (${one.status}): ${Object.entries(u).filter(([k]) => k !== 'ApiUri').map(([k, v]) => `${k}: ${kindOf(v)}${shown(k, v)}`).join(', ')}`);
    // 3. The embeds a "post to web" switch might live in, one at a time.
    for (const e of WEB_EMBEDS) {
      const r = await rm.get(`/Units/${id}?embeds=${e}&fields=UnitID,${e}`);
      if (!r.ok) { log(`  embed ${e}: refused (${r.status})`); continue; }
      const v = (asList(r.data)[0] || {})[e];
      const row = Array.isArray(v) ? v[0] : v;
      const keys = row && typeof row === 'object' ? Object.entries(row).filter(([k]) => k !== 'ApiUri')
        .map(([k, x]) => `${k}: ${kindOf(x)}${shown(k, x)}`).join(', ') : kindOf(v);
      // A user-defined field shows its own name; its value only when that name is about the web.
      const udf = Array.isArray(v) ? v.filter((x) => x && typeof x === 'object' && (x.Name || x.FieldName))
        .map((x) => { const n = String(x.Name || x.FieldName); return `"${n.slice(0, 40)}"${WEBBY.test(n) && !PERSON.test(n) ? ` = ${String(x.Value ?? '').slice(0, 30)}` : ''}`; }) : [];
      log(`  embed ${e}: ${Array.isArray(v) ? `list of ${v.length}` : 'one'}; ${keys}${udf.length ? `; named: ${udf.join(', ')}` : ''}`);
    }
  }
  // 4. The units' own yes/no fields (user-defined values), building by building: how often each
  //    says what, and for every home the site lists now, what they say and when Rent Manager
  //    last posted it to online listings. Only fields whose names are about the web or listings.
  for (const p of props) {
    const r = await rm.get(`/Units?filters=PropertyID,eq,${p.pid}&pagesize=${PAGE}&fields=UnitID,Name,LastSuccessfulOnlineListingsPosting,UserDefinedValues&embeds=UserDefinedValues`);
    if (!r.ok) { log(`${p.name}: user-defined values not readable (${r.status}).`); continue; }
    const tally = {};
    const listed = new Set((p.units || []).map((u) => u.uid));
    const lines = [];
    for (const u of asList(r.data)) {
      const vals = (Array.isArray(u.UserDefinedValues) ? u.UserDefinedValues : [])
        .filter((v) => v && WEBBY.test(String(v.Name || '')) && !PERSON.test(String(v.Name || '')))
        .map((v) => [String(v.Name).trim(), String(v.Value ?? '').trim() || '(blank)']);
      for (const [n, v] of vals) { tally[n] = tally[n] || {}; tally[n][v] = (tally[n][v] || 0) + 1; }
      if (listed.has(u.UnitID)) {
        lines.push(`    listed ${String(u.Name).trim()}: ${vals.map(([n, v]) => `${n} ${v}`).join(', ') || 'no such fields'}`
          + `; last online-listings posting ${u.LastSuccessfulOnlineListingsPosting || 'never'}`);
      }
    }
    log(`${p.name}: ${Object.entries(tally).map(([n, c]) => `${n} ${Object.entries(c).map(([v, k]) => `${v} ×${k}`).join(' ')}`).join('; ') || 'no web fields'}`);
    lines.forEach((l) => log(l));
  }
  log(`${rm.state.requests} requests. Nothing written.`);
  return { written: false };
}

export async function run({ env = process.env, argv = process.argv.slice(2), file = DATA, now = new Date(), log = console.log } = {}) {
  const dry = argv.includes('--dry-run');
  const data = JSON.parse(readFileSync(file, 'utf8'));
  const today = todayInRochester(now);
  const rm = client(env);
  if (argv.includes('--inspect')) return inspect({ rm, data, log });
  const pids = data.properties.filter((p) => p.pid && !p.external).map((p) => p.pid);
  const before = data.properties.filter((p) => !p.external).reduce((s, p) => s + (p.units || []).length, 0);

  const { embeds, first } = await acceptedEmbeds(rm, pids[0]);
  const unitsByPid = new Map([[pids[0], first]]);
  for (const pid of pids) {
    if (unitsByPid.get(pid)) continue;
    const rows = await unitsOf(rm, pid, embeds);
    if (!Array.isArray(rows)) throw new RMError(rm.explain(rows.error, `the units of property ${pid}`), rows.error.status);
    unitsByPid.set(pid, rows);
  }
  if (!first) {   // the first building was only used to find the embeds; read it properly
    const rows = await unitsOf(rm, pids[0], embeds);
    if (!Array.isArray(rows)) throw new RMError(rm.explain(rows.error, `the units of property ${pids[0]}`), rows.error.status);
    unitsByPid.set(pids[0], rows);
  }

  const web = new Map();
  for (const pid of pids) for (const [id, v] of await webSwitches(rm, pid)) web.set(id, v);

  // The worksheet's list sits beside the data file (data/vacancy-sheet.json beside data/properties.json).
  let sheet = null;
  try { sheet = JSON.parse(readFileSync(join(dirname(file), 'vacancy-sheet.json'), 'utf8')); } catch { /* none yet */ }
  const fresh = sheetFor(sheet, today);

  const { report, skipped, total, open, webOn } = apply(data, unitsByPid, today, web, fresh);
  log(`Rent Manager: ${total} units read across ${pids.length} buildings, ${open} open; ${rm.state.requests} requests.`
    + (embeds.length < KNOWN_EMBEDS.length ? ` (It took only these embeds: ${embeds.join(', ') || 'none'}.)` : ''));
  if (!webOn) log('Show On Web: no unit says Yes, so it is not in use yet; homes are listed by their status alone.');
  if (sheet && !fresh) log(`Lease worksheet: last read ${sheet.as_of}, more than ${STALE_DAYS} days ago, so Rent Manager alone decides what is open.`);
  if (fresh) log(`Lease worksheet (read ${fresh.as_of}) decides which units are open in ${Object.keys(fresh.buildings).length} buildings; Rent Manager gives their rents.`);
  log(report.length ? report.join('\n') : 'No change to what is open or its rents.');
  skipped.forEach((s) => log(`Left off: ${s}`));
  if (open === 0 && before > 0 && !argv.includes('--allow-empty')) {
    throw new RMError(`Rent Manager shows nothing open anywhere, but the site lists ${before}. Nothing written: check the website user's permissions in Rent Manager, or run with --allow-empty if every building really is full.`);
  }
  if (open > Math.max(10, Math.ceil(total * 0.25)) && !argv.includes('--allow-many')) {
    throw new RMError(`Rent Manager shows ${open} of ${total} units open, more than a quarter. That is far likelier a misread than real, so nothing was written. Check a few in Rent Manager, then run with --allow-many if it is right.`);
  }
  if (dry) { log('Dry run: nothing written.'); return { report, written: false }; }
  data.units_as_of = today;
  writeFileSync(file, `${JSON.stringify(data, null, 1)}\n`);
  log(`Wrote data/properties.json (availability as of ${today}).`);
  return { report, written: true };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  run().catch((err) => {
    console.error(`Availability: ${err.message}`);
    process.exit(1);
  });
}
