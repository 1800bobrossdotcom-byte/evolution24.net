#!/usr/bin/env node
/* tools/mgmt-fees/MaintLabor.gs: the adding up and the linking, with made-up timesheet lines and
   month tabs laid out like Management Fees 2026's (including one whose columns start a column
   early, as Nov 2026's do).   node scripts/test-maint-labor.cjs */
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const CODE = fs.readFileSync(path.join(__dirname, '..', 'tools', 'mgmt-fees', 'MaintLabor.gs'), 'utf8');
const ctx = {};
vm.createContext(ctx);
vm.runInContext(CODE + '\n;this.T = { buildingOf_, tabMonth_, laborRow_, laborCol_, linkFormula_, tally_, monthsThrough_, linkMonthTabs_, rowKind_, brandTint_, BUILDINGS };', ctx);
const T = ctx.T;

let n = 0;
let failed = 0;
function test(name, fn) {
  n += 1;
  try { fn(); console.log('ok', name); } catch (e) { failed += 1; console.log('FAIL', name + ':', e.message); }
}
const col = (label) => T.BUILDINGS.findIndex((b) => b.label === label);

test('pay-log names, month-tab headings and Summary headings all find their building', () => {
  const cases = {
    '561 South Main': '561 Main St', '301 Central Avenue': '301 Central Ave', 'Water Street': '168-176 N. Water St',
    '168-176 N. Water St': '168-176 N. Water St', '181 St. Paul': 'St Paul', 'St Paul': 'St Paul',
    '145 South Fitzhugh': '145 S Fitzhugh', '379 South Main': '379 S Main St', 'Charlotte Sq': 'Charlotte Square',
    '300 Alexander': '357 Alexander', '357 Alexander': '357 Alexander', '31 Genesee Street': '31 Genesee St',
    '2215 James Street': '2215 James St', '121 Park Drive': '121 Park Dr',
  };
  for (const [name, label] of Object.entries(cases)) assert.strictEqual(T.buildingOf_(name), col(label), name);
  for (const admin of ['Evolution24 Admin', 'Office / all properties', 'Office']) assert.strictEqual(T.buildingOf_(admin), 'admin', admin);
  for (const other of ['The Biltmore', '444 Armstrong', '4940 Hillcrest', 'Property', 'Check', '']) {
    assert.strictEqual(T.buildingOf_(other), -1, other);
  }
});

test('month tab names', () => {
  assert.strictEqual(T.tabMonth_('Dec 2026'), '2026-12');
  assert.strictEqual(T.tabMonth_('Sept 2026'), '2026-09');
  assert.strictEqual(T.tabMonth_('July 2026 Revised'), '2026-07');
  assert.strictEqual(T.tabMonth_('January 2027'), '2027-01');
  assert.strictEqual(T.tabMonth_('Summary YTD'), null);
  assert.strictEqual(T.tabMonth_('Mgmt Fees Paid'), null);
  assert.strictEqual(T.laborRow_('2026-12'), 5);
  assert.strictEqual(T.laborRow_('2027-01'), 6);
  assert.strictEqual(T.laborRow_('2027-12'), 17);
  assert.deepStrictEqual(Array.from(T.monthsThrough_('2027-02-14')), ['2026-12', '2027-01', '2027-02']);
});

test('Evolution24 Admin is kept out of Maint Labor and shared evenly to the cent; other buildings are not billed here', () => {
  const lines = [
    { person: 'Bill', day: '2026-12-02', property: 'Office / all properties', hours: 2, pay: 102.58 },
    { person: 'Gianni ($23 role)', day: '2026-12-02', property: 'Evolution24 Admin', hours: 1, pay: 23 },
    { person: 'Summer', day: '2026-12-03', property: '301 Central Avenue', hours: 61, pay: 1708 },
    { person: 'Neven', day: '2026-12-04', property: 'Water Street', hours: 15, pay: 375 },
    { person: 'Bill', day: '2026-12-05', property: 'The Biltmore', hours: 6.5, pay: 321.98 },
    { person: 'Bill', day: '2026-11-28', property: 'Water Street', hours: 3, pay: 90 },     // before the start
    { person: 'Bill', day: '2027-01-03', property: '300 Alexander', hours: 2, pay: 60 },
  ];
  const t = T.tally_(lines, ['2026-12', '2027-01']);
  const dec = t.by['2026-12'];
  assert.strictEqual(dec.cents[col('301 Central Ave')], 170800);
  assert.strictEqual(dec.cents[col('168-176 N. Water St')], 37500);
  assert.strictEqual(dec.cents[col('Charlotte Square')], 0);
  assert.strictEqual(dec.admin, 10258 + 2300);
  assert.deepStrictEqual(Array.from(dec.adminShare), [1142, 1142, 1142, 1142, 1142, 1142, 1142, 1141, 1141, 1141, 1141]);
  assert.strictEqual(dec.notHere, 32198);
  assert.strictEqual(dec.cents.reduce((a, b) => a + b, 0), 170800 + 37500);
  assert.strictEqual(t.by['2027-01'].cents[col('357 Alexander')], 6000);
  assert.strictEqual(t.lines.length, 6);
  assert.deepStrictEqual(Array.from(t.lines, (l) => l.to),
    ['Evolution24 Admin', 'Evolution24 Admin', '301 Central Ave', '168-176 N. Water St', 'Not billed here', '357 Alexander']);
});

test('a Maint Labor cell: blank gets the link, a link keeps its extras, a typed amount stays', () => {
  const ref = "'Timesheet Labor'!C6";
  assert.strictEqual(T.linkFormula_('', '', ref), "='Timesheet Labor'!C6");
  assert.strictEqual(T.linkFormula_('', 0, ref), "='Timesheet Labor'!C6");
  assert.strictEqual(T.linkFormula_("='Timesheet Labor'!C5+457", 0, ref), "='Timesheet Labor'!C6+457");
  assert.strictEqual(T.linkFormula_("='Timesheet Labor'!C6", 0, ref), null);
  assert.strictEqual(T.linkFormula_('', 1014, ref), null);
  assert.strictEqual(T.linkFormula_('=546.12+406+457', 1409.12, ref), null);
});

/* A month tab as a grid, with just the Sheets calls linkMonthTabs_ makes. */
function tab(name, offset, maint) {
  const heads = ['', 'Property', '', '561 Main St', '301 Central Ave', '2215 James St', '121 Park Dr', '145 S Fitzhugh',
    '168-176 N. Water St', '31 Genesee St', '357 Alexander', '379 S Main St', 'St Paul', 'Charlotte Square', '', 'Check'];
  const rows = 75;
  const cols = 16;
  const grid = Array.from({ length: rows }, () => Array.from({ length: cols }, () => ({ v: '', f: '' })));
  heads.forEach((h, c) => { if (c >= 1) grid[0][c - (c >= 3 ? offset : 0)].v = h; });
  grid[19][1].v = 'Current Month Expenses';
  grid[27][1].v = 'Maint Labor';
  grid[31][1].v = 'TOTAL SEPTEMBER EXPENSES DUE: ';
  grid[33][1].v = 'Past Expenses Due:';
  grid[41][1].v = 'Maint Labor';      // Past Expenses Due: never touched
  Object.entries(maint || {}).forEach(([c, cell]) => { grid[27][Number(c)] = cell; });
  const range = (r, c, nr, nc) => ({
    getValues: () => grid.slice(r - 1, r - 1 + nr).map((row) => row.slice(c - 1, c - 1 + nc).map((x) => x.v)),
    getFormulas: () => grid.slice(r - 1, r - 1 + nr).map((row) => row.slice(c - 1, c - 1 + nc).map((x) => x.f)),
    getValue: () => grid[r - 1][c - 1].v,
    getFormula: () => grid[r - 1][c - 1].f,
    getNumberFormat: () => '#,##0.00',
    setValue(v) { grid[r - 1][c - 1].v = v; return this; },
    setFormula(f) { grid[r - 1][c - 1] = { v: 0, f }; return this; },
    setNote() { return this; },
    setFontWeight() { return this; },
    setNumberFormat() { return this; },
    clearContent() { for (let i = 0; i < nr; i++) for (let j = 0; j < nc; j++) grid[r - 1 + i][c - 1 + j] = { v: '', f: '' }; return this; },
  });
  return { grid, getName: () => name, getLastRow: () => grid.length, getLastColumn: () => cols, getRange: range,
    insertRowAfter: (r) => grid.splice(r, 0, Array.from({ length: cols }, () => ({ v: '', f: '' }))) };
}

test('linking: the right row, the right columns (also when they start early), Past Expenses untouched', () => {
  const dec = tab('Dec 2026', 0, { 4: { v: 1014, f: '' } });           // E: 301 Central, typed in
  const nov = tab('Nov 2026', 0);
  const jan = tab('Jan 2027', 1, { 4: { v: 0, f: "='Timesheet Labor'!C5+457" } });  // copied from Dec, early columns
  const out = T.linkMonthTabs_({ getSheets: () => [nov, dec, jan, { getName: () => 'Summary YTD' }] });
  assert.strictEqual(dec.grid[27][3].f, "='Timesheet Labor'!B5");      // 561 Main St
  assert.strictEqual(dec.grid[27][4].f, '');                            // left alone
  assert.strictEqual(dec.grid[27][13].f, "='Timesheet Labor'!L5");     // Charlotte Square
  assert.strictEqual(jan.grid[27][2].f, "='Timesheet Labor'!B6");      // 561 Main St, one column early
  assert.strictEqual(jan.grid[27][3].f, "='Timesheet Labor'!C6");
  assert.strictEqual(jan.grid[27][4].f, "='Timesheet Labor'!D6+457");  // the copied link: re-pointed, +457 kept
  assert.strictEqual(nov.grid[27][3].f, '');                            // before December: untouched
  assert.strictEqual(dec.grid[41][3].f, '');
  assert.deepStrictEqual(Array.from(out.kept), ['Dec 2026 301 Central Ave']);
  assert.strictEqual(dec.grid[28][1].v, 'Evolution24 Admin');         // right under Maint Labor
  assert.strictEqual(dec.grid[28][3].f, "='Timesheet Labor'!B69");    // 561 Main St's share, December
  assert.strictEqual(dec.grid[28][13].f, "='Timesheet Labor'!L69");   // Charlotte Square's share
  assert.strictEqual(jan.grid[28][2].f, "='Timesheet Labor'!B70");    // January, columns one early
  assert.strictEqual(dec.grid[32][1].v, 'TOTAL SEPTEMBER EXPENSES DUE: ');   // the total moved down one
  assert.strictEqual(out.cells, 10 + 11 + 11 + 11);
  const again = T.linkMonthTabs_({ getSheets: () => [dec] });         // a second refresh: nothing to do
  assert.strictEqual(again.cells, 0);
  assert.strictEqual(dec.grid.filter((r) => r[1].v === 'Evolution24 Admin').length, 1);
});

test('brand: what kind of line each row is, and highlight colours as brand tints', () => {
  assert.strictEqual(T.rowKind_(1, '', 'Property'), 'head');
  assert.strictEqual(T.rowKind_(12, 'September 2026', 'Income'), 'section');
  assert.strictEqual(T.rowKind_(20, '', 'Current Month Expenses'), 'section');
  assert.strictEqual(T.rowKind_(34, 'Prior Months', 'Past Expenses Due:'), 'section');
  assert.strictEqual(T.rowKind_(32, '', 'TOTAL SEPTEMBER EXPENSES DUE: '), 'total');
  assert.strictEqual(T.rowKind_(3, 'September 2026', 'Total Management Fees Paid'), 'section');
  assert.strictEqual(T.rowKind_(10, '', 'Total Management Fees Paid'), 'total');
  assert.strictEqual(T.rowKind_(18, '', '   Under (Carryover)/Over'), 'total');
  assert.strictEqual(T.rowKind_(19, '', 'YTD Total Variance through August 2026'), 'total');
  assert.strictEqual(T.rowKind_(28, '', 'Maint Labor'), 'line');
  assert.strictEqual(T.rowKind_(29, '', 'Evolution24 Admin'), 'line');
  assert.strictEqual(T.brandTint_('#00ff00'), '#E1E8D4');   // the bright green block
  assert.strictEqual(T.brandTint_('#cccccc'), '#F4F1EA');   // the grey carry-over line
  assert.strictEqual(T.brandTint_('#ffff00'), '#F3E3C8');
  assert.strictEqual(T.brandTint_('#ffffff'), null);
  assert.strictEqual(T.brandTint_('#DEBB92'), null);
});

console.log(failed ? `${failed} FAILED` : `all ${n} passed`);
process.exit(failed ? 1 : 0);
