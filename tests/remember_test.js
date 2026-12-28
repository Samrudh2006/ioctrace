/* Remembering a list is the one thing this page stores, so every way it can go
   wrong is fixed here: a list saved and read back byte-identical, a list too long
   refused with both numbers instead of cut down, an unreadable entry deleted
   rather than half-restored, a browser that refuses storage reported as refusing,
   and a delete that failed said out loud instead of looking like it worked. */
const batch = require("../batch.js");

let failures = 0;
function eq(label, got, want) {
  const a = JSON.stringify(got);
  const b = JSON.stringify(want);
  if (a !== b) { console.error("FAIL " + label + " - expected " + b + ", got " + a); failures++; }
}
function check(label, ok) {
  if (!ok) { console.error("FAIL " + label); failures++; }
}

/* A Storage-shaped object, with the failure modes a real browser has. */
function fakeStore(options) {
  const opts = options || {};
  const data = Object.assign({}, opts.data || {});
  return {
    data,
    getItem(k) {
      if (opts.getThrows) throw new Error("SecurityError: storage is blocked");
      return Object.prototype.hasOwnProperty.call(data, k) ? data[k] : null;
    },
    setItem(k, v) {
      if (opts.setThrows) throw new Error("QuotaExceededError: quota");
      data[k] = String(v);
    },
    removeItem(k) {
      if (opts.removeThrows) throw new Error("SecurityError: storage is blocked");
      delete data[k];
    }
  };
}

const LIST = "1.10.16.1\r\nevil[.]example\nhxxps://bad[.]example/login.php\n44d88612fea8a8f36de82e1278abb02f";
const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/;

/* 1. What was saved comes back byte-identical, with the count and the time. */
{
  const store = fakeStore();
  const saved = batch.rememberSave(store, LIST, "report.csv");
  eq("a list under the cap is saved", saved.saved, true);
  eq("the saved count is the list's own length", saved.characters, LIST.length);
  check("the saved time is an ISO stamp", ISO.test(saved.saved_at));
  eq("the source is carried", saved.source, "report.csv");
  const loaded = batch.rememberLoad(store);
  eq("the text comes back byte-identical", loaded.text, LIST);
  eq("the count comes back", loaded.characters, LIST.length);
  eq("the source comes back", loaded.source, "report.csv");
  check("the key is the versioned one", Object.keys(store.data)[0] === batch.REMEMBER_KEY);
}

/* 2. Over the cap: refused, with both numbers, and nothing written. */
{
  const store = fakeStore();
  const long = "a".repeat(batch.REMEMBER_LIMIT + 1);
  const saved = batch.rememberSave(store, long, "huge.log");
  eq("an over-cap list is not saved", saved.saved, false);
  check("the refusal names the length", saved.reason.includes(String(batch.REMEMBER_LIMIT + 1)));
  check("the refusal names the limit", saved.reason.includes(String(batch.REMEMBER_LIMIT)));
  check("the refusal says nothing was cut", saved.reason.includes("nothing was cut"));
  eq("nothing was written", Object.keys(store.data).length, 0);
  eq("nothing loads back", batch.rememberLoad(store), null);
}

/* 3. Exactly at the cap is inside it. */
{
  const store = fakeStore();
  const exact = "b".repeat(batch.REMEMBER_LIMIT);
  eq("a list of exactly the cap is saved", batch.rememberSave(store, exact).saved, true);
  eq("and reads back at the same length", batch.rememberLoad(store).characters, batch.REMEMBER_LIMIT);
}

/* 4. An empty list clears what was stored, and says so. */
{
  const store = fakeStore();
  batch.rememberSave(store, LIST, "the pasted list");
  const cleared = batch.rememberSave(store, "   \n  ", "the pasted list");
  eq("an empty list is not saved", cleared.saved, false);
  eq("it is reported as a clear", cleared.cleared, true);
  eq("the stored entry is gone", Object.keys(store.data).length, 0);
}

/* 5. An unreadable entry is deleted, not half-restored. */
{
  const store = fakeStore({ data: { [batch.REMEMBER_KEY]: "{not json" } });
  const loaded = batch.rememberLoad(store);
  eq("an unreadable entry returns no text", loaded.text, undefined);
  check("it is reported as a problem", typeof loaded.problem === "string" && loaded.problem.includes("not readable"));
  eq("and it is deleted", Object.keys(store.data).length, 0);
}

/* 6. An entry from another version is deleted rather than guessed at. */
{
  const store = fakeStore({ data: { [batch.REMEMBER_KEY]: JSON.stringify({ schema: "ioctrace.remember/0", text: "x" }) } });
  const loaded = batch.rememberLoad(store);
  check("an older schema is reported", typeof loaded.problem === "string" && loaded.problem.includes("older version"));
  eq("and it is deleted", Object.keys(store.data).length, 0);
}

/* 7. A browser that refuses to write is reported as refusing, and the older entry stands. */
{
  const store = fakeStore({ data: { [batch.REMEMBER_KEY]: JSON.stringify({ schema: "ioctrace.remember/1", text: "keep", characters: 4, source: "s", saved_at: "2026-01-01T00:00:00Z" }) }, setThrows: true });
  const saved = batch.rememberSave(store, LIST, "the pasted list");
  eq("a refused write is not saved", saved.saved, false);
  check("the refusal says the browser refused", saved.reason.includes("refused to store"));
  eq("the older entry is untouched", batch.rememberLoad(store).text, "keep");
}

/* 8. A browser that refuses to read is reported, not thrown at the page. */
{
  const store = fakeStore({ getThrows: true });
  const loaded = batch.rememberLoad(store);
  check("a refused read is reported", typeof loaded.problem === "string" && loaded.problem.includes("refused to read"));
  eq("and nothing is claimed to be restored", loaded.text, undefined);
}

/* 9. A delete that failed says it failed instead of looking done. */
{
  const store = fakeStore({ removeThrows: true });
  const gone = batch.rememberForget(store);
  eq("a refused delete is not reported as removed", gone.removed, false);
  check("the reason is given", typeof gone.reason === "string" && gone.reason.includes("refused to delete"));
}

/* 10. No storage at all: every path says so rather than pretending. */
{
  eq("saving without storage is refused", batch.rememberSave(null, LIST).saved, false);
  check("and says the browser gives no storage", batch.rememberSave(null, LIST).reason.includes("no storage"));
  eq("loading without storage returns nothing", batch.rememberLoad(null), null);
  eq("forgetting without storage removes nothing", batch.rememberForget(null).removed, false);
}

/* 11. A delete that worked is reported as done and leaves nothing behind. */
{
  const store = fakeStore();
  batch.rememberSave(store, LIST, "the pasted list");
  eq("forget reports the delete", batch.rememberForget(store).removed, true);
  eq("nothing is left", Object.keys(store.data).length, 0);
  eq("and nothing loads", batch.rememberLoad(store), null);
}

/* 12. A stored list that is not a string is treated as from another version. */
{
  const store = fakeStore({ data: { [batch.REMEMBER_KEY]: JSON.stringify({ schema: "ioctrace.remember/1", text: 42 }) } });
  check("a non-string body is reported", typeof batch.rememberLoad(store).problem === "string");
  eq("and deleted", Object.keys(store.data).length, 0);
}

/* 13. A list saved out of a box that held only the start of a bigger file says so. */
{
  const store = fakeStore();
  const cut = { name: "big.log", shown: 20000, total: 512345 };
  const saved = batch.rememberSave(store, LIST, "big.log", cut);
  eq("the save records what the box was cut from", saved.cut_from, cut);
  const back = batch.rememberLoad(store);
  eq("and the restore carries it", back.cut_from, cut);
  eq("while the text is still the text", back.text, LIST);
}

/* 14. A record from before this field loads with no cut fact rather than failing. */
{
  const store = fakeStore({ data: { [batch.REMEMBER_KEY]: JSON.stringify({ schema: "ioctrace.remember/1", saved_at: "then", characters: LIST.length, source: "the pasted list", text: LIST }) } });
  const back = batch.rememberLoad(store);
  eq("an older record still loads", back.text, LIST);
  eq("and says nothing about a cut it never recorded", back.cut_from, null);
}

if (failures) { console.error(failures + " check(s) failed"); process.exit(1); }
console.log("all checks passed");
