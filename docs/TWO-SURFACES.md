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

| Question | Python | JavaScript | Compared by |
|---|---|---|---|
| the verdict sentence for a saved case | ioctrace/score.py:statement | score.js:statement | scripts/check_statement_parity.py |
| the band a score falls in | ioctrace/score.py:_band | score.js:band | none yet |
| the score a set of indicators produces | ioctrace/score.py:evaluate | score.js:evaluate | none yet |
| the lower bound a case reports | ioctrace/score.py:_lower_bound | score.js:lowerBound | scripts/check_statement_parity.py |
| the sentence for a missing band and a missing score | ioctrace/score.py:statement | score.js:statement | scripts/check_same_phrases.py |
| the kind a token is read as | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| which file extensions a token is read from | ioctrace/indicator.py:classify | extract.js:classifyToken | scripts/check_token_parity.py |
| how a list field is rendered for a reader | ioctrace/render.py:_as_text | value_text.js:valueText | scripts/check_value_rendering.py |
| the age of a source, in words | ioctrace/score.py:_age_text | score.js:ageText | none yet |
| the phrase for a condition that lowered the score | ioctrace/score.py:_condition_phrase | score.js:conditionPhrase | none yet |
| whether a source is listed on a blocklist | ioctrace/score.py:_listed | score.js:listed | none yet |
| the file a saved case names as its evidence | ioctrace/evidence.py:load | console.html:load | scripts/check_cli_page_parity.py |
