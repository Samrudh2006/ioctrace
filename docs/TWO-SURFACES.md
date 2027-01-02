# Two surfaces, one answer

Every question this project answers is answered more than once: the command line and the report answer it
in Python, the landing page and the console answer it in JavaScript. The defects that have cost this
repository the most are the ones where the two answers drifted - 378 of 440 saved cases carried a verdict
sentence the page worded differently, and five tokens were read as two different kinds. Each was found by
a guard after it had shipped.

This is the table that makes the next one visible before it ships. Every row is a question, where the
Python surface answers it, where the page answers it, and which guard compares the two. A row with
`none yet` is a question nothing compares: it is honest to have those, and it is not honest to leave them
unnamed.

The table is hand-written today, and that is the part to fix next: a table maintained beside the thing it
describes is a table that is right until someone edits one of them. The row list should be derived from
the guards themselves - each parity guard declares the question it compares and the two surfaces it reads,
and this file is rendered from those declarations the way the figures are rendered from their data - so the
only hand-written part left is a question nothing compares yet, marked as such. Until that landing, the
rows below are a claim, and the guard checks the claim against the files rather than trusting it.

`scripts/check_two_surfaces.py` holds this file to its own claims: every named file must exist, every
named symbol must appear in it, and every guard named in the last column must exist. It cannot decide
whether the two answers agree - that is the guard's job - but it can refuse a table that points at
nothing, which is how a table like this dies.

## What was checked on 2 January

The five rows below that first said `none yet` were not gaps in the product, they were gaps in this
document. `scripts/check_statement_parity.py` already compares the score, the band and the sentence for
every committed case and for the synthetic cases it builds - its own pass line says "every one scoring to
the same number, the same band and the same sentence". So two of the five were compared directly, and
three - the age in words, the condition phrase, the listed check - are compared only through the sentence
that contains them: a difference in a branch no committed case reaches would not be seen.

That is the difference the last column now records: `scripts/check_statement_parity.py` means compared on
its own, `(through the sentence)` means compared where a committed or synthetic case reaches the branch.
A question compared only through the sentence is the one to guard next, and this table said otherwise for
an hour because it was written from memory rather than from the guard's own pass line.

| Question | Python | JavaScript | Compared by |
|---|---|---|---|
| the verdict sentence for a saved case | ioctrace/score.py:statement | score.js:statement | scripts/check_statement_parity.py |
| the band a score falls in | ioctrace/score.py:_band | score.js:band | scripts/check_statement_parity.py |
| the score a set of indicators produces | ioctrace/score.py:evaluate | score.js:evaluate | scripts/check_statement_parity.py |
| the lower bound a case reports | ioctrace/score.py:_lower_bound | score.js:lowerBound | scripts/check_statement_parity.py |
| the sentence for a missing band and a missing score | ioctrace/score.py:statement | score.js:statement | scripts/check_same_phrases.py |
| the kind a token is read as | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| which file extensions a token is read from | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| how a list field is rendered for a reader | ioctrace/render.py:_as_text | value_text.js:valueText | scripts/check_value_rendering.py |
| the age of a source, in words | ioctrace/score.py:_age_text | score.js:ageText | scripts/check_statement_parity.py (through the sentence) |
| the phrase for a condition that lowered the score | ioctrace/score.py:_condition_phrase | score.js:conditionPhrase | scripts/check_statement_parity.py (through the sentence) |
| whether a source is listed on a blocklist | ioctrace/score.py:_listed | score.js:listed | scripts/check_statement_parity.py (through the sentence) |
| the file a saved case names as its evidence | ioctrace/evidence.py:load | console.html:load | scripts/check_cli_page_parity.py |
