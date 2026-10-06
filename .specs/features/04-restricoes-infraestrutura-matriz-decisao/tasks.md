# Tasks: Plotagem Completa de Restrições e Infraestrutura na Matriz de Decisão (Etapa 4)

## Execution Protocol (MANDATORY)

Implement these tasks with the `tlc-spec-driven` skill. Follow its Execute flow and Critical Rules.
- One atomic commit per task.
- Test gate must pass before task completion.

---

**Design**: `.specs/features/04-restricoes-infraestrutura-matriz-decisao/design.md`  
**Status**: In Design  

---

## Test Coverage Matrix

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
|---|---|---|---|---|
| Config & Resolution (`src/config.py`, `main.py`) | unit | Resolução correta de `gas_gpkg` e buffer 3.0m | `tests/unit/test_subfolder_resolution.py` | `.venv/bin/pytest tests/unit/test_subfolder_resolution.py` |
| Decision Matrix Engine (`src/decision_matrix/`) | unit | Buffers de gás, operadores C_i e camadas no GPKG | `tests/unit/test_decision_matrix.py` | `.venv/bin/pytest tests/unit/test_decision_matrix.py` |
| Cartographic Styles (`src/visualization/map_styles.py`) | unit | Dicionário de estilos e cores fixas da infra | `tests/unit/test_image_exporter.py` | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Map Exporter Engine (`src/visualization/map_exporter.py`) | unit | Renderização de prancha da Etapa 4 com multicamadas | `tests/unit/test_image_exporter.py` | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Pipeline Integration (`main.py`) | integration | Validação ponta a ponta gerando mapa com restrições | `tests/unit/` | `.venv/bin/pytest tests/unit/` |

## Gate Check Commands

| Gate Level | When to Use | Command |
|---|---|---|
| Quick | Tarefas unitárias de buffer e estilo | `.venv/bin/pytest tests/unit/test_decision_matrix.py tests/unit/test_image_exporter.py` |
| Full | Após integração cartográfica | `.venv/bin/pytest tests/unit/` |
| Build | Conclusão da feature | `.venv/bin/pytest tests/` |

---

## Execution Plan

### Phase 1: Configuração e Camada de Gás
Adicionar variáveis de gás e suporte a `BUFFER_GAS_M=3.0` em config e resolução de caminhos.
```
T1
```

### Phase 2: Engine de Buffers e Persistência GPKG
Geração de buffer de gás, operadores binários de colisão e salvamento das camadas físicas e de buffer no GPKG.
```
T2
```

### Phase 3: Estilização Cartográfica Fixa
Definição de cores e estilos consistentes para redes físicas e buffers translúcidos.
```
T3
```

### Phase 4: Renderizador Multicamada e Legenda
Plotagem de todas as restrições na prancha A4 da Etapa 4 com legenda temática por blocos.
```
T4
```

### Phase 5: Integração no Pipeline e Verificação
Acoplamento no `main.py`, testes unitários e validação com dados reais de Linhares.
```
T5
```

---

## Task Breakdown

### T1: [Configuração da Camada de Gás Subterrâneo e Buffer 3.0m]
**What**: Adicionar variáveis `BUFFER_GAS_M = 3.0` e `KEYWORDS_GAS` no `src/config.py`, `.env.example` e resolução no `main.py`.
**Where**: `src/config.py`, `.env.example`, `main.py`
**Depends on**: None
**Requirement**: INFRA-01
**Done when**:
- [x] `BUFFER_GAS_M = 3.0` e `KEYWORDS_GAS` disponíveis em `src/config.py`.
- [x] `resolve_municipality_data_paths` localiza `Linhares - Subterraneo Gas.gpkg`.
- [x] Testes unitários de resolução aprovados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(config): adicionar suporte a camada de gas subterraneo com buffer de 3.0m`

---

### T2: [Atualizar Engine de Buffers e Persistência no GPKG da Etapa 4]
**What**: Suportar buffer de gás, aplicar $C_{\text{gas}}$ e persistir camadas físicas e poligonais no GPKG da Matriz de Decisão.
**Where**: `src/decision_matrix/buffers_exclusion.py`
**Depends on**: T1
**Requirement**: INFRA-01, INFRA-02
**Done when**:
- [x] Buffer de gás ($3,0\text{m}$) incluído em `apply_decision_matrix_exclusions`.
- [x] `save_decision_matrix_artifact` grava camadas de buffers individuais e feições físicas.
- [x] Testes unitários validam colisão com tubulações de gás.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(decision_matrix): incluir buffer de gas e persistencia de camadas fisicas no gpkg`

---

### T3: [Definir Paleta de Cores Fixas e Estilos de Infraestrutura]
**What**: Adicionar configurações e estilos canônicos em `src/visualization/map_styles.py`.
**Where**: `src/visualization/map_styles.py`
**Depends on**: None
**Requirement**: INFRA-03
**Done when**:
- [x] Cores fixas definidas para postes (`#333333`), BT (`#E65100`), MT (`#B71C1C`), água (`#1976D2`), esgoto (`#5D4037`), gás (`#8E24AA`), bueiros (`#0097A7`) e centroides aptos/inaptos.
- [x] Estilos de buffers definidos com $\alpha = 0.25$.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): padronizar cores fixas e estilos de infraestrutura e buffers`

---

### T4: [Implementar Renderização Multicamada da Etapa 4 e Legenda por Blocos]
**What**: Criar função de plotagem com empilhamento correto de $z$-order e legenda agrupada omitindo camadas ausentes.
**Where**: `src/visualization/map_exporter.py`
**Depends on**: T2, T3
**Requirement**: INFRA-04, INFRA-05, INFRA-06
**Done when**:
- [ ] Prancha da Etapa 4 desenha linhas físicas e buffers translúcidos sobre o fundo do bairro.
- [ ] Centroides coloridos por aptidão (verde/vermelho).
- [ ] Legenda temática em blocos gerada sem poluição visual.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): renderizar todas as restricoes de infraestrutura no mapa da etapa 4`

---

### T5: [Integrar no Pipeline Principal e Validar Suíte Completa]
**What**: Acoplar parâmetros em `main.py`, rodar testes unitários e validar geração real de mapa em Linhares.
**Where**: `main.py`, `tests/unit/test_decision_matrix.py`, `tests/unit/test_image_exporter.py`
**Depends on**: T4
**Requirement**: INFRA-01 a INFRA-06
**Done when**:
- [ ] Pipeline roda com sucesso gerando prancha da Etapa 4 completa.
- [ ] 100% da suíte do pytest aprovada.
**Tests**: integration
**Gate**: build
**Commit**: `test(decision_matrix): validar fluxo completo de matriz de decisao com restricoes de infra`

---

## Task Granularity Check

| Task | Scope | Status |
|---|---|---|
| T1 | 3 arquivos de config/resolução | ✅ Granular |
| T2 | 1 módulo (`buffers_exclusion.py`) | ✅ Granular |
| T3 | 1 arquivo (`map_styles.py`) | ✅ Granular |
| T4 | 1 módulo (`map_exporter.py`) | ✅ Granular |
| T5 | Pipeline e testes unitários | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
|---|---|---|---|
| T1 | None | Início Fase 1 | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | None | Início Fase 3 | ✅ Match |
| T4 | T2, T3 | Fase 2 + 3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
