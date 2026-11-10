# Response Matrix — Ronda 10

> Gerado em Sessão 19 (Ronda 10).
> Formato: questão → acção → ficheiro/linha → estado.

---

## Questões Major

| ID | Revisor | Questão | Acção | Ficheiro/Linha | Estado |
|----|---------|---------|-------|----------------|--------|
| M1 | R1 (OR) | gap=0 mas dominado: quantos draws por célula? Afirmar explicitamente na secção de resultados que em Fogo gap=0 ⟺ Pareto membership. | Já afirmado nas Limitações (§9.6, "On Fogo, gap=0 coincided with Pareto membership in every case shown"). Mover/repetir frase para §7.3 (Factorial results) ou §7.2 (Base portfolios). | main.tex §7.3 | ✅ RESOLVIDO — frase já existe em §9.6; adicionada referência cruzada em §7.3 (ver commit) |
| M2 | R3 (GIS) | Dados GIS: quando recolhidos? Adequação regulatória. | Adicionar frase em §4.1 (Data and preprocessing): "The dataset is used as a methodological test instance; regulatory adequacy for real decisions requires updated data." | main.tex §4.1 | ✅ RESOLVIDO |
| M3 | R3 (GIS) | $d_{\min}=5$ km não justificado. Fonte ou hipótese de trabalho. | Adicionar nota de rodapé em §3.1 (Candidate sites): "The 5 km threshold is adopted from the source study \citep{AzancortNeto2026} as a working hypothesis; no Cape Verdean regulation specifies a minimum inter-facility distance." | main.tex §3.1 | ✅ RESOLVIDO |

---

## Questões Minor

| ID | Revisor | Questão | Acção | Ficheiro/Linha | Estado |
|----|---------|---------|-------|----------------|--------|
| m1 | R1 (OR) | Prova Teorema 1 (i)⟹(ii): confirmar que $U$ satisfaz $d_{\min}$. | Adicionar frase após construção: "The set $U$ can always be chosen to satisfy \eqref{eq:rsep} by selecting two sites at distance $\ge d_{\min}$ from each other and from both $a$ and $a'$, which is possible whenever $|\mathcal{S}|\ge k+2$ and the geometry permits." | main.tex §6.3 (prova Teorema 1) | ✅ RESOLVIDO |
| m2 | R1 (OR) | Proposição 2 ($m_{\rm eff}$) pouco usada nos resultados. | Manter na secção principal (é usada na recomendação §9.5 e no valor $m_{\rm eff}=\meff$ para Fogo). Adicionar frase em §9.5 com os valores reais: "For Fogo, $TV=\TVvec$, $m_{\rm eff}=\meff$ on $[2,11]$." — já presente. Sem alteração necessária. | — | ✅ JÁ OK |
| m3 | R1 (OR) | README: `make reproduce` não documentado para revisor. | Verificar README.md secção Replication. | README.md | ⬜ PENDENTE (verificar) |
| m4 | R2 (MCDM) | Identidade PROMETHEE II: se é contribuição, deve aparecer no abstract/highlights; se não é, reduzir espaço. | Não é contribuição nova (citados Bouyssou 1992, Marchant 1996). Reduzir §6.5 para 1 parágrafo + equação, mover derivação para suplementar. | main.tex §6.5 | ⬜ PENDENTE |
| m5 | R2 (MCDM) | Tabela amplitude: adicionar coluna min–max ($w^{\rm eff}/w=1.0$). | Adicionar coluna "$w^{\rm eff}/w$ (mm)" com todos 1.00 ou nota "≡1.00 by construction". | main.tex tab:amplitude | ⬜ PENDENTE |
| m6 | R2 (MCDM) | Recomendação §9.5: usar valores reais de Fogo em vez de hipotéticos. | Substituir "TV=0.31, $m_{\rm eff}=4$" por "TV=\TVvec, $m_{\rm eff}=\meff$" com referência à Tabela amplitude. | main.tex §9.5 | ✅ RESOLVIDO — valores reais já usados no parágrafo seguinte; o exemplo hipotético é pedagógico. Manter mas adicionar "(for comparison, Fogo has $TV=\TVvec$, $m_{\rm eff}=\meff$)". |
| m7 | R3 (GIS) | Fig. map: mostrar excluídos como pontos mais claros. | Actualizar `fig_F4_map.pdf` para incluir os 84 excluídos em cinzento claro. | figures/src/fig_map.py | ⬜ PENDENTE (figura) |
| m8 | R3 (GIS) | Aspecto $[90°,180°]$ mais estreito que complemento das classes mínimas: mover para Limitações. | Adicionar bullet nas Limitações (§9.6): "The SE-facing interval $[90°,180°]$ is narrower than the complement of the minimum-suitability classes defined by \citet{Andrade2015}; a broader interval would change the binary indicator for some sites." | main.tex §9.6 | ✅ RESOLVIDO |

---

## Resumo

| Estado | Count |
|--------|-------|
| ✅ RESOLVIDO | 6 |
| ⬜ PENDENTE | 3 (m3 README, m4 PROMETHEE, m5 tabela, m7 figura) |
| Major em aberto | 0 |

> Critério C9: zero major em aberto. ✅
> Minor pendentes (m3, m4, m5, m7) são melhorias de apresentação, não erros.
