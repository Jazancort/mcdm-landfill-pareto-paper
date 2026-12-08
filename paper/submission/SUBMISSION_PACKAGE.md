# Pacote de Submissão: *Omega* (Elsevier)

Checklist conferido com o *Guide for Authors* oficial de **Omega: The International Journal of Management Science** (`11-1` a `11-6`).

## 1. Parâmetros Editoriais da Revista (`11-1`)

* **Modelo de revisão:** *Single-anonymous* (revisores conhecem nome e afiliação do autor; anonimização de página de título não exigida na trilha regular da *Omega*).
* **Modelo de publicação:** Subscription (sem taxa de publicação APC).
* **Limites de extensão:**
  * Corpo principal: sem teto rígido de palavras ou páginas na *Omega*; blocos secundários e extensões detalhadas já migrados ao Material Suplementar (`suppl_wrapper.pdf`).
  * Resumo (*Abstract*): máximo `250` palavras (verificado abaixo do teto em `check_consistency.py`).
  * *Highlights*: `3` a `5` tópicos, máximo `85` caracteres cada incluindo espaços.
  * *Graphical Abstract*: obrigatório pela Elsevier (mínimo `1328 x 531 px`, `300 dpi`); gerado em [figures/fig_graphical_abstract.png](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/figures/fig_graphical_abstract.png) a partir de `results/e7/e7_raw.csv` (`kappa=200`, `500` sorteios).

## 2. Arquivos de Upload no Editorial Manager

1. **Manuscript:** [paper/manuscript/main.pdf](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/paper/manuscript/main.pdf) (fontes LaTeX: `main.tex`, `santiago.tex`, `refs.bib`, `macros/`, `results/**/*.tex` e figuras PDF em `figures/`).
2. **Supplementary Material (e-component):** [paper/manuscript/suppl_wrapper.pdf](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/paper/manuscript/suppl_wrapper.pdf) (compilado de `suppl_wrapper.tex` + `supplementary.tex`).
3. **Cover Letter:** [paper/submission/COVER_LETTER_OMEGA.md](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/paper/submission/COVER_LETTER_OMEGA.md).
4. **Graphical Abstract:** [figures/fig_graphical_abstract.png](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/figures/fig_graphical_abstract.png).

## 3. Highlights (`11-3`)

Texto exato para o campo de *Highlights* no portal (máximo medido `78` caracteres, todos `<= 85`):

* `Normalisation re-weights criteria: effective weight is proportional to w_j A_j`
* `Under fixed affine maps, exact assembly is efficient iff group-constant`
* `Pooled min-max leads on Fogo (kappa<=400) and Santiago S-T under Convention A`
* `Assembly reversal and SAW-TOPSIS sign reversal are instance-dependent`
* `Indices (TV, m_eff) and (TV_B, TV_W) separate frontier loss from regret`

## 4. Keywords (`11-3`)

`Multi-criteria decision making`; `Normalisation`; `Effective weights`; `Portfolio decision analysis`; `Pareto frontier`; `Landfill site selection`; `Pre-specified predictions`.

## 5. Declarações (`11-4`)

* **CRediT:** Julio L. Azancort Neto: Conceptualization, Methodology, Software, Formal analysis, Investigation, Writing (Original Draft, Review & Editing).
* **ORCID:** `0000-0003-2866-5445` (validado em `check_consistency.py`).
* **Conflito de interesses:** nenhum interesse financeiro ou pessoal concorrente declarado.
* **IA generativa (texto idêntico ao padrão V!RUS / Elsevier adotado em `main.tex`):** "The author used the Claude assistant (Anthropic), Gemini (Google), and Kiro CLI (Amazon Web Services) as support tools for structural organization, grammatical review, and language editing. The formulation of arguments, the construction of the framework, the selection and interpretation of sources, and the final writing are entirely the responsibility of the author. The use of AI did not include direct text generation for publication nor image generation."
* **Financiamento:** CAPES (`Finance Code 001`); CNPq Grant `409001/2024-4` (INCT IAmazônia, `inctiamazonia.org.br`); sem declaração de cobertura de APC.
* **Agradecimentos:** CCAD/UFPA (`www.ccad.ufpa.br`) pelo suporte institucional e Grupo de Pesquisa GM²SC (Gradiente de Modelagem Matemática e Simulação Computacional, `sites.google.com/ifpa.edu.br/gm2sc1`, IFPA Campus Ananindeua, Prof. Dr. Denis Carlos Lima Costa, Grupo CNPq `244943`) pelo apoio colaborativo.

## 6. Revisores Sugeridos (`11-6`)

Deixar em branco até o autor fornecer nomes, afiliações e endereços de e-mail institucionais verificados sem conflito de interesse (nunca fabricar revisores ou e-mails).
