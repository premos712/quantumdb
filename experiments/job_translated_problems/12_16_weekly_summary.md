# 12/16 Weekly Summary: Old vs. New Join-Ordering Formulations

Snapshot date: **2026-12-16**

## 1. Summary

The new formulation is substantially easier to optimize on the tested
four-relation queries. It halves the logical-qubit count from 16 to 8, reduces
the CX count from 240 to 64 at p=2, and is approximately 2.8--3.5x faster than
the old formulation.

Key results:

- On the completed JOB runs, New raises mean `P(ground)` from 3.88e-6 to
  0.623 at p=2 and from 0.000214 to 0.790 at p=3. Mean full `P(valid)` rises
  from below 0.001 to approximately 0.96. New has lower decoded expected
  `C_out` in 12/15 p=2 pairs and 13/15 p=3 pairs.
- **JoinGym is complete at `p=2, seed=1`** across all 100 four-relation
  queries (100 matched pairs, 200 runs). New produced a lower expected
  `C_out` on **87/100** queries. Its most probable plan was optimal on
  **49/100** queries, up from **31/100** for Old. Mean decoded probability
  of an optimal plan rose from 21.48% to 43.80%. Mean optimization time
  fell from 10.76 to 3.86 minutes per run (**2.79×** speedup).
- Exact static analysis of all 103 four-relation queries shows that New has a
  fully valid ground space in 103/103 queries. Old does so in only 11/103:
  44 Old ground states have invalid relation bits and another 48 have valid
  relation bits but invalid predicate bits.
- When two legal plans differed at just one join, squared log favored the
  larger estimated result 257 times on VLDB JOB and 2,325 times on JoinGym.
  Linear log never reversed those estimates. Against actual JoinGym row
  counts, linear log made 724 fewer ranking errors (Section 6.4).

New improved both Hamiltonian convergence and decoded plan quality in the
completed comparison. The 100 JoinGym queries each used one initialization
per formulation. The results do not measure variation across seeds or the
effect of increasing JoinGym depth to `p=3`.

## 2. Formulations

### 2.1 Old formulation

- Relation and predicate variables are represented independently.
- Logical-qubit count: `(R + P)(R - 2)`.
- Objective: squared log-cardinality.
- The four-relation queries in this experiment use 16 logical qubits.
- The default constraint penalty is `R - 2 = 2`.

### 2.2 New formulation

- Predicate variables are removed. Predicate applicability is represented by
  the product of its two endpoint relation variables.
- Logical-qubit count: `R(R - 2)`.
- Objective: linear log-cardinality, which keeps the Hamiltonian two-local.
- Every four-relation query uses 8 logical qubits.
- The constraint penalty is scaled from the cardinality coefficients rather
  than fixed to the number of encoded joins.

The comparison intentionally excludes the experimental reduced squared-log
HUBO. That version preserves the reduced qubit count but introduces
higher-order interactions and was much harder to optimize in the earlier
pilot.

## 3. Benchmark selection

### 3.1 JOB

The matched JOB experiment contains the translated queries `3a`, `3b`, and
`3c`. They are the available four-relation JOB problems for which both
formulations fit in the 16 GiB GPU using an exact double-precision
statevector.

- Queries: 3
- Relations per query: 4
- Depths: p=2 and p=3
- Seeds: 1--5
- Formulations: old and new linear
- Total completed runs: `3 x 2 x 5 x 2 = 60`
- Total matched old/new pairs: 30

The exact minimum modeled `C_out` is obtained by enumerating distinct
left-deep relation plans using each translated JOB problem's cardinalities and
selectivities. This is a model-cost comparison, not PostgreSQL execution
time.

### 3.2 JoinGym (p=2, seed=1)

The source subset contains 100 four-relation, 500 five-relation and 100
six-relation queries. The matched GPU experiment covers all 100 four-relation
queries. Both formulations fit on the 16 GiB GPU at this size.

- **Completed** 100/100 matched pairs at `p=2, seed=1`, with one Old and one
  New linear run per query (200/200 runs).
- The full JoinGym `p=3` matrix is deferred. Section 6.4 uses the larger
  700-query dataset for offline scoring only.

The official JoinGym source commit used for conversion is
`028edcda552603630b27491ed1ab286b3dc8601f`.

JoinGym exact prefix cardinalities are used only for evaluating `C_out` and
finding the exact best left-deep plan. They are not given to either
Hamiltonian. Both formulations receive the same base cardinalities and
combined pair selectivities.

The [JoinGym converter](convert_joingym_qaoa.py) floors base and pair row
counts at one when deriving log coefficients. It leaves exact evaluation
counts unchanged, including zeros. This input floor does not apply to a
multi-table estimate assembled later. When the exact optimum is zero,
`C_out` ratios are undefined. Decoded `P(optimal)`, absolute regret and
log1p regret remain meaningful for those queries.

## 4. Matched QAOA configuration

Both formulations use the same configuration within every matched pair:

- Qiskit Aer GPU statevector simulation
- Exact double precision
- No finite-shot sampling
- No noise model
- Relaxed per-gate QAOA circuit
- COBYLA optimizer
- At most 10,000 objective evaluations
- Initial parameters sampled uniformly from `[0, 2*pi)`
- The same numeric random seed for each old/new pair

The initial vectors do not have the same length because the two circuits have
different numbers of parameters. The same seeded random stream is used, so
their common prefix is identical.

Invalid bitstrings are **not discarded** when plan quality is evaluated. For
the old formulation, predicate qubits are first marginalized. The decoder
then repairs invalid relation strings into relation orders, groups all strings
that decode to the same plan, and calculates the decoded plan distribution.
Validity probability is reported separately.

## 5. Metrics

No raw Hamiltonian energy is compared across formulations because the two
Hamiltonians have different objectives and scales.

### 5.1 Hamiltonian optimization

- **P(ground):** total final-state probability on every exact Hamiltonian
  ground state. Higher is better.
- **Normalized remaining energy gap:**
  `(E_final - E_ground) / (E_uniform - E_ground)`. Zero means ground energy;
  one means the uniform-superposition baseline. Lower is better.

These metrics measure whether QAOA optimized the formulation it was given.
They do not prove that the selected database plan has minimum `C_out`.

### 5.2 Constraint feasibility

- **Relation P(valid):** probability that the relation variables directly
  encode a valid left-deep plan before decoder repair. On JoinGym, each
  encoded prefix must also have an exact row-count entry. A zero is valid.
- **Full P(valid):** probability of passing the relation checks and,
  for Old, the predicate checks. Section 6.5 illustrates each failure.
- **Ground fully valid:** whether all exact Hamiltonian ground states satisfy
  the formulation constraints.

### 5.3 Database-plan quality

- **Decoded P(C_out-optimal):** probability assigned to exact
  minimum-`C_out` plans after decoding and grouping bitstrings.
- **Top plan optimal:** whether the highest-probability decoded plan is an
  exact minimum-`C_out` plan.
- **Top C_out ratio:** cost of the highest-probability decoded plan divided by
  the exact optimum.
- **Expected C_out ratio:** probability-weighted decoded plan cost divided by
  the exact optimum.
- **Expected log1p regret:** the log-scale difference between decoded expected
  cost and optimum. This is more robust to heavy-tailed costs and remains
  defined when the optimum is zero.

`Expected C_out ratio` is sensitive to a small probability on an extremely
expensive plan. For this reason both the mean and median ratio are shown in
the summary, and expected log1p regret should be used for zero-cardinality
and heavy-tail comparisons.

### 5.4 Resources

- Logical qubits
- Number of relaxed circuit parameters
- Circuit depth
- CNOT (`CX`) gate count
- Optimization time and time per objective evaluation

## 6. Detailed results

### 6.1 JOB

| Formulation | p | Runs | Top optimal | Mean P(ground) | Mean gap | Mean relation P(valid) | Mean full P(valid) | Mean decoded P(optimal) | Mean expected ratio | Mean expected log1p regret |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Old | 2 | 15 | 4/15 | 3.88e-6 | 0.1017 | 0.1338 | 0.000731 | 0.1805 | 100.6 | 1.788 |
| **New linear** | **2** | **15** | **6/15** | **0.6227** | **0.0226** | **0.9665** | **0.9665** | **0.4640** | **23.4** | **0.610** |
| Old | 3 | 15 | 5/15 | 0.000214 | 0.1782 | 0.0995 | 0.000523 | 0.1924 | 149.7 | 1.914 |
| **New linear** | **3** | **15** | **6/15** | **0.7897** | **0.0111** | **0.9609** | **0.9609** | **0.3995** | **17.4** | **0.671** |

New has a smaller normalized energy gap and a higher probability of
valid states at both JOB depths. The improvement in top-plan accuracy is
more modest, which demonstrates the difference between optimizing a surrogate
Hamiltonian and selecting the minimum-`C_out` plan.

### 6.2 Final JoinGym results (p=2, seed=1)

**New lowered expected cost on 87 queries. Old did so on 13.** Expected
cost averages over all decoded plans, weighted by probability. If we
instead select just the most probable plan, New has lower cost on 49
queries, Old on 13, and the plans tie on 38. A tie can occur even when
neither plan is optimal.

| Metric | Old | New linear |
|---|---:|---:|
| Completed runs | 100 | 100 |
| Mean P(ground) | 0.105% | 67.05% |
| Mean normalized remaining energy gap | 0.12035 | 0.01397 |
| Mean relation P(valid) before repair | 5.33% | 97.82% |
| Mean full P(valid) before repair | 0.197% | 97.82% |
| Mean probability of a fully valid, optimal state | 0.113% | 43.02% |
| Mean decoded P(optimal) | 21.48% | 43.80% |
| Queries where the most probable plan is optimal | 31/100 | 49/100 |
| Mean expected log1p regret | 3.043 | 1.026 |
| Median expected log1p regret | 3.220 | 0.814 |

New assigned more probability to optimal plans on 55 queries, and Old
did so on 45. This differs from the 87 expected-cost wins because avoiding
an extremely expensive plan can reduce expected cost even when the
probability of the optimum falls.

**Cost ratios cover 94 queries.** Six queries have an exact optimum of
zero. We include them in all metrics above and exclude them from the
ratios below. A ratio of 1 means the plan matches the optimum.

| Cost relative to the exact optimum | Old | New linear |
|---|---:|---:|
| Mean top-plan ratio | 21,043.05 | 850.95 |
| Median top-plan ratio | 25.59 | 1.76 |
| Mean expected ratio | 53,820.12 | 1,582.84 |
| Median expected ratio | 987.63 | 7.56 |

**Results by zero-cardinality status.** The three groups below partition
all 100 queries. A zero prefix means at least one intermediate result in
the query's exact cardinality data has zero rows.

| Query group | Queries | Old top optimal | New top optimal | Old mean decoded P(optimal) | New mean decoded P(optimal) |
|---|---:|---:|---:|---:|---:|
| No zero prefix | 84 | 22/84 | 38/84 | 19.21% | 38.45% |
| Zero prefix, positive optimum | 10 | 4/10 | 5/10 | 25.58% | 54.98% |
| Zero optimum | 6 | 5/6 | 6/6 | 46.43% | 99.9984% |

### 6.3 Exact ground-state fidelity across all 103 queries

| Benchmark | Formulation | Queries | Ground space fully valid | Ground contains minimum-C_out relation state | Ground-decoded top plan optimal | Median ground-decoded expected ratio |
|---|---|---:|---:|---:|---:|---:|
| JOB | Old | 3 | 0/3 | 0/3 | 0/3 | 33.46 |
| JOB | New linear | 3 | 3/3 | 1/3 | 1/3 | 3.28 |
| JoinGym | Old | 100 | 11/100 | 21/100 | 31/100 | 24.42 |
| JoinGym | New linear | 100 | 100/100 | 52/100 | 52/100 | 1.44 |

This table separates two issues:

- Old has 44/103 ground states with invalid relation bits and 48/103 with
  valid relation bits but invalid predicate bits.
- Before decoding, **99.80% of Old’s output probability was invalid** on
  JoinGym versus **2.18% for New**. The most common error was selecting
  the wrong number of tables at a join step (Section 6.5). Its constraint penalty is
  too small relative to changes in the squared-log objective.
- New fixes ground-state feasibility on all 103 queries, but its linear-log
  ground state is minimum-`C_out` in only 53/103 queries.

For example, in JoinGym `q3_43`, the old ground energy is 5.69 while the
lowest fully valid energy is 10.15. In `q3_24`, the corresponding energies are
4.72 and 30.09. QAOA is therefore correctly incentivized to approach invalid
states for those old-formulation instances.

### 6.4 Squaring the log can make a larger join result look cheaper

**What counts as one reversal?** Imagine two ways to run the same query.
Both plans join A and B first. Plan 1 adds C next, while Plan 2 adds D.
Both finish with all four tables. Only the second join changes the cost.
We count one reversal if the scoring rule gives the **lower score** to the
plan that produces **more rows** at that step. Lower scores win.

| Plan | Estimated rows at the step that changes | Log score | Squared log score |
|---|---:|---:|---:|
| 1. Add C next | **0.001** | **−3** | 9 |
| 2. Add D next | 10 | 1 | **1** |

Linear log picks Plan 1 because −3 is less than 1. Squaring turns −3 into
9, so Plan 2 wins instead. That is **one reversal for squared log and zero
for linear log**. The estimates themselves stay the same.

#### How often did the score reverse the estimated row counts?

We compared two legal plans for the same query at a time, always changing
just one intermediate result. One query can yield many such pairs. We
enabled all applicable predicates and scored both plans directly, before
QAOA or decoding. Each row excludes pairs with equal estimated costs.

| Dataset | Queries | Plan pairs compared | Squared log reversals | Linear log reversals |
|---|---:|---:|---:|---:|
| [Original VLDB JOB](design_study/VLDB_FIDELITY.md) | 23 | 3,726 | **257 (6.90%)** | 0 |
| [JoinGym](design_study/README.md) | 700 | 17,014 | **2,325 (13.67%)** | 0 |

The arithmetic explains the difference. For two positive estimates
`a < b`, the log score always favors `a`. Squaring reverses the order
exactly when `a × b < 1`. If the product equals one, the scores tie.

#### Did fewer reversals help when we checked actual row counts?

**Yes, for these one-step comparisons.** JoinGym supplies actual row
counts, so we could check which plan really produced fewer rows. Estimates
can be wrong, so even a score that follows them perfectly can pick the
wrong plan. Excluding ties in actual cost leaves 15,501 plan pairs.

| Score | Favored the larger actual result | Gave both plans the same score |
|---|---:|---:|
| Squared log | 2,656 (17.13%) | 7 |
| Linear log | 1,932 (12.46%) | 7 |

Linear log made **724 fewer errors**, a drop of **4.67 percentage points**.
This advantage did not extend to all plan comparisons. When we also
included pairs that differed at several steps, squared log ranked 78.75%
of 116,136 pairs correctly and linear log ranked 77.00% correctly.

#### Insight: Why input preprocessing misses the reversal

The example above can occur even if every input row count is at least one.
Give each table 1,000 rows. Let the only join selectivities be `10^-6`
for A–B and B–C and `10^-2` for B–D. The three pair estimates are 1, 1
and 10,000 rows. A one-row input floor changes none of them.

After A–B produces an estimated one row, adding C gives
`1 × 1,000 × 10^-6 = 0.001` estimated rows. Adding D gives
`1 × 1,000 × 10^-2 = 10`. These are predictions. Actual row counts are
integers. In the original JOB data, every connected pair estimated at
least one row, yet 22 of 23 queries had a connected multi-table estimate
below one.

We can calculate either estimate in advance. The [Old QUBO builder](../../base/Scripts/QUBOGenerator.py#L77-L93)
encodes the square of each step's log in the Hamiltonian, so the preference
already exists before optimization. Flooring each intermediate estimate
before squaring would change the objective and tie all estimates below one.

#### Why a larger penalty cannot fix this example

Both plans are legal and pay zero penalty. The same issue appears in
[VLDB JOB q109](https://github.com/lfd/vldb24/tree/522bc8d665f2467dee7d718b74aafc83e4c1471e/base/Experiments/Problems/benchmarks/job/q109).
At the only step that differs, the cheaper plan estimates 0.011864 rows
and the other estimates 18. The original threshold-free QUBO gives the
second plan the lowest energy even though its modeled total cost is
**9.89×** the optimum.

The original QUBO can leave applicable predicates off. When we let it
choose the lowest-energy legal predicate settings for each plan, we found
111 reversals across 19 JOB queries, compared with 257 when all applicable
predicates were on. Raising the penalty multiplier from 2 to 25 increased
the number of queries with entirely legal ground states from 9 to 23.
At both settings, the lowest-energy legal plans included a cost optimum
in only 8 of 23 queries.

### 6.5 What makes a bitstring invalid, and why is Old’s rate so high?

**Invalid describes the raw encoding before the decoder repairs it.** A
valid plan can be expensive. An invalid bitstring can still decode to the
cheapest plan. At `p=2, seed=1`, Old assigned **99.80%** of its probability
to invalid bitstrings on average across 100 JoinGym queries. New assigned
**2.18%**. These percentages describe probability mass within each run,
averaged across queries. They do not count failed queries.

#### Reading a four-table example

For tables A, B, C and D, each table has two bits. The first says whether
it is present after join 1, the second after join 2. The final join always
uses all four tables, so we omit it. Read the pairs below in A, B, C, D
order and assume A–B and B–C are connected by predicates.

| Bits for A, B, C, D | After join 1 | After join 2 | What the bits say |
|---|---|---|---|
| `11 11 01 00` | A, B | A, B, C | Valid. Join A and B, add C, then D. |
| `11 01 01 00` | A | A, B, C | Invalid. The first join needs two tables. |
| `10 11 01 01` | A, B | B, C, D | Invalid. A disappears after the first join. |

Old also has a separate bit for each predicate at each step. Even with the
first row's valid table choices, turning on B–C at join 1 is illegal because
C has not joined yet. New derives that bit from the product of the B and C
membership bits, so this particular error is impossible.

#### Which checks failed?

We replayed all 200 saved parameter sets on CPU. Each bitstring enters
only the **first** applicable row below, so multiple violations never
inflate the total. Percentages are averages over all outputs, including
valid ones.

| First failed check | Old | New linear |
|---|---:|---:|
| Wrong table count at either join (expected 2, then 3) | 81.832% | 1.719% |
| Counts correct, but a previously joined table disappears | 8.993% | 0.186% |
| Counts and nesting correct, but a prefix lacks JoinGym row-count data | 3.846% | 0.272% |
| Relation checks pass, but a predicate uses an absent table | 5.132% | 0.000% |
| **All checks pass** | **0.197%** | **97.822%** |

The first three rows explain why Old needs relation repair so often
(94.67%). The third is a JoinGym evaluation rule. A missing prefix
differs from a recorded count of zero, which passes this check. The
Hamiltonian does not explicitly penalize missing JoinGym entries.

#### Why minimizing energy can favor an invalid answer

**The uniform baseline is independent of the penalty weight.** Changing
λ changes energies while the validity checks and the number of passing
bitstrings stay fixed. The baseline alone cannot explain why Old performs
poorly after optimization.

We enumerated every bitstring for each of the 100 JoinGym queries.
Of 12 structurally valid relation orders, 7 have row counts for both
prefixes. New therefore accepts 7 of 256 bitstrings (2.734%). Old lets
each applicable predicate be on or off at each step. Four of the seven
orders allow 8 predicate assignments each and three allow 16 each.
That gives `4 × 8 + 3 × 16 = 80` fully valid bitstrings out of 65,536
(0.122%) per query.

**At Old's default λ = 2, violating a constraint can save energy.**
In 89 of 100 queries, some invalid states have lower energy than every
valid state. In 88 queries, at least one such state has the wrong table
count. Across all 100 queries, the mean probability of all states below
the best valid energy rises from **5.93%** under the uniform distribution
to **50.33%** after optimization. New has no such states at its default
weight on these queries.

The [CPU replay](design_study/validity.csv) also shows why the overall
Old mean of **0.197%** can be misleading. On **91 of 100** queries, full
`P(valid)` fell below the uniform baseline. It averaged **0.014%** on
the 89 queries with a lower-energy invalid state and **1.684%** on the
other 11. Even a fully valid ground space does not guarantee that QAOA
concentrates probability there. These groups contain different queries.
Measuring the effect of λ on QAOA requires rerunning the same queries
with different weights.

For example, the lowest-energy valid state in `q3_24` joins `k` and `mk`
first. Flipping just one Old bit activates the `mi–mk` predicate before
`mi` appears. The squared cost falls from 30.09 to 17.52. Adding the
two-unit penalty brings the total to **19.52**, still below **30.09**.
This example shows how a violation can pay off. The table above shows
that incorrect table counts dominate the observed errors.

#### Why Old can still return an optimal plan

The decoder sums over predicate bits and uses the relation scores to
construct a connected order. Several bitstrings can map to the same
order. For Old, only **0.113%** of the raw probability was both fully
valid and optimal, yet **21.48%** decoded to optimal plans. The most
probable decoded plan was optimal on **31 of 100** queries. Reporting
both measures separates correct raw encodings from successful repairs.

The [CPU replay](design_study/validity.py) checked the energy and both
validity probabilities against each original run. The [per-run breakdown](design_study/validity.csv)
uses the saved parameters without repeating optimization.

#### How much does the decoder contribute?

The [decoder](run_matched_job_qaoa.py#L103-L125) applies a classical
greedy heuristic to every relation bitstring, including valid ones.
It scores each table as twice its first bit plus its second bit, starts
with a highest-scoring table, then [prefers connected tables](../../base/Scripts/Postprocessing.py#L75-L91)
at each step. This can repair an invalid order or change a legal one
when cross products are allowed. It uses the join graph without
evaluating candidate plans by `C_out`.

**Ties can make the result depend on table numbering.** In the second
example above, `11 01 01 00` gives A, B, C and D scores of 3, 1, 1 and 0.
If both B and C connect to A, either could complete the first join.
The code picks the first maximum in the candidate list. It draws no
random numbers, but renumbering tables can change which tied table
comes first and therefore change the plan cost.

Across the 100 JoinGym queries, feeding all 256 relation bitstrings
equal probability through the same decoder gave **20.34%** mean
`P(optimal)`. With QAOA at `p=2, seed=1`, Old reached **21.48%** and
New reached **43.80%**. Old was only **1.14 percentage points** above
this baseline. Reporting raw validity alongside decoded quality and
the uniform baseline helps separate the effect of QAOA from the
decoder's preference for connected plans.

### 6.6 What does a wrong table count mean? Can a larger penalty fix it?

A table count measures how many **tables** the bits select at a step.
Cardinality estimates how many **rows** those tables produce. For example,
`11 11 00 00` selects A and B at both steps. The second step never adds
a third table. This is a count error even if the estimated row count is
perfectly accurate.

For each raw state we sum the four membership bits at each step to get
`(n1, n2)`. We then sum the probabilities for each of the 25 possible
pairs and average across the same 100 queries (`p=2, seed=1`). Only
`(2, 3)` passes the count check. Other checks can still fail.

| Where the count fails | Old | New linear |
|---|---:|---:|
| First step only | 17.491% | 0.441% |
| Second step only | 33.009% | 1.278% |
| Both steps | 31.332% | 0.001% |
| **Any step** | **81.832%** | **1.719%** |

Old's most common count pair is `(2, 2)` at **22.58%** of all probability.
Across all pairs, 50.03% select too few tables at one or both steps and
never too many, 15.52% select too many and never too few, and 16.28%
underselect at one step and overselect at the other. Each state counts once
in this breakdown. Totals may differ slightly due to rounding.

#### Why would selecting fewer tables help the optimizer?

Both formulations add the same soft count penalty
`λ × [(n1 − 2)² + (n2 − 3)²]`. Missing one table at one step costs λ.
In `q3_24`, compare two Old encodings with all applicable predicates enabled.
Both select `{k, mk, t}` at step 2, so only step 1 changes.

| Step 1 | Estimated rows | Squared log cost at step 1 | Count penalty at λ = 2 | Total energy over both steps |
|---|---:|---:|---:|---:|
| `{k, mk}` | 7,564 | 15.04 | 0 | 30.09 |
| `{k}` | 160 | 4.86 | 2 | 21.90 |

Omitting `mk` saves about 10.19 energy units and costs only 2.
A weight above 10.19 removes this particular incentive. Other violations
can require different weights.

#### What changes when we tune only the penalty?

The [exact energy sweep](design_study/ground.csv) counts queries where
**every minimum-energy state passes all checks**. Each column keeps its
own objective and predicate encoding fixed. M is the largest log10 base
table row count in that query.

| Penalty weight λ | Old, independent predicates | New linear, derived predicates |
|---|---:|---:|
| 2 (Old default) | 11/100 | 0/100 |
| 4 | 19/100 | 0/100 |
| 1.1 M (New default, 7.32–7.89) | 27/100 | 100/100 |
| 1.1 M² | 100/100 | 100/100 |
| 50 | 100/100 | 100/100 |

**Tuning can close the ground-state feasibility gap on these queries.**
New also fails at λ = 2. At the same 1.1 M weight, New reaches 100/100
while Old reaches 27/100. To isolate the objective, deriving predicates
for both at 1.1 M gives 20/100 for squared and 100/100 for linear.
The default comparison therefore combines objective scale, encoding and
weight. A larger penalty leaves the order of zero-penalty plans unchanged
(Section 6.4).

These counts cannot predict the sampling probability at depth two.
In a [separate controlled experiment](design_study/README.md#3-does-lower-energy-mean-lower-decoded-cost)
with derived predicates, eight qubits and five seeds, increasing λ from
1.1 M to 50 raised squared P(valid) from 18.40% to 92.55% and lowered
linear P(valid) from 96.80% to 87.95%. The original 16-qubit Old circuit
would need fresh optimization at the larger weight to measure its response.

#### What happens to a wrong count after measurement?

The [decoder](run_matched_job_qaoa.py#L103) sums over predicate settings.
Each table scores two points for membership at step 1 and one at step 2.
For `11 11 00 00`, A and B score 3 each, C and D score 0 each. The decoder
starts with a highest-scoring table and adds one remaining table at a time,
preferring the highest-scoring connected candidate. It falls back to the
highest remaining score if no neighbor exists. Ties can leave the choice
of the missing table to the decoder.

We passed only states with wrong counts through the same decoder, keeping
their original probabilities. They contributed **17.59 percentage points**
of Old's **21.48%** decoded optimal probability. Equivalently, about
**21.5%** of the wrong-count probability decoded to an optimal order.
This measures recovery under the current decoder. It does not establish
how a different decoder would perform. The [replay data](design_study/validity.csv)
record each pair in `n0_0` through `n4_4` and its aggregate optimal recovery
across wrong counts in `wrong_count_decoded_optimal`.

## 7. Qubit, circuit, and runtime cost

The circuit resources are identical across the tested four-relation queries
except for a small number of old circuits with fewer predicate terms.

| Formulation | p | Logical qubits | Typical relaxed parameters | Typical depth | Typical CX | JOB mean min/run | JoinGym mean min/run (seed=1) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Old | 2 | 16 | 184 | 79 | 240 | 11.07 | 10.76 |
| **New linear** | **2** | **8** | **64** | **46** | **64** | **3.95** | **3.86** |
| Old | 3 | 16 | 276 | 109 | 360 | 15.69 | Deferred |
| **New linear** | **3** | **8** | **96** | **64** | **96** | **4.44** | Deferred |

At `p=2, seed=1`, the ratio of mean JoinGym optimization times was
**2.79×**. New used half the logical qubits and 64 versus 240 typical CX
gates. Timing excludes final decoding and report generation.

| JoinGym optimization time | Old | New linear |
|---|---:|---:|
| Median minutes per run | 10.72 | 3.90 |
| Mean milliseconds per evaluation | 64.57 | 23.31 |
| Total hours across 100 runs | 17.94 | 6.44 |
| Runs reaching the 10,000-evaluation limit | 100 | 96 |

### 7.1 How long does one query take at 10,000 evaluations?

**On the local RTX 5080, budget about 51–58 hours for five-table Old
in single precision and 38–39 minutes for six-table New in double
precision.** Great Lakes adds room for five-table Old in double precision.
None of the individual GPUs in Section 7.2 can hold six-table Old or
seven-table New in double precision.

Each entry covers one query, one seed, `p=2` and one GPU. Times exclude
queueing, final decoding and quality checks. Memory is for the raw
double-precision statevector alone, at `16 × 2^qubits` bytes. “No fit”
means the full vector exceeds usable single-GPU memory.

| Relations | Available JOB / JoinGym queries | Old qubits · memory | Old time per query on 5080 | New qubits · memory | New time per query on 5080 |
|---:|---:|---|---|---|---|
| 4 | 3 / 100 | 16 · 1 MiB | 11.07 min JOB, 10.76 min JoinGym | 8 · 4 KiB | 3.95 min JOB, 3.89 min JoinGym |
| 5 | 20 / 500 | 30 · 16 GiB | **50.5 h JOB, 58.3 h JoinGym** (single only) | 15 · 512 KiB | **8.14 min** JOB mean, also used for JoinGym planning |
| 6 | 2 / 100 | 44 · 256 TiB | No fit | 24 · 256 MiB | **39.4 min JOB, 37.9 min JoinGym** |
| 7 | 0 translated / 400 | 70, 75 or 80 · ≥16 ZiB | No fit | 35 · 512 GiB | No fit |

- **Completed runs.** Four-table times use Section 7. JoinGym New is
  normalized to 10,000 evaluations at 23.31 ms each because four runs
  stopped early. Five-table New uses 20 completed JOB runs.
- **Short runs.** The [5080 timing data](design_study/rtx5080_pilots.csv)
  use four evaluations each for Old on JOB `1a` and JoinGym `q2_0`, and
  20 each for New on JOB `32a` and JoinGym `q32_0`. We multiplied mean
  seconds per evaluation by 10,000. Both six-table CPU replays reproduced
  the GPU energy and completed decoding and quality checks in 35–36 seconds.
- **Query counts.** JOB counts cover our translated inputs. JoinGym counts
  include the separate seven-table pilot pool. Both six-table datasets
  have five distinct predicate pairs. The seven-table JoinGym inputs
  have seven to nine pairs, so Old needs `(7 + P) × 5` qubits.

**Seven-table alternative.** On JoinGym `q10_0`, a [local CPU test](design_study/cpu_mps_pilots.csv)
with a truncated matrix product state (MPS) took 0.64, 3.26 and 20.05 s
for one evaluation at bond dimensions 16, 32 and 64. Extrapolating gives
**1.8, 9.1 and 55.7 hours** per 10,000 evaluations. The same parameters
gave energies of 251.48, 240.79 and 245.44. Accuracy remains unverified.
These timings cover approximate energy evaluation only.

### 7.2 Hardware options for five-table Old

The last column gives a **bandwidth-only scenario** for one 30-qubit
query at 10,000 evaluations. Only the 5080 row uses local measurements.
The two endpoints correspond to JOB `1a` and JoinGym `q2_0`. They do
not bound the runtime of other queries.

| Platform | GPU or Slurm partition | Memory per device | Bandwidth used (GB/s) | Old 5, hours per query |
|---|---|---:|---:|---:|
| [Local](https://www.nvidia.com/en-eu/geforce/graphics-cards/50-series/rtx-5080/) | GeForce RTX 5080 | 16 GB | 960 | 50.5–58.3, single |
| [Great Lakes](https://documentation.its.umich.edu/node/4976) | V100 · `gpu` | 16 GB | 897 | No fit in double |
| Great Lakes | A100 MIG · `gpu_mig40` | 40 GB slice | ~968 | 100–116, double |
| Great Lakes | A40 · `spgpu` | 48 GB | 696 | 139–161, double |
| Great Lakes | RTX PRO 6000 Blackwell · `gpu-rtx6000` | 96 GB | 1,597 | 61–70, double |
| Commercial cloud | [H100 SXM](https://www.nvidia.com/en-us/data-center/h100/) | 80 GB | 3,350 | 29–33, double |
| Commercial cloud | [H200 SXM](https://www.nvidia.com/en-us/data-center/h200/) | 141 GB | 4,800 | 20–23, double |
| Commercial cloud | [B200 on Google Cloud A4](https://docs.cloud.google.com/docs/compute-area/gpus) | 180 GB | 8,000 | 12–14, double |

We modeled double-precision time as `5080 single-precision time × 2 ×
960 / target bandwidth`. This assumes twice the memory traffic and
the same fraction of peak bandwidth on each device. For the A100
[3g.40gb MIG profile](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/supported-mig-profiles.html)
we assumed half the full card's 1,935 GB/s. Actual rates can differ
substantially with FP64 throughput, circuit execution, shared resources
and CPU overhead. For smaller circuits, use Section 7.1 as a starting
budget until measured. Scaling those times by peak bandwidth alone
would ignore the substantial fixed cost per evaluation.

## 8. Interpretation and limitations

1. **The new formulation is more scalable in the tested setting.** It reduces
   qubits, circuit size, runtime, normalized energy gap, and invalid-state
   probability at the same time.
2. **The comparison does not show that linear log is always a better database
   cost model.** Static enumeration shows that squared log can rank valid
   plans more faithfully on some positive-cardinality queries.
3. **Penalty choices affect feasibility.** The matched GPU results use the
   project's default Old multiplier of 1. Section 6.4 separately evaluates
   the VLDB authors' multiplier of 2 and a tuned multiplier of 25.
4. **Exact statevector is not hardware execution.** There are no shots,
   device noise, routing overheads, or error mitigation in this experiment.
5. **JoinGym uses one seed.** All 100 pairs used `p=2, seed=1`. Repeating
   the same queries with other seeds would measure sensitivity to random
   initialization. Only JOB has matched results at both depths.
6. **Only four-relation queries are dynamically compared.** Five-relation old
   instances require 30 logical qubits and do not fit the current 16 GiB GPU
   with a double-precision exact-statevector workflow.

## 9. Reproducibility

Runner:

`experiments/job_translated_problems/run_matched_job_qaoa.py`

Summarizer:

`experiments/job_translated_problems/summarize_matched_job_qaoa.py`

Raw and generated JOB results:

`/home/fdai/job-old-new-linear-results/`

Raw and generated JoinGym results:

`/home/fdai/joingym-old-new-linear-results/`

The [JoinGym launcher](run_matched_joingym_p2_seed1.sh) reads the 100
query IDs from `/home/fdai/joingym-qaoa-inputs/manifest.json`. Each query
has an `old` and a `new_linear` JSON file ending in `_p2_seed1.json`.
The final tables use `runs.csv`, `aggregate.csv`, `paired_costs.csv`,
`zero_cardinality_cohorts.csv` and `runtime.csv` in the JoinGym results
directory.

Exact ground-validity and decoder analysis:

`/home/fdai/job-joingym-ground-decoder-analysis/`

## 10. Next steps

### 10.1 Tune the Old formulation’s penalty weight

All completed matched QAOA runs used the Old generator’s default multiplier
of 1, giving `λ = R − 2 = 2` for four relations. The VLDB authors’ published
[benchmark script](https://github.com/lfd/vldb24/blob/522bc8d665f2467dee7d718b74aafc83e4c1471e/base/DigitalAnnealing.py#L403-L413)
uses a multiplier of 2. For the [no-threshold configuration](https://github.com/lfd/vldb24/blob/522bc8d665f2467dee7d718b74aafc83e4c1471e/base/Scripts/QUBOGenerator.py#L169-L206)
that corresponds to Old, this gives `λ = 4` for four relations.

[Schönberger et al., Section 4.3, p. 518](https://www.vldb.org/pvldb/vol17/p511-schonberger.pdf#page=8)
recommend empirical tuning. A small penalty can let an invalid state save
more in cost than it pays for violating a constraint. A large penalty can
slow convergence. The paper gives a conservative bound, `A = C_max + ε`,
but prescribes no single numerical weight for all queries or solvers.

In the four-relation JoinGym sweep (Section 6.6), all ground states passed
the validity checks on 11/100 queries at `λ = 2`, 19/100 at `λ = 4`, and
100/100 at `λ = 1.1 M²` or `50`. These exact results leave open how quickly
QAOA reaches valid states and how good the decoded plans are.

We will compare these four settings on a tuning subset at `p=2`, using
matched seeds and equal evaluation budgets. We will track full `P(valid)`,
`P(ground)` and decoded expected `C_out` against evaluation count and elapsed
time. We will then fix the penalty rule and compare tuned Old, default Old
and New linear on held-out queries to measure how much of the observed
plan-quality and runtime gap remains.

### 10.2 Extend the comparison to five relations

The 5080 ran five-table Old in single precision at 18.20–20.98 seconds
per evaluation (Section 7.1). At the JoinGym rate, running all 500
queries sequentially would take about 3.3 GPU-years for Old alone.
Start with a small matched sample.

- **Benchmark Great Lakes.** Time 20 double-precision evaluations on
  each candidate GPU with the same queries, depth and seed. Record
  initialization separately and measure peak GPU memory. Replace the
  bandwidth scenarios in Section 7.2 with observed rates before choosing
  a GPU or committing to a full batch.
- **Check the final metrics.** The current dense 30-qubit bit matrix
  alone needs 240 GiB of host RAM. Evaluate states in batches and verify
  against the four-table results before running five-table Old end to end.
- **Compare like for like.** Run Old and New with the same precision,
  GPU, seed and evaluation budget. Report the penalty rule, validity,
  decoded plan quality and elapsed time at common checkpoints.
