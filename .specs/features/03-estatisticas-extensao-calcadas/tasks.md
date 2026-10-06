# Tasks: Estatísticas e Contagem Linear de Extensão de Calçadas

## Execution Protocol (MANDATORY)

Implement these tasks with the `tlc-spec-driven` skill. Follow its Execute flow and Critical Rules.
- One atomic commit per task.
- Test gate must pass before task completion.

---

**Design**: `.specs/features/03-estatisticas-extensao-calcadas/design.md`  
**Status**: Completed  

---

## Test Coverage Matrix

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
|---|---|---|---|---|
| Core Engine (`src/analysis/`) | unit | 1:1 com `compute_sidewalk_statistics` e agrupamentos | `tests/unit/test_sidewalk_statistics.py` | `.venv/bin/pytest tests/unit/test_sidewalk_statistics.py` |
| Formatação & Export (`src/analysis/`) | unit | Testes de serialização TXT e JSON e agregação | `tests/unit/test_sidewalk_statistics.py` | `.venv/bin/pytest tests/unit/test_sidewalk_statistics.py` |
| Integration (`main.py`) | integration | Validação do fluxo completo no encerramento da execução | `tests/unit/test_sidewalk_statistics.py` | `.venv/bin/pytest tests/unit/` |

## Gate Check Commands

| Gate Level | When to Use | Command |
|---|---|---|
| Quick | Após tarefas unitárias | `.venv/bin/pytest tests/unit/test_sidewalk_statistics.py` |
| Full | Após tarefas de integração | `.venv/bin/pytest tests/unit/` |
| Build | Conclusão da feature | `.venv/bin/pytest tests/` |

---

## Execution Plan

### Phase 1: Core Engine de Estatísticas
Criação do módulo e dataclasses de cálculo linear e filtros de agrupamento.
```
T1 → T2
```

### Phase 2: Formatação, Serialização e Artefatos
Geração dos textos formatados, JSON e TXT.
```
T3
```

### Phase 3: Integração no Pipeline e Verificação
Acoplamento no encerramento de `run_pipeline` em `main.py` e testes finais.
```
T4 → T5
```

---

## Task Breakdown

### T1: [Configuração ENV/CLI e Módulo Core de Estatísticas de Calçadas]
**What**: Adicionar variáveis `ARBO_SIDEWALK_MIN_REAL_WIDTH` e `ARBO_SIDEWALK_MIN_ACCESSIBLE_WIDTH` em `src/config.py` e `.env.example`, suporte no CLI de `main.py`, e implementar `src/analysis/sidewalk_statistics.py` com `SidewalkStatsResult` e `compute_sidewalk_statistics`.
**Where**: `src/config.py`, `.env.example`, `src/analysis/sidewalk_statistics.py`
**Depends on**: None
**Requirement**: STAT-01, STAT-02, STAT-03, STAT-04
**Done when**:
- [x] Variáveis `SIDEWALK_MIN_REAL_WIDTH` e `SIDEWALK_MIN_ACCESSIBLE_WIDTH` configuradas em `src/config.py` e `.env.example`.
- [x] Dataclass `SidewalkStatsResult` implementada com todas as métricas lineares e contagens.
- [x] Filtro $< \text{min\_real\_width}$ separa trechos sem calçada física.
- [x] Agrupamento $\ge \text{min\_real\_width}$ e $\ge \text{min\_accessible\_width}$ computado com precisão métrica.
- [x] Testes unitários validam cálculos matemáticos com dados sintéticos.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(stats): implementar variaveis env e modulo de calculo de estatisticas de calcadas`

---

### T2: [Adicionar Formatação em Tabela e Exportação TXT/JSON]
**What**: Adicionar funções `format_statistics_table` e `export_sidewalk_statistics_artifacts`.
**Where**: `src/analysis/sidewalk_statistics.py`
**Depends on**: T1
**Requirement**: STAT-05, STAT-06
**Done when**:
- [x] Tabela em formato de texto limpo gerada com colunas de km, metros, % e contagem.
- [x] Serialização para `estatisticas_calcadas.json` e `estatisticas_calcadas.txt`.
- [x] Testes unitários para formatação e exportação aprovados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(stats): adicionar formatacao de tabela e exportacao de artefatos txt e json`

---

### T3: [Integrar Apresentação no Console e Anexação aos Parâmetros]
**What**: Acoplar `compute_sidewalk_statistics` no final de `run_pipeline` em `main.py` com saída via `logger.runtime()` e anexação ao `parametros_execucao.txt`.
**Where**: `main.py`
**Depends on**: T2
**Requirement**: STAT-05, STAT-06
**Done when**:
- [x] Ao final de `run_pipeline`, as estatísticas são calculadas a partir de `width_res`.
- [x] Tabela emitida no console com `logger.runtime()`.
- [x] Arquivo `parametros_execucao.txt` é atualizado contendo a seção final de estatísticas de calçada.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(pipeline): integrar exibicao e gravacao de estatisticas de calcadas no encerramento`

---

### T4: [Criar Testes Automatizados Unitários e de Borda]
**What**: Desenvolver suíte abrangente em `tests/unit/test_sidewalk_statistics.py` com casos normais e edge cases (GeoDataFrame vazio, calçadas apenas estreitas, etc.).
**Where**: `tests/unit/test_sidewalk_statistics.py`
**Depends on**: T1, T2, T3
**Requirement**: STAT-01 a STAT-06
**Done when**:
- [x] Testes cobrem: DataFrame vazio, calçadas todas $<1.0$m, calçadas todas $\ge 1.5$m, e distribuição mista.
- [x] 100% dos testes unitários do módulo passam.
**Tests**: unit
**Gate**: full
**Commit**: `test(stats): adicionar testes unitarios completos para estatisticas de calcada`

---

### T5: [Validação Ponta a Ponta com Base Real]
**What**: Executar pipeline completo verificando a geração de `estatisticas_calcadas.txt`, `estatisticas_calcadas.json` e tabela no log.
**Where**: `main.py`
**Depends on**: T4
**Requirement**: STAT-01 a STAT-06
**Done when**:
- [x] Pipeline roda para Colatina ou Linhares e exibe a tabela de estatísticas.
- [x] Artefatos gerados conferidos no disco.
- [x] Toda a suíte do pytest passa sem regressões.
**Tests**: integration
**Gate**: build
**Commit**: `test(pipeline): validar execucao ponta a ponta com estatisticas de calcada`

---

## Task Granularity Check

| Task | Scope | Status |
|---|---|---|
| T1 | 1 módulo (`src/analysis/sidewalk_statistics.py`) | ✅ Granular |
| T2 | 1 módulo (`src/analysis/sidewalk_statistics.py`) | ✅ Granular |
| T3 | 1 arquivo (`main.py`) | ✅ Granular |
| T4 | 1 arquivo de teste (`tests/unit/test_sidewalk_statistics.py`) | ✅ Granular |
| T5 | Validação integrada | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
|---|---|---|---|
| T1 | None | Início Fase 1 | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | Fase 2 → T3 | ✅ Match |
| T4 | T1, T2, T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |

## Test Co-location Validation

| Task | Code Layer | Matrix Requires | Task Says | Status |
|---|---|---|---|---|
| T1 | Core Engine | unit | unit | ✅ OK |
| T2 | Export / Formatting | unit | unit | ✅ OK |
| T3 | Pipeline Integration | unit | unit | ✅ OK |
| T4 | Tests | unit | unit | ✅ OK |
| T5 | Integration Test | integration | integration | ✅ OK |
