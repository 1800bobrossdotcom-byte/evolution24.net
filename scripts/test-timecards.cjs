// The timecards script (tools/pay-log/Timecards.gs) against a pay log made by tools/pay-log/make.py.
//   node scripts/test-timecards.cjs            (needs Python with openpyxl; no LibreOffice: only typed-in cells are read)
// Runs the real script with Apps Script's services replaced by strict in-memory stand-ins: any method
// the stand-ins don't have (and so, as far as they know, Apps Script doesn't either) fails the test.
// The pay log is a real one from make.py, read cell by cell, so the script is tested against the
// layout make.py actually writes: the dates in A, the six slots in B to M, Work done in P, the
// property list on Monthly summary.
'use strict';
process.env.TZ = 'UTC';
const fs = require('fs');
const os = require('os');
const path = require('path');
const vm = require('vm');
const assert = require('assert');
const { execFileSync } = require('child_process');

const ROOT = path.join(__dirname, '..');
const CODE = fs.readFileSync(path.join(ROOT, 'tools', 'pay-log', 'Timecards.gs'), 'utf8')
  .replace("const PAY_LOGS_FOLDER = '';", "const PAY_LOGS_FOLDER = 'https://drive.google.com/drive/folders/paylogs-folder-id';");
const SHEETS_MIME = 'application/vnd.google-apps.spreadsheet';
const XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

/* ---- a real pay log, as make.py lays it out ------------------------------------------------ */
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'timecards-'));
const dump = path.join(tmp, 'log.json');
execFileSync('python3', ['-c', `
import json, sys, datetime as dt
sys.path.insert(0, ${JSON.stringify(path.join(ROOT, 'tools', 'pay-log'))})
import make
from openpyxl import load_workbook
p = make.build({'name': 'Dana Example', 'rate': 25, 'log_starts': '2026-11-28'}, __import__('pathlib').Path(${JSON.stringify(tmp)}) / 'log.xlsx')
wb = load_workbook(p)
def plain(v):
    if isinstance(v, (dt.datetime, dt.date)): return {'date': v.strftime('%Y-%m-%d')}
    return v
log = [[plain(c.value) for c in row] for row in wb[make.LOG].iter_rows(min_row=1, max_col=23)]
names = [wb[make.MONTH][f'A{r}'].value for r in range(9, 29)]
json.dump({'rows': log, 'names': names}, open(${JSON.stringify(dump)}, 'w'))
`], { stdio: 'inherit' });
const LOG = JSON.parse(fs.readFileSync(dump, 'utf8'));

/* ---- strict stand-ins ------------------------------------------------------------------ */
function strict(obj, name) {
  return new Proxy(obj, {
    get(t, k) {
      if (typeof k === 'symbol' || k in t) return t[k];
      throw new Error(`${name}.${String(k)} is not part of the stand-in (is it real Apps Script?)`);
    },
  });
}

class Sheet {
  constructor(name, rows, cols) { Object.assign(this, { name, maxRows: rows, maxCols: cols, cells: new Map(), writes: 0 }); }
  cell(r, c) {
    const k = `${r},${c}`;
    if (!this.cells.has(k)) this.cells.set(k, { value: '', note: '' });
    return this.cells.get(k);
  }
  peek(r, c) { return (this.cells.get(`${r},${c}`) || { value: '' }).value; }
  note(r, c) { return (this.cells.get(`${r},${c}`) || { note: '' }).note; }
  api() {
    const sheet = this;
    const range = (r, c, nr = 1, nc = 1) => {
      assert(Number.isInteger(r) && Number.isInteger(c) && r >= 1 && c >= 1 && nr >= 1 && nc >= 1, `bad range ${r},${c},${nr},${nc}`);
      assert(r + nr - 1 <= sheet.maxRows && c + nc - 1 <= sheet.maxCols, `range ${r},${c},${nr},${nc} is outside the sheet`);
      const grid = (fn) => Array.from({ length: nr }, (_, i) => Array.from({ length: nc }, (_, j) => fn(r + i, c + j)));
      const put = (cell, v) => {
        assert(['string', 'number', 'boolean'].includes(typeof v), `can't set ${v}`);
        sheet.writes++;
        if (typeof v === 'string' && v.startsWith('=')) throw new Error(`a formula was written: ${v}`);
        cell.value = typeof v === 'string' && v.startsWith("'") ? v.slice(1) : v;
        cell.text = typeof v === 'string' && v.startsWith("'");
      };
      const api = strict({
        getValue: () => sheet.peek(r, c),
        getFormulas: () => grid((i, j) => { const v = sheet.peek(i, j); return typeof v === 'string' && v.startsWith('=') ? v : ''; }),
        // a formula cell shows what it works out to (`shown`, when a check sets one)
        getValues: () => grid((i, j) => { const cl = sheet.cells.get(`${i},${j}`); return cl && 'shown' in cl ? cl.shown : sheet.peek(i, j); }),
        getNote: () => sheet.note(r, c),
        getNotes: () => grid((i, j) => sheet.note(i, j)),
        setValue: (v) => { grid((i, j) => put(sheet.cell(i, j), v)); return api; },
        setValues: (rows) => {
          assert(rows.length === nr && rows.every((row) => row.length === nc), `setValues: ${rows.length} x ${rows[0] && rows[0].length} into ${nr} x ${nc}`);
          grid((i, j) => put(sheet.cell(i, j), rows[i - r][j - c]));
          return api;
        },
        setNote: (n) => { assert(typeof n === 'string', 'setNote takes text'); grid((i, j) => { sheet.cell(i, j).note = n; }); return api; },
      }, 'Range');
      return api;
    };
    const a1 = (ref) => {
      const m = /^([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$/.exec(ref);
      assert(m, `A1 reference ${ref}`);
      const col = (s) => s.split('').reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0);
      return m[3] ? range(Number(m[2]), col(m[1]), Number(m[4]) - Number(m[2]) + 1, col(m[3]) - col(m[1]) + 1) : range(Number(m[2]), col(m[1]));
    };
    return strict({
      getName: () => sheet.name,
      getRange: (...a) => (typeof a[0] === 'string' ? a1(a[0]) : range(...a)),
      getMaxColumns: () => sheet.maxCols,
      getLastRow: () => Math.max(0, ...[...sheet.cells].filter(([, v]) => v.value !== '').map(([k]) => Number(k.split(',')[0]))),
    }, 'Sheet');
  }
}

function payLog(rows, names) {
  const log = new Sheet('Pay log', rows.length + 5, 23);
  rows.forEach((row, i) => row.forEach((v, j) => {
    if (v === null || v === undefined) return;
    log.cell(i + 1, j + 1).value = v && v.date ? new Date(`${v.date}T00:00:00Z`) : v;
  }));
  const list = new Sheet('Monthly summary', 60, 14);
  names.forEach((n, i) => { if (n) list.cell(9 + i, 1).value = n; });
  return { sheets: [log, new Sheet('Weekly summary', 10, 10), list], log };
}

function world() {
  const books = {};
  const folders = {};
  const folder = (id, parent) => { folders[id] = { id, parent, files: [] }; return folders[id]; };
  folder('paylogs-folder-id', null);
  folder('dana', 'paylogs-folder-id');
  folder('deep', 'dana');
  folder('elsewhere', null);
  const add = (id, name, home, mime = SHEETS_MIME) => {
    folders[home].files.push({ id, name, mime });
    if (mime === SHEETS_MIME) books[id] = payLog(LOG.rows, LOG.names);
  };
  add('dana-log', 'Evolution24 Pay Log - Dana Example', 'dana');
  add('sam-log', 'Evolution24 Pay Log - Sam Example (Porter)', 'deep');
  add('template', 'Evolution24 Pay Log - Template', 'paylogs-folder-id');
  add('xlsx', 'Evolution24 Pay Log - Old.xlsx', 'paylogs-folder-id', XLSX_MIME);
  add('budget', 'Budget 2026', 'paylogs-folder-id');
  add('outside', 'Evolution24 Pay Log - Not Ours', 'elsewhere');
  books['sam-log'].sheets[0].cell(5, 2).value = 'Sam Example';
  books['sam-log'].sheets[0].cell(7, 2).value = 'Porter';
  books['dana-log'].sheets[0].cell(5, 2).value = 'Dana Example';
  const all = () => Object.values(folders).flatMap((f) => f.files.map((x) => ({ ...x, folder: f.id })));
  const iterator = (items) => { let i = 0; return strict({ hasNext: () => i < items.length, next: () => items[i++] }, 'Iterator'); };
  const folderApi = (f) => strict({
    getId: () => f.id,
    getParents: () => iterator(f.parent ? [folderApi(folders[f.parent])] : []),
    getFolders: () => iterator(Object.values(folders).filter((x) => x.parent === f.id).map(folderApi)),
    getFilesByType: (mime) => iterator(f.files.filter((x) => x.mime === mime).map((x) => fileApi({ ...x, folder: f.id }))),
  }, 'Folder');
  const fileApi = (f) => strict({ getId: () => f.id, getName: () => f.name, getMimeType: () => f.mime,
    getParents: () => iterator([folderApi(folders[f.folder])]) }, 'File');
  const props = {};
  const pad = (n) => String(n).padStart(2, '0');
  const sandbox = {
    SpreadsheetApp: strict({
      openById: (id) => {
        const b = books[id];
        if (!b) throw new Error(`No spreadsheet ${id}`);
        return strict({
          getSheetByName: (n) => { const s = b.sheets.find((x) => x.name === n); return s ? s.api() : null; },
          getSpreadsheetTimeZone: () => 'America/New_York',
        }, 'Spreadsheet');
      },
    }, 'SpreadsheetApp'),
    DriveApp: strict({
      getFolderById: (id) => { assert(folders[id], `no folder ${id}`); return folderApi(folders[id]); },
      getFileById: (id) => { const f = all().find((x) => x.id === id); if (!f) throw new Error(`No item with the given ID ${id}`); return fileApi(f); },
    }, 'DriveApp'),
    MimeType: { GOOGLE_SHEETS: SHEETS_MIME },
    ContentService: strict({
      MimeType: { JSON: 'JSON' },
      createTextOutput: (s) => { const out = strict({ text: s, setMimeType: () => out }, 'TextOutput'); return out; },
    }, 'ContentService'),
    Utilities: strict({
      formatDate: (d, tz, pattern) => {
        assert(Object.prototype.toString.call(d) === '[object Date]', 'formatDate needs a Date');
        assert.strictEqual(pattern, 'yyyy-MM-dd');
        return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
      },
      getUuid: () => '0123456789abcdef-0123-4567-89ab'.replace(/[0-9a-f]/g, () => '0123456789abcdef'[Math.floor(Math.random() * 16)]),
    }, 'Utilities'),
    PropertiesService: strict({ getScriptProperties: () => strict({
      getProperty: (k) => (k in props ? props[k] : null), setProperty: (k, v) => { props[k] = String(v); } }, 'Properties') }, 'PropertiesService'),
    LockService: strict({ getScriptLock: () => strict({ tryLock: () => true, releaseLock: () => {} }, 'Lock') }, 'LockService'),
    console: { log: () => {} },
  };
  vm.createContext(sandbox);
  vm.runInContext(CODE, sandbox);
  const token = vm.runInContext('tokenFor_()', sandbox);
  const post = (body) => JSON.parse(sandbox.doPost({ postData: { contents: JSON.stringify(body) } }).text);
  return { sandbox, books, token, post };
}

/* ---- the checks ---------------------------------------------------------------------------- */
let passed = 0;
const check = (name, fn) => { fn(); passed++; console.log(`  ok  ${name}`); };
const W = world();
const dana = W.books['dana-log'].log;
const rowOf = (iso) => {
  for (let r = 11; r <= dana.maxRows; r++) {
    const v = dana.peek(r, 1);
    if (v instanceof Date && v.toISOString().slice(0, 10) === iso) return r;
  }
  throw new Error(`no row for ${iso}`);
};
const slotsOf = (iso) => { const r = rowOf(iso); return Array.from({ length: 6 }, (_, k) => [dana.peek(r, 2 + 2 * k), dana.peek(r, 3 + 2 * k), dana.note(r, 2 + 2 * k)]); };
const push = (days) => W.post({ token: W.token, action: 'push', days });
const DAY = '2026-12-03';   // a Thursday on the log (it starts Saturday 2026-11-28)

console.log('Timecards.gs');
check('the pay log make.py wrote has the layout the script expects', () => {
  assert.strictEqual(dana.peek(8, 2), 'Property 1');
  assert.ok(LOG.names.includes('301 Central Avenue') && LOG.names.includes('Evolution24 Admin'));
  rowOf(DAY);
});

check('a wrong or missing token is refused, and nothing is written', () => {
  const before = dana.writes;
  assert.deepStrictEqual(W.post({ token: 'nope', action: 'push', days: [] }), { error: 'Wrong token.' });
  assert.deepStrictEqual(W.post({ action: 'list' }), { error: 'Wrong token.' });
  assert.deepStrictEqual(JSON.parse(W.sandbox.doPost({ postData: { contents: 'not json' } }).text), { error: 'Bad request.' });
  assert.strictEqual(dana.writes, before);
});

check('list: the pay logs in the folder and under it, with who each is for; not the template, an .xlsx, another sheet, or one outside', () => {
  const r = W.post({ token: W.token, action: 'list' });
  assert.ok(r.ok);
  assert.deepStrictEqual(r.payLogs.map((l) => [l.fileId, l.person, l.role]),
    [['dana-log', 'Dana Example', ''], ['sam-log', 'Sam Example', 'Porter']]);
});

check('a day goes into the first free slots, named as the pay log names its properties', () => {
  const r = push([{ fileId: 'dana-log', date: DAY, lines: [
    { property: '301 Central Ave', hours: 3.5, note: 'Unit 4B faucet' },
    { property: '', hours: 1.25, note: '' },
    { property: '179-189 St Paul', hours: 2, note: 'Hall lights' },
  ] }]);
  assert.deepStrictEqual(r.results, [{ status: 'synced', hours: 6.75 }]);
  const s = slotsOf(DAY);
  assert.deepStrictEqual(s.slice(0, 4).map((x) => [x[0], x[1]]),
    [['301 Central Avenue', 3.5], ['Evolution24 Admin', 1.25], ['181 St. Paul', 2], ['', '']]);
  assert.ok(s[0][2].startsWith('Caliper') && s[0][2].includes('Unit 4B faucet'));
  assert.strictEqual(dana.peek(rowOf(DAY), 16), 'Unit 4B faucet · Hall lights');
  assert.ok(dana.note(rowOf(DAY), 16).startsWith('Caliper'));
});

check('sending the same day again writes nothing', () => {
  const before = dana.writes;
  const r = push([{ fileId: 'dana-log', date: DAY, lines: [
    { property: '301 Central Ave', hours: 3.5, note: 'Unit 4B faucet' },
    { property: '', hours: 1.25, note: '' },
    { property: '179-189 St Paul', hours: 2, note: 'Hall lights' },
  ] }]);
  assert.strictEqual(r.results[0].status, 'synced');
  assert.strictEqual(dana.writes, before);
});

check('hours typed by hand stay; the app works around them', () => {
  const r0 = rowOf('2026-12-04');
  dana.cell(r0, 2).value = 'Water Street'; dana.cell(r0, 3).value = 2;            // slot 1, typed
  dana.cell(r0, 16).value = 'Boiler check';                                      // Work done, typed
  push([{ fileId: 'dana-log', date: '2026-12-04', lines: [{ property: '561 S Main St', hours: 4, note: 'Snow' }] }]);
  assert.deepStrictEqual([dana.peek(r0, 2), dana.peek(r0, 3), dana.note(r0, 2)], ['Water Street', 2, '']);
  assert.deepStrictEqual([dana.peek(r0, 4), dana.peek(r0, 5)], ['561 South Main', 4]);
  assert.strictEqual(dana.peek(r0, 16), 'Boiler check');
});

check('an edit in the app rewrites only its own slots, keeping their places', () => {
  push([{ fileId: 'dana-log', date: DAY, lines: [{ property: '179-189 St Paul', hours: 2.5, note: '' }, { property: '301 Central Ave', hours: 4, note: '' }] }]);
  const s = slotsOf(DAY);
  assert.deepStrictEqual(s.slice(0, 3).map((x) => [x[0], x[1]]), [['301 Central Avenue', 4], ['', ''], ['181 St. Paul', 2.5]]);
  assert.strictEqual(s[1][2], '');
  assert.strictEqual(dana.peek(rowOf(DAY), 16), '');   // the app's Work done, cleared with its notes
});

check('a slot whose note was deleted is the person\'s from then on', () => {
  const r0 = rowOf(DAY);
  dana.cell(r0, 2).note = '';                         // take over 301 Central
  push([{ fileId: 'dana-log', date: DAY, lines: [{ property: '301 Central Ave', hours: 1, note: '' }] }]);
  assert.deepStrictEqual([dana.peek(r0, 2), dana.peek(r0, 3)], ['301 Central Avenue', 4]);    // kept as it was
  assert.deepStrictEqual([dana.peek(r0, 4), dana.peek(r0, 5)], ['301 Central Avenue', 1]);    // the app's hours beside it
  assert.deepStrictEqual([dana.peek(r0, 6), dana.peek(r0, 7)], ['', '']);                     // St Paul gone
});

check('a day with nothing left clears the app\'s slots only', () => {
  push([{ fileId: 'dana-log', date: '2026-12-04', lines: [] }]);
  const r0 = rowOf('2026-12-04');
  assert.deepStrictEqual([dana.peek(r0, 2), dana.peek(r0, 3), dana.peek(r0, 4), dana.peek(r0, 5)], ['Water Street', 2, '', '']);
});

check('a full day says what did not fit', () => {
  const r0 = rowOf('2026-12-05');
  for (let k = 0; k < 6; k++) { dana.cell(r0, 2 + 2 * k).value = 'Water Street'; dana.cell(r0, 3 + 2 * k).value = 1; }
  const r = push([{ fileId: 'dana-log', date: '2026-12-05', lines: [{ property: 'The Biltmore', hours: 2 }] }]);
  assert.strictEqual(r.results[0].status, 'error');
  assert.match(r.results[0].message, /All six slots on 2026-12-05 are taken: 2 h at The Biltmore not written/);
});

check('a name not on the list goes in as given, and is reported', () => {
  const r = push([{ fileId: 'dana-log', date: '2026-12-01', lines: [{ property: '440-452 Armstrong', hours: 3 }, { property: '=HYPERLINK("x")', hours: 1 }] }]);
  assert.strictEqual(r.results[0].status, 'synced');
  assert.match(r.results[0].message, /not on the property list: 440-452 Armstrong, =HYPERLINK/);
  const r0 = rowOf('2026-12-01');
  assert.strictEqual(dana.peek(r0, 2), '440-452 Armstrong');
  assert.strictEqual(dana.cell(r0, 4).text, true);    // written as text, never as a formula
});

check('a date off the log, a file outside the folder, the template and an .xlsx are refused', () => {
  const r = push([
    { fileId: 'dana-log', date: '2028-01-03', lines: [{ property: 'Water Street', hours: 1 }] },
    { fileId: 'outside', date: DAY, lines: [{ property: 'Water Street', hours: 1 }] },
    { fileId: 'template', date: DAY, lines: [{ property: 'Water Street', hours: 1 }] },
    { fileId: 'xlsx', date: DAY, lines: [{ property: 'Water Street', hours: 1 }] },
    { fileId: 'nope', date: DAY, lines: [] },
  ]);
  assert.match(r.results[0].message, /2028-01-03 is not on this pay log \(it runs 2026-11-28 to /);
  r.results.slice(1).forEach((x) => { assert.strictEqual(x.status, 'error'); assert.match(x.message, /not a pay log in the pay-logs folder/); });
  assert.strictEqual(W.books.outside.log.writes, 0);
  assert.strictEqual(W.books.template.log.writes, 0);
});

check('two levels down is still inside the folder', () => {
  const r = push([{ fileId: 'sam-log', date: DAY, lines: [{ property: 'Charlotte Sq', hours: 2 }] }]);
  assert.strictEqual(r.results[0].status, 'synced');
  assert.strictEqual(W.books['sam-log'].log.peek(rowOf(DAY), 2), 'Charlotte Square');
});

check('property names: the pay log\'s own when one fits for sure, none when two could', () => {
  const m = (raw) => W.sandbox.matchProperty_(raw, LOG.names.filter(Boolean));
  assert.strictEqual(m('301 Central Ave'), '301 Central Avenue');
  assert.strictEqual(m('145 S. Fitzhugh St'), '145 South Fitzhugh');
  assert.strictEqual(m('168-176 N Water St'), 'Water Street');
  assert.strictEqual(m('379 S Main St'), '379 South Main');
  assert.strictEqual(m('561 South Main Street'), '561 South Main');
  assert.strictEqual(m('the biltmore'), 'The Biltmore');
  assert.strictEqual(m('444 Armstrong Rd'), '444 Armstrong');
  assert.strictEqual(m('440-452 Armstrong'), '');
  assert.strictEqual(m('Main St'), '');
  assert.strictEqual(m('Some Other Place'), '');
});

check('read: the hours people typed, never the app\'s own slots or Work done', () => {
  const r0 = rowOf('2026-12-08');
  dana.cell(r0, 2).value = 'Water Street'; dana.cell(r0, 3).value = 3;          // typed
  dana.cell(r0, 4).value = '';             dana.cell(r0, 5).value = '1:30';     // typed, no property, h:mm
  dana.cell(r0, 16).value = 'Boiler';                                           // typed Work done
  push([{ fileId: 'dana-log', date: '2026-12-08', lines: [{ property: '301 Central Ave', hours: 2, note: 'Faucet' }] }]);
  const r1 = rowOf('2026-12-09');
  dana.cell(r1, 2).value = 'The Biltmore'; dana.cell(r1, 3).value = '2.5';
  dana.cell(r1, 4).value = 'The Biltmore'; dana.cell(r1, 5).value = 1;          // the same property twice adds up
  dana.cell(r1, 6).value = 'Water Street'; dana.cell(r1, 7).value = 'n/a';      // not hours
  const before = dana.writes;
  const r = W.post({ token: W.token, action: 'read', fileIds: ['dana-log', 'outside'], from: '2026-12-08', to: '2026-12-09' });
  assert.ok(r.ok);
  assert.strictEqual(dana.writes, before);                                       // reading writes nothing
  const [log, outside] = r.logs;
  assert.strictEqual(log.person, 'Dana Example');
  assert.strictEqual(log.rate, 25);                                              // B6, the rate of pay
  assert.strictEqual(log.rateUnit, 'hour');
  assert.strictEqual(log.first, '2026-11-28');
  assert.deepStrictEqual(log.days, [
    { date: '2026-12-08', lines: [{ property: 'Water Street', hours: 3, pay: null }, { property: 'Evolution24 Admin', hours: 1.5, pay: null }], note: 'Boiler', counted: true, dayHours: null, ours: 2 },
    { date: '2026-12-09', lines: [{ property: 'The Biltmore', hours: 3.5, pay: null }], note: '', counted: true, dayHours: null, ours: 0 },
  ]);
  assert.match(outside.error, /not a pay log in the pay-logs folder/);
});

check('read: the dates asked for only; the app\'s Work done is not read back', () => {
  const r = W.post({ token: W.token, action: 'read', fileIds: ['dana-log'], from: '2026-12-03', to: '2026-12-03' });
  assert.deepStrictEqual(r.logs[0].days, [{ date: '2026-12-03', lines: [{ property: '301 Central Avenue', hours: 4, pay: null }], note: '', counted: true, dayHours: null, ours: 1 }]);
  const d = W.sandbox.readDay_(['Water Street', 2, '', '', '', '', '', '', '', '', '', ''], ['', '', '', '', '', '', '', '', '', '', '', ''], 'Fixed it', 'Caliper: from the app', [76.9, '', '', '', '', '']);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(d)), { lines: [{ property: 'Water Street', hours: 2, pay: 76.9 }], note: '', ours: 0 });
  assert.match(W.post({ token: W.token, action: 'read', fileIds: Array(21).fill('x') }).error, /At most 20/);
});

check('read: the sheet\'s own pay for each slot, and a day its totals leave out', () => {
  const r0 = rowOf('2026-12-10');
  dana.cell(r0, 2).value = 'Water Street'; dana.cell(r0, 3).value = 4; dana.cell(r0, 18).value = 92.31;   // slot pay, worked out by the sheet
  // the week's "Week total" sums one row short of Thursday (as a row inserted above it would leave it)
  let t = r0; while (dana.peek(t, 1) !== 'Week total') t++;
  const was = dana.peek(t, 14);
  const m = /^=SUM\(N(\d+):N(\d+)\)$/.exec(was);
  assert.ok(m, `week total formula ${was}`);
  dana.cell(t, 14).value = `=SUM(N${m[1]}:N${r0 - 1})`;
  const r = W.post({ token: W.token, action: 'read', fileIds: ['dana-log'], from: '2026-12-10', to: '2026-12-10' });
  assert.deepStrictEqual(r.logs[0].days, [{ date: '2026-12-10', lines: [{ property: 'Water Street', hours: 4, pay: 92.31 }], note: '', counted: false, dayHours: null, ours: 0 }]);
  dana.cell(t, 14).value = was;
  assert.strictEqual(W.post({ token: W.token, action: 'read', fileIds: ['dana-log'], from: '2026-12-10', to: '2026-12-10' }).logs[0].days[0].counted, true);
});

check('read: each day\'s own Day hours cell, and what each Week total says it adds up', () => {
  const r0 = rowOf('2026-12-11');
  dana.cell(r0, 2).value = 'Water Street'; dana.cell(r0, 3).value = 6;
  dana.cell(r0, 4).value = 'The Biltmore'; dana.cell(r0, 5).value = 2;
  dana.cell(r0, 14).shown = 6;                                        // Day hours shows 6: the second slot left out
  const r1 = rowOf('2026-12-07');
  dana.cell(r1, 14).shown = 3;                                        // Day hours with nothing in the slots
  let t = r0; while (dana.peek(t, 1) !== 'Week total') t++;
  dana.cell(t, 14).shown = 40;                                        // the Week total, as the sheet works it out
  const r = W.post({ token: W.token, action: 'read', fileIds: ['dana-log'], from: '2026-12-05', to: '2026-12-11' });
  const days = JSON.parse(JSON.stringify(r.logs[0].days));
  assert.deepStrictEqual(days.find((d) => d.date === '2026-12-11'),
    { date: '2026-12-11', lines: [{ property: 'Water Street', hours: 6, pay: null }, { property: 'The Biltmore', hours: 2, pay: null }], note: '', counted: true, dayHours: 6, ours: 0 });
  assert.deepStrictEqual(days.find((d) => d.date === '2026-12-07'), { date: '2026-12-07', lines: [], note: '', counted: true, dayHours: 3, ours: 0 });
  assert.deepStrictEqual(JSON.parse(JSON.stringify(r.logs[0].weeks)), [{ first: '2026-12-05', last: '2026-12-11', hours: 40 }]);
  [dana.cell(r0, 14), dana.cell(r1, 14), dana.cell(t, 14)].forEach((cl) => { delete cl.shown; });
});

console.log(`${passed} checks passed`);
