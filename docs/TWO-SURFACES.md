# Two surfaces, one answer

Every question this project answers is answered more than once: the command line and the report answer it
in Python, the landing page and the console answer it in JavaScript. The defects that have cost this
repository the most are the ones where the two answers drifted - 378 of 440 saved cases carried a verdict
sentence the page worded differently, and five tokens were read as two different kinds.

This file is rendered from the guards that compare those answers. Each guard declares the questions it
compares and the two places it reads, in `ANSWERS`, and `scripts/render_two_surfaces.py` writes the table
below from those declarations. Do not edit the table by hand: run the renderer. A table maintained beside
the thing it describes drifts from it, which this document did within an hour of being written by hand.

Two rules about what a row's last column means.

**A comparison that passes through a rendered artefact tests the renderer as well as the field.** When it
fails you cannot tell which surface moved. Comparing the field directly isolates the disagreement;
comparing through the sentence catches it only when the sentence happens to carry the difference, and
attributes it to neither. `through the sentence` in the last column is therefore the weaker claim, and
those rows want a guard of their own.

**A branch no committed case reaches is invisible to both.** The same shape as a fault whose premise has
rotted: the comparison passes because nothing asked it about the branch. So the case that matters for a
sentence-only row is the one for a branch nothing currently exercises - if every branch is reached, the
guard has nothing to add and the sentence comparison was enough.


| Question | Python | JavaScript | Compared by |
|---|---|---|---|
| the verdict sentence for a saved case | ioctrace/score.py:statement | score.js:statement | scripts/check_statement_parity.py |
| the band a score falls in | ioctrace/score.py:_band | score.js:band | scripts/check_statement_parity.py |
| the score a set of indicators produces | ioctrace/score.py:evaluate | score.js:evaluate | scripts/check_statement_parity.py |
| the lower bound a case reports | ioctrace/score.py:_lower_bound | score.js:lowerBound | scripts/check_statement_parity.py (through the sentence) |
| the sentence for a missing band and a missing score | ioctrace/score.py:statement | score.js:statement | scripts/check_same_phrases.py |
| the kind a token is read as | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| which file extensions a token is read from | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| how a list field is rendered for a reader | ioctrace/render.py:_as_text | value_text.js:valueText | scripts/check_value_rendering.py |
| the file a saved case names as its evidence | ioctrace/evidence.py:load | console.html:load | scripts/check_cli_page_parity.py |
| the age of a source, in words | ioctrace/score.py:_age_text | score.js:ageText | none yet |
| the phrase for a condition that lowered the score | ioctrace/score.py:_condition_phrase | score.js:conditionPhrase | none yet |
| whether a source is listed on a blocklist | ioctrace/score.py:_listed | score.js:listed | none yet |

Rendered from 5 guard(s) and 3 hand-written row(s); 3 question(s) have no guard yet: the age of a source, in words, the phrase for a condition that lowered the score, whether a source is listed on a blocklist.
