/* =============================================================================
   The holiday promotion email: $500 off the first month and a $100 Visa gift
   card on new leases signed in December 2026 (data/deals.json holiday_promo).

   Who gets it: everyone who has sent an enquiry through the website (spam is
   held apart and never counted), less
     - anyone who rents from us now or has a lease starting: every address on a
       current or future tenant in Rent Manager, read fresh before each batch
       and compared in memory, never stored;
     - anyone who unsubscribed, or whose address bounced or marked us as spam;
     - our own addresses (staff test enquiries);
     - anyone it already went to.
   If Rent Manager cannot be read, or says there are no residents at all,
   nothing is sent.

   How it goes: a test to the office first (sendTest); the list send is refused
   until a test has gone in the last week. Then sendBatch sends the next 50 at a
   time, through Resend's batch endpoint, each email with its own unsubscribe
   link (and the one-click unsubscribe header Gmail and Yahoo ask for). Each
   address is claimed in campaign_sends before its email goes, so a second
   press of Send, or two people pressing it, cannot mail anyone twice.
   ============================================================================= */
'use strict';

const { CONFIG, esc, sendEmail, replyTo } = require('./leads.js');
const { greetName, prefsFor } = require('./confirm.js');
const { residentEmails } = require('./rentmanager.js');

const PROMO = CONFIG.holiday_promo || {};       // from data/deals.json, by scripts/build.py (data/ is not deployed)
const NAME = 'holiday-2026';
const TEST_TO = 'gianni@evolution24.net';
const BATCH = 50;
const TEST_WITHIN = 7 * 86400;
const OURS = /@(evolution24\.net|charlottesquareroc\.com)$/i;
const ADDRESS = /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[a-z]{2,}$/i;
const PHONE = CONFIG.office_phone;
const PHONE_TEL = `+1${PHONE.replace(/[^\d]/g, '')}`;
const STREET = CONFIG.office_address;
const ORIGIN = 'https://evolution24.net';
const UTM = `utm_source=email&utm_medium=email&utm_campaign=${NAME}`;

const now = () => Math.floor(Date.now() / 1000);
const todayNY = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }).format(new Date());

/** Subject, HTML and text for one person. Pure, so it can be previewed. */
function promoEmail({ name = '', unsubscribe, test = false }) {
  const first = greetName(name);
  const hello = first ? `Hi ${first},` : 'Hello,';
  const deals = `${ORIGIN}/deals/?${UTM}`;
  const img = `${ORIGIN}/assets/img/email`;
  const privacy = `${ORIGIN}/privacy/`;
  const subject = `${test ? '[Test] ' : ''}$500 off your first month, plus a $100 Visa gift card`;
  const preheader = 'Holiday savings at every Evolution24 building, on new leases signed by December 31.';
  const lead = 'Sign a new lease with us by December 31 and we’ll take $500 off your first month’s rent and send you a $100 Visa gift card.';
  const where = 'It’s good at every Evolution24 building in Rochester, Syracuse, Manlius and Geneva. At Charlotte Square it comes on top of the holiday pricing.';
  const terms = PROMO.terms || '$500 off the first month’s rent and a $100 Visa gift card on new leases signed December 1–31, 2026.';
  const why = 'You’re getting this one-time holiday offer because you contacted Evolution24 Properties through evolution24.net.';

  const serif = "'Instrument Serif', Georgia, 'Times New Roman', serif";
  const sans = "Manrope, 'Helvetica Neue', Helvetica, Arial, sans-serif";
  const T = 'role="presentation" cellpadding="0" cellspacing="0" border="0"';
  const p = (css, inner) => `<p style="margin:0 0 16px;font-family:${sans};${css}">${inner}</p>`;
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>${esc(subject)}</title>
<style>
  body { margin: 0; padding: 0; }
  a { color: #8a6232; }
  @media (max-width: 620px) { .px { padding-left: 20px !important; padding-right: 20px !important; } .h1 { font-size: 34px !important; } .fig { font-size: 44px !important; } }
</style>
</head>
<body style="margin:0;padding:0;background:#f4f1ea;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;">${esc(preheader)}&#8199;&#65279;&#847;&#8199;&#65279;&#847;&#8199;&#65279;&#847;</div>
<table ${T} width="100%" style="background:#f4f1ea;">
  <tr>
    <td align="center" class="px" style="padding:28px 16px 36px;">
      <table ${T} width="600" style="width:100%;max-width:600px;background:#FFFFFF;border-radius:12px;overflow:hidden;">
        <tr><td style="background:#151613;"><a href="${esc(deals)}"><img src="${img}/holiday-2026.jpg" width="600" height="280" alt="Evolution24 Properties. Holiday savings at every building: $500 off your first month, plus a $100 Visa gift card." style="display:block;border:0;width:100%;max-width:600px;height:auto;color:#debb92;font-family:${sans};font-size:18px;line-height:1.4;"></a></td></tr>
        <tr>
          <td class="px" style="padding:34px 40px 8px;">
            <h1 class="h1" style="margin:0 0 18px;font-family:${serif};font-weight:400;font-size:40px;line-height:1.08;color:#151613;">Holiday <em style="color:#8a6232;">savings.</em></h1>
            ${p('font-size:16px;line-height:1.6;color:#3b3c36;', esc(hello))}
            ${p('font-size:16px;line-height:1.6;color:#3b3c36;', esc(lead))}
            ${p('font-size:16px;line-height:1.6;color:#3b3c36;', esc(where))}
          </td>
        </tr>
        <tr>
          <td class="px" style="padding:6px 40px 4px;">
            <table ${T} width="100%" style="border-top:1px solid #e4ded2;border-bottom:1px solid #e4ded2;">
              <tr>
                <td width="50%" style="padding:18px 0;vertical-align:top;"><div class="fig" style="font-family:${serif};font-size:52px;line-height:1;color:#8a6232;">$500</div><div style="margin-top:6px;font-family:${sans};font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:#5c5d55;">off your first month</div></td>
                <td width="50%" style="padding:18px 0;vertical-align:top;"><div class="fig" style="font-family:${serif};font-size:52px;line-height:1;color:#8a6232;">$100</div><div style="margin-top:6px;font-family:${sans};font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:#5c5d55;">Visa gift card</div></td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td class="px" style="padding:26px 40px 8px;">
            <table ${T}><tr><td style="border-radius:999px;background:#151613;"><a href="${esc(deals)}" style="display:inline-block;padding:15px 28px;font-family:${sans};font-size:13px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#f4f1ea;text-decoration:none;border-radius:999px;">See the homes &rarr;</a></td></tr></table>
            <p style="margin:18px 0 0;font-family:${sans};font-size:15px;line-height:1.6;color:#3b3c36;">Or call us at <a href="tel:${PHONE_TEL}" style="color:#8a6232;font-weight:600;white-space:nowrap;">${esc(PHONE)}</a>. We’re a small, family-owned team and we answer.</p>
          </td>
        </tr>
        <tr>
          <td class="px" style="padding:26px 40px 34px;">
            <p style="margin:0;font-family:${sans};font-size:16px;line-height:1.5;color:#151613;">The Evolution24 Properties leasing team</p>
            <p style="margin:2px 0 0;font-family:${sans};font-size:14px;line-height:1.5;color:#5c5d55;">${esc(STREET)}</p>
          </td>
        </tr>
      </table>
      <table ${T} width="600" style="width:100%;max-width:600px;">
        <tr>
          <td class="px" style="padding:20px 40px 0;font-family:${sans};font-size:12px;line-height:1.7;color:#8c8a80;">
            ${esc(terms)} Equal Housing Opportunity.<br><br>
            ${esc(why)} Evolution24 Properties, ${esc(STREET)}.<br>
            <a href="${esc(privacy)}" style="color:#5c5d55;text-decoration:underline;">Privacy</a> &nbsp;·&nbsp; <a href="${esc(unsubscribe)}" style="color:#5c5d55;text-decoration:underline;">Unsubscribe</a>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>`;
  const text = [
    'Holiday savings.', '', hello, '', lead, '', where, '',
    '$500 off your first month · $100 Visa gift card', '',
    `See the homes: ${deals}`, `Or call us at ${PHONE}. We’re a small, family-owned team and we answer.`, '',
    'The Evolution24 Properties leasing team', STREET, '', '--',
    `${terms} Equal Housing Opportunity.`, '', `${why} Evolution24 Properties, ${STREET}.`,
    `Privacy: ${privacy}`, `Unsubscribe: ${unsubscribe}`,
  ].join('\n');
  return { subject, html, text };
}

const rows = async (env, sql, ...args) => (await env.DB.prepare(sql).bind(...args).all()).results;
const setOf = (list) => new Set(list.map((r) => String(r.email || '').trim().toLowerCase()));

/** Everyone on the enquiry list, sorted into who gets it and why the rest do not.
 *  Throws when Rent Manager cannot be read. */
async function audience(env, { fresh = false } = {}) {
  const people = await rows(env,
    `SELECT lower(trim(email)) AS email, MAX(id) AS inquiry_id, (array_agg(first_name ORDER BY ts DESC))[1] AS first_name
       FROM inquiries GROUP BY lower(trim(email))`);
  const unsubscribed = setOf(await rows(env, 'SELECT email FROM email_prefs WHERE unsubscribed_at IS NOT NULL'));
  const bounced = setOf(await rows(env,
    `SELECT DISTINCT lower(trim(i.email)) AS email FROM emails m JOIN inquiries i ON i.id = m.inquiry_id
      WHERE m.bounced_at IS NOT NULL OR m.complained_at IS NOT NULL`));
  const done = new Map((await rows(env, 'SELECT email, status FROM campaign_sends WHERE campaign = ?', NAME)).map((r) => [r.email, r.status]));
  const rm = await residentEmails(env, { fresh });
  if (!rm.tenants) throw new Error('Rent Manager listed no current or future tenants at all, which can’t be right, so nothing will be sent.');

  const counts = { enquirers: people.length, invalid: 0, ours: 0, unsubscribed: 0, bounced: 0, residents: 0, sent: 0, sending: 0, failed: 0, pending: 0 };
  const pending = [];
  for (const p of people) {
    const e = p.email;
    let skip = '';
    if (!ADDRESS.test(e)) skip = 'invalid';
    else if (OURS.test(e)) skip = 'ours';
    else if (unsubscribed.has(e)) skip = 'unsubscribed';
    else if (bounced.has(e)) skip = 'bounced';
    else if (rm.emails.has(e)) skip = 'residents';
    else if (done.get(e) === 'sent') skip = 'sent';
    else if (done.get(e) === 'sending') skip = 'sending';
    if (skip) { counts[skip]++; continue; }
    if (done.get(e) === 'failed') counts.failed++;
    counts.pending++;
    pending.push(p);
  }
  return { counts, pending, rm: { tenants: rm.tenants, withEmail: rm.withEmail, byStatus: rm.byStatus, at: rm.at } };
}

/** When the offer may be emailed: from its first day to its last, Eastern time. */
function offerOpen(env = {}) {
  const today = /^\d{4}-\d{2}-\d{2}$/.test(env.CAMPAIGN_TODAY || '') ? env.CAMPAIGN_TODAY : todayNY();   // the tests set the day
  if (!PROMO.from || !PROMO.until) return { open: false, why: 'The holiday promotion is not set in data/deals.json.' };
  if (today < PROMO.from) return { open: false, why: `The offer starts ${PROMO.from}.` };
  if (today > PROMO.until) return { open: false, why: `The offer ended ${PROMO.until}.` };
  return { open: true, why: '' };
}

async function lastTest(env) {
  const r = await env.DB.prepare('SELECT MAX(ts) AS ts FROM campaign_sends WHERE campaign = ? AND status = ?').bind(`${NAME}:test`, 'sent').first();
  return r && r.ts ? Number(r.ts) : 0;
}

/** Where things stand, for the dashboard. Never throws: a problem is in .problem. */
async function status(env) {
  const out = { name: NAME, subject: promoEmail({ unsubscribe: '#' }).subject, from: PROMO.from, until: PROMO.until, test_to: TEST_TO, batch: BATCH };
  const w = offerOpen(env);
  out.window = w;
  out.email_on = Boolean(env.RESEND_API_KEY);
  try {
    out.last_test = await lastTest(env);
    const s = await env.DB.prepare(
      `SELECT COUNT(*) FILTER (WHERE m.delivered_at IS NOT NULL) AS delivered, COUNT(*) FILTER (WHERE m.opened_at IS NOT NULL) AS opened,
              COUNT(*) FILTER (WHERE m.clicked_at IS NOT NULL) AS clicked, COUNT(*) FILTER (WHERE m.bounced_at IS NOT NULL) AS bounced,
              COUNT(*) FILTER (WHERE m.complained_at IS NOT NULL) AS complained
         FROM campaign_sends c JOIN emails m ON m.resend_id = c.resend_id WHERE c.campaign = ? AND c.status = 'sent'`).bind(NAME).first();
    out.stats = s || {};
  } catch (err) { out.problem = `Could not read the send log: ${String(err.message || err).slice(0, 200)}`; return out; }
  try {
    const a = await audience(env);
    out.counts = a.counts;
    out.rm = a.rm;
  } catch (err) { out.problem = String(err.message || err).slice(0, 300); }
  out.ready = !out.problem && out.email_on && w.open && Boolean(out.last_test) && now() - out.last_test < TEST_WITHIN && out.counts.pending > 0;
  return out;
}

const links = (token) => `${ORIGIN}/unsubscribe/${token}/`;
const unsubHeaders = (url) => ({ 'List-Unsubscribe': `<${url}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' });

/** The test, to the office: the real email, with a real unsubscribe link for that address. */
async function sendTest(env, to = TEST_TO) {
  const address = String(to || '').trim().toLowerCase();
  if (!OURS.test(address) || !ADDRESS.test(address)) return { ok: false, note: 'A test goes to an @evolution24.net address only.' };
  if (!env.RESEND_API_KEY) return { ok: false, note: 'Email is not set up on this deployment (RESEND_API_KEY).' };
  const prefs = await prefsFor(env, address, now());
  const mail = promoEmail({ name: address === TEST_TO ? 'Gianni' : '', unsubscribe: links(prefs.token), test: true });
  const sent = await sendEmail(env, { to: [address], subject: mail.subject, html: mail.html, text: mail.text, reply: replyTo(env), headers: unsubHeaders(links(prefs.token)) });
  await env.DB.prepare(
    `INSERT INTO campaign_sends (campaign, email, ts, status, resend_id, note) VALUES (?, ?, ?, ?, ?, ?)
     ON CONFLICT (campaign, email) DO UPDATE SET ts = EXCLUDED.ts, status = EXCLUDED.status, resend_id = EXCLUDED.resend_id, note = EXCLUDED.note`,
  ).bind(`${NAME}:test`, address, now(), sent.ok ? 'sent' : 'failed', sent.id || null, sent.ok ? null : String(sent.error).slice(0, 300)).run();
  return sent.ok ? { ok: true, to: address, id: sent.id } : { ok: false, note: sent.error };
}

/** Resend's batch endpoint: up to 100 emails in one request, one id back for each. */
async function sendMany(env, emails, key) {
  const url = `${String(env.RESEND_API_URL || 'https://api.resend.com/emails').replace(/\/+$/, '')}/batch`;
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify(emails),
      signal: AbortSignal.timeout(25000),
    });
    let body = null;
    try { body = await res.json(); } catch { /* the status will do */ }
    if (res.ok) return { ok: true, ids: ((body && body.data) || []).map((d) => d && d.id) };
    const words = (body && (body.message || body.error || body.name)) || res.statusText;
    return { ok: false, status: res.status, error: `${res.status}: ${String(words).slice(0, 300)}` };
  } catch (err) {
    return { ok: false, status: 0, error: err && (err.name === 'TimeoutError' || err.name === 'AbortError') ? 'The email provider took too long to answer.' : `Could not reach the email provider: ${String(err).slice(0, 200)}` };
  }
}

/** Send the next batch. expect is the number the dashboard showed as still to go: if the list
 *  has changed since, nothing is sent and the new number comes back. */
async function sendBatch(env, { expect } = {}) {
  const w = offerOpen(env);
  if (!w.open) return { ok: false, note: w.why };
  if (!env.RESEND_API_KEY) return { ok: false, note: 'Email is not set up on this deployment (RESEND_API_KEY).' };
  const tested = await lastTest(env);
  if (!tested || now() - tested > TEST_WITHIN) return { ok: false, note: `Send yourself the test first (to ${TEST_TO}) and check it.` };
  let a;
  try { a = await audience(env, { fresh: true }); } catch (err) { return { ok: false, note: String(err.message || err).slice(0, 300) }; }
  if (Number(expect) !== a.counts.pending) return { ok: false, changed: true, pending: a.counts.pending, note: `The list changed: ${a.counts.pending} to go now. Check it and press Send again.` };
  if (!a.counts.pending) return { ok: true, sent: 0, pending: 0, note: 'Everyone on the list has it.' };

  const t = now();
  const claimed = [];
  for (const p of a.pending.slice(0, BATCH)) {
    const got = await env.DB.prepare(
      `INSERT INTO campaign_sends (campaign, email, ts, status) VALUES (?, ?, ?, 'sending')
       ON CONFLICT (campaign, email) DO UPDATE SET ts = EXCLUDED.ts, status = 'sending', note = NULL WHERE campaign_sends.status = 'failed'
       RETURNING email`).bind(NAME, p.email, t).first();
    if (!got) continue;                                   // someone else's press has it
    const prefs = await prefsFor(env, p.email, t);
    if (!prefs || prefs.unsubscribed_at) {               // unsubscribed a moment ago
      await env.DB.prepare('DELETE FROM campaign_sends WHERE campaign = ? AND email = ?').bind(NAME, p.email).run();
      continue;
    }
    claimed.push({ ...p, token: prefs.token });
  }
  if (!claimed.length) return { ok: true, sent: 0, pending: a.counts.pending, note: 'Another send is under way.' };

  const from = String(env.LEAD_FROM || '').trim() || 'Evolution24 Properties <onboarding@resend.dev>';
  const reply = replyTo(env);
  const emails = claimed.map((p) => {
    const mail = promoEmail({ name: p.first_name, unsubscribe: links(p.token) });
    return { from, to: [p.email], subject: mail.subject, html: mail.html, text: mail.text, ...(reply ? { reply_to: reply } : {}), headers: unsubHeaders(links(p.token)) };
  });
  const r = await sendMany(env, emails, `${NAME}-${t}-${claimed[0].email}`.slice(0, 250));
  const day = new Date().toISOString().slice(0, 10);
  for (let i = 0; i < claimed.length; i++) {
    const p = claimed[i];
    const id = r.ok ? (r.ids[i] || null) : null;
    await env.DB.prepare('UPDATE campaign_sends SET status = ?, resend_id = ?, note = ? WHERE campaign = ? AND email = ?')
      .bind(r.ok ? 'sent' : 'failed', id, r.ok ? null : r.error, NAME, p.email).run();
    if (r.ok) {
      // In the emails log too, so Resend's delivery reports (api/email-events.js) stamp it,
      // and a bounce keeps the address off the next promotion.
      await env.DB.prepare('INSERT INTO emails (ts, day, kind, inquiry_id, sent, resend_id) VALUES (?, ?, ?, ?, 1, ?)')
        .bind(t, day, 'campaign', p.inquiry_id, id).run().catch(() => {});
    }
  }
  const left = a.counts.pending - (r.ok ? claimed.length : 0);
  if (!r.ok) {
    const limit = r.status === 429 ? ' Resend’s sending limit was reached (its free plan sends 100 a day): carry on later and it picks up where it stopped.' : '';
    return { ok: false, sent: 0, pending: a.counts.pending, note: `Not sent: ${r.error}.${limit}` };
  }
  return { ok: true, sent: claimed.length, pending: left };
}

module.exports = { NAME, TEST_TO, BATCH, promoEmail, audience, status, sendTest, sendBatch };
