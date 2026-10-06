# Tasks: Classificador Multicritério de Espécies Arbóreas e Listagem Completa de Opções (Etapa 5)

## Execution Protocol (MANDATORY)

Implement these tasks with the `tlc-spec-driven` skill. Follow its Execute flow and Critical Rules.
- One atomic commit per task.
- Test gate must pass before task completion.

---

**Design**: `.specs/features/05-classificador-multicriterio-especies/design.md`  
**Status**: In Design  

---

## Test Coverage Matrix

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
|---|---|---|---|---|
| Attribute Parser (`src/species_selection/botanical_engine.py`) | unit | Conversão segura de DAP, altura, bifurcação e frutos | `tests/unit/test_botanical_engine.py` | `.venv/bin/pytest tests/unit/test_botanical_engine.py` |
| Multi-Criteria Classifier (`src/species_selection/`) | unit | 1:1 com as 8 regras botânicas de exclusão | `tests/unit/test_botanical_engine.py` | `.venv/bin/pytest tests/unit/test_botanical_engine.py` |
| Top-5 Ranker & Exporter (`src/species_selection/`) | unit | Validação das colunas opcao_1 a 5, qtd e lista | `tests/unit/test_botanical_engine.py` | `.venv/bin/pytest tests/unit/test_botanical_engine.py` |
| Cartography Exporter (`src/visualization/map_exporter.py`) | unit | Top 5 espécies no mapa + Outras espécies | `tests/unit/test_image_exporter.py` | `.venv/bin/pytest tests/unit/test_image_exporter.py` |
| Pipeline Integration (`main.py`) | integration | Execução ponta a ponta gerando GPKG/CSV enriquecidos | `tests/unit/` | `.venv/bin/pytest tests/unit/` |

## Gate Check Commands

| Gate Level | When to Use | Command |
|---|---|---|
| Quick | Tarefas unitárias do motor botânico | `.venv/bin/pytest tests/unit/test_botanical_engine.py` |
| Full | Após integração cartográfica | `.venv/bin/pytest tests/unit/` |
| Build | Conclusão da feature | `.venv/bin/pytest tests/` |

---

## Execution Plan

### Phase 1: Parsing e Classificador Multicritério
Normalização de atributos botânicos e implementação das 8 regras de compatibilidade.
```
T1 → T2
```

### Phase 2: Ranqueamento e Extração de Opções
Geração da lista completa de espécies aptas e colunas `especie_opcao_1` a `especie_opcao_5`.
```
T3
```

### Phase 3: Cartografia e Artefatos Enriquecidos
Atualização da exportação de GPKG/CSV e da prancha da Etapa 5 com agregação Top 5.
```
T4
```

### Phase 4: Validação Integrada e Testes
Testes unitários rigorosos e validação em Linhares Shell.
```
T5
```

---

## Task Breakdown

### T1: [Implementar Parser Robusto de Atributos Botânicos]
**What**: Desenvolver funções de parsing e higienização para diâmetros (DAP), comprimentos de frutos, alturas e bifurcações da base CSV.
**Where**: `src/species_selection/botanical_engine.py`
**Depends on**: None
**Requirement**: SPEC-01
**Done when**:
- [ ] Strings com faixas numéricas (ex: "18 a 43", "5 a 7") e valores nulos são convertidos de forma determinística em floats utilizáveis.
- [ ] Testes unitários cobrem parsing com edge cases.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(botanical): implementar parser robusto de atributos biometricos da base de especies`

---

### T2: [Implementar Motor do Classificador Multicritério de Espécies]
**What**: Desenvolver função `classify_compliant_species_for_site` avaliando as 8 regras (copa, fiação, raízes, DAP, bifurcação, espinhos, toxicidade, bueiros).
**Where**: `src/species_selection/botanical_engine.py`
**Depends on**: T1
**Requirement**: SPEC-01, SPEC-02
**Done when**:
- [ ] Cada regra filtra as espécies incompatíveis com base nos parâmetros do ponto.
- [ ] Retorna DataFrame contendo todas as espécies aceitas para a cova.
- [ ] Testes unitários validam exclusão de espécies com espinhos, raízes superficiais perto de canos, e copas excessivas.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(botanical): implementar regras multicriterio do classificador botanico`

---

### T3: [Adicionar Listagem Completa de Aptas e Ranqueamento Top-5]
**What**: Calcular `qtd_especies_aptas`, `lista_especies_aptas` e as colunas `especie_opcao_1` a `especie_opcao_5` no GeoDataFrame.
**Where**: `src/species_selection/botanical_engine.py`
**Depends on**: T2
**Requirement**: SPEC-02, SPEC-03
**Done when**:
- [ ] Cada centroide viável recebe atributos com quantidade de espécies aptas e nomes completos.
- [ ] Top 5 espécies ranqueadas preenchem as colunas individuais `especie_opcao_1` a `5`.
- [ ] Testes unitários aprovados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(botanical): incluir listagem completa de aptas e colunas top 5 opcoes`

---

### T4: [Atualizar Prancha da Etapa 5 com Top 5 Espécies + Outras e GPKG/CSV]
**What**: Adaptar `save_species_selection_artifact` e `map_exporter.py` para mapear as 5 espécies mais recomendadas e agrupar as demais na legenda.
**Where**: `src/species_selection/botanical_engine.py`, `src/visualization/map_exporter.py`
**Depends on**: T3
**Requirement**: SPEC-04, SPEC-05
**Done when**:
- [ ] GeoPackage e CSV contêm todas as colunas de opções enriquecidas.
- [ ] Prancha A4 da Etapa 5 renderiza as 5 espécies principais com cores fixas e agrega as restantes sob "Outras espécies nativas recomendadas".
- [ ] Testes unitários cartográficos aprovados.
**Tests**: unit
**Gate**: quick
**Commit**: `feat(cartography): renderizar top 5 especies recomendadas e enriquecer artefatos`

---

### T5: [Integrar no Pipeline e Validar Testes Ponta a Ponta]
**What**: Conectar no pipeline principal em `main.py`, rodar a suíte completa de testes e validar em Linhares Shell.
**Where**: `main.py`, `tests/unit/test_botanical_engine.py`
**Depends on**: T4
**Requirement**: SPEC-01 a SPEC-06
**Done when**:
- [ ] Execução real em Linhares gera CSV e GPKG com as listas de espécies aptas e top 5 opções.
- [ ] Toda a suíte do pytest aprovada sem quebras.
**Tests**: integration
**Gate**: build
**Commit**: `test(botanical): validar fluxo completo do classificador multicriterio de especies`

---

## Task Granularity Check

| Task | Scope | Status |
|---|---|---|
| T1 | 1 módulo (`botanical_engine.py`) | ✅ Granular |
| T2 | 1 módulo (`botanical_engine.py`) | ✅ Granular |
| T3 | 1 módulo (`botanical_engine.py`) | ✅ Granular |
| T4 | 2 arquivos (`botanical_engine.py`, `map_exporter.py`) | ✅ Granular |
| T5 | Pipeline e testes unitários | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
|---|---|---|---|
| T1 | None | Início Fase 1 | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | Fase 1 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
