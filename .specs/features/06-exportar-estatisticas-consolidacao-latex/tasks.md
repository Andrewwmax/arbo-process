# Task Breakdown: Consolidação de Estatísticas em CSV e Geração de Código LaTeX Preenchido

**Branch:** `feat/exportar-estatisticas-consolidacao-latex`  
**Referência:** `src/export/consolidar_estatisticas_latex.py`, `src/config.py`, `main.py`  

---

## Tasks

- [x] **T1: Resolução de Diretórios e Extração Consolidada com Exportação CSV**
  - Implementar detecção automática dos últimos diretórios de execução por município (`find_latest_run_directories`).
  - Implementar funções de extração resilientes para calçadas (`estatisticas_calcadas.json`), radiometria (GeoTIFFs), métrica/decisão (GPKGs com camadas e atributos de colisão) e espécies recomendadas (CSVs).
  - Implementar exportação padronizada dos 4 CSVs (`resumo_estatisticas_calcadas.csv`, `resumo_estatisticas_radiometricas.csv`, `resumo_estatisticas_metrica_decisao.csv`, `resumo_especies_selecionadas.csv`).
  - *Commit Convencional:* `feat(export): implementar extracao e consolidacao automatica de estatisticas em csv`

- [x] **T2: Motor de Preenchimento e Geração do Documento LaTeX**
  - Implementar formatação numérica ABNT/LaTeX (vírgulas decimais, pontos de milhar, escape `\%`).
  - Implementar preenchimento das 5 tabelas (`tab:res_largura_calcadas`, `tab:res_ndvi_prioridade`, `tab:res_metrica_espacial`, `tab:res_interferencias_infra`, `tab:res_especies_recomendadas`).
  - Implementar substituição contextual dos valores quantitativos nos parágrafos do texto base `tabelas.tex` sem alterar a redação.
  - Salvar artefato gerado como `tabelas_preenchidas.tex`.
  - *Commit Convencional:* `feat(export): implementar geracao automatizada do codigo latex preenchido`

- [x] **T3: Suíte de Testes Automatizados**
  - Criar testes unitários em `tests/unit/test_consolidar_estatisticas_latex.py` cobrindo localização de pastas, extrações, consistência de CSVs e integridade do LaTeX gerado.
  - *Commit Convencional:* `test(export): adicionar testes unitarios para consolidacao csv e preenchimento latex`

- [x] **T4: Integração na CLI do Pipeline e Validação Ponta a Ponta**
  - Integrar variável de ambiente e parâmetro em `src/config.py`.
  - Adicionar argumentos `--export-statistics` e `--only-statistics` em `main.py`.
  - Executar validação real com os dados mais recentes de `Outputs/` e registrar relatório em `validation.md`.
  - *Commit Convencional:* `feat(cli): integrar flags de consolidacao de estatisticas e latex ao pipeline principal`
