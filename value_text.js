/* One rule for a field value, in one place, so every surface can be held to it.

   The console had its own third spelling of a value - "listed: false, matched: , entries: 260" for
   an object, "(empty)" for an empty list, "-" for a null - while the command line, the Markdown
   report and the landing page printed Python or JSON. The rule is now: a null and an empty list say
   "(none)", a list is its items joined with commas, an object is JSON with its keys sorted, and
   anything else is its text.

   It lives here rather than inside app.js's IIFE so tests/value_text_test.js can require it: the
   console was a quarter of the rule with a live-page read as its only proof. */
(function (root, factory) {
  var valueText = factory();
  if (typeof module !== "undefined" && module.exports) { module.exports = valueText; }
  if (root) { root.valueText = valueText; }
})(typeof window !== "undefined" ? window : null, function () {
  return function valueText(value) {
    if (value === null || value === undefined) return "(none)";
    if (Array.isArray(value)) return value.length ? value.map(valueText).join(", ") : "(none)";
    if (typeof value === "object") {
      var ordered = {};
      Object.keys(value).sort().forEach(function (k) { ordered[k] = value[k]; });
      return JSON.stringify(ordered);
    }
    return String(value);
  };
});
