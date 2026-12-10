# Stage 17, Part A0.1: the sampling method, as its paper states it

Kim, O'Connor, Pipiras and Sapsis, Sampling low-fidelity outputs for estimation of high-fidelity density and its
tails, SIAM/ASA Journal on Uncertainty Quantification 13 (2025), issue 1, 30 to 62, doi:10.1137/24M1639142, read on
7 December 2026 in arXiv:2402.17984 version 3, with the authors' code at github.com/mjkim1001/MFsampling, commit 4bcb3c9. Every equation and section
number below is that version's; `inputs/mfsampling/SOURCE.md` records how both were read, what is used from each, and
why one fragment of the paper is quoted and the rest is stated in other words. This note describes the method and this
study's implementation of it (`src/stage17_mf.py`); what Stage 17 then does with it is Brief 35's design, recorded in
DECISIONS.md D196 and in `predictions_stage17.md`.

## 1. What is sampled

The setting is two models of the same event (Section 2). The cheap one is run many times: a population of N0 of its
outputs, written X, whose distribution is known or estimated from the population itself. The expensive one is run for
N of those cases, giving the outputs Y, and what is wanted is the density of Y, with its tails. So the question the
paper answers is which N of the N0 cheap cases to run expensively.

The sample is built in three parts (Section 5.1). Two thresholds x_L and x_R split the population: every value below
x_L and every value above x_R is taken whole, r_L of them on the left and r_R on the right, and the thresholds are
themselves order statistics of the population, x_L the r_L-th smallest and x_R the r_R-th largest (eqs. 3.3 and 3.5).
The remaining N - r_L - r_R cases are drawn from the middle by a proposal density p_X, which is the method's one free
choice. Where the proposal can be inverted it is sampled by the inverse transform, and where the fitted mean function is
piecewise monotone the paper says that Metropolis-Hastings or the inverse transform can be used (Section 5.2); the
case this study reproduces draws the middle exactly, as the authors' code does for it.

## 2. The proposal and the weights

The three parts together form the proposal density of eq. (3.1): the conditional density of X in each tail, weighted
by that part's share c_L or c_R of the sample, and c_0 p_X(x) in the middle, with c_L = r_L/N, c_R = r_R/N and
c_0 = 1 - c_L - c_R. The tails' shares are tied to the population by eq. (3.2), N c_L = N0 P(X <= x_L), and its mirror
in eq. (3.5): taking r values whole out of N0 represents a probability r/N0 with weight r/N in the sample.

The weights are the ratio of the true density of X to the proposal, eq. (3.8): P(X <= x_L)/c_L for a value in the left
tail, P(X >= x_R)/c_R for one in the right, and f_X(x)/(c_0 p_X(x)) in the middle. Every tail value therefore carries
the same weight, and a middle value carries more the less likely the proposal was to draw it.

This study computes the weights as eq. (3.8) writes them (`weights_38`). The authors' code computes them times c_0, a
common factor that the normalisation of eq. (3.6) removes; a test holds the two to that factor. For the two tail
probabilities their code uses the population's own empirical distribution function, the share of values at or below a
point: at x_L, the r_L-th smallest, that share is r_L/N0, and above x_R, the r_R-th largest, it is (r_R - 1)/N0. The
two are therefore not equal for equal r, and the second is the quantity whose accuracy the paper's own eq. (5.9)
studies. This study follows their code, and a test holds the weights to their saved values.

## 3. The estimate of the density

The estimate is the weighted kernel estimate of eq. (3.6): the average over the N pairs of a kernel of bandwidth h
centred on each Y, each term multiplied by its weight, with the weights normalised to sum to N. This study uses the
Gaussian kernel, as the authors' code does, and evaluates the estimate exactly at each point asked
(`kde_pdf`, `kde_cdf`); their code evaluates it on a grid and interpolates, through the R package `ks`, which is the
one difference the gate's kernel estimates show, of the order of a thousandth in relative terms.

## 4. The optimal proposal

Section 3.2 asks which p_X makes the estimate best, and answers it for the variance of the estimated density. Where
the mean function m, the expected high-fidelity output given the cheap one, is monotone, the optimal proposal is
eq. (3.18): p_X proportional to the derivative of m, normalised by m(x_R) - m(x_L). It draws cases where the
high-fidelity output changes fastest with the cheap one, and it does not depend on the density of X at all.

Where m is not monotone the density of Y is a sum over m's monotone pieces (eq. 3.22), and the optimal proposal is
eq. (3.25), p_X proportional to the density of X over the density of Y at m(x). This study implements eq. (3.18) for a
monotone m with its inverse known (`MonotoneOptimal`), on a grid where it is not (`OnGrid`), and eq. (3.25) through
the piecewise linear mean function of the next section (`plr_proposal`).

## 5. The mean function, where it is not known beforehand

In use, m is not known: it is what the expensive runs reveal. Section 5.2 makes the sampling adaptive. A small initial
set of n_0 pairs is drawn with the cheap outputs uniform between the thresholds, m is fitted to them by piecewise
linear regression, and the proposal is rebuilt from the fit; each new case is then drawn from the current proposal and
the fit is updated. The fitted m is linear on each interval between its breakpoints (eq. 5.1), which makes its inverse
and its slope on each piece explicit (eq. 5.2), so that eqs. (3.22) and (3.25) can be evaluated. Algorithm 1 is the
sampling with m known, and Algorithm 2 this adaptive version.

The paper's own studies fit the piecewise linear regression with the R package `segmented` (Muggeo (2008)), choosing
the number of breakpoints by the smallest value of Akaike's criterion. This study ports that algorithm rather than
calling R (`fit_plr`): Muggeo's iteration with its line search, its limits that keep a breakpoint inside the data's
central quantiles and at least two points before each, its bootstrap restarting, and its seed read from the data, with
the same criterion over the same numbers of breakpoints. The port was written against `segmented` 2.3-0 and is held by
tests to recover a known kink, to be no worse than a brute-force search over breakpoints, to respect the package's
limits, and to be deterministic. One property of the method is worth stating because it is not a defect of the port:
on data that are a straight line, the criterion with `segmented` often prefers a breakpoint where there is none.

Added on 10 December 2026 (DECISIONS.md D209): `segmented` scores and draws the fit it returns as least squares on
the line and the hinges at its final breakpoints, with the step terms of its last model set to zero (`segmented.lm`,
after its check for coefficients that are not available). The port first kept that last model's own coefficients and
residual sum of squares, which differ from these wherever the iteration has not converged. It was repaired, with a
test that holds the fit to least squares at its breakpoints, before the parts that use the fit were computed again.

## 6. The tails

Beyond the extreme values of Y the kernel estimate has nothing to work with, so Section 4 replaces it there. Two
thresholds y_L and y_R are the rr-th smallest and rr-th largest of the N values of Y, and the estimate of eq. (4.1) is
the kernel estimate between them and a generalized Pareto density beyond each, eq. (4.2) in its scale and shape, fitted
to the exceedances. The level of each tail is eq. (4.3): the weighted share of the sample beyond the threshold, so that
the tail carries the probability the sample gives it.

Three details of this implementation (`Modified`), each registered in DECISIONS.md D196 (3):

1. The share of eq. (4.3) is computed over the values strictly beyond the threshold, as the authors' code computes it,
   because the generalized Pareto fit uses the exceedances strictly above the threshold and the share and the fit then
   describe the same set. The paper prints the inequality the other way, which differs by the threshold value itself;
   `tail_rule="paper"` computes that instead, and a test holds the difference.
2. The pieces are renormalised so that the distribution function reaches one, which the paper allows and the authors'
   code does not do. The gate compares densities without it, as their saved results were made.
3. The fit is by weighted maximum likelihood, as Section 4 states, over the region in which the weighted likelihood
   has a maximum: a positive scale, the distribution's end point above the largest exceedance, and a shape above -1.
   The restriction on the shape is not a convenience. Below -1 the likelihood is unbounded, because the density
   diverges at the end point as it comes down to the largest exceedance, so there is nothing to maximise. The point an
   optimiser stops at in that direction is not an estimate, and this code followed it in 9 of 200 tail fits before the
   restriction was added (DECISIONS.md D197).

Section 5.3 asks how far into a tail the thresholds can go. Its answer is a rule about the empirical tail probability
at an order statistic: the ratio of the true tail probability to the empirical one at the r-th largest value of a
population of N0 is N0/(r - 1) times a Beta variable with parameters r and N0 + 1 - r (eqs. 5.9 to 5.11), whose spread
is small once r is about ten or more. The paper's numerical studies use 25, and so does Stage 17.

## 7. What the paper's conclusion leaves open, and what Stage 17 takes from it

The Conclusions name several directions. One sentence names two together: "incorporating costs of low- and
high-fidelity outputs and considering more than two sources". It goes on to say that these, as explored by three works
it cites, present another interesting direction. Only that fragment is quoted, because the preprint carries the
arXiv.org non-exclusive licence rather than a Creative Commons one; the rest of the sentence is stated here in other
words, and `inputs/mfsampling/SOURCE.md` says so too.

Brief 35 takes up both on this problem. The archive has three models of the same event, not two, at costs that are
measured rather than assumed: the lumped twin of the neighbour cell, the reactive cross-section, and the
three-dimensional neighbour. Part B of the stage uses the paper's estimator as the paper states it, with the lumped
model as the cheap source and the cross-section as the expensive one, and scores it against the pool it was taken
from. Part C adds the third source and the costs, and the plan in which the two cheap models are chained is this
study's own construction, not the paper's; wherever its numbers appear, both facts are said.

## 8. The gate: one of the paper's own cases, reproduced

Part A0.2 required this implementation to reproduce one of the paper's simulated cases before any run of the neighbour
was made for the sampling. The case is m3 with homoscedastic noise (Section 6.2.2 and its Table 2), the case of the
paper's Figures 7 and 8. The comparison is against the authors' saved results for that case, replication by
replication on their own grid, because a figure cannot show agreement finely enough; the acceptance was fixed and
pushed before the comparison was first run, and it did not change afterwards.

It passed at the second attempt, and both attempts are recorded in `results/stage17_gate_attempts.json` with their
outputs kept as written. The first attempt passed the true density and the three kernel estimates and failed for the
estimate with generalized Pareto tails, which was then found to have been computed in the authors' saved file by an
earlier version of their own tail level and by their optimiser rather than by the maximum of the likelihood. The second
attempt, labelled post hoc, compares that one estimate against the computation that made their file, and the method
Stage 17 uses is the one described in section 6 above. DECISIONS.md D196 (5) to (7) records all of it, and the numbers
are in `results/stage17_paper_numbers.json`.
