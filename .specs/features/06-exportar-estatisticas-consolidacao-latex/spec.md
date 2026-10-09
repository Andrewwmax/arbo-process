# Feature Specification: Consolidação de Estatísticas em CSV e Geração Automatizada de Código LaTeX Preenchido

**Branch:** `feat/exportar-estatisticas-consolidacao-latex`  
**Referência:** `src/export/`, `src/config.py`, `main.py`, `Outputs/`  
**Status:** In Progress  

---

## 1. Problem Statement

Atualmente, o pipeline `arbo-process` gera relatórios estatísticos e artefatos fragmentados em cada pasta de execução individual em `Outputs/` (`estatisticas_calcadas.json`, GeoTIFFs, GPKGs e CSVs).
Para a escrita do artigo e TCC, é necessário consolidar todos os resultados empíricos das 4 cidades/bairros de estudo:
1. Em arquivos tabulares CSV consolidados (`resumo_estatisticas_calcadas.csv`, `resumo_estatisticas_radiometricas.csv`, `resumo_estatisticas_metrica_decisao.csv` e `resumo_especies_selecionadas.csv`);
2. Em um documento LaTeX pronto e preenchido (`tabelas_preenchidas.tex`), baseado exatamente na estrutura de redação científica de `src/export/tabelas.tex`, atualizando todas as 5 tabelas e os números/percentuais descritos nos parágrafos, **sem alterar o texto pré-existente**.

Além disso, essa funcionalidade precisa ser acionável via linha de comando (`--export-statistics` e `--only-statistics`) em `main.py`, bem como de forma autônoma via script em `src/export/`, mantendo estrita integridade com o código que já está pronto.

---

## 2. Goals

- [ ] Desenvolver o módulo `src/export/consolidar_estatisticas_latex.py` com resolução automática das execuções mais recentes de cada bairro em `Outputs/` (`colatina_saosilvano`, `linhares_shell`, `saomateus_litoraneo`, `vitoria_ilhadofrade`).
- [ ] Extrair e consolidar métricas de:
  1. **Geometria de Calçadas** (seções, km linear, média, mediana, mín, máx, desvio padrão, classes $< 1$m, $\ge 1$m e $\ge 1,5$m);
  2. **Radiometria e Vegetação** (MSAVI médio, dossel denso $\ge 0,5$, sem vegetação $< 0,3$, índice de prioridade $PI$ médio);
  3. **Métrica Espacial & Matriz de Decisão** (covas DBSCAN, $ME_p$ médio, mediana, mín/máx, covas inaptas vs. aptas, colisões com poste, fiação, tubulação e gás);
  4. **Seleção Botânica Multicritério** (distribuição de espécies nativas recomendadas por local e total metropolitano).
- [ ] Exportar os 4 arquivos CSV consolidados em `Outputs/` e diretório de saída parametrizável.
- [ ] Gerar documento LaTeX preenchido (`tabelas_preenchidas.tex`) substituindo rigorosamente os valores numéricos, porcentagens e tabelas do modelo de referência `tabelas.tex`, preservando 100% da redação científica.
- [ ] Integrar nova flag na CLI do `main.py` (`--export-statistics` e `--only-statistics`) e variável de ambiente (`EXPORT_STATISTICS_LATEX`).
- [ ] Implementar suíte de testes unitários com 100% de aprovação.

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Alteração da redação textual de `tabelas.tex` | O texto científico está padronizado e validado; apenas dados quantitativos devem ser preenchidos. |
| Modificação nas etapas 1 a 5 do pipeline | A feature foca na extração e consolidação dos artefatos já gerados. |

---

## 4. Requirements & Non-Functional Constraints

- **Formatação Brasileira/LaTeX**: Separador decimal com vírgula (ex: `1,52 m`), símbolo de porcentagem com escape (`\%`), números inteiros com separador de milhar com ponto (ex: `10.057`).
- **Resiliência a Camadas e Colunas Opcionais**: Tratar casos onde colunas (`colisao_gas`, `especie_recomendada` vs. `especie_ideal`) variam entre versões ou municípios.
- **Não-destrutividade**: Não alterar arquivos fonte consolidados ou o template base original `tabelas.tex`.
