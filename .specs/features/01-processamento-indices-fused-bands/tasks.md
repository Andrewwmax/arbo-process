# Tasks: Incorporação do Processamento de Índices a partir de Bandas Fundidas

## Execution Protocol (MANDATORY)

Implement these tasks with the `tlc-spec-driven` skill. Follow its Execute flow and Critical Rules.
- One atomic commit per task.
- Test gate must pass before task completion.

---

**Design**: `.specs/features/01-processamento-indices-fused-bands/design.md`  
**Status**: Completed  

---

## Test Coverage Matrix

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
|---|---|---|---|---|
| Core Engine (`src/indices/`) | unit | 1:1 com classes de índice (`NDVI`, `SAVI`, `OSAVI`, `MSAVI`) | `tests/unit/test_indices.py` | `.venv/bin/pytest tests/unit/test_indices.py` |
| Pipeline & Config (`src/config.py`, `src/utils.py`) | unit | Resolução de caminhos e parâmetros CLI/ENV | `tests/unit/test_generalized_indices_cli.py` | `.venv/bin/pytest tests/unit/test_generalized_indices_cli.py` |
| Integration (`main.py`) | integration | Execução completa a partir de raster 4 bandas | `tests/integration/test_pipeline_colatina.py` | `.venv/bin/pytest tests/integration/` |

## Gate Check Commands

| Gate Level | When to Use | Command |
|---|---|---|
| Quick | Após tarefas unitárias | `.venv/bin/pytest tests/unit/test_indices.py` |
| Full | Após tarefas de integração | `.venv/bin/pytest tests/unit/` |
| Build | Conclusão da feature | `.venv/bin/pytest tests/` |

---

## Execution Plan

### Phase 1: Foundation & Classes de Índice
Unificação das classes `Indice` e cálculo direto das bandas Red/NIR.
```
T1 → T2
```

### Phase 2: Configuração e Resolução de Entradas
Adição dos parâmetros CLI/ENV e resolução do raster fundido 4 bandas.
```
T3 → T4
```

### Phase 3: Integração no Pipeline e Validação
Acoplamento no `run_pipeline` e testes de ponta a ponta.
```
T5 → T6
```

---

## Task Breakdown

### T1: [Integrar Classes Indice em src/indices/]
**What**: Incorporar classes `Indice`, `NDVI`, `SAVI`, `OSAVI`, `MSAVI` de `process_raw_bands_to_indice.py` como motor de cálculo em `src/indices/`.
**Where**: `src/indices/spectral.py`
**Depends on**: None
**Requirement**: IND-03, IND-04
**Done when**:
- [ ] Classes `Indice`, `NDVI`, `SAVI`, `OSAVI`, `MSAVI` importáveis de `src.indices`.
- [ ] Validação de NoData `-9999.0` e clipping $[-1.0, 1.0]$ implementados.
- [ ] Testes unitários para cada índice passam.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(indices): integrar classes Indice para calculo de 4 bandas`

---

### T2: [Criar Função de Processamento Direto de Raster 4 Bandas]
**What**: Implementar função que lê raster 4 bandas, extrai Red/NIR, processa índice e salva GeoTIFF monobanda.
**Where**: `src/indices/pipeline.py`
**Depends on**: T1
**Requirement**: IND-04, IND-05, IND-06
**Done when**:
- [ ] Função `calculate_index_from_fused_raster(fused_tif, index_name, output_tif, red_band=3, nir_band=4)` implementada.
- [ ] Valida se imagem tem pelo menos 4 bandas (lança `ValueError` caso contrário).
- [ ] GeoTIFF gerado com compressão LZW, CRS e transform preservados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(indices): adicionar funcao de calculo direto a partir de raster 4 bandas`

---

### T3: [Adicionar Parâmetros de Raster Fundido em src/config.py e .env]
**What**: Configurar `ARBO_FUSED_RASTER_PATH` e `ARBO_KEYWORDS_FUSED_RASTER` em `src/config.py` e `.env.example`.
**Where**: `src/config.py`
**Depends on**: None
**Requirement**: IND-01, IND-02
**Done when**:
- [ ] `FUSED_RASTER_PATH` e `KEYWORDS_FUSED_RASTER` configurados com fallbacks adequados.
- [ ] `.env.example` atualizado.
**Tests**: none
**Gate**: quick
**Commit**: `feat(config): adicionar suporte a variaveis de raster fundido 4 bandas`

---

### T4: [Adicionar Flag CLI e Resolução de Caminhos para Raster Fundido]
**What**: Adicionar `--fused-raster-path` no CLI e suporte no `resolve_municipality_data_paths`.
**Where**: `main.py`
**Depends on**: T3
**Requirement**: IND-01, IND-02
**Done when**:
- [ ] CLI aceita `--fused-raster-path`.
- [ ] `resolve_municipality_data_paths` localiza `raster/*.tif` automaticamente.
- [ ] Logs com `logger.trace()` registram o arquivo resolvido.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cli): adicionar argumento --fused-raster-path e resolucao automatica`

---

### T5: [Integrar Cálculo de Índice no Fluxo da Etapa 1 do Pipeline]
**What**: Modificar Etapa 1 do `run_pipeline` para calcular o índice via `calculate_index_from_fused_raster` quando o raster fundido for fornecido.
**Where**: `src/preprocessing/candidate_mask.py`
**Depends on**: T2, T4
**Requirement**: IND-06
**Done when**:
- [ ] Etapa 1 detecta raster fundido de 4 bandas e invoca o novo motor de cálculo.
- [ ] Raster de índice gerado alimenta perfeitamente a Etapa 2 (pixels vagos).
**Tests**: integration
**Gate**: full
**Commit**: `feat(pipeline): integrar calculo de indice a partir de raster fundido na etapa 1`

---

### T6: [Testes de Integração e Validação com Imagem CBERS-4A Real]
**What**: Executar testes automatizados ponta a ponta validando o cálculo de NDVI a partir de `COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif`.
**Where**: `tests/unit/test_indices.py`
**Depends on**: T5
**Requirement**: IND-01 a IND-06
**Done when**:
- [ ] Teste automatizado com cena sintética e real aprovado.
- [ ] Suíte completa do pytest passa sem regressões.
**Tests**: unit/integration
**Gate**: build
**Commit**: `test(indices): adicionar testes para processamento de bandas fundidas`

---

## Task Granularity Check

| Task | Scope | Status |
|---|---|---|
| T1 | 1 módulo (`src/indices/spectral.py`) | ✅ Granular |
| T2 | 1 função (`src/indices/pipeline.py`) | ✅ Granular |
| T3 | 1 arquivo de config (`src/config.py`) | ✅ Granular |
| T4 | 1 arquivo (`main.py`) | ✅ Granular |
| T5 | 1 arquivo (`src/preprocessing/candidate_mask.py`) | ✅ Granular |
| T6 | Testes (`tests/unit/test_indices.py`) | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
|---|---|---|---|
| T1 | None | Início Fase 1 | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | None | Início Fase 2 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T2, T4 | Fase 2 → T5 | ✅ Match |
| T6 | T5 | T5 → T6 | ✅ Match |

## Test Co-location Validation

| Task | Code Layer | Matrix Requires | Task Says | Status |
|---|---|---|---|---|
| T1 | Core Engine | unit | unit | ✅ OK |
| T2 | Core Engine | unit | unit | ✅ OK |
| T3 | Config | none | none | ✅ OK |
| T4 | CLI / Resolution | unit | unit | ✅ OK |
| T5 | Pipeline | integration | integration | ✅ OK |
| T6 | Tests | unit/integration | unit/integration | ✅ OK |
