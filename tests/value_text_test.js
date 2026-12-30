/* The console's value rule, held by a test instead of by a screenshot.

   The console printed "listed: false, matched: , entries: 260" for an object, "(empty)" for an
   empty list and "-" for a null, while the other three surfaces printed Python or JSON. One rule now
   lives in value_text.js: a null and an empty list say "(none)", a list is its items joined with
   commas, an object is compact JSON with sorted keys, anything else is its text. */
const valueText = require("../value_text.js");

let failures = 0;
function eq(label, got, want) {
  const a = JSON.stringify(got);
  const b = JSON.stringify(want);
  if (a !== b) { console.error("FAIL " + label + " - expected " + b + ", got " + a); failures++; }
}

eq("a null says (none)", valueText(null), "(none)");
eq("undefined says (none)", valueText(undefined), "(none)");
eq("an empty list says (none)", valueText([]), "(none)");
eq("a list is joined", valueText(["a", "b"]), "a, b");
eq("a one-item list is its item", valueText(["only"]), "only");
eq("an object is compact JSON with sorted keys",
   valueText({ listed: true, matched: null, entries: 3 }), '{"entries":3,"listed":true,"matched":null}');
eq("a nested list inside an object stays JSON", valueText({ a: ["x", "y"] }), '{"a":["x","y"]}');
eq("a boolean reads as text", valueText(true), "true");
eq("a number reads as text", valueText(7), "7");
eq("a string is itself", valueText("as given"), "as given");
if (valueText({ a: 1 }).indexOf("'") !== -1) {
  console.error("FAIL an object carries a Python single quote"); failures++;
}

if (failures) { console.error("value text: " + failures + " check(s) failed"); process.exit(1); }
console.log("value text: all checks passed");
