# 12. Held-out questions, intervals and ties

**What you will learn**

- why the questions that choose a pipeline must not be the ones that report its score;
- what a confidence interval says, and how ragcourt computes one;
- why "no significant difference" is a common, useful answer, and how ties are decided;
- what "too few to rank" means.

A score like 0.62 is an average over a few dozen questions. With other questions of the same kind it could
have been 0.55 or 0.70. A number without its uncertainty invites you to pick a winner that is only luck.
ragcourt never shows a number without saying how sure it is, and never names a winner the numbers cannot
support.

## Dev and held-out

Questions are split once: one third **dev**, two thirds **held-out**, in each kind of question, by a hash
of each question and the seed, so the split never changes between runs.

Why: if you try ten pipelines and pick the best on some questions, its score on *those same* questions is
flattered by luck: you picked it partly because it was lucky on them. Measured on questions that played
no part in the choice, the score is honest. So ragcourt's search **chooses** on dev questions and
**reports** on held-out ones: every number in a leaderboard, every interval and every blame is from
held-out questions.

## The overall score

Each kind of question gets its own mean; **overall** is the mean of those means. So every kind weighs the
same, whether it has 60 questions or 35, and an easy, plentiful kind cannot hide a hard one.

## The 95% interval: `0.62 [0.50, 0.78]`

ragcourt uses the **bootstrap**: it draws the held-out questions again, at random, with replacement, as
many as there are (so some appear twice and some not at all), and recomputes the score. It does this
2,000 times. The middle 95% of those scores is the interval. Read it as: "with other questions like these,
the score would most likely be between 0.50 and 0.78". A wide interval means few questions or very mixed
results. The draws use a fixed seed, so the same run gives the same interval.

```python
from ragcourt.core.stats import interval, resamples

scores = [1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0]  # hit_at_k of ten questions
result = interval(scores, resamples(len(scores), 2000, seed=0))
assert result.mean == 0.7
assert result.low < 0.7 < result.high  # ten questions: a wide interval
assert result.high - result.low > 0.4
```

## Ties: "no significant difference"

Two pipelines' intervals overlapping does not by itself say much, because both were measured on the same
questions. So ragcourt compares them **paired**: on each bootstrap draw, it takes the *difference* between
the two on the same drawn questions. If the 95% interval of that difference contains 0, the two cannot be
told apart, and the board says so:

```text
No significant difference between A and B: no winner.
```

It marks with `=` every entry the top cannot be told apart from. On small document sets this is the most
common honest answer, and a useful one: it means "pick the cheaper one". Of the four steps of the
Kubernetes run in chapter 26, only one named a winner.

**The smallest difference** (printed per kind): half the width of the top two's paired interval.
Differences smaller than this cannot be seen with these questions; to see them, write more questions
(`--questions 150`).

**Leaders per kind**: when another entry is clearly better on one kind of question, even if not overall,
the board says so: `On paraphrase, … dense leads.`

## Too few to rank

A kind with fewer than 30 held-out questions (`min_held_out`) is printed with its count
(`exact_term: too few to rank (1 held-out questions)`) and left out of the overall score. If *every* kind
is too few, the board is marked **indicative** and names no winner. Small document sets often produce
few distractor or exact-term questions; ragcourt says so rather than guess. The `demo` recording is like
this: 13 short documents, every board indicative.

## When the search must pick among ties

The search (chapter 16) still has to carry one pipeline into its next step. Among entries tied on dev,
it keeps the cheaper one (in money: local models cost nothing), then the one that scored higher on dev,
then the one giving the language model fewer tokens per question, then the first listed, and says so:

```text
Chosen for the next step (on dev questions): … (tied on dev with 2 more; kept the cheaper, then the higher on dev, then the smaller)
```

Because the choice is made on the smaller dev set and the board shows held-out numbers, the two can
disagree. Then a note says so, and another note names any kind of question the choice fails, because an
overall tie can hide one (from the FastAPI run):

```text
Note: on paraphrase questions this choice scores 0.02, separably below markdown:size=512,overlap=64 |
mxbai-embed-large | dense | none (0.22). If those questions matter to you, prefer it.
```

Read the notes: they are where "best overall" and "best for you" part ways.

**Next:** Part 2 begins: [the audit: checking chunks by code](13-the-audit.md).
