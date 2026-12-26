# Cover Letter: *Omega* (Elsevier)

Dear Editors-in-Chief and Editorial Board of *Omega: The International Journal of Management Science*,

Please find enclosed an original research manuscript entitled:

**"Normalisation as implicit re-weighting in multi-criteria portfolio selection: closed form and cost against an exact Pareto frontier"**

by Julio L. Azancort Neto (Universidade Federal do Pará, Brazil; ORCID: 0000-0003-2866-5445), submitted for consideration as an original research article in *Omega*.

### Contribution and Fit with *Omega*

Regional facility siting and multi-site infrastructure planning are combinatorial portfolio problems: several locations must be selected jointly subject to pairwise separation constraints. Whereas applied multi-criteria decision-making (MCDM) workflows typically rank individual sites and assemble portfolios greedily from the top of the list, methodological comparisons almost exclusively evaluate agreement between rankings rather than efficiency against an optimality benchmark.

This manuscript bridges analytical MCDM theory and combinatorial location analysis within a single managerial framework:

1. **Analytical mechanism:** Building on the nominal-versus-effective weight formulation of Choo et al. (1999), the study parametrises implicit re-weighting directly by the column amplitude $A_j$ ($w_j^{\mathrm{eff}} \propto w_j A_j$) across min-max, vector, and midrank normalisations, introduces two operational distortion indices ($(\mathrm{TV}, m_{\mathrm{eff}})$ and the group decomposition $(\mathrm{TV}_B, \mathrm{TV}_W)$), and proves a necessary and sufficient condition (Theorem 1): under additive aggregation and fixed affine normalisation maps, exact portfolio assembly via a 0-1 integer linear programme solved with HiGHS over maximal cliques (validated against exhaustive enumeration and distinguishing the 389-site admissible reference space $\mathcal{A}'$ from the 473-site candidate grid $\mathcal{A}$ in the source dataset) is Pareto-efficient on every $r$-separated instance if and only if amplitudes are constant within each objective group.
2. **Decision-quality evaluation:** On a real siting problem of 389 admissible sites on Fogo Island, Cape Verde ($1{,}944{,}653$ feasible three-site portfolios under a $10\,\mathrm{km}$ separation constraint), the analysis enumerates the exact three-objective Pareto frontier and evaluates a balanced $2^3$ design (aggregation $\times$ normalisation $\times$ assembly) across six Dirichlet weight-dispersion concentrations ($\kappa \in [25, 1000]$), supplemented by stochastic extensions to VIKOR and continuous linear PROMETHEE II (Types III and V), symmetric Convention B orientation sensitivity diagnostics, and high-cardinality extensions ($k \in \{5, 10\}$, Experiment E8) using Benson's (1978) efficiency MILP and a minimax optimality-gap MILP. Pooled greedy normalisation favours min-max whenever detectable ($\kappa \le 400$ at $k=3$; SAW greedy normalisation also favours min-max across $k \in \{5, 10\}$; operator divergence appears at $\kappa = 1000$), whereas the preferred aggregation operator reverses sign with weight uncertainty ($\kappa = 25$ vs. $\kappa = 200$ TOST equivalence vs. $\kappa = 1000$).
3. **Internal replication and diagnostic transparency:** The study evaluates 15 distinct pre-specified items across 16 labelled checks (explicitly separating two distinct deterministic implementation checks across three labels, S0/K1 and K2, from thirteen empirical predictions and descriptors) on two internal Santiago Island instances: a geographic transfer (S-T, $N = 601$) and an independently elicited value model (S-N, $N = 178$, 12 active criteria, Cabral 2012, reconstructed from source boundary rules and verified without silent fallbacks). These runs are accompanied by projected UTM aspect verification, a continuous additive $\varepsilon$-dominance shortfall analysis, ideal/nadir Pareto range sensitivity, and exploratory S-T realistic-exclusion sensitivity checks.
4. **Actionable practice:** These results yield four zero-cost audit checks for analysts and managers deploying MCDM scores in public-sector and infrastructure siting decisions.

### Originality, Data Availability, and Declarations

This manuscript is original, has not been published elsewhere, and is not under consideration by any other journal. The Fogo candidate spatial dataset and composite objective dimensions $(F_1, F_2, F_3)$ derive from prior published work on multi-objective NSGA-II siting (*IEEE Access* 14, 2026, 83991--84015; Azancort Neto et al., 2026); the present study addresses a distinct methodological question (implicit weight distortion across MCDM normalisations and greedy vs. exact portfolio assembly) using universal theoretical bounds (Theorem 1 and Lemma 1), 120 independent synthetic multi-distribution instances (Experiment E6), exhaustive combinatorial enumeration, factorial Monte Carlo simulations, and an independent Santiago Island replication (including Cabral 2012's independent model as a structural boundary test below the $\mathrm{TV}_W$ threshold).

All code, pre-specification documents, and computed outputs are archived in the public GitHub repository (`https://github.com/Jazancort/mcdm-landfill-pareto-paper`) and Zenodo concept archive (Concept DOI: `10.5281/zenodo.23676428`). Because the repository Git commits were stamped locally prior to execution and not lodged in an independent external registry, this manuscript describes the replication protocols transparently as *pre-specified* rather than *pre-registered*. Submission follows the traditional **subscription** publishing path (no APC). The author declares no competing financial or personal interests, and complete sections on Declaration of generative AI, Funding, and Acknowledgements are included before the References.

Thank you for considering this manuscript for publication in *Omega*.

Sincerely,

**Julio L. Azancort Neto**
Instituto de Tecnologia, Universidade Federal do Pará (UFPA), Belém, PA, Brazil
ORCID: `0000-0003-2866-5445`
