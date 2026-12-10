/**
 * Management Fees 2026: Maint Labor from the contractor timesheets (pay logs).
 *
 * Each month's tab has a "Maint Labor" line under "Current Month Expenses", a column per building.
 * From December 2026 on, that line comes from the contractors' pay logs: what each pay log works out
 * as their pay, for the hours they logged at each building that month. It only reads the pay logs;
 * it never writes to them.
 *
 * Set up, once:
 *  1. Open "Management Fees 2026". Extensions > Apps Script. Replace the code there with this file.
 *  2. Project Settings (the gear): tick "Show appsscript.json manifest file in editor". Back in the
 *     editor, replace appsscript.json with tools/mgmt-fees/appsscript.json.
 *  3. Save. Choose refreshMaintLabor at the top and press Run; allow access when asked. Whoever runs
 *     it needs to be able to open every contractor's pay log.
 *  4. In the sheet: Evolution24 > Refresh maint labor whenever you want it up to date, or
 *     Evolution24 > Refresh every morning.
 *
 * What it makes and changes:
 *  Contractors       the people whose pay logs count: Bill, Neven and Summer to start with. Add a
 *                    new contractor by typing their name under the others, as their pay log is named
 *                    ("Evolution24 Pay Log - Name"); paste the pay log's link in column B if it is
 *                    named differently. Column C says what was found.
 *  Timesheet Labor   one row a month from December 2026: each building's labor, the total, Evolution24
 *                    Admin (office time), and what was logged to buildings that have no column in
 *                    this workbook (not billed here). Further down, each building's share of
 *                    Evolution24 Admin, month by month.
 *  Timesheet Lines   every line it counted: month, contractor, date, building as logged, which
 *                    column it went to, hours, pay. For checking a number.
 *  Month tabs        from "Dec 2026" on, each building's Maint Labor cell becomes a link to its
 *                    month's row on Timesheet Labor, e.g. ='Timesheet Labor'!C5. To add an outside
 *                    invoice, add it to the formula: ='Timesheet Labor'!C5+457. A refresh keeps the
 *                    "+457". A cell that already holds a typed amount is left alone and listed when
 *                    the refresh ends. A new month's tab made by copying the last one is put right
 *                    at the next refresh. Each of these tabs also gets an "Evolution24 Admin" line right
 *                    under Maint Labor: each building's even share of the office time, in its total.
 *
 * Evolution24 Admin: hours logged as "Evolution24 Admin" (or, on older pay logs, "Office / all
 * properties") are office time. They are kept out of Maint Labor and shared evenly, to the cent,
 * across the buildings on their own line, Evolution24 Admin, under Maint Labor.
 */

const START = { year: 2026, month: 12 };          // the first month the timesheets fill in
const LOG_PREFIX = 'Evolution24 Pay Log - ';
const LOG_TAB = 'Pay log';
const LOG_FIRST_ROW = 11;
const SLOTS = 6;            // property and hours slots in each day's row
const SLOT_PAY_COL = 18;    // R: the first slot's pay (hidden)
const TABS = { people: 'Contractors', labor: 'Timesheet Labor', lines: 'Timesheet Lines' };
const FIRST_CONTRACTORS = ['Bill', 'Neven', 'Summer'];
const PEOPLE_FIRST_ROW = 4;
const LABOR_FIRST_ROW = 5;  // December 2026's row; each month after it is the next row down
const LABOR_ROWS = 60;      // months kept on Timesheet Labor (five years)
const SHARE_FIRST_ROW = LABOR_FIRST_ROW + LABOR_ROWS + 4;   // December's row in the Admin shares table
const ADMIN = /^(evolution\s*24 admin|e24 admin|admin|office|all properties|office\s*\/\s*all properties)$/i;
const ADMIN_LABEL = 'Evolution24 Admin';
const NOT_HERE = 'Not billed here';
const ADMIN_ROW = 'Evolution24 Admin';

// The buildings with a column in the month tabs, in their order, with every name they go by: the
// pay logs' names, the month tabs' headings and the Summary tabs' shorter ones.
const BUILDINGS = [
  { label: '561 Main St', names: ['561 South Main', '561 S Main', '561 Main St', '561 Main'] },
  { label: '301 Central Ave', names: ['301 Central Avenue', '301 Central Ave', '301 Central'] },
  { label: '2215 James St', names: ['2215 James Street', '2215 James St', '2215 James'] },
  { label: '121 Park Dr', names: ['121 Park Drive', '121 Park Dr', '121 Park'] },
  { label: '145 S Fitzhugh', names: ['145 South Fitzhugh', '145 S Fitzhugh', '145 South Fitzhugh Street'] },
  { label: '168-176 N. Water St', names: ['Water Street', '168-176 N. Water St', '168-176 N Water St', 'Water St'] },
  { label: '31 Genesee St', names: ['31 Genesee Street', '31 Genesee St', '31 Genesee'] },
  // The pay logs first listed this building as "300 Alexander"; it is 357 Alexander.
  { label: '357 Alexander', names: ['357 Alexander', '357 Alexander St', '357 Alexander Street', '300 Alexander'] },
  { label: '379 S Main St', names: ['379 South Main', '379 S Main St', '379 S Main', '379 Main St'] },
  { label: 'St Paul', names: ['181 St. Paul', 'St Paul', 'St. Paul', '181 St Paul', '181 St. Paul Street'] },
  { label: 'Charlotte Square', names: ['Charlotte Square', 'Charlotte Sq', '50 Charlotte Square'] },
];

const INK = '#151613';
const CREAM = '#E5E6D3';
const PAPER = '#F4F1EA';
const INPUT = '#F8EEDF';
const MUTED = '#6B6A63';
const TAN = '#DEBB92';
const ACCENT = '#8A6232';
const LINE = '#D8D3C6';
const WHITE = '#FFFFFF';
const SANS = 'Manrope';
const MONEY = '#,##0.00;-#,##0.00;"–"';
const HOURS = '0.0#;-0.0#;"–"';

/* ---- menu ------------------------------------------------------------------------------ */

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Evolution24')
    .addItem('Refresh maint labor', 'refreshMaintLabor')
    .addItem('Brand the workbook', 'brandWorkbook')
    .addSeparator()
    .addItem('Refresh every morning', 'refreshEveryMorning')
    .addItem('Stop refreshing', 'stopRefreshing')
    .addToUi();
}

function refreshEveryMorning() {
  stopRefreshing();
  ScriptApp.newTrigger('refreshMaintLabor').timeBased().everyDays(1).atHour(6).create();
  toast_('Maint labor will refresh every morning around 6.');
}

function stopRefreshing() {
  ScriptApp.getProjectTriggers().filter((t) => t.getHandlerFunction() === 'refreshMaintLabor')
    .forEach((t) => ScriptApp.deleteTrigger(t));
}

/* ---- the refresh ----------------------------------------------------------------------- */

function refreshMaintLabor() {
  const lock = LockService.getDocumentLock();
  if (!lock.tryLock(30000)) return;
  try {
    const ss = SpreadsheetApp.getActive();
    const tz = ss.getSpreadsheetTimeZone();
    const people = readContractors_(ss);
    const read = readPayLogs_(people, tz);
    writeContractors_(ss, people);
    const months = monthsThrough_(today_(tz));
    const labor = tally_(read.lines, months);
    writeLabor_(ss, labor, months, tz);
    writeLines_(ss, labor.lines);
    const linked = linkMonthTabs_(ss);
    const notes = [];
    people.filter((p) => p.problem).forEach((p) => notes.push(p.name + ': ' + p.problem));
    if (read.unpriced) notes.push(read.unpriced + ' h logged without a pay amount (no rate on the pay log?) count as $0.');
    linked.kept.forEach((k) => notes.push(k + ' already had an amount typed in, so it was left as it is.'));
    if (linked.missing.length) notes.push('No Maint Labor line found on: ' + linked.missing.join(', ') + '.');
    const msg = 'Maint labor refreshed: ' + labor.lines.length + ' timesheet lines, '
      + linked.cells + ' Maint Labor cells linked.';
    if (notes.length && isInteractive_()) SpreadsheetApp.getUi().alert(msg + '\n\n' + notes.join('\n'));
    else toast_(msg);
  } finally {
    lock.releaseLock();
  }
}

/* ---- contractors and their pay logs ----------------------------------------------------- */

function readContractors_(ss) {
  let sheet = ss.getSheetByName(TABS.people);
  if (!sheet) sheet = makeContractors_(ss);
  const last = sheet.getLastRow();
  if (last < PEOPLE_FIRST_ROW) return [];
  return sheet.getRange(PEOPLE_FIRST_ROW, 1, last - PEOPLE_FIRST_ROW + 1, 2).getValues()
    .map((r, i) => ({ row: PEOPLE_FIRST_ROW + i, name: text_(r[0]), link: text_(r[1]), files: [], problem: '' }))
    .filter((p) => p.name);
}

function makeContractors_(ss) {
  const sheet = ss.insertSheet(TABS.people);
  sheet.getRange('A1').setValue('Contractors whose timesheets fill in Maint Labor').setFontWeight('bold').setFontSize(13);
  sheet.getRange('A2').setValue('Add a contractor by typing their name as their pay log is named ("'
    + LOG_PREFIX + 'Name"). Paste the pay log\'s link in B if it is named differently.').setFontColor(MUTED);
  sheet.getRange(3, 1, 1, 3).setValues([['Contractor', 'Pay log (optional link)', 'Found']])
    .setFontWeight('bold').setBackground(INK).setFontColor(CREAM);
  sheet.getRange(PEOPLE_FIRST_ROW, 1, FIRST_CONTRACTORS.length, 1)
    .setValues(FIRST_CONTRACTORS.map((n) => [n]));
  sheet.getRange(PEOPLE_FIRST_ROW, 1, 30, 2).setBackground(INPUT);
  sheet.setColumnWidth(1, 160).setColumnWidth(2, 320).setColumnWidth(3, 420);
  sheet.setFrozenRows(3);
  return sheet;
}

function writeContractors_(ss, people) {
  const sheet = ss.getSheetByName(TABS.people);
  people.forEach((p) => {
    const found = p.files.length
      ? p.files.map((f) => f.getName()).join(', ') + (p.problem ? ' — ' + p.problem : '')
      : p.problem || 'No pay log found';
    sheet.getRange(p.row, 3).setValue(found).setFontColor(p.files.length && !p.problem ? INK : '#B3261E');
  });
}

/** Each contractor's pay logs: the linked file, or every "Evolution24 Pay Log - Name" (and
 *  "... - Name (role)") Drive finds, leaving out copies and the template. */
function payLogsFor_(person, all) {
  if (person.link) {
    const id = (person.link.match(/[-\w]{25,}/) || [])[0];
    if (!id) { person.problem = 'The link in column B is not a Google Sheet link.'; return []; }
    try { return [DriveApp.getFileById(id)]; } catch (e) { person.problem = 'Could not open the linked pay log.'; return []; }
  }
  const want = (LOG_PREFIX + person.name).toLowerCase();
  return all.filter((f) => {
    const n = f.getName().trim().toLowerCase();
    return n === want || n.indexOf(want + ' (') === 0;
  });
}

function allPayLogs_() {
  const out = [];
  const it = DriveApp.searchFiles("title contains 'Pay Log' and mimeType = 'application/vnd.google-apps.spreadsheet' and trashed = false");
  while (it.hasNext()) {
    const f = it.next();
    if (/^copy of /i.test(f.getName()) || /template/i.test(f.getName())) continue;
    out.push(f);
  }
  return out;
}

function readPayLogs_(people, tz) {
  const all = people.some((p) => !p.link) ? allPayLogs_() : [];
  const lines = [];
  let unpriced = 0;
  people.forEach((person) => {
    person.files = payLogsFor_(person, all);
    if (!person.files.length && !person.problem) person.problem = 'No pay log named "' + LOG_PREFIX + person.name + '" found.';
    person.files.forEach((file) => {
      try {
        const sheet = SpreadsheetApp.openById(file.getId()).getSheetByName(LOG_TAB);
        if (!sheet) { person.problem = file.getName() + ' has no "' + LOG_TAB + '" tab.'; return; }
        const last = sheet.getLastRow();
        if (last < LOG_FIRST_ROW) return;
        const rows = last - LOG_FIRST_ROW + 1;
        const add = (date, property, hours, pay) => {
          if (!(date instanceof Date) || isNaN(date) || typeof hours !== 'number' || !(hours > 0)) return;
          if (typeof pay !== 'number') { unpriced += hours; pay = 0; }
          lines.push({ person: person.name, day: Utilities.formatDate(date, tz, 'yyyy-MM-dd'),
            property: text_(property), hours: hours, pay: pay });
        };
        if (text_(sheet.getRange('B8').getValue()) === 'Property 1') {
          const width = Math.min(sheet.getMaxColumns(), SLOT_PAY_COL + SLOTS - 1);
          sheet.getRange(LOG_FIRST_ROW, 1, rows, width).getValues().forEach((row) => {
            for (let k = 0; k < SLOTS; k++) add(row[0], row[1 + 2 * k], row[2 + 2 * k], row[SLOT_PAY_COL - 1 + k]);
          });
        } else {
          // The first pay log layout: a line per property, the date in F, pay in D.
          sheet.getRange(LOG_FIRST_ROW, 1, rows, 6).getValues().forEach((row) => add(row[5], row[1], row[2], row[3]));
        }
      } catch (e) {
        person.problem = file.getName() + ' could not be read: ' + e.message;
      }
    });
  });
  return { lines: lines, unpriced: Math.round(unpriced * 100) / 100 };
}

/* ---- adding up (no Sheets calls: tests/mgmt-fees runs these) ----------------------------- */

const norm_ = (s) => String(s || '').toLowerCase().replace(/\bstreet\b/g, 'st').replace(/\bavenue\b/g, 'ave')
  .replace(/\bdrive\b/g, 'dr').replace(/\bsouth\b/g, 's').replace(/\bnorth\b/g, 'n').replace(/\bsquare\b/g, 'sq')
  .replace(/[^a-z0-9]+/g, ' ').trim();

/** The building (index into BUILDINGS) a name stands for, -1 for none, 'admin' for Evolution24 Admin. */
function buildingOf_(name) {
  if (ADMIN.test(String(name || '').trim())) return 'admin';
  const n = norm_(name);
  if (!n) return -1;
  return BUILDINGS.findIndex((b) => b.names.some((x) => norm_(x) === n));
}

/** 'yyyy-MM' keys from START through the given 'yyyy-MM-dd', in order. */
function monthsThrough_(day) {
  const out = [];
  let y = START.year;
  let m = START.month;
  const [ly, lm] = day.split('-').map(Number);
  while ((y < ly || (y === ly && m <= lm)) && out.length < LABOR_ROWS) {
    out.push(y + '-' + String(m).padStart(2, '0'));
    m += 1;
    if (m > 12) { m = 1; y += 1; }
  }
  return out;
}

/** Splits cents evenly over n buildings; the leftover cents go to the first ones. */
function splitCents_(cents, n) {
  const each = Math.floor(cents / n);
  const left = cents - each * n;
  return Array.from({ length: n }, (_, i) => each + (i < left ? 1 : 0));
}

/** Totals by month and building, in cents, plus the lines behind them. */
function tally_(lines, months) {
  const nb = BUILDINGS.length;
  const by = {};
  months.forEach((m) => { by[m] = { cents: new Array(nb).fill(0), hours: new Array(nb).fill(0), admin: 0, adminHours: 0, notHere: 0 }; });
  const out = [];
  lines.forEach((l) => {
    const month = l.day.slice(0, 7);
    if (!by[month]) return;
    const cents = Math.round(l.pay * 100);
    const b = buildingOf_(l.property);
    const t = by[month];
    let to;
    if (b === 'admin') { t.admin += cents; t.adminHours += l.hours; to = ADMIN_LABEL; }
    else if (b < 0) { t.notHere += cents; to = NOT_HERE; }
    else { t.cents[b] += cents; t.hours[b] += l.hours; to = BUILDINGS[b].label; }
    out.push({ month: month, person: l.person, day: l.day, property: l.property || '(none)', to: to, hours: l.hours, pay: l.pay });
  });
  months.forEach((m) => { by[m].adminShare = splitCents_(by[m].admin, nb); });
  out.sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : a.person < b.person ? -1 : a.person > b.person ? 1 : 0));
  return { by: by, lines: out };
}

/** 'Dec 2026', 'Sept 2026', 'July 2026 Revised' → '2026-12', '2026-09', '2026-07'; else null. */
function tabMonth_(name) {
  const m = String(name).trim().match(/^([A-Za-z]+)\.?\s+(\d{4})\b/);
  if (!m) return null;
  const i = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
    .indexOf(m[1].slice(0, 3).toLowerCase());
  return i < 0 ? null : m[2] + '-' + String(i + 1).padStart(2, '0');
}

/** Timesheet Labor's row for a month. */
function laborRow_(month) {
  const [y, m] = month.split('-').map(Number);
  return LABOR_FIRST_ROW + (y - START.year) * 12 + (m - START.month);
}

/** Timesheet Labor's column letter for BUILDINGS[i]: B, C, ... */
const laborCol_ = (i) => String.fromCharCode(66 + i);

/** What a Maint Labor cell should hold, or null to leave it: a blank or zero cell gets the link;
 *  a cell already linked keeps whatever was added after the link ("+457"), pointed at the right
 *  row; a typed amount or another formula is left alone. */
function linkFormula_(formula, value, ref) {
  const LINK = /'Timesheet Labor'!\$?[A-Z]+\$?\d+/;
  if (formula && LINK.test(formula)) {
    const next = formula.replace(LINK, ref);
    return next === formula ? null : next;
  }
  if (formula) return null;
  if (value === '' || value === null || value === 0) return '=' + ref;
  return null;
}

/* ---- writing ---------------------------------------------------------------------------- */

function writeLabor_(ss, labor, months, tz) {
  let sheet = ss.getSheetByName(TABS.labor);
  if (!sheet) sheet = ss.insertSheet(TABS.labor);
  const nb = BUILDINGS.length;
  const width = nb + 4;
  sheet.getRange('A1').setValue('Maint labor from the contractor timesheets').setFontWeight('bold').setFontSize(13);
  sheet.getRange('A2').setValue('Refreshed ' + Utilities.formatDate(new Date(), tz, 'MMM d, yyyy h:mm a')
    + '. Pay as logged on each pay log. Evolution24 Admin (office time) is shared evenly across the '
    + nb + ' buildings, to the cent: each one\'s share is in the table further down.'
    + ' Read only: Evolution24 > Refresh maint labor rewrites it.').setFontColor(MUTED);
  sheet.getRange(4, 1, 1, width).setValues([['Month'].concat(BUILDINGS.map((b) => b.label), ['Total billed', ADMIN_LABEL, NOT_HERE])])
    .setFontWeight('bold').setBackground(INK).setFontColor(CREAM).setWrap(true);
  const rows = months.map((m) => {
    const t = labor.by[m];
    const [y, mo] = m.split('-').map(Number);
    const cells = t.cents.map((c) => c / 100);
    return [new Date(y, mo - 1, 1)].concat(cells, [cells.reduce((a, b) => a + b, 0), t.admin / 100, t.notHere / 100]);
  });
  sheet.getRange(LABOR_FIRST_ROW, 1, LABOR_ROWS, width).clearContent();
  if (rows.length) {
    sheet.getRange(LABOR_FIRST_ROW, 1, rows.length, width).setValues(rows);
    sheet.getRange(LABOR_FIRST_ROW, 1, rows.length, 1).setNumberFormat('mmm yyyy');
    sheet.getRange(LABOR_FIRST_ROW, 2, rows.length, width - 1).setNumberFormat(MONEY);
    sheet.getRange(LABOR_FIRST_ROW, nb + 2, rows.length, 1).setFontWeight('bold');
  }
  // Evolution24 Admin, each building's share: what the month tabs' Evolution24 Admin line shows.
  sheet.getRange(SHARE_FIRST_ROW - 2, 1).setValue(ADMIN_LABEL + ': each building\'s share')
    .setFontWeight('bold').setFontSize(12);
  sheet.getRange(SHARE_FIRST_ROW - 1, 1, 1, nb + 2).setValues([['Month'].concat(BUILDINGS.map((b) => b.label), ['Total'])])
    .setFontWeight('bold').setBackground(INK).setFontColor(CREAM).setWrap(true);
  const shares = months.map((m) => {
    const [y, mo] = m.split('-').map(Number);
    const cells = labor.by[m].adminShare.map((c) => c / 100);
    return [new Date(y, mo - 1, 1)].concat(cells, [labor.by[m].admin / 100]);
  });
  sheet.getRange(SHARE_FIRST_ROW, 1, LABOR_ROWS, nb + 2).clearContent();
  if (shares.length) {
    sheet.getRange(SHARE_FIRST_ROW, 1, shares.length, nb + 2).setValues(shares);
    sheet.getRange(SHARE_FIRST_ROW, 1, shares.length, 1).setNumberFormat('mmm yyyy');
    sheet.getRange(SHARE_FIRST_ROW, 2, shares.length, nb + 1).setNumberFormat(MONEY);
  }
  sheet.setFrozenRows(4);
  sheet.setFrozenColumns(1);
  sheet.setColumnWidth(1, 90);
  for (let c = 2; c <= width; c++) sheet.setColumnWidth(c, 100);
}

function writeLines_(ss, lines) {
  let sheet = ss.getSheetByName(TABS.lines);
  if (!sheet) sheet = ss.insertSheet(TABS.lines);
  sheet.clearContents();
  const head = ['Month', 'Contractor', 'Date', 'Logged as', 'Billed to', 'Hours', 'Pay'];
  const rows = lines.map((l) => [l.month, l.person, l.day, l.property, l.to, l.hours, l.pay]);
  sheet.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold').setBackground(INK).setFontColor(CREAM);
  if (rows.length) {
    sheet.getRange(2, 1, rows.length, head.length).setValues(rows);
    sheet.getRange(2, 6, rows.length, 1).setNumberFormat(HOURS);
    sheet.getRange(2, 7, rows.length, 1).setNumberFormat(MONEY);
  }
  sheet.setFrozenRows(1);
}

/** Points each month tab's Maint Labor cells (from START on) at Timesheet Labor. */
function linkMonthTabs_(ss) {
  const out = { cells: 0, kept: [], missing: [] };
  const first = START.year + '-' + String(START.month).padStart(2, '0');
  ss.getSheets().forEach((sheet) => {
    const month = tabMonth_(sheet.getName());
    if (!month || month < first || laborRow_(month) >= LABOR_FIRST_ROW + LABOR_ROWS) return;
    const lastRow = Math.min(sheet.getLastRow(), 80);
    const lastCol = Math.min(sheet.getLastColumn(), 30);
    if (lastRow < 2 || lastCol < 2) return;
    const labels = sheet.getRange(1, 2, lastRow, 1).getValues().map((r) => text_(r[0]));
    const start = labels.findIndex((s) => /current month expenses/i.test(s));
    const at = labels.findIndex((s, i) => i > start && start >= 0 && /^maint\.?\s*labou?r$/i.test(s));
    if (at < 0) { out.missing.push(sheet.getName()); return; }
    const row = at + 1;
    const heads = sheet.getRange(1, 1, 1, lastCol).getValues()[0];
    const range = sheet.getRange(row, 1, 1, lastCol);
    const formulas = range.getFormulas()[0];
    const values = range.getValues()[0];
    let lastBuilding = -1;
    heads.forEach((h, c) => {
      const b = buildingOf_(h);
      if (typeof b !== 'number' || b < 0) return;
      lastBuilding = c;
      const ref = "'" + TABS.labor + "'!" + laborCol_(b) + laborRow_(month);
      const next = linkFormula_(formulas[c], values[c], ref);
      if (next) { sheet.getRange(row, c + 1).setFormula(next); out.cells += 1; }
      else if (!(formulas[c] && formulas[c].indexOf(TABS.labor) >= 0)) {
        out.kept.push(sheet.getName() + ' ' + BUILDINGS[b].label);
      }
    });
    if (lastBuilding >= 0) adminRow_(sheet, labels, start, row, heads, month, out);
  });
  return out;
}

/** The Evolution24 Admin line, right under Maint Labor in the month's expenses, so each building's
 *  share of office time is in its total. Made once (a row inserted under Maint Labor: Sheets moves
 *  the totals and other tabs' references along with it), then each building's cell is linked to its
 *  share on Timesheet Labor, like Maint Labor. */
function adminRow_(sheet, labels, start, maintRow, heads, month, out) {
  const total = labels.findIndex((s, i) => i > start && /^total\b.*\bexpenses due/i.test(s));
  // An earlier version put the line under the total, apart from it: take that one away.
  if (total >= 0) {
    for (let i = total + 1; i <= total + 2 && i < labels.length; i++) {
      if (labels[i] === ADMIN_ROW) { sheet.getRange(i + 1, 1, 1, heads.length).clearContent(); labels[i] = ''; }
    }
  }
  let at = labels.findIndex((s, i) => i > start && (total < 0 || i < total) && s === ADMIN_ROW);
  if (at < 0) {
    sheet.insertRowAfter(maintRow);
    sheet.getRange(maintRow + 1, 2).setValue(ADMIN_ROW)
      .setNote('Office time from the contractor timesheets (logged as Evolution24 Admin), shared evenly across '
        + 'the buildings. From the Timesheet Labor tab.');
    at = maintRow;                                   // 0-based index of the new row
  }
  const row = at + 1;
  const range = sheet.getRange(row, 1, 1, heads.length);
  const formulas = range.getFormulas()[0];
  const values = range.getValues()[0];
  const shareRow = SHARE_FIRST_ROW + (laborRow_(month) - LABOR_FIRST_ROW);
  heads.forEach((h, c) => {
    const b = buildingOf_(h);
    if (typeof b !== 'number' || b < 0) return;
    const next = linkFormula_(formulas[c], values[c], "'" + TABS.labor + "'!" + laborCol_(b) + shareRow);
    if (next) { sheet.getRange(row, c + 1).setFormula(next); out.cells += 1; }
  });
}

/* ---- the brand treatment ---------------------------------------------------------------- */
/* Evolution24 > Brand the workbook: our colours and type on every visible tab. Formatting only:
   no value, formula, row or column changes, so nothing that adds up or links can break. Safe to run
   again, e.g. after making a new month's tab. Colours someone added to mark something (the bright
   green block of fee lines, the grey carry-over line) keep their meaning as a softer brand tint. */

const SECTION = /^(income|current month expenses|past expenses due|mgmt fees paid|expenses paid|expense variance|income variance|management fees)/i;
const TOTAL_ROW = /^(total|ytd total|under \(carryover\))/i;

/** What kind of line a ledger row is: 'head' (row 1), 'total', 'section' or 'line'. */
function rowKind_(row, a, b) {
  if (row === 1) return 'head';
  const label = text_(b);
  if (label && (text_(a) || SECTION.test(label))) return 'section';   // a month in A heads a section
  if (TOTAL_ROW.test(label)) return 'total';
  return 'line';
}

/** A colour someone picked, as the brand tint closest in meaning; white and our own stay. */
function brandTint_(hex) {
  const h = String(hex || '').toLowerCase();
  if (!/^#[0-9a-f]{6}$/.test(h) || h === '#ffffff') return null;
  if ([INK, CREAM, TAN, PAPER, ACCENT, INPUT, LINE].map((c) => c.toLowerCase()).indexOf(h) >= 0) return null;
  const r = parseInt(h.slice(1, 3), 16), g = parseInt(h.slice(3, 5), 16), b = parseInt(h.slice(5, 7), 16);
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  if (max - min < 24) return PAPER;                                      // greys
  if (g === max && g - Math.max(r, b) > 20) return '#E1E8D4';            // greens: sage
  if (r === max && g > b + 40 && g > 150) return '#F3E3C8';              // yellows, oranges: light tan
  if (r === max) return '#F2DAD3';                                       // reds, pinks: blush
  return '#DCE5EC';                                                      // blues, purples: mist
}

function isLedger_(sheet) {
  const lastCol = Math.min(sheet.getLastColumn(), 30);
  if (lastCol < 4) return false;
  const heads = sheet.getRange(1, 1, 1, lastCol).getValues()[0];
  return heads.filter((h) => typeof buildingOf_(h) === 'number' && buildingOf_(h) >= 0).length >= 3;
}

function brandWorkbook() {
  const ss = SpreadsheetApp.getActive();
  let done = 0;
  ss.getSheets().forEach((sheet) => {
    if (sheet.isSheetHidden()) return;
    const name = sheet.getName();
    if (name === TABS.people || name === TABS.labor || name === TABS.lines) { brandOwn_(sheet); done += 1; return; }
    if (isLedger_(sheet)) brandLedger_(sheet); else brandPlain_(sheet);
    sheet.setTabColor(tabMonth_(name) ? TAN : /summary|fees paid/i.test(name) ? INK : MUTED);
    done += 1;
  });
  toast_('Brand treatment applied to ' + done + ' tabs.');
}

/** The month tabs and the summaries: buildings across, lines down. */
function brandLedger_(sheet) {
  const rows = Math.min(sheet.getLastRow(), 200);
  const cols = Math.min(sheet.getLastColumn(), 30);
  if (rows < 1 || cols < 1) return;
  const all = sheet.getRange(1, 1, rows, cols);
  const values = all.getValues();
  const formats = all.getNumberFormats();
  const bgs = all.getBackgrounds();
  const outBg = [], outColour = [], outWeight = [], outFormat = [], outAlign = [];
  for (let r = 0; r < rows; r++) {
    const kind = rowKind_(r + 1, values[r][0], values[r][1]);
    const bg = [], colour = [], weight = [], format = [], align = [];
    for (let c = 0; c < cols; c++) {
      const v = values[r][c];
      const numeric = typeof v === 'number' || (formats[r][c] && /[0#]/.test(formats[r][c]));
      const pct = /%/.test(formats[r][c] || '');
      let b = brandTint_(bgs[r][c]) || WHITE;
      let f = INK;
      let w = 'normal';
      if (kind === 'head') { b = INK; f = CREAM; w = 'bold'; }
      else if (kind === 'section') { b = c < 2 ? TAN : '#EFDDC4'; w = 'bold'; }
      else if (kind === 'total') { b = CREAM; w = 'bold'; }
      if (c === 0 && kind !== 'head') { f = kind === 'section' ? INK : ACCENT; w = 'bold'; }
      bg.push(b);
      colour.push(f);
      weight.push(w);
      format.push(c >= 2 && kind !== 'head' && typeof v !== 'string' && !pct && (numeric || v === '') ? MONEY : (formats[r][c] || ''));
      align.push(kind === 'head' ? (c >= 2 ? 'center' : 'left') : c >= 2 ? 'right' : 'left');
    }
    outBg.push(bg); outColour.push(colour); outWeight.push(weight); outFormat.push(format); outAlign.push(align);
  }
  sheet.setHiddenGridlines(true);
  all.setFontFamily(SANS).setFontSize(10).setVerticalAlignment('middle')
    .setBackgrounds(outBg).setFontColors(outColour).setFontWeights(outWeight)
    .setNumberFormats(outFormat).setHorizontalAlignments(outAlign);
  all.setBorder(false, false, false, false, false, false);
  sheet.getRange(1, 1, 1, cols).setWrap(true).setFontSize(9);
  sheet.setRowHeight(1, 40);
  // A hairline under every line, a firm rule over every total.
  sheet.getRange(2, 1, Math.max(rows - 1, 1), cols)
    .setBorder(null, null, true, null, null, true, LINE, SpreadsheetApp.BorderStyle.SOLID);
  for (let r = 1; r < rows; r++) {
    if (rowKind_(r + 1, values[r][0], values[r][1]) === 'total') {
      sheet.getRange(r + 1, 1, 1, cols).setBorder(true, null, null, null, null, null, INK, SpreadsheetApp.BorderStyle.SOLID_MEDIUM);
    }
  }
  sheet.setColumnWidth(1, 120);
  sheet.setColumnWidth(2, 340);
  for (let c = 3; c <= cols; c++) {
    const h = values[0][c - 1];
    sheet.setColumnWidth(c, typeof buildingOf_(h) === 'number' && buildingOf_(h) >= 0 ? 108 : (h ? 90 : 24));
  }
  sheet.setFrozenRows(1);
  sheet.setFrozenColumns(2);
}

/** Notes, Mgmt Fees Paid and anything else: our type, and an ink band on a heading row. */
function brandPlain_(sheet) {
  const rows = Math.min(sheet.getLastRow(), 400);
  const cols = Math.min(sheet.getLastColumn(), 30);
  if (rows < 1 || cols < 1) return;
  const all = sheet.getRange(1, 1, rows, cols);
  all.setFontFamily(SANS).setFontSize(10).setFontColor(INK).setVerticalAlignment('middle');
  const bgs = all.getBackgrounds().map((row) => row.map((h) => brandTint_(h) || WHITE));
  all.setBackgrounds(bgs);
  sheet.getRange(1, 1, 1, cols).setBackground(INK).setFontColor(CREAM).setFontWeight('bold');
  sheet.setRowHeight(1, 32);
  sheet.setHiddenGridlines(true);
  sheet.getRange(2, 1, Math.max(rows - 1, 1), cols)
    .setBorder(null, null, true, null, null, true, LINE, SpreadsheetApp.BorderStyle.SOLID);
  sheet.setFrozenRows(1);
}

/** Contractors, Timesheet Labor, Timesheet Lines. */
function brandOwn_(sheet) {
  const rows = Math.max(sheet.getLastRow(), 3);
  const cols = Math.max(sheet.getLastColumn(), 3);
  sheet.getRange(1, 1, rows, cols).setFontFamily(SANS).setVerticalAlignment('middle');
  sheet.setHiddenGridlines(true);
  if (sheet.getName() !== TABS.lines) {
    sheet.getRange('A1').setFontColor(ACCENT).setFontSize(14).setFontWeight('bold');
    sheet.setRowHeight(1, 34);
  }
  sheet.setTabColor(ACCENT);
}

/* ---- small things ----------------------------------------------------------------------- */

function text_(v) {
  return v === null || v === undefined ? '' : String(v).trim();
}

function today_(tz) {
  return Utilities.formatDate(new Date(), tz, 'yyyy-MM-dd');
}

function toast_(msg) {
  try { SpreadsheetApp.getActive().toast(msg, 'Evolution24', 8); } catch (e) { /* run by a trigger */ }
}

function isInteractive_() {
  try { SpreadsheetApp.getUi(); return true; } catch (e) { return false; }
}
