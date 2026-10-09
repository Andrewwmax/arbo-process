# Relatório de Validação: Consolidação de Estatísticas em CSV e Geração Automatizada de Código LaTeX Preenchido

**Branch:** `feat/exportar-estatisticas-consolidacao-latex`  
**Data:** 2026-10-09  
**Status:** Aprovado  

---

## 1. Resumo da Execução

A Feature 6 foi desenvolvida, testada e validada em sua totalidade segundo os critérios do protocolo `/tlc-spec-driven` e as diretrizes do projeto:
- **Resolução Automática:** Identificação dinâmica das 4 últimas execuções de municípios em `Outputs/` (`colatina_saosilvano`, `linhares_shell`, `saomateus_litoraneo` e `vitoria_ilhadofrade`);
- **Exportação CSV:** Geração padronizada de 4 arquivos consolidados com todas as métricas extraídas das execuções reais:
  1. `resumo_estatisticas_calcadas.csv`
  2. `resumo_estatisticas_radiometricas.csv`
  3. `resumo_estatisticas_metrica_decisao.csv`
  4. `resumo_especies_selecionadas.csv`
- **Preenchimento Cirúrgico de LaTeX:** Geração de `tabelas_preenchidas.tex` (em `Outputs/` e em `src/export/`) a partir de `tabelas.tex`, atualizando as 5 tabelas e todos os dados escalares e percentuais presentes nos parágrafos, **mantendo 100% da redação científica e do texto original intactos**;
- **CLI Integrada:** Suporte a `--export-statistics` (integrado ao fluxo normal) e `--only-statistics` (execução standalone rápida) em `main.py`, com variável correspondente `EXPORT_STATISTICS_LATEX` em `src/config.py`.

---

## 2. Resultados Empíricos Consolidados

### Tabela 1: Métricas Descritivas e Acessibilidade das Calçadas
- **Seções Medidas Totais:** 33.731 seções ao longo de 67,181 km.
- **Largura Média:** 2,00 m (mediana 1,96 m).
- **Sem Calçada Física ($L_c < 1,0$m):** 33,91% (22,78 km).
- **Calçadas Reais ($L_c \ge 1,0$m):** 66,09% (44,40 km).
- **Calçadas Acessíveis ($L_c \ge 1,5$m):** 50,48% (33,91 km).

### Tabela 2: Indicadores Radiométricos e Prioridade Térmica
- **MSAVI/NDVI Médio Geral:** 0,23.
- **Dossel Arbóreo Denso ($\ge 0,50$):** 25,89%.
- **Superfícies sem Vegetação ($< 0,30$):** 60,14%.
- **Índice de Prioridade ($PI$) Médio:** 0,45 (Moderada).

### Tabela 3: Métrica Espacial e Redução DBSCAN
- **Covas Consolidadas pós-DBSCAN (20m):** 906 covas.
- **Métrica Espacial Média ($ME_p$):** 86,86 (mediana 86,73).
- **Faixa de $ME_p$:** 20,00 a 100,00.

### Tabela 4: Matriz de Decisão e Exclusões de Infraestrutura
- **Covas Avaliadas:** 906.
- **Covas Inaptas ($ME_p = 0$):** 335 (37,0%).
- **Covas Aptas / Viáveis ($ME_p > 0$):** 571 (63,0%).
- **Colisões Registradas:** Postes (878 / 96,9%), Fiação (605 / 66,8%), Tubulação (876 / 96,7%).

### Tabela 5: Distribuição de Espécies Nativas Recomendadas
- *Cabralea canjerana* (Canjarana): 380 covas (66,5%).
- *Cecropia hololeuca* (Embaúba-Prateada): 104 covas (18,2%).
- *Rapanea umbellata* (Capororocão): 62 covas (10,9%).
- *Virola bicuhyba* (Bicuíba): 24 covas (4,2%).
- *Euterpe edulis* (Palmito-Juçara): 1 cova (0,2%).
- **Total de Covas Viáveis:** 571 (100%).

---

## 3. Cobertura de Testes Automatizados

- **Testes Unitários:** `tests/unit/test_consolidar_estatisticas_latex.py` (6 testes aprovados).
- **Suíte Completa:** 136/136 testes aprovados (`pytest tests/`).
