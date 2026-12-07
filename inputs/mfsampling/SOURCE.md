# Kim, O'Connor, Pipiras and Sapsis: the multifidelity sampling method of Stage 17

M. Kim, K. O'Connor, V. Pipiras, T. Sapsis, Sampling low-fidelity outputs for estimation of high-fidelity density and
its tails, SIAM/ASA Journal on Uncertainty Quantification 13 (2025), issue 1, 30 to 62, doi:10.1137/24M1639142
(the identifier and the volume, issue, pages and year read from the Crossref record of that identifier on 7 December
2026; the brief's citation gives the same volume, year and pages). Preprint: arXiv:2402.17984 (stat.ME), version 3 of
23 September 2024, licensed under the arXiv.org perpetual non-exclusive licence. Authors' affiliations as the preprint
gives them: University of North Carolina (Kim, Pipiras), Optiver (O'Connor), and Sapsis without one on that page.

Read on 7 December 2026 in the arXiv HTML of version 3, https://arxiv.org/html/2402.17984v3, section by section,
because this machine cannot reach the publisher's server. The published version was not seen, so every equation
number, section number and value below is version 3's; where the published version renumbered anything, the numbers
here are the preprint's.

The preprint carries the arXiv.org perpetual non-exclusive licence, not a Creative Commons licence, so this file and
`note/stage17_method.md` quote one fragment of the paper and state the rest in other words. That is a deliberate
limit, not an omission: the full sentence behind the quotation is in the paper's Conclusions and is paraphrased
immediately after the quotation.

## The authors' code

github.com/mjkim1001/MFsampling, read at commit 4bcb3c9db3207fa6caa7ae43f97c1b19ab70ae45 (the head on 7 December
2026). The repository carries no licence file, so nothing of it is copied into this repository: no file, no fragment of
code and no saved result. `src/stage17_authors_run.py` describes in words what their code does where the gate needs to
repeat it, and the only things written here from their saved results are statistics computed from them
(`results/stage17_gate_paired.json`, `results/stage17_ridge_check.json`, `results/stage17_gate_attempts.json`).
`sh get_published_study.sh` clones the two-cell solver this archive already used; the authors' repository is cloned
into the same gitignored `external/` directory and is not part of this archive.

Two files of theirs are named in the records because the gate is held to them:
`figures/mexp-homoN6_homo_noise6.rds`, committed on 15 February 2024, the saved results behind the paper's Figures 7
and 8 for the case this stage reproduces, with SHA-256
910f34ebf1604c2996b7d68e5205e8d16762a0564406fdf8adfdbe99689b5308; and `scripts/sampler.R` with `scripts/fitgpd.R`,
whose history matters because their commit 866a476 of 21 December 2023 changed how a tail's level is computed, after
the saved file's results were produced and before the file was committed (DECISIONS.md D196 (6)).

## What is used from the paper, by its own numbers

Equations, each used in `src/stage17_mf.py` and described in `note/stage17_method.md`:

- (3.1) the proposal distribution with its three pieces and the weights c_L, c_0 and c_R of the sample's three parts;
- (3.2) and (3.5) the numbers r_L and r_R of population values taken whole into each tail, and the thresholds x_L and
  x_R as order statistics of the population of low-fidelity outputs;
- (3.6) the weighted kernel estimate of the density of the high-fidelity output;
- (3.8) the importance weights, one expression per piece of (3.1);
- (3.18) the optimal proposal where the mean function is monotone, proportional to its derivative;
- (3.22) and (3.25) the density of the high-fidelity output and the optimal proposal where the mean function is not
  monotone, summed over its monotone pieces;
- (4.1) the estimate with generalized Pareto tails beyond the thresholds y_L and y_R;
- (4.2) the generalized Pareto density, in the scale and shape the paper writes;
- (4.3) the level of each tail, the weighted share of the sample beyond the threshold;
- (5.1) and (5.2) the piecewise linear mean function, its inverse on each piece and its slope;
- (5.5) the kernel estimate of the density of the low-fidelity output;
- (5.9), (5.10) and (5.11) the ratio of the true to the empirical tail probability at an order statistic, its Beta
  distribution and the resulting rule for how far into a tail the empirical probability can be trusted.

Algorithms 1 and 2: the sampling with a known mean function, and the adaptive sampling that estimates the mean function
as it goes, with an initial set of n_0 pairs drawn uniformly.

Sections: 2 and 5.1, what is sampled and how; 3.1 and 3.2, the scheme and the optimality of the proposal; 4, the
tails; 5.2, the piecewise linear regression, fitted in the paper's own studies with the R package `segmented`
(Muggeo (2008)) and the number of breakpoints chosen by the smallest value of Akaike's criterion; 5.3, the choice of
r_L and r_R, where the paper's numerical studies of Sections 6.1 and 6.2 use 25; 6, the numerical studies, whose case
m3 with homoscedastic noise (Section 6.2.2 and its Table 2: the low-fidelity output normal with mean 5 and variance 1,
the mean function the exponential of half of it, noise of standard deviation 6, a population of 10^6, a sample of 150,
25 values whole in each tail and a kernel bandwidth of 3) is the case the gate reproduces.

## The one quotation, and the direction this stage takes from it

From the paper's Conclusions, among the directions it leaves open: "incorporating costs of low- and high-fidelity
outputs and considering more than two sources". The sentence goes on to say that these, as explored by three works it
cites, are another interesting direction. Both are what Brief 35 asks this stage to take up, and the reading is
confirmed in the paper itself, not only in an account of it: this archive has three models of one event at three
measured costs (DECISIONS.md D196).
