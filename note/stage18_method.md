# Stage 18, Part A0.2: the estimator of the delivered heat, and its gate

This note states how Stage 18 estimates the distribution, over the sixteen tests of Fransson et al., of the heat that
reached the neighbour: the likelihood, the two estimates, how the uncertainty of sixteen tests is kept apart from the
uncertainty of the model's inputs, the leave-one-out rule, and the gate the estimator has to pass before any threshold
or need is computed at a draw other than the nominal one. The code is `src/stage18_fit.py` and `src/stage18_gate.py`,
with their tests in `src/test_stage18.py`; the decisions are DECISIONS.md D211 and D212. Sections 1 to 9 were written
and pushed before the gate was first run. Section 10, the gate's result, is added after it.

## 1. What is estimated

D is the heat delivered to the facing half of the neighbour in one test, in joules, as the 21.39 s pulse from t = 0
(D199). It differs from test to test. Over tests it is taken as log-normal: ln D is normal with mean mu and standard
deviation sigma, so exp(mu) is the median of the delivered heat and sigma its spread from test to test. The sixteen
tests are asked for mu and sigma, and nothing is assumed of either beforehand.

The model of the neighbour, the reactive cross-section (D173), has uncertain inputs: the kinetics K, the roll's
properties R and the contact C. A joint draw fixes them: one K and one R for all sixteen tests, and one C for each
test (D211 (3)). At a joint draw the model turns each test's outcome into a statement about that test's D. The
estimate is made at each joint draw separately, from the sixteen statements at that draw. The inputs' uncertainty
enters only afterwards, through how the estimates differ from one joint draw to the next (section 6).

## 2. What a test says at a joint draw

For each test and joint draw one search returns the threshold EX, the least delivered energy at which the
cross-section runs away, as a bracket by A2's rule, and, where the test propagated, the need NX, the delivered energy
at which it runs away at the test's measured time, as a bracket by step 16's rule (D211 (4)). What the test then says
of D is `stage18_fit.observation`:

| the test | its search ended with | what it says of D |
|---|---|---|
| did not propagate | a bracket of the threshold | D lies below the threshold: (0, EX], EX the bracket's midpoint |
| did not propagate | a runaway with no delivery (threshold zero) | nothing can be true of D: the draw contradicts the test, and its likelihood is zero |
| did not propagate | no runaway up to 1e6 J | nothing |
| propagated | a bracket of the need (the threshold's bracket, where no energy reproduces the time) | D lies in the bracket (a, b] |
| propagated | a runaway by the measured time with no delivery | nothing |
| propagated | no early run up to 1e6 J | D lies above the highest late energy |
| propagated | a need not monotone, or not finished in 40 added runs | D lies at or above the threshold, taken as above its midpoint |
| either | a run that failed | the test is left out of that draw's fit, and counted |

The paper's classification is used for all sixteen tests. The two registered sensitivities on the two tests it classes
as not propagated whose neighbour read 626 and 808 °C (D89) change these two tests' rows only: left out in one, and
entered as propagated at an unknown time, D at or above the threshold, in the other.

## 3. The likelihood

Given the joint draw the tests are independent, each a new pair of cells in a new contact. The likelihood of the
sixteen statements is the product of the probabilities the log-normal gives them,

    L(mu, sigma) = prod_i [ Phi((ln b_i - mu) / sigma) - Phi((ln a_i - mu) / sigma) ],

with a_i = 0 for a test that says only that D lies below b_i (the first term alone) and b_i infinite for one that says
only that D lies above a_i (one less the second term). A test that says nothing has the factor one. The brackets enter
with the widths the searches leave them, at most 0.00125 of the test's ejected energy for a need and 1 % for a
threshold; no width is added and none is removed. This is the likelihood of the outcomes and the times together: a
test that propagated at its measured time and a test that did not are both data. The logarithm of each factor is
computed so that it keeps its digits in either tail (`_lp`).

## 4. The log-normal's estimate and its intervals

The estimate is the maximum of the likelihood over mu and sigma (`mle`). No prior is placed on either. The ranges
searched are the search's own and are not priors: the median between 1 J and 1e6 J, which is A2's range of energies,
and sigma up to 5.

Where one energy lies in every bracket and under every bound, the likelihood tends to one as the spread tends to
nothing, and its supremum is reached at no spread. The estimate is then sigma = 0, with the median at the middle, in
the logarithm, of the range of energies that fit every test. The same is reported where the likelihood maximised over
mu does not rise from the lowest spread at which it is evaluated (1e-5). Such a fit says that the tests at that draw
do not tell the spread from zero; it is counted, and it is an estimate like any other.

The 95 % interval of each parameter comes from the profile (`interval_mu`, `interval_sigma`): the values of the
parameter at which the likelihood, maximised over the other one, lies within half of 3.841, the 95 % point of
chi-square with one degree of freedom, of the maximum. It is the connected part of that set which holds the estimate.
Where the profile has not fallen that far at an end of the range on one side, the interval is one-sided: it runs to
that end, its other end is taken at half of 2.706, the one-sided 95 % level, and it is flagged. With the estimate at
sigma = 0 the interval of sigma is one-sided from zero. No prior is added to close an interval.

The numerics: the likelihood maximised over mu at one sigma is found by a bounded search, the log-likelihood of
censored normal data being concave in the mean; the maximum over sigma is sought first on a grid of 61 values of
ln sigma between 1e-5 and 5 and then between the neighbours of the grid's best point; an interval's end is found by
stepping away from the estimate in steps that double until the profile has fallen far enough, and then by root-finding
between the last two steps.

## 5. The estimate that assumes no family

Beside the log-normal's stands the maximum of the likelihood over every distribution of D, for interval-censored data
(`npmle`; Turnbull, Journal of the Royal Statistical Society B 38 (1976), 290 to 295, the standard reference, not read
again for this stage: the estimate is defined here in full and tested against hand computations). The ends of the
sixteen statements cut the energies into cells. Mass can lie only on the cells that are inside at least one statement
and are not dominated by another cell, and the likelihood fixes how much mass each such cell holds and not where
inside the cell it lies. The masses are found by the self-consistency iteration, each mass multiplied by the mean,
over the tests, of its share of each test's probability, until no cell could gain by more than a relative 1e-11.

Its median (`np_quantile`) is the cell in which the cumulative mass passes one half, reported as the cell and, for a
single number, as the cell's middle in the logarithm; where the cell starts at zero or has no upper end, the tests fix
the median from one side only, and that is flagged. The median's 95 % interval is the likelihood ratio's
(`np_median_interval`): for each end m of a statement, the largest likelihood among distributions with half their mass
at or below m is found by the same iteration with the two sides' masses each summing to one half, and m is inside
where twice the fall from the maximum is at most 3.841. The interval runs from the lowest end inside to the next end
above the highest one inside, since a median anywhere up to that next end is the same statement of the data. On exact
values this is the sign test's interval. The estimate's spread is half the distance, in the logarithm, between its
15.87 % and 84.13 % points, which for a normal ln D would be sigma. It is a point estimate with no interval: with nine
brackets those two points are near the second and the eighth, and no interval free of a family could be both valid and
of use there.

## 6. The two uncertainties, kept apart and then combined

The sixteen tests' uncertainty is what sections 4 and 5 give at one joint draw: the profile interval, which says how
well sixteen tests fix mu and sigma if the model's inputs were known to be that draw's. Across the joint draws it is
summarised by the median of the intervals' lower ends and the median of their upper ends, with the number of one-sided
intervals beside it.

The inputs' uncertainty is the spread of the point estimates across the joint draws: the 2.5 and 97.5 percentiles of
the fitted mu, and of the fitted sigma, over the draws that have an estimate. It says how far the answer moves as K, R
and C move over their registered ranges, the sixteen tests taken as they are.

Neither interval contains the other's uncertainty, and each is reported under its own name. They are combined by one
rule. At each joint draw j the profile gives a confidence curve for the parameter,

    C_j(x) = Phi( sign(x - estimate_j) * sqrt( 2 * (max log-likelihood_j - profile log-likelihood_j(x)) ) ),

which reads one half at the estimate and 0.025 and 0.975 at the two ends of that draw's 95 % interval
(`confidence_mu`, `confidence_sigma`). Where the estimate is sigma = 0 the curve of sigma holds one half at zero, so
that it reads 0.95 at the one-sided limit. The combined interval is the 2.5 % and 97.5 % points of the equal-weight
mixture of the draws' curves, the lowest x at which their mean reaches each level (`mixture_quantile`). With one draw
it is that draw's profile interval; with tests that fixed the parameter exactly at every draw it would be the
percentiles of the estimates across the draws. The median of the delivered heat in joules is exp(mu), and its share of
the calorimetry's median ejected energy is that divided by 76,741.25 J (D122); intervals carry over end by end. The
rule is fixed again in `predictions_stage18.md`, with how a joint draw without an estimate enters it.

## 7. Leave-one-out

For each test in turn and each joint draw, mu and sigma are fitted to the other fifteen tests' statements at that
draw, and the probability that the test left out propagates is P(D >= EX), EX being its own threshold's midpoint at
that draw (`loo_probability`, `p_exceed`). The left-out test's outcome, its need and its measured time play no part.
P is 1 where its threshold is zero and 0 where the cross-section does not run away up to 1e6 J; where the fit of the
fifteen has no spread, P is 1 or 0 as EX lies at or below the fitted median or above it. The test's probability is the
mean of P over the joint draws at which the other fifteen have a fit.

The sixteen probabilities are scored against the outcomes by the mean log score and the Brier score (`scores`),
beside one probability for every test that knows nothing of the model: (k + 0.5)/(n + 1) with k of the n = 15 others
propagated (`comparator`), which is 8.5/16 for a test that propagated and 9.5/16 for one that did not, and scores
-0.7499 and 0.2778 on nine and seven. Scores are not clipped. An averaged probability of exactly 0 or 1 that is wrong
scores minus infinity in the logarithm and is reported so, with the Brier score beside it. The number of propagations
the model fitted to all sixteen expects among the sixteen, the sum of P(D >= EX) over the tests, is an in-sample
figure and is called one wherever it appears.

## 8. Joint draws that contradict a test

At a joint draw where a test that did not propagate runs away with no delivery, no D is possible for that test and
the likelihood is zero for every mu and sigma. Such a draw has no estimate. It is counted and named, and it is never
dropped silently (D24 is the precedent): every statistic taken over the joint draws is taken over those with an
estimate, with the number of contradicted draws stated beside it; in the analysis that weights the draws by their
likelihood its weight is zero; and in leave-one-out a draw is left out for a test only where one of the other fifteen
is contradicted, so that a draw which contradicts only the test left out still gives that test a probability, which
is 1. A draw in which a search failed keeps its other tests, with the test left out counted. How these draws enter
each statistic is stated statistic by statistic in `predictions_stage18.md`.

## 9. The gate

The gate asks what this estimator returns on sets of sixteen tests whose truth is known (`src/stage18_gate.py`).

The synthetic truth. Each of the sixteen tests keeps its archived cross-section threshold at the nominal draw. Its D
is drawn from a log-normal with known mu and sigma, independently over tests. A test whose D reaches its threshold
propagates and is observed as the search would observe it: the search's own rule is run on a stand-in that runs away
at or above the threshold and runs away by the measured time at or above D, and returns a bracket that holds D. A test
whose D falls short is observed as the upper bound at its threshold. The median at each spread is the one at which
nine of the sixteen propagate in expectation.

The reading of the brief's sentence. The censoring pattern of the nominal draw, nine brackets and seven upper bounds
at the archived energies, is taken by count: sets are drawn until 1,000 have exactly nine brackets, with the
thresholds at the archived energies and the brackets where the search's own lattice puts them. Which tests propagate
is left free. Fixing them would condition on sixteen outcomes that the likelihood treats as data, and a test fixed as
not propagated whose D was drawn above its threshold would contradict its own statement. The first 1,000 sets as
drawn, whatever their number of brackets, are reported beside the registered ones and do not enter the verdict.

The spreads are 0.1, 0.25 and 0.5. The logarithms of the nine archived needs have a standard deviation of 0.23, and
the three values lie about a factor of two either side of it.

On each set the gate computes the log-normal's fit with its two 95 % intervals and the nonparametric estimate with its
median, the median's interval and its spread. Over the 1,000 sets of an arm it reports the bias of each estimate (its
mean less the truth), its standard deviation, and how often each interval holds the truth. A set on which an estimate
raises is recorded with the error and counts as a set with no fit and no interval.

Acceptance, fixed in the script and pushed before the gate was first run. At each of the three spreads, over the
1,000 sets with nine brackets:

1. at least 99 % of the sets give a fit with a spread and two-sided intervals of mu and of sigma;
2. the 95 % interval of mu holds the truth in 0.90 to 0.99 of the sets;
3. the 95 % interval of sigma holds the truth in 0.90 to 0.99 of the sets;
4. the bias of the fitted mu is at most a quarter of its standard deviation over the sets;
5. the bias of the fitted sigma is at most a half of its standard deviation over the sets;
6. the nonparametric median's interval holds the truth in at least 0.85 of the sets;
7. the bias of the logarithm of the nonparametric median is at most its standard deviation over the sets.

The gate passes when all seven lines pass at all three spreads. The limits' reasons: a likelihood-ratio interval from
sixteen exact values covers 0.94 and one from nine covers 0.92 to 0.93, and censoring leaves between nine and sixteen
values' worth; a coverage above 0.99 would mean intervals too wide to be the profile's; the fitted spread of sixteen
exact values is low by about a quarter of its standard deviation, and by more with fewer; the sign test's interval,
which the nonparametric one is on exact values, covers 0.89 to 0.96 as the number of values runs from 9 to 16, so 0.85
is the floor below which the interval would be at fault and not merely discrete. Two failed attempts end the gate with
a report. Every attempt's record, with its seeds, the limits and the code's hashes, is kept in
`results/stage18_gate_attempts.json`, and an attempt's files are never overwritten.

What the gate reads off, whatever its verdict, is what sixteen tests can and cannot tell:

- the smallest spread they can tell from zero: with the median put midway, in the logarithm, between the ninth and
  the tenth threshold in order, the share of 1,000 sets with nine brackets in which no one energy fits every test, at
  spreads of 0.003, 0.005, 0.01, 0.02, 0.03 and 0.05, and the smallest of the six at which that share is at least
  0.95;
- the width of the interval on the median: the median over sets of the ratio of the interval's upper end to its lower
  end, at each of the three spreads, for the log-normal's median and for the nonparametric one.

## 10. The gate's result

The gate was run twice (DECISIONS.md D217, D219; `results/stage18_gate_attempts.json`).

Attempt 1 failed one of the seven lines of section 9 at two of the three spreads, and passed the other six at all
three. The line was the upper limit on how often mu's interval holds the truth on the sets with nine brackets: 0.960
at a spread of 0.1, and 0.999 and 1.000 at 0.25 and 0.5, against a limit of 0.99. The cause was the acceptance and not
the estimator. The number of tests that propagate carries most of what a set of sixteen says about the median, and
the gate's median is the one at which nine propagate in expectation. Holding the sets to nine brackets therefore
keeps the sets whose most informative number sits at its expected value, and their fitted medians lie closer to the
truth than those of sets of sixteen in general, while the interval, which has to hold whatever number propagated, is
as wide as the scatter of all sets. On the first 1,000 sets as drawn the same interval held the truth in 0.935, 0.930
and 0.933.

The rule was then changed in one line and extended by one, before attempt 2 was run, and attempt 2 drew sets of its
own. The change was written after attempt 1 was read, so it is post hoc, and the gate's verdict is to be read with
that label:

2. the 95 % interval of mu holds the truth in at least 0.90 of the sets with nine brackets, with no upper limit;
8. on the first 1,000 sets as drawn, the 95 % interval of mu holds the truth in 0.90 to 0.99 of the sets.

Attempt 2 passed all eight lines at all three spreads. At spreads of 0.1, 0.25 and 0.5: every set gave a fit; mu's
interval held the truth in 0.972, 0.998 and 0.999 of the sets with nine brackets and in 0.943, 0.918 and 0.926 of the
sets as drawn; sigma's in 0.905, 0.945 and 0.947; the bias of mu was 0.09, 0.13 and 0.14 of its standard deviation
and that of sigma 0.43, 0.25 and 0.21 of its own; the nonparametric median's interval held the truth in 0.945, 0.991
and 0.997, with a bias of 0.08, 0.01 and 0.05 of its standard deviation. A separate script that imports nothing of
the stage recomputed every line of both attempts from their tables of sets and agrees with both records
(`src/stage18_recheck.py`).

What sixteen tests can tell, from attempt 2 with attempt 1's values in brackets:

- A spread of 0.01 from zero. With nine brackets at the archived energies, no one energy fits every test in 0.950
  (0.958) of 1,000 sets at a spread of 0.01, in 0.605 (0.619) at 0.005 and in 0.108 (0.102) at 0.003. The brackets
  are about 1 % wide, and a spread below that is hidden inside them.
- The median to within a ratio, between the two ends of its 95 % interval, of 1.13 (1.13), 1.36 (1.36) and 1.86
  (1.85) at spreads of 0.1, 0.25 and 0.5: about 6 %, 16 % and 36 % either side. The nonparametric median's interval
  is wider: 1.15 (1.17), 1.45 (1.44) and 1.97 (1.95).

What they cannot tell:

- The spread to better than a factor of about 1.6 either way: the ends of sigma's interval are 0.60 and 1.51, 0.62
  and 1.60, and 0.62 and 1.69 times the truth, and the fitted spread is low by 5 to 10 % on average.
- At a small spread sigma's interval is somewhat narrow. At 0.1 it held the truth in 0.905 (0.923) of the sets with
  nine brackets and 0.935 (0.927) of the sets as drawn, against the 0.95 it names; the line passed by half a standard
  error in attempt 2.
- The interval on the median is not an interval given that nine propagated. It holds the truth in 0.92 to 0.94 of
  sets of sixteen tests and in 0.96 to 1.00 of those in which nine propagate, and it is reported as it is.
