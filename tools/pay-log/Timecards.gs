/**
 * Evolution24 timecards: hours from the field app's timer, written into each person's pay log.
 *
 * Ownership: this script is part of Evolution24 Field, a white-label edition of Caliper, which is
 * proprietary software of Gianni Arone and Declan Mulligan (Caliper). It is licensed to
 * Evolution24 Properties at no charge under a white-label license; Evolution24 Properties does not
 * own it. (c) 2026 Caliper. All rights reserved.
 *
 * When someone stops a timer in the Evolution24 Field app (Caliper), or a timesheet entry is added,
 * changed or deleted, the app sends that person's whole day here: the hours at each property. This
 * script writes them into that day's row of their pay log (the Google Sheet tools/pay-log/make.py
 * lays out): a property and its hours in a free slot, as if they had typed it.
 *
 * What it will and won't touch:
 *  - Only slots it wrote itself. Each one carries a cell note on the property that starts
 *    "Caliper". On every send it clears its own slots for that day and writes them again, so a
 *    second send of the same day changes nothing, and an edit or a delete in the app is carried over.
 *  - Never a slot someone typed in. Hours typed by hand stay as they are, and the app's hours go in
 *    the slots that are still free. To keep a slot the app wrote as it is, delete its note: from
 *    then on it is yours, and the app leaves it alone (and writes its own hours elsewhere).
 *  - The "Work done" note on the right only when it is empty, or was written by the app.
 *  - Only Google Sheets with "Pay Log" in the name, not the template, in the pay-logs folder below
 *    (and folders under it, three deep). Nothing else, whatever it is asked.
 *  - Property names are matched to the pay log's own property list (Monthly summary): "301 Central
 *    Ave" in the app goes in as "301 Central Avenue". A name not on the list goes in as the app has
 *    it (the sheet warns, and the labor report counts it under Other); time with no property goes
 *    in as Evolution24 Admin.
 *  - If all six slots of the day are already taken, the hours that do not fit are not written, and
 *    the app shows that on the person's timesheet.
 *
 * It also reads: the hours people type into their pay logs go back to the app's timesheet. Only
 * typed slots are read, never the app's own (the ones with the "Caliper" note), so no hour is
 * counted twice, and the app never writes what it read back into the sheet.
 *
 * ONE-TIME SETUP (about ten minutes, by someone who can edit every pay log):
 *   1. Go to script.google.com and press New project. Name it "Evolution24 timecards". Delete the
 *      sample code, paste this whole file in, and Save.
 *   2. Project Settings (the gear): tick "Show appsscript.json manifest file in editor". Back in the
 *      editor, replace appsscript.json with tools/pay-log/timecards.appsscript.json.
 *   3. Below, set PAY_LOGS_FOLDER to the address of the folder (or shared drive) the pay logs are in,
 *      as it shows in the browser's address bar when that folder is open. Save.
 *   4. Choose setup at the top and press Run. Allow access when Google asks (if it says the app
 *      isn't verified: Advanced → Go to the project). The Execution log lists the pay logs it can
 *      see, and the connection token.
 *   5. Deploy → New deployment → gear icon → Web app. Execute as: Me. Who has access: Anyone.
 *      Deploy, and copy the Web app URL. ("Anyone" lets the app reach it; the token keeps everyone
 *      else out. Who can open the pay logs is still their Share setting.)
 *   6. In the app (Evolution24 Field): Integrations → Google timecards. Paste the Web app
 *      URL and the token, Save, then Find pay logs and choose each person's.
 * The script writes as whoever deployed it, so that account needs Edit access to every pay log.
 *
 * AFTER A CHANGE TO THIS FILE: Save, then Deploy → Manage deployments → pencil → Version: New
 * version → Deploy. The address stays the same. Lost the token? Run showToken.
 */

const PAY_LOGS_FOLDER = '';   // the pay-logs folder's address (or just its id), from the browser
const LOG_NAME = /pay\s*log/i;
const MAX_DEPTH = 3;           // how many folders deep a pay log may sit
const LOG_TAB = 'Pay log';
const LIST_TAB = 'Monthly summary';
const LIST_RANGE = 'A9:A28';   // the property list (make.py: SLOTS = 20 rows from A9)
const FIRST_ROW = 11;          // the first row of the first week
const SLOTS = 6;               // property and hours slots in each day's row: B C, D E, … L M
const DAY_HOURS_COL = 14;      // N: Day hours (a "Week total" row sums its week here)
const DAY_PAY_COL = 15;        // O: Pay
const WORK_DONE_COL = 16;      // P: "Work done (optional)"
const SLOT_PAY_COL = 18;       // R to W, hidden: each slot's pay, as the sheet works it out
const WEEK_TOTAL = 'Week total';
const MARK = 'Caliper';        // the note that marks a slot as the app's
const OLD_MARKS = ['Round24'];  // what it was called before: still the app's
const NO_PROPERTY = 'Evolution24 Admin';   // time logged with no property
const MAX_DAYS = 60;           // per request
const MAX_READ = 20;           // pay logs per read

const json_ = (o) => ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);

/**
 * The app's request: POST {"token": "…", "action": "list"} or
 * {"token": "…", "action": "push", "days": [{"fileId", "date": "YYYY-MM-DD", "lines": [{"property", "hours", "note"}]}]} or
 * {"token": "…", "action": "read", "fileIds": ["…"], "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}.
 */
function doPost(e) {
  let body;
  try { body = JSON.parse((e && e.postData && e.postData.contents) || '{}'); } catch (err) { return json_({ error: 'Bad request.' }); }
  if (!sameToken_(body.token)) return json_({ error: 'Wrong token.' });
  if (!folderId_()) return json_({ error: 'PAY_LOGS_FOLDER is not set in the script.' });
  if (body.action === 'list') return json_({ ok: true, payLogs: listPayLogs_() });
  if (body.action === 'read') {
    const ids = Array.isArray(body.fileIds) ? body.fileIds.map(String) : [];
    if (ids.length > MAX_READ) return json_({ error: `At most ${MAX_READ} pay logs at a time.` });
    return json_({ ok: true, logs: readLogs_(ids, String(body.from || ''), String(body.to || '')) });
  }
  if (body.action !== 'push') return json_({ error: 'Unknown action.' });
  const days = Array.isArray(body.days) ? body.days : [];
  if (days.length > MAX_DAYS) return json_({ error: `At most ${MAX_DAYS} days at a time.` });
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(30000)) return json_({ error: 'Busy: another send is being written. Try again in a minute.' });
  try {
    return json_({ ok: true, results: pushDays_(days) });
  } finally {
    lock.releaseLock();
  }
}

/** A plain "it is running" for a browser; it says nothing about the pay logs. */
function doGet() {
  return json_({ ok: true, service: 'Evolution24 timecards' });
}

/** Run once from the editor: checks the folder, lists the pay logs it can see, prints the token. */
function setup() {
  if (!folderId_()) throw new Error('Set PAY_LOGS_FOLDER at the top of the script first (the folder address from the browser).');
  const logs = listPayLogs_();
  console.log(`${logs.length} pay log(s) in the folder:`);
  logs.forEach((l) => console.log(`  ${l.name}  ·  ${l.person || '(no name in B5)'}${l.role ? ' · ' + l.role : ''}`));
  showToken();
}

function showToken() {
  console.log('Connection token. Paste the next line, and only that, into the app (Integrations → Google timecards):');
  console.log(tokenFor_());
}

function tokenFor_() {
  const props = PropertiesService.getScriptProperties();
  let token = props.getProperty('TOKEN');
  if (!token) {
    token = Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, '');
    props.setProperty('TOKEN', token);
  }
  return token;
}

/** Compares every character, so the time taken says nothing about how much of a guess was right. */
function sameToken_(given) {
  const want = tokenFor_();
  const got = typeof given === 'string' ? given : '';
  let diff = got.length === want.length ? 0 : 1;
  for (let i = 0; i < want.length; i++) diff |= want.charCodeAt(i) ^ (got.charCodeAt(i) || 0);
  return diff === 0;
}

function folderId_() {
  const m = /\/folders\/([\w-]+)/.exec(PAY_LOGS_FOLDER) || /^([\w-]{10,})$/.exec(PAY_LOGS_FOLDER.trim());
  return m ? m[1] : '';
}

/* ---- which files ------------------------------------------------------------------------ */

function isPayLogName_(name) {
  return LOG_NAME.test(name) && !/template/i.test(name);
}

/** Every pay log in the folder and the folders under it: id, name, and who it is for (B5, B7). */
function listPayLogs_() {
  const files = [];
  const seen = {};
  const visit = (folder, depth) => {
    if (seen[folder.getId()]) return;
    seen[folder.getId()] = true;
    const it = folder.getFilesByType(MimeType.GOOGLE_SHEETS);
    while (it.hasNext()) {
      const f = it.next();
      if (seen[f.getId()] || !isPayLogName_(f.getName())) continue;
      seen[f.getId()] = true;
      files.push(f);
    }
    if (depth >= MAX_DEPTH) return;
    const sub = folder.getFolders();
    while (sub.hasNext()) visit(sub.next(), depth + 1);
  };
  visit(DriveApp.getFolderById(folderId_()), 0);
  return files
    .sort((a, b) => (a.getName() < b.getName() ? -1 : a.getName() > b.getName() ? 1 : 0))
    .map((f) => {
      let person = '', role = '';
      try {
        const sheet = SpreadsheetApp.openById(f.getId()).getSheetByName(LOG_TAB);
        if (sheet) { person = text_(sheet.getRange('B5').getValue()); role = text_(sheet.getRange('B7').getValue()); }
      } catch (err) { /* listed without a name; opening it to write will say why */ }
      return { fileId: f.getId(), name: f.getName(), person, role };
    });
}

/** A file the script may write: a pay log (by name and type) inside the pay-logs folder. */
function allowedPayLog_(fileId, cache) {
  if (fileId in cache) return cache[fileId];
  let ok = false;
  try {
    const f = DriveApp.getFileById(fileId);
    if (f.getMimeType() === MimeType.GOOGLE_SHEETS && isPayLogName_(f.getName())) {
      const top = folderId_();
      let level = f.getParents();
      for (let depth = 0; depth <= MAX_DEPTH && !ok && level.hasNext(); depth++) {
        const next = [];
        while (level.hasNext()) {
          const folder = level.next();
          if (folder.getId() === top) { ok = true; break; }
          next.push(folder.getParents());
        }
        level = merged_(next);
      }
    }
  } catch (err) { ok = false; }
  cache[fileId] = ok;
  return ok;
}

/** Several folder iterators as one. */
function merged_(iterators) {
  let i = 0;
  return {
    hasNext() { while (i < iterators.length && !iterators[i].hasNext()) i++; return i < iterators.length; },
    next() { this.hasNext(); return iterators[i].next(); },
  };
}

/* ---- writing a day ------------------------------------------------------------------------ */

function pushDays_(days) {
  const allowed = {};
  const books = {};
  return days.map((day) => {
    try {
      const fileId = String((day && day.fileId) || '');
      const date = String((day && day.date) || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return { status: 'error', message: 'No date.' };
      if (!allowedPayLog_(fileId, allowed)) return { status: 'error', message: 'That file is not a pay log in the pay-logs folder, or the script cannot open it.' };
      if (!books[fileId]) {
        const ss = SpreadsheetApp.openById(fileId);
        const sheet = ss.getSheetByName(LOG_TAB);
        if (!sheet) return { status: 'error', message: `The pay log has no "${LOG_TAB}" tab.` };
        const list = ss.getSheetByName(LIST_TAB);
        books[fileId] = {
          sheet, tz: ss.getSpreadsheetTimeZone(),
          names: list ? list.getRange(LIST_RANGE).getValues().map((r) => text_(r[0])).filter(Boolean) : [],
        };
      }
      return writeDay_(books[fileId], date, Array.isArray(day.lines) ? day.lines : []);
    } catch (err) {
      return { status: 'error', message: String((err && err.message) || err).slice(0, 300) };
    }
  });
}

function writeDay_(book, date, lines) {
  const sheet = book.sheet;
  const last = sheet.getLastRow();
  if (last < FIRST_ROW) return { status: 'error', message: 'The pay log has no days on it.' };
  const column = sheet.getRange(FIRST_ROW, 1, last - FIRST_ROW + 1, 1).getValues();
  let row = 0, first = '', end = '';
  column.forEach((cell, i) => {
    if (!isDate_(cell[0])) return;
    const d = Utilities.formatDate(cell[0], book.tz, 'yyyy-MM-dd');
    if (!first) first = d;
    end = d;
    if (d === date && !row) row = FIRST_ROW + i;
  });
  if (!row) {
    return { status: 'error', message: first ? `${date} is not on this pay log (it runs ${first} to ${end}). Start a new one for the next year.` : 'The pay log has no dated days.' };
  }

  const slots = sheet.getRange(row, 2, 1, 2 * SLOTS);
  const values = slots.getValues()[0];
  const notes = slots.getNotes()[0];
  const workDone = sheet.getRange(row, WORK_DONE_COL);
  const plan = planDay_(values, notes, lines, book.names, { workDone: workDone.getValue(), workDoneNote: workDone.getNote() });

  plan.writes.forEach((w) => {
    sheet.getRange(row, 2 + 2 * w.slot, 1, 2).setValues([[w.property, w.hours === '' ? '' : w.hours]]);
    sheet.getRange(row, 2 + 2 * w.slot).setNote(w.note);
  });
  if (plan.workDone) {
    workDone.setValue(safe_(plan.workDone.value));
    workDone.setNote(plan.workDone.note);
  }
  const result = { status: plan.unplaced.length ? 'error' : 'synced', hours: plan.hours };
  const said = [];
  if (plan.unplaced.length) {
    said.push(`All six slots on ${date} are taken: ${plan.unplaced.map((l) => `${l.hours} h at ${l.property}`).join(', ')} not written`);
  }
  if (plan.unlisted.length) said.push(`not on the property list: ${plan.unlisted.join(', ')}`);
  if (said.length) result.message = said.join('; ');
  return result;
}

/**
 * The day's slots after this send, worked out without touching the sheet (so it can be tested).
 *   values  the row's B to M: property, hours, property, hours, …
 *   notes   the notes on those cells
 *   lines   [{ property, hours, note }] from the app: the person's whole day
 *   names   the pay log's property list
 * Returns the slots to write ({ slot, property, hours, note }), lines that found no room, names not
 * on the list, the hours written, and the Work done cell when it is the app's to write.
 */
function planDay_(values, notes, lines, names, opts) {
  const o = opts || {};
  const slots = [];
  for (let k = 0; k < SLOTS; k++) {
    const property = values[2 * k], hours = values[2 * k + 1];
    const ours = isOurs_(notes[2 * k]);
    slots.push({ k, property, hours, ours, free: ours || (text_(property) === '' && text_(hours) === '') });
  }

  // the app's lines, named as the pay log names its properties; two app names for one property add up
  const merged = [];
  const unlisted = [];
  (lines || []).forEach((l) => {
    const hours = Math.round((Number(l && l.hours) || 0) * 100) / 100;
    if (!(hours > 0)) return;
    const raw = text_(l.property);
    const match = raw ? matchProperty_(raw, names) : (names.find((n) => norm_(n) === norm_(NO_PROPERTY)) || NO_PROPERTY);
    const property = match || raw;
    if (!match && unlisted.indexOf(raw) < 0) unlisted.push(raw);
    const same = merged.find((m) => m.property === property);
    if (same) { same.hours = Math.round((same.hours + hours) * 100) / 100; if (l.note) same.notes.push(text_(l.note)); }
    else merged.push({ property, hours, notes: l.note ? [text_(l.note)] : [] });
  });

  // a line keeps the slot it had last time, if it is still the app's; the rest fill free slots in order
  const placed = {};
  const left = [];
  merged.forEach((m) => {
    const s = slots.find((x) => x.ours && !placed[x.k] && text_(x.property) === m.property);
    if (s) placed[s.k] = m; else left.push(m);
  });
  const unplaced = [];
  left.forEach((m) => {
    const s = slots.find((x) => x.free && !placed[x.k]);
    if (s) placed[s.k] = m; else unplaced.push({ property: m.property, hours: m.hours });
  });

  // only what changes is written, so sending the same day twice leaves the sheet as it was
  const writes = [];
  let hours = 0;
  slots.forEach((s) => {
    const m = placed[s.k];
    if (m) {
      hours += m.hours;
      const note = `${MARK} timer · ${m.hours} h` + (m.notes.length ? `\n${m.notes.join('; ')}` : '') +
        '\nThe app rewrites this slot. Delete this note to keep it as typed.';
      const same = s.ours && text_(s.property) === m.property && Number(s.hours) === m.hours && notes[2 * s.k] === note;
      if (!same) writes.push({ slot: s.k, property: safe_(m.property), hours: m.hours, note });
    } else if (s.ours) {
      writes.push({ slot: s.k, property: '', hours: '', note: '' });   // the app's, and no longer needed
    }
  });

  // Work done: the app's notes for the day, if the cell is empty or the app's own
  let workDone = null;
  const notesText = merged.map((m) => m.notes.join('; ')).filter(Boolean).join(' · ').slice(0, 500);
  const cellIsOurs = isOurs_(o.workDoneNote);
  const doneNote = `${MARK}: from the field app's timer notes. Delete this note to keep the cell as typed.`;
  if (cellIsOurs || text_(o.workDone) === '') {
    if (notesText && !(cellIsOurs && text_(o.workDone) === notesText)) workDone = { value: notesText, note: doneNote };
    else if (!notesText && cellIsOurs) workDone = { value: '', note: '' };
  }
  return { writes, unplaced, unlisted, hours: Math.round(hours * 100) / 100, workDone };
}

/* ---- reading the typed hours -------------------------------------------------------------- */

/**
 * Each pay log's typed hours between from and to (inclusive), with the sheet's own numbers:
 * [{ fileId, person, rate, rateUnit, totals: { hours, pay }, days, first, last }]
 * Each day: { date, lines: [{ property, hours, pay }], note, counted, dayHours, ours }. `pay` is
 * the pay the sheet works out for that slot (a weekly rate shared by hours); `counted` is false for a
 * day the sheet's totals leave out (a row outside every "Week total" sum, as an inserted row can be);
 * `dayHours` is the day's own Day hours cell (null when blank or "–"), and `ours` the hours in slots
 * the app wrote, so a Day hours cell that disagrees with the day's slots can be pointed out.
 * weeks: [{ first, last, hours }] each "Week total" row: the dates it adds up and what it says.
 */
function readLogs_(fileIds, from, to) {
  const allowed = {};
  const okDate = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d);
  const num = (v) => (typeof v === 'number' && isFinite(v) ? Math.round(v * 100) / 100 : null);
  return fileIds.map((fileId) => {
    try {
      if (!allowedPayLog_(fileId, allowed)) return { fileId, error: 'That file is not a pay log in the pay-logs folder, or the script cannot open it.' };
      const ss = SpreadsheetApp.openById(fileId);
      const sheet = ss.getSheetByName(LOG_TAB);
      if (!sheet) return { fileId, error: `The pay log has no "${LOG_TAB}" tab.` };
      const tz = ss.getSpreadsheetTimeZone();
      const top = sheet.getRange(5, 1, 5, DAY_PAY_COL).getValues();   // rows 5 to 9
      const person = text_(top[0][1]);
      const rate = num(top[1][1]) > 0 ? num(top[1][1]) : null;        // B6: the rate of pay
      const rateUnit = /week/i.test(text_(top[1][3])) ? 'week' : 'hour';   // D6: per hour / per week
      const totals = { hours: num(top[4][DAY_HOURS_COL - 1]), pay: num(top[4][DAY_PAY_COL - 1]) };   // row 9
      const last = sheet.getLastRow();
      if (last < FIRST_ROW) return { fileId, person, rate, rateUnit, totals, days: [], error: 'The pay log has no days on it.' };
      const width = Math.min(sheet.getMaxColumns(), SLOT_PAY_COL + SLOTS - 1);
      const range = sheet.getRange(FIRST_ROW, 1, last - FIRST_ROW + 1, width);
      const values = range.getValues();
      const notes = range.getNotes();
      // the rows each "Week total" adds up, from its Day hours formula (=SUM(N13:N19))
      const sums = sheet.getRange(FIRST_ROW, DAY_HOURS_COL, last - FIRST_ROW + 1, 1).getFormulas();
      const spans = [];
      const weekRows = [];   // [row index, span or null]
      values.forEach((row, i) => {
        if (text_(row[0]) !== WEEK_TOTAL) return;
        const m = /^=\s*SUM\(\s*\$?[A-Z]+\$?(\d+)\s*:\s*\$?[A-Z]+\$?(\d+)\s*\)\s*$/i.exec(String(sums[i][0] || ''));
        if (m) spans.push([Number(m[1]), Number(m[2])]);
        weekRows.push([i, m ? [Number(m[1]), Number(m[2])] : null]);
      });
      const dateAt = (i) => (i >= 0 && i < values.length && isDate_(values[i][0]) ? Utilities.formatDate(values[i][0], tz, 'yyyy-MM-dd') : '');
      const days = [];
      let first = '', end = '';
      values.forEach((row, i) => {
        if (!isDate_(row[0])) return;
        const date = Utilities.formatDate(row[0], tz, 'yyyy-MM-dd');
        if (!first) first = date;
        end = date;
        if ((okDate(from) && date < from) || (okDate(to) && date > to)) return;
        const pays = [];
        for (let k = 0; k < SLOTS; k++) pays.push(row[SLOT_PAY_COL - 1 + k]);
        const day = readDay_(row.slice(1, 1 + 2 * SLOTS), notes[i].slice(1, 1 + 2 * SLOTS), row[WORK_DONE_COL - 1], notes[i][WORK_DONE_COL - 1], pays);
        const r = FIRST_ROW + i;
        const counted = !spans.length || spans.some((s) => r >= s[0] && r <= s[1]);
        const dayHours = num(row[DAY_HOURS_COL - 1]);
        if (day.lines.length || day.ours > 0 || dayHours > 0) days.push({ date, lines: day.lines, note: day.note, counted, dayHours, ours: day.ours });
      });
      // each Week total: the dates in the rows it adds up (or, with no SUM to go by, the rows
      // since the last Week total) and the hours it shows
      const weeks = [];
      let prev = -1;
      weekRows.forEach(([i, span]) => {
        const a = span ? span[0] - FIRST_ROW : prev + 1;
        const b = span ? span[1] - FIRST_ROW : i - 1;
        prev = i;
        let wFirst = '', wLast = '';
        for (let k = Math.max(0, a); k <= Math.min(b, values.length - 1); k++) {
          const d = dateAt(k);
          if (d) { if (!wFirst) wFirst = d; wLast = d; }
        }
        if (!wFirst) return;
        if ((okDate(from) && wFirst < from) || (okDate(to) && wLast > to)) return;
        weeks.push({ first: wFirst, last: wLast, hours: num(values[i][DAY_HOURS_COL - 1]) });
      });
      if (!first) return { fileId, person, rate, rateUnit, totals, days: [], error: 'No dates in column A from row ' + FIRST_ROW + ': is this laid out like the pay-log template?' };
      return { fileId, person, rate, rateUnit, totals, days, weeks, first, last: end };
    } catch (err) {
      return { fileId, error: String((err && err.message) || err).slice(0, 300) };
    }
  });
}

/**
 * One day's typed hours (worked out without the sheet, so it can be tested).
 *   values, notes  the row's B to M: property, hours, property, hours, … and their notes
 *   workDone, workDoneNote  column P and its note
 *   pays  the sheet's pay for each slot (the hidden columns), when it has worked it out
 * Slots the app wrote (note "Caliper…") are skipped, their hours only added up in `ours`; so is the
 * Work done the app wrote.
 */
function readDay_(values, notes, workDone, workDoneNote, pays) {
  const lines = [];
  let ours = 0;
  for (let k = 0; k < SLOTS; k++) {
    if (isOurs_(notes[2 * k])) { ours = Math.round((ours + hoursOf_(values[2 * k + 1])) * 100) / 100; continue; }
    const hours = hoursOf_(values[2 * k + 1]);
    if (!(hours > 0)) continue;
    const property = text_(values[2 * k]) || NO_PROPERTY;
    const p = pays && typeof pays[k] === 'number' && isFinite(pays[k]) ? Math.round(pays[k] * 100) / 100 : null;
    const same = lines.find((l) => l.property === property);
    if (same) {
      same.hours = Math.round((same.hours + hours) * 100) / 100;
      same.pay = same.pay === null || p === null ? null : Math.round((same.pay + p) * 100) / 100;
    } else lines.push({ property, hours, pay: p });
  }
  const note = isOurs_(workDoneNote) ? '' : text_(workDone).slice(0, 500);
  return { lines, note, ours };
}

/** Hours as typed: 7.5, "7.5", "7:30", or a time-of-day cell (7:30 as a duration). */
function hoursOf_(v) {
  if (typeof v === 'number') return isFinite(v) ? Math.round(v * 100) / 100 : 0;
  if (isDate_(v)) {
    if (v.getFullYear() > 1900) return 0;   // a real date, not a duration
    return Math.round((v.getHours() + v.getMinutes() / 60) * 100) / 100;
  }
  const s = text_(v).replace(',', '.');
  const hm = /^(\d{1,2}):(\d{2})$/.exec(s);
  if (hm) return Math.round((Number(hm[1]) + Number(hm[2]) / 60) * 100) / 100;
  const n = Number(s.replace(/\s*h(ou)?rs?$/i, ''));
  return isFinite(n) && n > 0 ? Math.round(n * 100) / 100 : 0;
}

/* ---- property names ------------------------------------------------------------------------ */

const WORDS_ = { ave: 'avenue', av: 'avenue', st: 'street', str: 'street', rd: 'road', dr: 'drive', blvd: 'boulevard',
  pl: 'place', sq: 'square', n: 'north', s: 'south', e: 'east', w: 'west', apts: '', apt: '', the: '', and: '' };
// words that tell one property from another less than the rest do ("street"); not used to match
const PLAIN_ = { street: true, avenue: true, road: true, drive: true, boulevard: true, place: true, north: true, east: true, west: true };

function norm_(s) {
  return text_(s).toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim()
    .split(' ').map((w) => (w in WORDS_ ? WORDS_[w] : w)).filter(Boolean).join(' ');
}

/**
 * The pay log's name for a property the app names its own way, or '' when none fits for sure:
 * the same words; or the same street number (a range like 179-189 covers 181) and a word in
 * common; or every telling word of a list name that has no number ("Water Street" in
 * "168-176 N Water St"). Two candidates = no match.
 */
function matchProperty_(raw, names) {
  const n = norm_(raw);
  if (!n) return '';
  const exact = names.find((x) => norm_(x) === n);
  if (exact) return exact;
  const words = n.split(' ');
  const nums = words.filter((w) => /^\d+$/.test(w)).map(Number);
  const range = /(\d+)\s*-\s*(\d+)/.exec(raw);
  const lo = range ? Number(range[1]) : null, hi = range ? Number(range[2]) : null;
  const telling = (ws) => ws.filter((w) => !/^\d+$/.test(w) && w.length > 1 && !PLAIN_[w]);
  const mine = telling(words);
  const hits = names.filter((x) => {
    const xs = norm_(x).split(' ');
    const xNums = xs.filter((w) => /^\d+$/.test(w)).map(Number);
    const xTell = telling(xs);
    if (xNums.length) {
      const num = xNums[0];
      const numberFits = nums.indexOf(num) >= 0 || (lo !== null && num >= Math.min(lo, hi) && num <= Math.max(lo, hi));
      return numberFits && xTell.some((w) => mine.indexOf(w) >= 0);
    }
    return xTell.length > 0 && xTell.every((w) => mine.indexOf(w) >= 0);
  });
  return hits.length === 1 ? hits[0] : '';
}

/* ---- small things ---------------------------------------------------------------------------- */

function isDate_(v) {
  return Object.prototype.toString.call(v) === '[object Date]' && !isNaN(v.getTime());
}

/** A note the app wrote: it starts with the app's mark (or the name it had before). */
function isOurs_(note) {
  const s = String(note || '');
  return [MARK].concat(OLD_MARKS).some((m) => s.indexOf(m) === 0);
}

function text_(v) {
  return v === null || v === undefined ? '' : String(v).trim();
}

/** Text from the app goes in as text, never as a formula. */
function safe_(s) {
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}
