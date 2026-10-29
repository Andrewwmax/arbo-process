# Checklist Geral — Implementação da Auditoria arbo-process (v1.0 → v2.0)

Regras: 1 commit por item (Conventional Commits, `Refs: <ID>`), suíte de testes verde antes de cada commit, marcar `[x]` ao concluir (com hash do commit). Detalhes e decisões: [HANDOFF_AUDITORIA.md](HANDOFF_AUDITORIA.md).

Branch de trabalho: `refactor/auditoria-v2` (criada a partir de `dev-arbo`). Baseline: 137 testes passando, cobertura 74%.

## Fase 0 — Preparação
- [x] P0.1 Mudanças pendentes commitadas (arbo-process da4aa86; monografia fbe21cb)
- [x] P0.2 Tag `v1.0` criada nos dois repositórios (local; push pendente)
- [x] P0.3 Branch `refactor/auditoria-v2` criada
- [x] P0.4 Checklist e handoff commitados

## Fase 1 — Quick wins (limpeza)
- [x] 1.01 (68af9c8) Remover `gdal==3.4.1` e unificar o grupo `dev` no `pyproject.toml` (tópico 1)
- [x] 1.02 (fff4b8f) Remover imports inúteis (`ruff --fix`, F401) em todo o projeto (tópico 1)
- [x] 1.03 (91b8cae) Remover código comentado (`the_logger.py`, `process_raw_bands_to_indice.py`, `carto_elements.py`) (tópico 1)
- [x] 1.04 (8c34cc7) Remover a definição vazia duplicada de `preencher_documento_latex` (l.971) (tópico 1)
- [x] 1.05 (ccba339) Remover `MUNICIPALITY_SLUGS`, `SIMPLIFY_TOLERANCE` não usado, variáveis mortas (`bairro_bounds_utm`, `im`) (tópico 1)
- [x] 1.06 (5c6308f) Marcar como DEPRECIADO (`warnings.warn` + docstring) as funções só usadas em testes (tópico 1)
- [x] 1.07 (85ee386) Remover fallback `unary_union` obsoleto em `width_analysis/geometry.py` (tópico 1)
- [x] 1.08 (6685bf8) Padronizar imports em `src.` e remover fallback `try/except ImportError` em `main.py` (B9)
- [x] 1.09 (65855cb) Mover `import cKDTree` para o topo de `candidate_mask.py` (B1)
- [x] 1.10 (95e346d) `Optional[str]` em `output_dir` de `spatial_metric.py` (B7)
- [x] 1.11 (9e96a5d) `except Exception: pass` → `OSError` + log em `buffers_exclusion.py` (B8)
- [x] 1.12 (e5038e1) Manter só `parametros_execucao.txt`; remover `run_parameters.txt` (B14)
- [x] 1.13 (1e50a58) Remover alias CLI com erro `--max-index-treshold` (B16)
- [x] 1.14 (7e5d6db) Substituir `print()` por `logger` em `consolidar_estatisticas_latex.py` e `extrair_estatisticas_execucoes.py` (B13)
- [x] 1.15 (18bbb6b) Atualizar documentação (AGENTS.md: 86→137 testes; ARCHITECTURE.md) (B15)

## Fase 2 — Constantes, CRS, correções científicas e performance
- [x] 2.01 (e9e72bd) Unificar as 3 constantes de 1,5 m de calçada (`MIN_SIDEWALK_WIDTH` como oficial) sem mudar valores (B5)
- [x] 2.02 (78d00a5) `calculate_spatial_metric_value` retorna 0 se `l_c < MIN_SIDEWALK_WIDTH` + teste (B5)
- [x] 2.03 (80ec16a) Constantes novas no `config.py`/`.env`/`.env.example` com comentário de uso: `MAX_SEARCH_DISTANCE_M`, `NDVI_DENSE_CANOPY_THRESHOLD`, `DIST_MIN_TUBULACAO_RAIZ_M`, `MIN_POLYGON_AREA_M2`, `MIN_HOLE_AREA_M2`, sentinelas, percentis, semente (B2, B3, backlog tópico 2)
- [x] 2.04 (a705b77) Trocar literais por constantes já existentes (9 casos: `EXTRA_*`, `LIMIAR_MIN_FIACAO`, `BUFFER_BUEIRO_M`, bandas) e verificar que `main.py` repassa `EXTRA_*` a `width_analysis`
- [x] 2.05 (117345e) `ARBO_LOG_LEVEL` para o `config.py`, padrão `INFO` (M11, B17)
- [x] 2.06 (b033780) Teste automático de deriva `config.py` × `.env.example`; completar chaves ausentes (M11)
- [x] 2.07 (19f58aa) Integrar `schema_validator`: guarda de CRS métrico + `sanitize_geometries` + `validate_required_columns` (C2, A2)
- [x] 2.08 (612ecf5) Distância real ponto-geometria: `compute_nearest_distance_optimized` (STRtree), antiga mantida, nova chamada (C1)
- [x] 2.09 (86cb5d8) ME_p vetorizada: `calculate_spatial_metric_optimized` + `normalize_linear` vetorizado, escalar mantida (M2)
- [x] 2.10 (9aa570b) Extração de centroides vetorizada: `extract_vacant_centroids_optimized`, antiga mantida (M1)
- [x] 2.11 (d4f210e) Sentinelas `9999.0`/`99.0` → `np.inf`/`NaN` com tratamento explícito e log de descartes por largura (M3)
- [x] 2.12 (c039e13) Tratamento de erros de leitura de camadas: exceções específicas, log, registro das camadas usadas (A1)
- [x] 2.13 (ed0533f) Recorte raster: falha explícita ou fallback com warning e causa (A2)
- [x] 2.14 (8d219a7) Semente fixa para amostragem em `map_scale.py` (B11)
- [x] 2.15 (c833598) `d_tubulacao`/`d_bueiro` e "fiação presente" por raio calculados e passados ao motor (C3), sem alterar a metodologia
- [x] 2.16 (ff0f994) Funil de descarte: log + `funil_<slug>.csv` (M10)
- [x] 2.17 (b40f0a4) **C4** Corrigir contagem de colisões (`== 0`), adicionar `colisao_gas`/`colisao_bueiro` na Tabela 4 + teste de regressão
- [x] 2.18 (f6f07c4) Consolidação: falhas de leitura → warning + `[PENDENTE]` na tabela (A7)
- [x] 2.19 (96baf34) Tipagem completa (zero omissões ANN, remover `Any` genérico) em lotes por pacote (B6)
- [x] 2.20 (6567bc3) Comentários de significado de cada constante nos trechos de uso (A3 / tópico 2)

## Fase 3 — Arquitetura
- [x] 3.01 (2b0713e) `columns.py` (nomes de colunas) + validação de entrada por estágio (M7)
- [x] 3.02 (dc517ae) `src/io/artifact_store.py` com `OUTPUT_SUBDIR_*`; `save_*` passam a usá-lo (A6)
- [x] 3.03 (67a3dcd) `map_exporter` resolve caminhos pelo store; remover `glob` e fallbacks legados (M8)
- [x] 3.04 (7eb27e4) `RunContext` explícito + `try/finally` no reset; `log_file` via config (M6)
- [x] 3.05 (1fa4ed4) Leitura única das camadas: `load_infrastructure(paths) -> InfraLayers` (M4, M5)
- [x] 3.06 (661bbba) Registro declarativo `InfraLayerSpec` (A8)
- [x] 3.07 (60b116f) Orquestrador: `build_run_context`, `run_stage_*`, `PipelineResult`; `sys.exit` → exceções (A4)
- [x] 3.08 (107318a) `--from-stage` / `--resume-run` opcionais; fluxo normal segue ponta a ponta; `overwrite` na CLI (A5)
- [x] 3.09 (f2fdc0a) Teste ponta a ponta com mini-bairro sintético + comparação original × `_optimized` (M9)
- [x] 3.10 (c73a014) `pytest.skip` quando faltar dado real nos testes de integração (M13)

## Fase 4 — Entrega
- [x] 4.01 Suíte completa verde (198/198 testes) + cobertura medida: 84% (meta: ≥ 74%, sem queda)
- [x] 4.02 (432bde4) Regenerar tabelas LaTeX (após C4) e aplicar no repositório `raw-monograph-arbo-process` (commit `70c79cb`, tag `correcao-tabela4-c4`)
- [ ] 4.03 Merge da branch e tag `v2.0` ("delivery") nos dois repositórios
