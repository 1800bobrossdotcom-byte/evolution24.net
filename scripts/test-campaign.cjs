// Tests the holiday promotion email (api/_lib/campaign.js) against stand-ins for Rent Manager,
// Resend and the database, with made-up people. No network, no dependencies:
//   node scripts/test-campaign.cjs
// What it checks: residents in Rent Manager never get it; nor do unsubscribed, bounced or our
// own addresses; nothing goes before a test, outside the offer's dates, when Rent Manager
// cannot be read, or when the number confirmed is not the number to go; nobody gets it twice;
// a refused batch is tried again on the next press.
'use strict';
const http = require('http');
const path = require('path');
const assert = require('assert');

const campaign = require(path.join(__dirname, '..', 'api', '_lib', 'campaign.js'));

/* ---- The database, in memory: just the statements campaign.js and confirm.js send. ---- */
function fakeDb() {
  const t = { inquiries: [], prefs: new Map(), emails: [], sends: new Map() };
  let tok = 0;
  const run = (sql, a) => {
    const q = sql.replace(/\s+/g, ' ').trim();
    const rows = (r) => ({ results: r, meta: { changes: r.length } });
    if (q.startsWith('SELECT lower(trim(email)) AS email, MAX(id)')) {
      const by = new Map();
      for (const i of [...t.inquiries].sort((x, y) => x.ts - y.ts)) {
        const e = i.email.trim().toLowerCase();
        const had = by.get(e) || { email: e, inquiry_id: 0 };
        by.set(e, { email: e, inquiry_id: Math.max(had.inquiry_id, i.id), first_name: i.first_name });
      }
      return rows([...by.values()]);
    }
    if (q.startsWith('SELECT email FROM email_prefs WHERE unsubscribed_at')) return rows([...t.prefs.values()].filter((p) => p.unsubscribed_at));
    if (q.startsWith('SELECT DISTINCT lower(trim(i.email))')) {
      return rows(t.emails.filter((m) => m.bounced_at || m.complained_at)
        .map((m) => t.inquiries.find((i) => i.id === m.inquiry_id)).filter(Boolean).map((i) => ({ email: i.email.toLowerCase() })));
    }
    if (q.startsWith('SELECT email, status FROM campaign_sends')) return rows([...t.sends.values()].filter((s) => s.campaign === a[0]));
    if (q.startsWith('SELECT MAX(ts) AS ts FROM campaign_sends')) {
      const ts = [...t.sends.values()].filter((s) => s.campaign === a[0] && s.status === a[1]).map((s) => s.ts);
      return rows([{ ts: ts.length ? Math.max(...ts) : null }]);
    }
    if (q.startsWith('SELECT COUNT(*) FILTER')) {
      const ids = new Set([...t.sends.values()].filter((s) => s.campaign === a[0] && s.status === 'sent').map((s) => s.resend_id));
      const m = t.emails.filter((e) => ids.has(e.resend_id));
      return rows([{ delivered: m.filter((e) => e.delivered_at).length, opened: 0, clicked: 0, bounced: m.filter((e) => e.bounced_at).length, complained: 0 }]);
    }
    if (q.startsWith('INSERT INTO campaign_sends') && q.includes("'sending'")) {
      const k = `${a[0]}|${a[1]}`;
      const had = t.sends.get(k);
      if (had && had.status !== 'failed') return rows([]);
      t.sends.set(k, { campaign: a[0], email: a[1], ts: a[2], status: 'sending', resend_id: null, note: null });
      return rows([{ email: a[1] }]);
    }
    if (q.startsWith('INSERT INTO campaign_sends')) {
      t.sends.set(`${a[0]}|${a[1]}`, { campaign: a[0], email: a[1], ts: a[2], status: a[3], resend_id: a[4], note: a[5] });
      return rows([]);
    }
    if (q.startsWith('UPDATE campaign_sends SET status')) {
      const s = t.sends.get(`${a[3]}|${a[4]}`);
      Object.assign(s, { status: a[0], resend_id: a[1], note: a[2] });
      return rows([]);
    }
    if (q.startsWith('DELETE FROM campaign_sends')) { t.sends.delete(`${a[0]}|${a[1]}`); return rows([]); }
    if (q.startsWith('INSERT INTO email_prefs')) {
      if (!t.prefs.has(a[0])) t.prefs.set(a[0], { email: a[0], token: `tok${++tok}`, created_at: a[2], last_sent_at: null, unsubscribed_at: null });
      return rows([]);
    }
    if (q.startsWith('SELECT token, last_sent_at, unsubscribed_at FROM email_prefs')) return rows(t.prefs.has(a[0]) ? [t.prefs.get(a[0])] : []);
    if (q.startsWith('INSERT INTO emails')) { t.emails.push({ ts: a[0], day: a[1], kind: a[2], inquiry_id: a[3], resend_id: a[4] }); return rows([]); }
    throw new Error(`fake db: no handler for ${q.slice(0, 90)}`);
  };
  const stmt = (sql, args = []) => ({
    bind: (...b) => stmt(sql, b),
    all: async () => run(sql, args),
    first: async () => run(sql, args).results[0] || null,
    run: async () => run(sql, args),
  });
  return { prepare: (sql) => stmt(sql), t };
}

const listen = (fn) => new Promise((resolve) => { const s = http.createServer(fn); s.listen(0, '127.0.0.1', () => resolve(s)); });
const readJson = (req) => new Promise((resolve) => { let b = ''; req.on('data', (c) => { b += c; }); req.on('end', () => resolve(b ? JSON.parse(b) : null)); });

(async () => {
  /* ---- Rent Manager: two current tenants (one with a roommate contact), one future. ---- */
  const rm = { mode: 'ok', calls: [] };
  const TENANTS = {
    Current: [
      { TenantID: 1, Status: 'Current', Contacts: [{ Email: 'Resident.One@Example.com' }, { Email: 'roommate@example.com; other@example.com' }] },
      { TenantID: 2, Status: 'Current', Contacts: [{ Email: '' }] },
    ],
    Future: [{ TenantID: 3, Status: 'Future', Contacts: [{ Email: 'moving.in@example.com' }] }],
  };
  const rmServer = await listen(async (req, res) => {
    rm.calls.push(req.url);
    if (req.url.startsWith('/Authentication')) { await readJson(req); res.writeHead(200, { 'Content-Type': 'application/json' }); res.end('"tok"'); return; }
    if (rm.mode === 'down') { res.writeHead(500); res.end('{}'); return; }
    const status = new URL(req.url, 'http://x').searchParams.get('filters').split(',')[2];
    const list = rm.mode === 'empty' ? [] : TENANTS[status] || [];
    if (!list.length) { res.writeHead(404); res.end('[]'); return; }
    res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(list));
  });

  /* ---- Resend: single sends and batches. ---- */
  const resend = { mode: 'ok', single: [], batches: [] };
  let id = 0;
  const resendServer = await listen(async (req, res) => {
    const body = await readJson(req);
    if (req.url.endsWith('/batch')) {
      if (resend.mode === 'limit') { res.writeHead(429, { 'Content-Type': 'application/json' }); res.end('{"message":"Daily quota exceeded"}'); return; }
      resend.batches.push({ body, key: req.headers['idempotency-key'] });
      res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ data: body.map(() => ({ id: `re_${++id}` })) }));
      return;
    }
    resend.single.push(body);
    res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ id: `re_${++id}` }));
  });

  const db = fakeDb();
  let n = 0;
  const add = (email, first = 'Sam') => db.t.inquiries.push({ id: ++n, email, first_name: first, ts: n });
  // 120 people on the list, plus the ones who must be left off
  for (let i = 0; i < 120; i++) add(`person${i}@example.com`, i % 2 ? 'Alex' : '<b>x</b>');
  add('person0@example.com', 'Sam');                 // asked twice: one email
  add('resident.one@example.com');                   // a resident (different case in Rent Manager)
  add('ROOMMATE@example.com');                        // a resident's roommate
  add('moving.in@example.com');                      // a lease starting
  add('gone@example.com'); db.t.prefs.set('gone@example.com', { email: 'gone@example.com', token: 'g', unsubscribed_at: 5 });
  add('bounce@example.com'); db.t.emails.push({ inquiry_id: n, bounced_at: 9, resend_id: 'old' });
  add('vicki@evolution24.net');                      // ours
  add('not an email');

  const env = (over = {}) => Object.assign({
    DB: db, RESEND_API_KEY: 're_test', RESEND_API_URL: `http://127.0.0.1:${resendServer.address().port}/emails`,
    LEAD_FROM: 'Evolution24 Properties <leasing@example.com>', LEAD_TO: 'office@example.com',
    RM_USERNAME: 'u', RM_PASSWORD: 'p', RM_BASE_URL: `http://127.0.0.1:${rmServer.address().port}`, CAMPAIGN_TODAY: '2026-12-02',
  }, over);
  const LEFT_OFF = ['resident.one@example.com', 'roommate@example.com', 'moving.in@example.com', 'gone@example.com', 'bounce@example.com', 'vicki@evolution24.net'];

  const tests = [];
  const test = (name, fn) => tests.push([name, fn]);

  test('the email: the offer, the dates, a greeting only for a real name, unsubscribe and EHO', () => {
    const m = campaign.promoEmail({ name: 'Sam', unsubscribe: 'https://evolution24.net/unsubscribe/abc/' });
    assert.strictEqual(m.subject, '$500 off your first month, plus a $100 Visa gift card');
    for (const s of ['Hi Sam,', '$500', '$100 Visa gift card', 'December 1–31, 2026', 'Equal Housing Opportunity', 'https://evolution24.net/unsubscribe/abc/', '176 N Water Street', 'utm_campaign=holiday-2026']) {
      assert.ok(m.html.includes(s.replace('’', '’')) || m.html.includes(s.replace('&', '&amp;')), `html has ${s}`);
      assert.ok(m.text.includes(s), `text has ${s}`);
    }
    assert.ok(campaign.promoEmail({ name: '<b>x</b>', unsubscribe: '#' }).text.startsWith('Holiday savings.\n\nHello,'));
    assert.ok(campaign.promoEmail({ name: 'Sam', unsubscribe: '#', test: true }).subject.startsWith('[Test] '));
  });

  test('who gets it: residents (any case, roommates, leases starting), unsubscribed, bounced and ours are left off', async () => {
    const a = await campaign.audience(env(), { fresh: true });
    const to = new Set(a.pending.map((p) => p.email));
    assert.strictEqual(a.counts.pending, 120);
    LEFT_OFF.forEach((e) => assert.ok(!to.has(e), `${e} left off`));
    assert.deepStrictEqual([a.counts.residents, a.counts.unsubscribed, a.counts.bounced, a.counts.ours, a.counts.invalid], [3, 1, 1, 1, 1]);
    assert.strictEqual(a.pending.find((p) => p.email === 'person0@example.com').first_name, 'Sam');   // their latest enquiry's name
  });

  test('nothing goes before the test, or outside December', async () => {
    let r = await campaign.sendBatch(env(), { expect: 120 });
    assert.match(r.note, /test first/);
    r = await campaign.sendBatch(env({ CAMPAIGN_TODAY: '2027-01-01' }), { expect: 120 });
    assert.match(r.note, /ended/);
    assert.strictEqual(resend.batches.length, 0);
    assert.strictEqual((await campaign.status(env())).ready, false);
  });

  test('the test goes to the office only, marked [Test], with one-click unsubscribe', async () => {
    const r = await campaign.sendTest(env());
    assert.ok(r.ok, r.note);
    const m = resend.single.at(-1);
    assert.deepStrictEqual(m.to, ['gianni@evolution24.net']);
    assert.ok(m.subject.startsWith('[Test] '));
    assert.ok(m.html.includes('Hi Gianni,'));
    assert.match(m.headers['List-Unsubscribe'], /^<https:\/\/evolution24\.net\/unsubscribe\/tok\d+\/>$/);
    assert.strictEqual(m.headers['List-Unsubscribe-Post'], 'List-Unsubscribe=One-Click');
    assert.strictEqual((await campaign.sendTest(env(), 'someone@gmail.com')).ok, false);
    assert.strictEqual((await campaign.status(env())).ready, true);
  });

  test('nothing goes when Rent Manager cannot be read, or lists nobody', async () => {
    try {
    rm.mode = 'down';
    let r = await campaign.sendBatch(env(), { expect: 120 });
    assert.strictEqual(r.ok, false); assert.match(r.note, /Rent Manager answered 500/);
    // (the dashboard's view may show the last good read, up to 10 minutes old; a send always reads afresh)
    rm.mode = 'empty';
    r = await campaign.sendBatch(env(), { expect: 120 });
    assert.strictEqual(r.ok, false); assert.match(r.note, /no current or future tenants/);
    } finally { rm.mode = 'ok'; }
    assert.strictEqual(resend.batches.length, 0);
  });

  test('a confirmed number that is not the number to go sends nothing', async () => {
    const r = await campaign.sendBatch(env(), { expect: 119 });
    assert.strictEqual(r.changed, true); assert.strictEqual(r.pending, 120);
    assert.strictEqual(resend.batches.length, 0);
  });

  test('a refused batch is marked failed, and tried again on the next press', async () => {
    resend.mode = 'limit';
    const r = await campaign.sendBatch(env(), { expect: 120 });
    assert.strictEqual(r.ok, false); assert.match(r.note, /sending limit/);
    assert.strictEqual([...db.t.sends.values()].filter((s) => s.status === 'failed').length, 50);
    resend.mode = 'ok';
    assert.strictEqual((await campaign.audience(env())).counts.pending, 120);
  });

  test('it goes 50 at a time, each with its own unsubscribe link, to nobody left off, and to nobody twice', async () => {
    let pending = 120;
    const sizes = [];
    while (pending > 0) {
      const r = await campaign.sendBatch(env(), { expect: pending });
      assert.ok(r.ok, r.note);
      sizes.push(r.sent);
      pending = r.pending;
    }
    assert.deepStrictEqual(sizes, [50, 50, 20]);
    const all = resend.batches.flatMap((b) => b.body);
    const to = all.map((m) => m.to[0]);
    assert.strictEqual(new Set(to).size, 120);
    LEFT_OFF.forEach((e) => assert.ok(!to.includes(e), `${e} never sent`));
    assert.ok(all.every((m) => m.html.includes(m.headers['List-Unsubscribe'].slice(1, -1))));
    assert.strictEqual(new Set(all.map((m) => m.headers['List-Unsubscribe'])).size, 120);
    assert.ok(resend.batches.every((b) => b.key && b.key.startsWith('holiday-2026-')));
    const again = await campaign.sendBatch(env(), { expect: 0 });
    assert.strictEqual(again.sent, 0);
    assert.strictEqual(resend.batches.length, 3);
    const s = await campaign.status(env());
    assert.strictEqual(s.counts.sent, 120); assert.strictEqual(s.counts.pending, 0);
    assert.strictEqual(db.t.emails.filter((e) => e.kind === 'campaign').length, 120);
  });

  test('someone who enquires after the send gets it; someone who unsubscribes first does not', async () => {
    add('new.person@example.com', 'Riley');
    add('late.unsub@example.com');
    db.t.prefs.set('late.unsub@example.com', { email: 'late.unsub@example.com', token: 'lu', unsubscribed_at: 7 });
    const r = await campaign.sendBatch(env(), { expect: 1 });
    assert.ok(r.ok); assert.strictEqual(r.sent, 1);
    assert.deepStrictEqual(resend.batches.at(-1).body.map((m) => m.to[0]), ['new.person@example.com']);
  });

  let failed = 0;
  for (const [name, fn] of tests) {
    try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.stack.split('\n').slice(0, 3).join('\n     ')}`); }
  }
  rmServer.close(); resendServer.close();
  console.log(failed ? `${failed} of ${tests.length} failed` : `all ${tests.length} passed`);
  process.exit(failed ? 1 : 0);
})();
