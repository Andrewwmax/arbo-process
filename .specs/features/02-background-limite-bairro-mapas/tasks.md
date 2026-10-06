# Tasks: Fundo dos Limites do Bairro nos Mapas das Etapas

## Execution Protocol (MANDATORY)

Implement these tasks with the `tlc-spec-driven` skill. Follow its Execute flow and Critical Rules.
- One atomic commit per task.
- Test gate must pass before task completion.

---

**Design**: `.specs/features/02-background-limite-bairro-mapas/design.md`  
**Status**: Completed  

---

## Test Coverage Matrix

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
|---|---|---|---|---|
| Cartographic Styles (`src/visualization/map_styles.py`) | unit | Validação do dicionário de estilos de limite | `tests/unit/test_image_exporter.py` | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Map Exporter Engine (`src/visualization/map_exporter.py`) | unit | Renderização de raster e vetor com `bg_bairro_gdf` | `tests/unit/test_image_exporter.py` | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Pipeline Orchestrator (`main.py`) | integration | Repasse do vetor de bairro nas etapas | `tests/integration/` | `.venv/bin/pytest tests/integration/` |

## Gate Check Commands

| Gate Level | When to Use | Command |
|---|---|---|
| Quick | Tarefas de estilo e exportação | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Full | Tarefas de integração de mapas | `.venv/bin/pytest tests/unit/` |
| Build | Conclusão da feature | `.venv/bin/pytest tests/` |

---

## Execution Plan

### Phase 1: Estilização e Suporte no Renderizador
Definição de estilos visuais e suporte a `bg_bairro_gdf` nas funções de plotagem.
```
T1 → T2
```

### Phase 2: Integração nas Etapas e Pipeline
Repasse do vetor de limites do bairro em `export_all_pipeline_stage_maps` e `main.py`.
```
T3 → T4
```

### Phase 3: Validação e Testes
Verificação de geração de pranchas completas e aprovação na suíte de testes.
```
T5
```

---

## Task Breakdown

### T1: [Definir Estilos de Limite do Bairro em map_styles.py]
**What**: Adicionar configuração de estilo `bairro_boundary` em `VECTOR_STYLES` (`map_styles.py`).
**Where**: `src/visualization/map_styles.py`
**Depends on**: None
**Requirement**: BGD-03
**Done when**:
- [x] `VECTOR_STYLES["bairro_boundary"]` definido com cor, espessura, tracejado e zorder apropriados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): adicionar estilo cartografico para limite do bairro`

---

### T2: [Suportar bg_bairro_gdf em export_raster_to_image e export_vector_gdf_to_image]
**What**: Implementar renderização opcional de polígono de bairro em `plotar_raster` e `plotar_vetores` com inclusão na legenda.
**Where**: `src/visualization/map_exporter.py`
**Depends on**: T1
**Requirement**: BGD-02, BGD-04, BGD-05
**Done when**:
- [x] `export_raster_to_image` aceita e plota `bg_bairro_gdf`.
- [x] `export_vector_gdf_to_image` aceita e plota `bg_bairro_gdf`.
- [x] Legenda cartográfica inclui "Limite do Bairro".
- [x] Trata graciosamente caso `bg_bairro_gdf` seja None ou vazio.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): suportar camada de fundo do bairro na renderizacao de mapas`

---

### T3: [Propagar bairro_gdf em export_all_pipeline_stage_maps]
**What**: Carregar `bairro_gpkg` e repassar para todas as pranchas das etapas 1, 2, 3, 4 e 5.
**Where**: `src/visualization/map_exporter.py`
**Depends on**: T2
**Requirement**: BGD-01, BGD-02
**Done when**:
- [x] `export_all_pipeline_stage_maps` recebe e carrega `bairro_gpkg_path`.
- [x] Todas as chamadas de Etapa 1 a 5 recebem `bg_bairro_gdf=bairro_gdf`.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): propagar limite do bairro para todas as etapas do pipeline`

---

### T4: [Conectar paths['bairro_gpkg'] no run_pipeline em main.py]
**What**: Passar `paths["bairro_gpkg"]` na chamada de `export_all_pipeline_stage_maps`.
**Where**: `main.py`
**Depends on**: T3
**Requirement**: BGD-01
**Done when**:
- [x] `main.py` conecta `paths["bairro_gpkg"]` ao exportador de mapas.
- [x] Parâmetros da execução registram o uso da camada de fundo de bairro.
**Tests**: integration
**Gate**: full
**Commit**: `feat(pipeline): conectar vetor de bairro como fundo nos mapas das etapas`

---

### T5: [Atualizar Testes Unitários de Exportação de Imagem]
**What**: Adicionar teste unitário validando que mapas são gerados com `bg_bairro_gdf` e verificar suíte completa.
**Where**: `tests/unit/test_image_exporter.py`
**Depends on**: T4
**Requirement**: BGD-01 a BGD-05
**Done when**:
- [x] Teste unitário verifica inclusão do polígono de bairro no mapa.
- [x] Suíte completa do pytest passa sem regressões.
**Tests**: unit
**Gate**: build
**Commit**: `test(cartography): validar exportacao de mapas com camada de fundo do bairro`

---

## Task Granularity Check

| Task | Scope | Status |
|---|---|---|
| T1 | 1 arquivo (`src/visualization/map_styles.py`) | ✅ Granular |
| T2 | 1 arquivo (`src/visualization/map_exporter.py`) | ✅ Granular |
| T3 | 1 arquivo (`src/visualization/map_exporter.py`) | ✅ Granular |
| T4 | 1 arquivo (`main.py`) | ✅ Granular |
| T5 | 1 arquivo de testes (`tests/unit/test_image_exporter.py`) | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
|---|---|---|---|
| T1 | None | Início Fase 1 | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | Fase 1 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |

## Test Co-location Validation

| Task | Code Layer | Matrix Requires | Task Says | Status |
|---|---|---|---|---|
| T1 | Styles | unit | unit | ✅ OK |
| T2 | Exporter | unit | unit | ✅ OK |
| T3 | Exporter | unit | unit | ✅ OK |
| T4 | Pipeline | integration | integration | ✅ OK |
| T5 | Tests | unit | unit | ✅ OK |
