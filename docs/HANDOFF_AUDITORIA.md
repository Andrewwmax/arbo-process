# Handoff — Auditoria do arbo-process: decisões antes da implementação

Para um agente (ou pessoa) retomar a execução sem o histórico da conversa. Progresso em [CHECKLIST_AUDITORIA.md](CHECKLIST_AUDITORIA.md). Memória persistente: ai-memory (`decisions/arbo-process-auditoria-*`, `notes/arbo-process-backlog-constantes-env.md`).

## Estado
- Auditoria concluída (4 tópicos, somente leitura). Nenhum código foi alterado ainda.
- Relatórios (artefatos da conversa de auditoria, em `~/.gemini/antigravity/brain/437090cf-7f1c-46c4-8c6f-b0831cccb5bc/`): `topico1_codigo_morto.md`, `topico2_qualidade_geoespacial.md`, `topico3_arquitetura.md`, `topico4_manutenibilidade.md`.
- Baseline: 137 testes passando (~2 min), cobertura 74% (`main.py` 19%, `spatial_metric.py` 63%). `pytest-cov` e `vulture` foram instalados no `.venv`.
- Ainda falta o Relatório Técnico final consolidado (visão geral, notas, plano em 3 fases). Notas preliminares: arquitetura 5/10, manutenibilidade 6/10.

## Regras de execução definidas pelo usuário
1. Branch dedicada para todas as mudanças (`refactor/auditoria-v2`), nunca direto em `dev-arbo`.
2. **Um commit por alteração definida**, com mensagem que cite o ID do achado.
3. Atualizar o checklist (`[x]` + hash) a cada conclusão.
4. Tag `v1.0` do estado atual **antes** de qualquer alteração, com o **mesmo nome** em `arbo-process` e `raw-monograph-arbo-process` (`01_Documentos_Trabalho/01_Template_ABNT`). Ao final, tag `v2.0` ("delivery") nos dois.
5. Tag específica adicional para a correção das tabelas de colisão (C4) no repositório do texto.
6. Versões antigas e novas de funções otimizadas **convivem**: manter a antiga, criar a nova com sufixo `_optimized` e chamar a nova. O usuário vai comparar em testes. (Grafia no pedido: "optmized"; usar `_optimized` e confirmar se houver dúvida.)
7. Funções só usadas em testes: marcar como **DEPRECIADO**, não remover.
8. Constantes novas vão para `config.py` + `.env` + `.env.example`, **com comentário do significado de cada uso** no código.
9. Log sempre presente nas falhas e descartes.
10. Alterações de C3 são **só de código, sem alterar a metodologia/texto**.
11. `--from-stage`/`--resume-run` só entram se forem opcionais e o fluxo normal continuar ponta a ponta. Caso contrário, não adicionar.
12. O motor de espécies é um experimento extra: não reabrir valores de DAP, bifurcação e fruto.
13. Escopo restrito ao `arbo-process`.

## Decisões por tópico (resumo; detalhes nos relatórios)

### Tópico 1 — Código morto
- Manter `run_indices.py` e `extrair_estatisticas_execucoes.py` (CLIs de desenvolvimento).
- Manter `OUTPUT_SUBDIR_*` e `IDEAL_SIDEWALK_WIDTH` (abstrações de escrita). `schema_validator` será **integrado**, não depreciado. `gdal` sai do `pyproject.toml`.
- Falsos positivos do vulture a manter: classes `*Index` (registro por decorator), `_A` (matplotlib), `process_vegetation_index_tif_file` e `export_masked_vegetation_tif` (aliases).

### Tópico 2 — Qualidade geoespacial
- C1 distância real ponto-geometria (confirmado: erro de até +18 m, ME_p 100 em vez de 80). C2 guarda de CRS métrico. A1/A2 exceções específicas e log. M1–M3 vetorização com `_optimized`. M4/M5 `load_infrastructure` com leitura única (risco aceito, só em branch).
- B4 ignorar. B5: ME_p = 0 se `L_c < MIN_SIDEWALK_WIDTH`, unificando as 3 constantes de 1,5 m. B6: tipar **tudo**. B3: número com aplicação clara vira constante nomeada no env.
- Inventário numérico: ver `topico2_qualidade_geoespacial.md`. Mantêm-se no código: 100.0, 1000.0, 10000.0, 0.5 (centro do pixel), fatores das fórmulas SAVI/OSAVI/MSAVI, 1e-6.

### Tópico 3 — Arquitetura
- C3: calcular `d_tubulacao`/`d_bueiro` e definir "fiação presente" por raio (constante no env). Hoje as regras 2, 3 e 8 do motor são inertes no pipeline real.
- A4 orquestrador testável; A5 retomada opcional; A6 `ArtifactStore`; M6 `RunContext`; M7 colunas + validação; M8 mapas via store; M9 teste ponta a ponta sintético (raster 20×20, 1 calçada, 1 poste, 1 fio); B9–B12.
- B11: semente fixa em `map_scale.py:286`, via constante no env.

### Tópico 4 — Manutenibilidade
- **C4 (crítico):** `consolidar_estatisticas_latex.py:336-343` soma `colisao_*` (1 = livre, 0 = colisão). Corrigir para `== 0`, incluir gás e bueiro na Tabela 4, regenerar as tabelas, aplicar no texto com tag específica. Teste sintético: 3 colisões reais → `sum()` = 7.
- A7 falha de leitura → `[PENDENTE]`; A8 registro declarativo de camadas; M10 funil de descarte (log + CSV); M11 teste de deriva do env, `ARBO_LOG_LEVEL` no config com padrão `INFO`; M13 `pytest.skip`.
- B13 `print` → logger; B14 só `parametros_execucao.txt`; B15 documentação; B16 remover `--max-index-treshold`.

## Armadilhas conhecidas
- Aviso `DeprecationWarning` do NumPy 2.5 vem de dentro do `rasterio` (`src.read`), não do projeto.
- `get_output_dir()` cria pastas ao ser chamado. `get_app_logger()` não é singleton (um `LoggerManager` por módulo, 24 módulos).
- Cálculo de colisões e pastas de saída são consumidos por `consolidar_estatisticas_latex.py` via nomes de pasta literais (`02_Metrica_Espacial`, `03_Matriz_Decisao`). Mudar o store exige atualizar a consolidação.
- `.env` está no `.gitignore`; só `.env.example` é versionado.
- `AGENTS.md` do projeto: usar `[PENDENTE]` para lacunas, nunca inventar valores.

## Skills sugeridas
`tdd` (commits atômicos com teste primeiro), `python-testing-patterns`, `geomaster` (STRtree, CRS), `python-patterns`, `logging-master`, `env-master` (padronização de env), `diagnose`, `improve-codebase-architecture` (Fase 3).

## Estado dos repositórios na preparação
- `arbo-process` (`dev-arbo`, remoto `Andrewwmax/arbo-process`): sem tags; `README.md` com 16 linhas não commitadas.
- `raw-monograph-arbo-process` (`main`): sem tags; `Monografia.pdf` e `PreTextuais/Agradecimento.tex` modificados e não commitados.
- Pendência P0.1: decidir se essas mudanças entram no commit antes da tag `v1.0`.
