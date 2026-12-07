# Ronda 13: Plano de Fechamento A1 (*Omega*, Elsevier)

Plano consolidado a partir de quatro avaliações hostis calibradas para periódico **A1 (*Omega*, Elsevier)** sobre o estado atual do manuscrito (`main.pdf`, `39 pp.`, `run_checks.py` `17/17 EXIT=0`) e do repositório.

---

## 1. Diagnóstico do Painel A1 (*Omega*)

| Avaliador | Foco de Auditoria | Nota | Veredito | Principais Riscos de Rejeição |
| :--- | :--- | :---: | :--- | :--- |
| **Parecerista A** | Pesquisa Operacional, MILP, MOCO e Métricas | `4.5 / 10` | **Reject** (ou *Major Revision* severa) | Notação inconsistente em `eq:milp`, formulação poliedricamente fraca sem cliques nem teste $k>3$, confusão `Fogo_A` vs `Fogo_Aprime`, circularidade de $(F_1,F_2,F_3)$, normalização de `eq:gap`/`eq:R` por outliers |
| **Parecerista B** | Teoria MCDM, Provas, Convenção B e Estatística | `6.5 / 10` | **Major Revision** | Erro factual `1.0 pp` vs `2.8 pp` em `sec:sens-zdti`, ocultamento da Convenção B nas manchetes, omissão de `p_Holm=0.148` para `Asm_mm_TOP` em $\kappa=200$, prova falsa em `prop:order`, fragmento truncado em §6 |
| **Parecerista C** | SIG, Engenharia de Resíduos e Reprodutibilidade | `5.5 / 10` | **Major Revision** | Bug novo `B3 < 20 m` em `extract_sn()` (`8` sítios ilegais), desvios `A6`/`B2`/`C-5`/`A5`, sítios urbanos/aeródromo/56° em `S-T`, fallback `B1 = 1.000`, `aspect` Sobel em EPSG:4326, nota `Gomes, 2007` |
| **Auditor Red Team** | *Desk Reject*, Salami Slicing, Proveniência e Redação | `2.0 / 5.0` | **REJECT** | Salami slicing (15 citações a `AzancortNeto2026` + dataset Fogo reutilizado), contradição temporal do DOI Zenodo `v1.7`, vazamentos/overfulls `127 pt` no suplementar, `39 pp.` (~27.5k palavras), `S0/K1/K2` como descoberta |

---

## 2. Decisões do Autor (aprovadas em 2026-12-07)

Decisões fechadas para execução:

- **DEC-01 (`a'`): Reabrir S-N e aspecto UTM mantendo S-T principal**
  - *S-N:* corrigir `apply_exclusion_sn()` e `extract_sn()` (`B3 >= 20 m`, `A6 >= 3000 m`, `B2 >= 400 m`, `C-5` ativo pois OSM `B2 = 2 < 20` sem INGRH, `A5` `agri_all_utm` para distância e `regadios_gdf` para exclusão), erro explícito em `classify_b1_pc()`, `aspect` em `EPSG:32627` nos dois ramos (reportando quantos sítios mudam de classe SE-facing), e `"flat_cells_aspect"` preenchido. Protocolo: commit + testes de regressão + tag `prespec-santiago-amend-R13` antes de rodar MC; aceitar todos os resultados novos (inclusive eventual inversão de `S3a`/`S3b`).
  - *S-T:* manter admissibilidade principal (`dist_protected_area > 0`) por fidelidade ao modelo Fogo transferido (`473 -> 389`), explicitando instância de teste metodológico + sensibilidade exploratória (urbano/aeródromo/declive/rios) + Limitações. Documento formal: [PRESPEC_SANTIAGO_R13_AMEND.md](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/corpus/prespec/PRESPEC_SANTIAGO_R13_AMEND.md).

- **DEC-02 (`a''`): PO com cliques, teste de eficiência de Benson (1978) e `E8`**
  - Corrigir notação de `eq:milp` e `Fogo_A` vs `Fogo_Aprime`; adotar formulação com cliques maximais (`Erkut et al., 1996`) e nota técnica LP/tempo para `k in {3, 5, 10}` em `S-T` e Fogo no suplementar (sem `ε-constraint` nem `k = 15`).
  - **Descoberta geométrica pré-execução em Fogo (`d_min = 10 km`):** $\alpha(G) = 7$ (`k = 10` inviável) e seleção gulosa `SAW` trava em `4` sítios (inviável já em `k = 5`). Logo `E8` via MILP de **Benson (1978)** + gap minimax avalia: (i) Fogo `d_min = 5 km` em `k in {5, 10}` (8 células completas); (ii) Fogo `d_min = 10 km` em `k = 5` (ótimo + taxa de inviabilidade gulosa); (iii) Santiago `S-T` (`d_min = 10 km`, `k = 5`, $\alpha(G) = 14$). Documento formal: [PRESPEC_E8_HIGHK.md](file:///G:/Faculdade/Estudo/Mestrado/2022.1/Trabalhos/Multicriterio/03-latex/paper%20-%20Comparison%20between%20MCDM%20Methods%20for%20Landfill%20Site%20Selection/corpus/prespec/PRESPEC_E8_HIGHK.md).
  - Manter $\Lambda_\ell$ global como métrica primária e sensibilidade ideal/nadir apenas em `k = 3`; em `PO-04`, usar `"score-plus-ILP"` observando invariância a translação aditiva para $k$ fixo e sensibilidade a transformações não afins (`de Almeida & Vetschera, 2012`).

- **DEC-03 (`a`): Enxugamento para *Omega* (`11k a 13k` palavras via `texcount`, `~25 ± 2 pp.`)**
  - Executar cortes após `DEC-01` e `E8`. Manter `"16 pre-specified items: 3 deterministic implementation checks and 13 empirical predictions"` em vez de apagar `16` para `13` sem explicação.

- **DEC-04 (`a` + divulgação): Highlights externos + `Relation to prior work` (*single-anonymous*)**
  - Remover `\begin{highlights}` de `main.tex` (manter arquivo separado exigido pelo *Omega*, `3 a 5` bullets `<= 85` chars); adotar voz direta (*single-anonymous* confirmado no *Guide for Authors*), parágrafo explícito `"Relation to prior work"` (também na Cover Letter), reduzir `15` citações a `5 a 6` de proveniência e podar `AzancortNeto2024*` se não citados.

- **DEC-05 (`a` + Concept DOI): Zenodo `10.5281/zenodo.23676428` até aceitação**
  - Citar exclusivamente o concept DOI `10.5281/zenodo.23676428` durante a submissão e usar `"Reserve DOI"` no freeze pós-Ronda 13 para fixar o version DOI final.

---

## 3. Lista Especialista de Correções (`- [ ]`)

### Frente 0: Bloqueadores Editoriais, Governança e Pré-registro (Red Team + A + B + C)

- [ ] **R13-F0-01: Remover estatuto de descoberta de checagens determinísticas (`S0`, `K1`, `K2`, `Prop. 1`, `E1-P1`, `E5-R1`, `E6-P1`, diagonal `F8`)**
  - *Origem:* Parecerista A, Red Team (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L149`), `paper/manuscript/santiago.tex` (`\SantNumPred=16` em `L10`), `paper/submission/COVER_LETTER_OMEGA.md` (`L19`).
  - *Problema:* Verificações algébricas e invariantes unitários de código são reportados como `"predictions confirmed"` no Abstract, Cover Letter e tabelas de resultados, inflando o total de previsões de Santiago (`16` em vez de `13` itens empíricos) e simulando corroboração científica onde só existe identidade determinística.
  - *Ação:* Consolidar todas as checagens determinísticas em um único parágrafo de verificação de implementação em Métodos (§4/§5); remover menção de `S0`, `K1`, `K2` como descobertas do Abstract, Cover Letter e tabelas de resultado; ajustar `\SantNumPred` para o total estritamente empírico após decidir `DEC-01`.
  - *Aceitação:* Nenhuma checagem determinística listada como descoberta empírica no Abstract, Cover Letter ou tabelas de resultados.

- [ ] **R13-F0-02: Distinguir rigorosamente resultados pré-especificados vs análises *post hoc***
  - *Origem:* Red Team, Parecerista B (`P0`)
  - *Evidência:* `paper/manuscript/santiago.tex` (`L80-L82`), `paper/manuscript/main.tex` (`E5`, `E6`, `E7`, `F8`, `R1`, `sec:coding`, ICs da Fig. 5).
  - *Problema:* Experimentos *post hoc* (`E7`, `E6` rodado 17 dias depois, `E5`, `F8`, `R1`, `sec:coding`) e duas correções em Santiago feitas após inspeção dos dados (`E1` e contraste agrupado) são apresentados com retórica confirmatória equivalente ao pré-registro original.
  - *Ação:* Rotular explicitamente no texto, legendas e tabelas quais análises são confirmatórias (pré-especificadas) e quais são exploratórias ou de robustez *post hoc*, removendo vocabulário inflado de pré-registro onde não se aplica.
  - *Aceitação:* Separação inequívoca entre bloco confirmatório e extensões *post hoc* em todo o manuscrito e suplementar.

- [ ] **R13-F0-03: Mitigar risco de *Salami Slicing* e podar autocitações a `AzancortNeto2026`**
  - *Origem:* Red Team, Parecerista A, Parecerista C (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L699-L709`, `L992-L1026`, `L1071-L1076`, `L2060-L2067`, `L3444-L3449`), `refs.bib` (`AzancortNeto2024waste`, `AzancortNeto2024vol`).
  - *Problema:* `AzancortNeto2026` é citado 15 vezes, frequentemente na 3ª pessoa (`"their \S{}II-C and Table~3"`, `"their Table~10"`), enquanto todo o dataset Fogo e o portfólio ótimo vêm dele.
  - *Ação:* Reduzir citações a `AzancortNeto2026` ao estritamente necessário (proveniência dos dados e pesos de Fogo); corrigir voz narrativa inconsistente; explicitar na Introdução e na Cover Letter por que a pergunta metodológica (normalização x agregação x covariância e extensão para portfólio restrito) é cientificamente distinta do artigo aplicado anterior; checar necessidade de `AzancortNeto2024waste` e `AzancortNeto2024vol`.
  - *Aceitação:* Citações enxutas e com voz consistente; contraste explícito de escopo e contribuição na Introdução e Cover Letter.

- [ ] **R13-F0-04: Corrigir desalinhamento temporal do Zenodo DOI (`10.5281/zenodo.23688817`)**
  - *Origem:* Red Team (`P0`)
  - *Evidência:* `.zenodo.json` (`L437-L471`), `paper/submission/COVER_LETTER_OMEGA.md` (`L26`), `paper/manuscript/main.tex` (`L3471-L3473`).
  - *Problema:* `.zenodo.json` traz `publication_date: "2026-11-01"` e notas da `v1.7` (anteriores a Santiago S2 a S5, E6, F8, VIKOR e PROMETHEE II), além de `"version": "v1.9"` no topo, contradizendo a afirmação no manuscrito e na Cover Letter de que esse DOI já arquiva todos os scripts e resultados atuais.
  - *Ação:* Atualizar `.zenodo.json` (versão, data, descrição e inventário completo) apenas após concluir todas as rodadas da Ronda 13 e publicar um release novo (ou reservar placeholder explícito antes do depósito final).
  - *Aceitação:* Metadados `.zenodo.json`, versão no Cover Letter e `Data availability` em `main.tex` 100% coerentes no momento da submissão.

---

### Frente 1: Pesquisa Operacional, MILP, MOCO e Métricas (Parecerista A)

- [ ] **R13-PO-01: Padronizar notação matemática e índices de `eq:milp` e Teorema 1**
  - *Origem:* Parecerista A (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L792`, `L1177-L1186`, `L1734-L1743`, `L1783`, `L2338`).
  - *Problema:* `eq:milp` usa `\Aspace'` como conjunto de decisão em vez de `\Sites`; `d_{ij}` não possui ligação formal com `d(i,j)` de `eq:rsep` nem restrição explícita `i < j \in \Sites`; o símbolo $p$ colide entre cardinalidade ($p = k = 3$), contagem $p$ na `Prop. 2`, limiar PROMETHEE ($p=0.50$) e $p$-valor estatístico.
  - *Ação:* Unificar `k` (ou símbolo dedicado exclusivo) para cardinalidade em `eq:milp` e no Teorema 1, `\Sites` como domínio da variável binária $x_i$, e vincular formalmente $d_{ij} = d(i,j) < d_{\min}$ com índices $i < j \in \Sites$.
  - *Aceitação:* Zero colisão de símbolos entre cardinalidade, limiar PROMETHEE, contagem e $p$-valor; domínio e pares conflitantes formalmente bem definidos.

- [ ] **R13-PO-02: Corrigir benchmark `Fogo_A` vs `Fogo_Aprime` e texto invertido na Cover Letter**
  - *Origem:* Parecerista A (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L636-L638`, `L1193-L1200`), `scripts/run_milp_benchmark.py`, `paper/submission/COVER_LETTER_OMEGA.md` (`L17`).
  - *Problema:* `main.tex` mistura tempos medidos em `Fogo_Aprime` (`547.9 ms` / `0.12 s`) com o portfólio `{184, 430, 460}` rotulado `"in space \Aspace"` (onde `Fogo_A` tem `542.44 ms` / `0.1566 s`); `COVER_LETTER_OMEGA.md` (`L17`) inverte os termos ao escrever `"(validated against exhaustive enumeration with HiGHS)"`; falta tratar existência ou unicidade de ótimos alternativos.
  - *Ação:* Separar nitidamente métricas e tempos de `Fogo_A` vs `Fogo_Aprime` no texto e script; corrigir a frase na Cover Letter para refletir que o MILP no HiGHS é validado contra a enumeração exaustiva (ou vice-versa com precisão); reportar contagem/unicidade de ótimos alternativos.
  - *Aceitação:* Tempos, espaços (`\Aspace` vs `\Aspace'`) e portfólios auditados contra `run_milp_benchmark.py` e corrigidos na Cover Letter.

- [ ] **R13-PO-03: Fortalecer formulação MILP com cliques (`Erkut et al., 1996`) e testar escalabilidade ($k \in \{5, 10, 15\}$)**
  - *Origem:* Parecerista A (`P1` / bloqueador PO se `DEC-02(a)`)
  - *Evidência:* `paper/manuscript/main.tex` (`L1177-L1200`), `scripts/run_milp_benchmark.py`.
  - *Problema:* As desigualdades par a par $x_i + x_j \le 1$ possuem relaxação LP fraca ($x_i = 0.5$ admissível), e o benchmark limita-se a $k=3$, onde enumeração $O(N^3)$ ainda executa em fração de segundo, não justificando o uso do MILP na prática.
  - *Ação:* Implementar comparação entre formulação par a par e formulação fortalecida por cliques maximais do grafo de conflito (`Erkut et al., 1996`), medindo gap LP e tempo de CPU/HiGHS em $k \in \{3, 5, 10, 15\}$ (demonstrando onde $O(N^k)$ explode enquanto o MILP escala).
  - *Aceitação:* Script reprodutível com tabela/resumo de relaxação LP e tempo HiGHS para $k \in \{3, 5, 10, 15\}$ em `main.tex`/suplementar.

- [ ] **R13-PO-04: Clarificar estatuto heurístico da montagem aditiva em TOPSIS, VIKOR e PROMETHEE II**
  - *Origem:* Parecerista A (`P1`)
  - *Evidência:* `paper/manuscript/main.tex` (`L1174-L1186`, `L2336`), `VetscheraDeAlmeida2012`, `DeAlmeidaVetschera2012`.
  - *Problema:* Maximizar $\sum C_i x_i$, minimizar $\sum Q_i x_i$ ou maximizar $\sum \phi_i x_i$ é uma heurística de dois estágios (*score-plus-ILP*), não a otimização dos respectivos critérios de distância/fluxo no espaço conjunto de portfólios, além de ser sensível a deslocamento de escala (especialmente em $\phi_i$ de sinal misto).
  - *Ação:* Definir formalmente o procedimento como montagem *score-plus-ILP* em §4.5 e discutir a sensibilidade à origem dos escores (inclusive no caso $\phi_i$), distinguindo de abordagens MOCO/portfólio direto.
  - *Aceitação:* Terminologia precisa sem afirmar que $\max \sum C_i x_i$ otimiza TOPSIS/VIKOR/PROMETHEE ao nível de portfólio.

- [ ] **R13-PO-05: Resolver circularidade de $(F_1, F_2, F_3)$ e limitação conceitual de `F8`**
  - *Origem:* Parecerista A, Red Team (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L835-L842`, `L1383-L1384`, `L1860-L1870`, `L2389-L2472`), `paper/manuscript/supplementary.tex` (`L802-L869`).
  - *Problema:* O texto ainda enquadra $(F_1, F_2, F_3)$ como padrão quase externo, embora todo ótimo de `SAW/vec` ou `SAW/mm` já seja Pareto-eficiente em $\mathbb{R}^m$ (`rem:mcriterion_pareto`), `sec:design` admita que os pesos AHP não são ancorados às faixas de $\Aspace'$, e `F8` apenas substitua um benchmark endógeno por outro (`SAW/vec/grd` sobe para `100%` contra `F_vec`).
  - *Ação:* Reposicionar $(F_1, F_2, F_3)$ estritamente como índice de coerência condicional à premissa MAVT de ancoragem de amplitude e estrutura de grupos, evitando qualquer termo como `"external standard"` ou validação independente.
  - *Aceitação:* Enquadramento 100% consistente com §5.4 e §9 em todo o manuscrito e suplementar.

- [ ] **R13-PO-06: Tratar MOCO ($\varepsilon$-constraint) e normalização de `eq:gap` (`Q_3`) e `eq:R` (`R`) por ideal/nadir de $\mathcal{F}(w)$**
  - *Origem:* Parecerista A (`P1`)
  - *Evidência:* `paper/manuscript/main.tex` (`L898`, `L923-L932`, `L1301-L1306`, `L2209-L2211`, `L3259-L3275`), `scripts/run_sn_epsilon_gap.py` (`L46-L52`).
  - *Problema:* `DEV-E5-001` reduziu $N=389$ por gargalo da enumeração $O(N^3)$, sem explorar $\varepsilon$-constraint via MILP; além disso, `eq:gap` e `eq:R` dividem pelo alcance $\max-\min$ em *todo $\Tset$*, que é esticado por portfólios extremos com `perm = 0`, comprimindo `Q_3` para `0.05% a 1.14%` (abaixo de $\Delta = 2.5\text{ pp}$).
  - *Ação:* Discutir/executar $\varepsilon$-constraint via MILP para contornar o limite de enumeração em $k>3$ e reportar, em paralelo (ou como análise de sensibilidade), `Q_3` e `R` normalizados pelo intervalo ideal/nadir da fronteira eficiente $\mathcal{F}(w)$.
  - *Aceitação:* Métricas `Q_3` e `R` interpretadas sem artefato de compressão por outliers extremos de $\Tset$.

---

### Frente 2: Teoria MCDM, Provas, Convenção B e Estatística (Parecerista B)

- [ ] **R13-TM-01: Corrigir erro factual `1.0 pp` vs `2.8 pp` em `sec:sens-zdti`**
  - *Origem:* Parecerista B (`P0`)
  - *Evidência:* `paper/manuscript/supplementary.tex` (`L1612-L1614` vs `L1440`), `macros_sens_zdti.tex` (`L12`, `L20`).
  - *Problema:* O texto afirma *"other optimal cells change by at most 1.0 pp"*, mas `TOPSIS/vec/opt` varia `+2.8 pp` em $\kappa=25$ (`89.6%` para `92.4%`) e `-1.8 pp` em $\kappa=50$ (`96.2%` para `94.4%`).
  - *Ação:* Substituir `1.0 pp` pelo valor correto (`2.8 pp`, indicando $\kappa=25$ e $\kappa=50$, ou restringir explicitamente a declaração ao regime $\kappa=200$ se for o caso).
  - *Aceitação:* Valor em prosa 100% compatível com a tabela gerada por `macros_sens_zdti.tex`.

- [ ] **R13-TM-02: Qualificar manchetes com `"under Convention A"` e promover análise de Convenção B**
  - *Origem:* Parecerista B (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L140-L143`, `L159`, `L322-L323`, `L2986-L2990`, `L3297`, `L3393-L3395`), `results/fogo_convb_diag.json` (`L13-L19`).
  - *Problema:* Sob Convenção B (orientar custos *antes* da normalização $L_2$), em Fogo `SAW/vec/opt = 100.0%` e `SAW/vec/grd = 99.4%` (`+13.4 pp` sobre `SAW/mm/grd = 86.0%`). Logo, o fracasso de `43.2 pp` da normalização vetorial em Fogo decorre especificamente da **Convenção A** na presença de zeros de `perm`, e não de uma deficiência universal da norma $L_2$.
  - *Ação:* Qualificar explicitamente `"under Convention A"` no Abstract, Highlight 3, §1 e §10; promover o diagnóstico de Convenção B para subseção visível no corpo principal (§7 ou §9.3); verificar e reportar Convenção B também em Santiago (`S-T` e `S-N`).
  - *Aceitação:* Nenhuma afirmação global contra normalização vetorial sem qualificar a convenção de orientação.

- [ ] **R13-TM-03: Avaliar sensibilidade paramétrica e incluir ICs de `95%` em VIKOR e PROMETHEE II**
  - *Origem:* Parecerista B (`P1`)
  - *Evidência:* `paper/manuscript/main.tex` (`L2333-L2350`, `L3296`), `results/fogo_vikor_promethee.json`.
  - *Problema:* Os parâmetros VIKOR ($v=0.5$) e PROMETHEE II Tipo V ($q=0.05, p=0.50$) não têm análise de sensibilidade, embora $(q,p)=(0,0)$ leve ao Tipo I (`88.2%`), $(0,1)$ torne o método afim a SAW min/max (`100%`) e $p=0.50$ colapse o critério binário *aspect* para Tipo I; além disso, os ICs de `95%` (`[-4.6, 1.4]` e `[19.0, 26.2]`) foram omitidos do texto.
  - *Ação:* Incluir os ICs `95%` no texto principal e adicionar grade compacta de sensibilidade em $(q,p)$ para PROMETHEE II e $v \in \{0.25, 0.50, 0.75\}$ para VIKOR, explicando o colapso do critério binário.
  - *Aceitação:* ICs e análise paramétrica documentados e consistentes com `fogo_vikor_promethee.json`.

- [ ] **R13-TM-04: Corrigir omissão de `p_Holm=0.148` (`Asm_mm_TOP` em $\kappa=200$), discrepâncias `B`/`seeds` e multiplicidade em Santiago**
  - *Origem:* Parecerista B (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L238`, `L2362-L2364`, `L2800-L2809`, `L3015`), `results/e7/e7_holm.json`, `macros/macros.tex` (`L22-L68`, `L149-L151`), `paper/manuscript/santiago.tex` (`L110-L112`).
  - *Problema:* §1 (`L238`) e §9.5 (`L3015`) declaram ganho de `+2.2 pp` omitindo que ele perde significância após Holm (`p_Holm = 0.148`) e fica abaixo da margem prática $\Delta = 2.5\text{ pp}$; `macros/macros.tex` (`L22`) ainda comenta `B=10000` enquanto roda `B=2000`; há divergências de `0.1 a 0.3 pp` entre `tab:contrasts` (seeds `42/43`) e `e7_holm.json` (seed `99`); o ajuste de Holm em E7 foi feito por contraste (`m=6`) em vez de família global (`m=36`); faltam ajustes de multiplicidade nos ~20 testes de Santiago; a margem $\Delta = 2.5\text{ pp}$ precisa justificativa diferenciada para $Q_2$, $Q_3$ e $R$.
  - *Ação:* Qualificar `Asm_mm_TOP` ($\kappa=200$) em §1 e §9.5; alinhar seeds e `B` em `macros/macros.tex` e scripts; reportar Holm global (`m=36`) ao lado de `m=6` em E7 e ajuste de multiplicidade em Santiago; justificar $\Delta$ por métrica.
  - *Aceitação:* Zero omissão de não significância após Holm; seeds, `B` e sinais reconciliados em todos os arquivos de macro.

- [ ] **R13-TM-05: Corrigir erros formais, prova falsa e contradições locais em §6, §7 e Suplementar**
  - *Origem:* Parecerista B, Red Team (`P0`)
  - *Evidência e lista de reparos pontuais:*
    1. `main.tex:1448-1459` (`def:weff`): declarar explicitamente que $n_j$ em $s(i)$ é o atributo orientado como benefício (`1-c_j` para custo).
    2. `main.tex:1477` (`lem:amplitude`): precisar que $A_j = 1/\|\tilde{x}_j\|_2$ aplica-se à forma deslocada `eq:vec`.
    3. `main.tex:1644` (`prop:p1:stmt`): usar `\in \argmax` e assumir `\Tset \neq \emptyset`.
    4. `main.tex:1684-1686`: corrigir **fragmento de frase truncado sem verbo finito** (`"SAW with min--max normalisation over the 389 viable sites: Q_2[A']=100.0%..."`).
    5. `main.tex:1780-1790` (`thm:groupconst`): explicitar $d_{\min} > 0$, distinguir grupos de custo (`1 - \tilde{c}_j`) vs `\tilde{F}_l`, e declarar hipótese de atributos contínuos na construção interior.
    6. `main.tex:1871-1873`: restringir explicitamente à **suficiência `(ii) => (i)`** para normalização vetorial em instância fixa.
    7. `main.tex:1959-1980` (`prop:order`): adicionar `\begin{proof}`, especificar ordem da razão ($\sqrt{n_0/n_1}$), e **corrigir a afirmação falsa** de não colinearidade para $n_1 = 1$ (pois $\mathbf{1}-\mathbf{x}/\sqrt{1}$ e $(\mathbf{1}-\mathbf{x})/\sqrt{n_0}$ **são colineares**).
    8. `main.tex:2496-2501`, `3366-3377` (`tab:coding2x2` vs Conclusão): explicar na Conclusão por que normalizar sobre `473` sítios (incluindo `84` inadmissíveis) atingiu `97.8%` vs `86.0%` (`+11.8 pp`) no conjunto admissível (`389`) sob montagem gulosa (`R-V*`), e fundamentar sem contradição a recomendação de `"min--max on the admissible set is preferable"`.
    9. `supplementary.tex:131, 154-157` (`sec:external`): atualizar valores defasados de `rho_raw` (`0.3127`, `2.88x`, `0.40x` para `0.3101`, `2.86x`, `0.41x`).
    10. `macros/macros.tex` vs `results/unified/mc_unified_macros.tex` e `macros_e7.tex:22-25`: reconciliar valores e sinais conflitantes (`\AggLo`: `-2.2` vs `-2.1`; `\AsmVecSAWHi`: `6.4` vs `-6.4`; `\AsmVecTOPSISLo`: `14.2` vs `-14.2`).
  - *Aceitação:* Todas as 10 correções verificadas linha a linha e sem conflito de macros no build.

---

### Frente 3: SIG, Engenharia de Resíduos, Dados e Higiene do Repositório (Parecerista C + Red Team)

- [ ] **R13-GIS-01: Corrigir `santiago_extract.py`: `B3 < 20 m`, `A6/B2/C5/A5`, `S-T`, `B1`, `aspect` e relatório JSON**
  - *Origem:* Parecerista C, Parecerista A, Red Team (`P0`)
  - *Evidência:* `scripts/santiago_extract.py` (`L404-L410`, `L413-L444`, `L698-L712`, `L905-L923`), `results/santiago/df_santiago_sn.csv`, `results/santiago/df_santiago_st.csv`, `extract_report_st.json`, `extract_report_sn.json`.
  - *Problema:*
    1. `extract_sn()` reescreve `adm` inline omitindo `apply_exclusion_sn()`, deixando **8 sítios ilegais a `< 20 m` de ribeiras** (`2.10` a `18.71 m`) via ausência de `dist_B3 < 20`, além dos desvios `A6 < 3 km` (`5` sítios), `B2 < 400 m`, `C-5` e `A5` (`regadios_gdf`).
    2. `apply_exclusion_st()` exclui apenas `dist_protected_area == 0`, deixando `17` sítios em área urbana, `1` em polígono de aeródromo, `30` em cultivos, sítios a `0.24 m` de rios e declive de até `56.39°`.
    3. `classify_b1_pc()` aplica fallback silencioso `Base = 1.000` para qualquer `cod_form` desconhecido.
    4. O atributo `aspect` de Santiago foi calculado por filtro `Sobel` em `EPSG:4326` em vez de `gdaldem aspect` em `EPSG:32627`.
    5. O campo `"flat_cells_aspect"` está `null` em `extract_report_st.json` e `extract_report_sn.json`.
  - *Ação:* Executar correções conforme `DEC-01`: delegar exclusão em `extract_sn()` para `apply_exclusion_sn()`; tratar viabilidade mínima (ou sensibilidade explícita) em `apply_exclusion_st()`; auditar todos os `cod_form` de `geologia_santiago_wfs.geojson` removendo fallback `1.000` silencioso; recalcular `aspect` sobre DEM projetado em `EPSG:32627` com `gdaldem aspect`; preencher `"flat_cells_aspect"`.
  - *Aceitação:* Zero violação de `B3`, `A6`, `B2`, `C-5`, `A5` em S-N; `cod_form` 100% mapeado; `aspect` em `EPSG:32627`; relatório JSON completo.

- [ ] **R13-GIS-02: Limpar `Data availability`, atribuições e triagem geométrica**
  - *Origem:* Parecerista C, Red Team (`P1`)
  - *Evidência:* `paper/manuscript/main.tex` (`L3457-L3458`), referências a Cidade Velha e licença Zenodo.
  - *Problema:* Nota em `Data availability` menciona referência não verificada a `Gomes, 2007`; há divergência de identificação da área Cidade Velha (`WHC #1310` vs `decisions/2153`); falta especificar licença ODbL para dados derivados de fontes abertas; falta justificar brevemente $d_{\min} = 10\text{ km}$ e enquadrar $(F_1, F_2, F_3)$ como índices geométricos de triagem prévia.
  - *Ação:* Substituir a nota de `Gomes, 2007` pela atribuição direta a `Cabral (2012, Annex C)` (ou inserir a fonte primária verificada em `refs.bib`); harmonizar referência Cidade Velha e incluir licença ODbL.
  - *Aceitação:* Nenhuma menção a fonte não verificada; atribuições e licenças consistentes.

- [ ] **R13-ENV-01: Descontaminar integralmente `supplementary.tex` e `tab_kappa_supp.tex`**
  - *Origem:* Red Team, Parecerista B, Parecerista A (`P0`)
  - *Evidência:* `paper/manuscript/supplementary.tex` (`L302`, `L400`, `L475`, `L518`, `L708-L710`, `L1585`), `tab_kappa_supp.tex`.
  - *Problema:* Vazamento de caminhos locais (`G:\`, `Athena`), timestamp de máquina (`2026-09-30T23:23-03:00`), jargão interno (`Fase D/G/H`, `Fases Math--F`, `Marco A/B1`, `docs/contamination-note.md`, `NAO/NO`, `Gate G1`/`Gate G2` em `tab_kappa_supp.tex`), inconsistência `pre-registered` vs `pre-specified`, `\ufffd` / `9` travessões Unicode (provocando warning `hyperref` em `L302`) e **21 warnings `Overfull \hbox`** (chegando a `127.07 pt` em `L708-L710`).
  - *Ação:* Sanitizar texto, tabelas e macros do suplementar contra jargão interno e caminhos locais; substituir travessões Unicode por pontuação padrão ou `--` matemático quando apropriado; corrigir larguras/quebras de tabela eliminando os 21 `Overfull \hbox`; ampliar `check_pdf_text.py` para cobrir `suppl_wrapper.pdf`.
  - *Aceitação:* Zero vazamento interno e zero `Overfull \hbox` relevante em `suppl_wrapper.pdf`; `check_pdf_text.py` verde para `main.pdf` e `suppl_wrapper.pdf`.

- [ ] **R13-REPRO-01: Unificar scripts de figuras e higienizar arquivos temporários**
  - *Origem:* Red Team (`P1`)
  - *Evidência:* `scripts/fig_*.py` vs `paper/figs/src/fig_*.py`, `Makefile`, `scripts/fig_F2_interaction.py`, `scripts/fig_E5_synthetic_grid.py`.
  - *Problema:* Todas as 7 figuras têm versões divergentes entre `scripts/` e `paper/figs/src/` (`fig_E5_synthetic_grid.py` falha por `ROOT` errado em `paper/figs/src/` e `scripts/fig_E5_synthetic_grid.py` não exporta PDF); `fig_F2_interaction.py` e `fig_E5_synthetic_grid.py` estão no alvo `make figures` sem uso no PDF; raiz e `scripts/` acumulam ~130 arquivos temporários e ~70 scripts `_*.py` legados.
  - *Ação:* Definir fonte única canônica por figura no `Makefile` / `build_paper.py`, remover cópias duplicadas obsoletas, corrigir `ROOT` de `fig_E5_synthetic_grid.py` (se mantida no suplementar) e remover temporários/scripts mortos do repositório antes do freeze.
  - *Aceitação:* Mapa 1:1 entre script canônico e cada figura compilada; build limpo via `make figures`.

---

### Frente 4: Escrita *Omega*, Enxugamento, Figuras, LaTeX e Referências (Red Team + Painel)

- [ ] **R13-WRT-01: Reduzir extensão para `22 a 26 pp.` (`10k a 13k` palavras) e eliminar redundâncias**
  - *Origem:* Red Team, Parecerista A (`P0`, dependente de `DEC-03`)
  - *Evidência:* `paper/manuscript/main.tex` (`39 pp.`, ~27.5k palavras, `77` 8-gramas repetidos entre §1, §2, §6, §9 e §10; `sec:coding`).
  - *Problema:* Volume excessivo e repetitivo para *Omega*, com seções de arqueologia interna de implementação (`sec:coding`, detalhes históricos de `AzancortNeto2026`, rastreamento operacional).
  - *Ação:* Consolidar argumentos repetidos entre Introdução, Teoria, Discussão e Conclusão (eliminando os 77 8-gramas repetidos); mover ou compactar `sec:coding` para nota/suplementar; enxugar prosa mantendo apenas descobertas empíricas e teoremas centrais.
  - *Aceitação:* `main.pdf` dentro da faixa alvo definida em `DEC-03` (`22 a 26` páginas), com fluxo enxuto para *Omega*.

- [ ] **R13-WRT-02: Remover `\begin{highlights}` de `main.tex` e sincronizar `SUBMISSION_PACKAGE.md`**
  - *Origem:* Red Team (`P0`, dependente de `DEC-04`)
  - *Evidência:* `paper/manuscript/main.tex` (Página 1), `paper/submission/SUBMISSION_PACKAGE.md`.
  - *Problema:* `\begin{highlights}` provoca Página 1 isolada com `Overfull 123.6 pt` em `\maketitle`, renderiza glifo quebrado em `𝜅on` e diverge do texto de highlights preparado em `SUBMISSION_PACKAGE.md`.
  - *Ação:* Remover `\begin{highlights}` do `main.tex` (mantendo o arquivo separado exigido pelo sistema editorial da Elsevier) e sincronizar o texto final dos highlights em `SUBMISSION_PACKAGE.md` conforme limite de caracteres da revista (máximo 85 caracteres por bullet na Elsevier).
  - *Aceitação:* Página 1 inicia diretamente com Título, Autores, Resumo e Seção 1 sem `Overfull 123.6 pt` nem glifos corrompidos.

- [ ] **R13-WRT-03: Consertar referências cruzadas quebradas, estilo/notação e `refs.bib`**
  - *Origem:* Red Team, Parecerista B, Parecerista C (`P0`)
  - *Evidência:* `paper/manuscript/main.tex` (`L597`, `L933`, `L1286`, `L1573-L1608`, `L2201`, `L3259`, `L3341`), `paper/manuscript/santiago.tex` (`L66`, `L551`), `paper/manuscript/supplementary.tex` (`L785`, `L1207-L1234`), `refs.bib`, `refs_check.csv`.
  - *Problema:*
    1. `\label{sec:e1q3}` está dentro de `\emph{...}` (`main.tex:3259`), resolvendo incorretamente como **`Section 9.6`** nos refs (`L933` e `L1286`).
    2. `Remark~\ref{rem:nonmonotone}` em `supplementary.tex:785` imprime **`Remark 7.6`**.
    3. Mistura de notação `Q_2[...]` vs `Q_2(...)` entre `main.tex` e `santiago.tex`; grafia US `"catalog"` (`L597`) em texto UK (`"catalogue"`).
    4. `tab:e7grid` e `fig:binary_amplitude` sem `\subsection*` próprio em `supplementary.tex` (`L1207-L1234`).
    5. `44` entradas não citadas em `refs.bib`; divergência de título em `Costa2020` no `refs_check.csv`; literais numéricos hardcoded (`main.tex:1573-1608, 2201, 3341`, `santiago.tex:66, 551`, `tab_kappa_supp.tex`).
  - *Ação:* Criar subseção própria ou `\phantomsection` correto para `sec:e1q3` e `rem:nonmonotone`; uniformizar `Q_2[...]` e ortografia UK; organizar subseções do suplementar; podar `refs.bib`, validar `Costa2020` e migrar todos os literais restantes para macros rastreáveis.
  - *Aceitação:* Zero referência resolvida para seção/remark errado; `refs.bib` 100% citado e auditado; zero número empírico hardcoded restante.

- [ ] **R13-VIS-01: Corrigir defeitos visuais em 4 figuras e concluir `CAT-11` restantes**
  - *Origem:* Parecerista C, Parecerista B, Parecerista A, Red Team (`P1`)
  - *Evidência:*
    1. `paper/figs/src/fig_graphical_abstract.py` (`L139-L212`): rótulo `96.6` cortado pela linha horizontal `y = 100`; siglas (`mm`, `vec`, `Grd`, `Opt`, `TOP`) sem definição na figura; faltam setas de fluxo entre painéis e padronização de `Q_2`.
    2. `scripts/make_fig_kappa.py` (`L106-L156`): marcador Fogo (`+21.1`) ocluído por S-T (`+22.1`) em $\kappa=25$; legenda interna sem `+` e `x` ($\kappa \to \infty$); baixo contraste do tick `κ = ∞`.
    3. `fig_F3_pareto`: legenda `Pareto frontier (n = 181)` usa retângulo (`Patch`) em vez de marcador de ponto; losangos do painel `(c)` sem identificação clara dos métodos e com oclusão perto de `(0.55, 0.71)`.
    4. `fig_F4_map`: círculo de `#460` cruza o rótulo `Sta. Catarina`; legenda omite `Coastline`; círculos usam aproximação `111.0 km/deg` em `EPSG:4326` em vez de projeção métrica UTM / geodésica exata.
    5. `CAT-11` (`main.tex` e `santiago.tex`): inserir frase de análise entre `tab:amplitude` (`L1583-L1615`) e `fig:slope_weights` (`L1617`); corrigir ordem analítica de `tab:factorial` (`L2238-L2266`); inserir frase de síntese após `tab:santiago-predictions-k` (`santiago.tex:419-L421`); remover interpretação de resultados de dentro das legendas (`tab:factorial`, `tab:alignment`, `tab:santiago-predictions-sv`, `fig:kappa`, `tab:sens-zdti`).
  - *Aceitação:* Inspeção visual aprovada nas 4 figuras compiladas e zero legenda interpretativa / tabela sem ponte analítica.

---

## 4. Ordem de Execução Recomendada

Para avançarmos item a item sem retrabalho de compilação nem quebra de selos antes da hora:

- [x] **Etapa E1 (Decisões `DEC-01` a `DEC-05` + emendas pré-execução):** Decisões `(a')`/`(a'')` fechadas e emendas registradas (`PRESPEC_SANTIAGO_R13_AMEND.md`, `PRESPEC_E8_HIGHK.md`).
2. **Etapa E2 (Dados, SIG e PO):** `R13-GIS-01` (S-N/S-T aspect UTM/B1/C-5, commit + tag `prespec-santiago-amend-R13`, re-execução Santiago + sensibilidade exploratória S-T), `R13-PO-02` e `R13-PO-03` (benchmark `Fogo_A` vs `Fogo_Aprime`, cliques e `E8` via Benson 1978), `R13-PO-06` (ideal/nadir em `k = 3`), `R13-TM-03` e `R13-TM-04` (sensibilidade VIKOR/PROMETHEE, Holm global e seeds).
3. **Etapa E3 (Teoria e Correções Factuais):** `R13-PO-01`, `R13-PO-04`, `R13-PO-05`, `R13-TM-01`, `R13-TM-02`, `R13-TM-05`, `R13-F0-01`, `R13-F0-02`.
4. **Etapa E4 (Figuras, Limpeza do Repo e Suplementar):** `R13-REPRO-01`, `R13-VIS-01`, `R13-ENV-01`, `R13-GIS-02`.
5. **Etapa E5 (Enxugamento *Omega*, LaTeX e `refs.bib`):** `R13-F0-03`, `R13-WRT-01`, `R13-WRT-02`, `R13-WRT-03`.
6. **Etapa E6 (Auditoria Final e Freeze Zenodo):** Re-rodar `run_checks.py` + `check_pdf_text.py` (incluindo `suppl_wrapper.pdf`), nova rodada dos 4 avaliadores A1 e só então fechar `R13-F0-04` (release Zenodo + tag git).
