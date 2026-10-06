# Feature Specification: Estatísticas e Contagem Linear de Extensão de Calçadas

**Branch:** `feat/estatisticas-extensao-calcadas`  
**Referência:** `src/width_analysis/`, `main.py`  
**Status:** In Design  

---

## 1. Problem Statement

Na preparação da base cartográfica temática, foi adotada a convenção de garantir uma largura mínima de 1 metro na digitalização vetorial, mesmo em locais onde não há calçada física consolidada (vias rurais, acostamentos ou calçadas inexistentes).

Para relatórios urbanísticos, diagnósticos de caminhabilidade e artigos científicos, é imprescindível quantificar com exatidão a malha viária de calçadas, diferenciando:
1. Trechos sem calçada física ($L_c < 1.0\,\text{m}$, desconsiderados da contagem de calçada real);
2. Trechos com calçada real existente ($L_c \ge 1.0\,\text{m}$);
3. Trechos de calçada aptos e acessíveis ($L_c \ge \text{min\_sidewalk\_width}$, padrão $1.5\,\text{m}$).

Essa contagem linear (em metros e quilômetros) e a contagem de feições devem ser consolidadas e reportadas automaticamente ao término de cada execução do pipeline.

---

## 2. Goals

- [ ] Desenvolver um módulo de cálculo estatístico linear e quantitativo de calçadas (`sidewalk_statistics.py`).
- [ ] Aplicar filtro que desconsidere calçadas com largura $< 1.0\,\text{m}$ da contagem de calçadas reais.
- [ ] Contar e quantificar a extensão linear de todas as calçadas com largura $\ge 1.0\,\text{m}$ (calçadas reais existentes).
- [ ] Contar e quantificar a extensão linear de todas as calçadas com largura $\ge \text{min\_sidewalk\_width}$ (padrão $1.5\,\text{m}$, calçadas acessíveis para pedestres e plantio).
- [ ] Apresentar as estatísticas no log de encerramento (`logger.runtime`), gerar artefatos físicos `estatisticas_calcadas.txt` e `estatisticas_calcadas.json` na pasta de execução, e anexar ao arquivo `parametros_execucao.txt`.

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Modificação geométrica do vetor de calçadas de entrada | O vetor de entrada permanece inalterado; as estatísticas são analíticas e não destrutivas. |
| Cálculo de declividade longitudinal ou topografia 3D | A base altimétrica não faz parte do escopo de largura e extensão 2D. |

---

## 4. Assumptions & Open Questions

| Decisão / Premissa | Padrão Adotado | Racional | Confirmado? |
|---|---|---|---|
| Limiar de calçada real inexistente | $L_c < 1.0\,\text{m}$ | Convenção do projeto onde 1m foi adotado para desenhar o vetor mesmo sem calçada. | Sim |
| Limiar de calçada regulamentar | `min_sidewalk_width` (padrão $1.5\,\text{m}$) | NBR 9050 e gabarito mínimo de acessibilidade e plantio. | Sim |
| Cálculo da extensão linear | Comprimento cumulativo dos eixos centrais ponderados por amostragem e feições | Garante precisão métrica sem duplicidades. | Sim |

---

## 5. User Stories

### P1: Cálculo Estatístico Linear e Quantitativo de Calçadas ⭐ MVP

**User Story**: Como planejador urbano ou pesquisador, quero obter o relatório estatístico da extensão linear (metros/km) e contagem de calçadas categorizadas por largura ao final do processamento para quantificar a malha real e acessível do bairro.

**Acceptance Criteria (EARS)**:
1. The system SHALL compute sidewalk linear metrics based on the width analysis results (`pts_gdf` e `centerline_gdf`).
2. The system SHALL provide configurable thresholds loaded via ENV (`ARBO_SIDEWALK_MIN_REAL_WIDTH`, default 1.0; `ARBO_SIDEWALK_MIN_ACCESSIBLE_WIDTH`, default 1.5) and CLI overrides (`--min-real-sidewalk-width`).
3. The system SHALL exclude segments with width $< \text{min\_real\_width}$ (default $1.0\,\text{m}$) from the existing real sidewalk total.
4. The system SHALL calculate the total count and linear distance (m and km) of sidewalks with width $\ge \text{min\_real\_width}$ (calçadas reais existentes).
5. The system SHALL calculate the total count and linear distance (m and km) of sidewalks with width $\ge \text{min\_accessible\_width}$ (calçadas acessíveis / regulamentares, padrão $1.5\,\text{m}$).
6. The system SHALL log a structured summary block at the end of the pipeline run via `logger.runtime`.
7. The system SHALL save `estatisticas_calcadas.txt` and `estatisticas_calcadas.json` in the run output directory, and append the summary to `parametros_execucao.txt`.

---

## 6. Requirement Traceability

| Requirement ID | Story | Componente | Status |
|---|---|---|---|
| STAT-01 | P1 | Módulo de Estatísticas (`src/analysis/sidewalk_statistics.py`) | Pending |
| STAT-02 | P1 | Filtro de exclusão $< 1.0\,\text{m}$ | Pending |
| STAT-03 | P1 | Contagem e extensão linear $\ge 1.0\,\text{m}$ | Pending |
| STAT-04 | P1 | Contagem e extensão linear $\ge \text{min\_sidewalk\_width}$ | Pending |
| STAT-05 | P1 | Exibição no console (`logger.runtime`) | Pending |
| STAT-06 | P1 | Exportação de artefatos (TXT e JSON) | Pending |

---

## 7. Success Criteria

- [ ] Execução em Linhares ou Colatina exibe tabela com km total, km $<1.0$m, km $\ge 1.0$m e km $\ge 1.5$m.
- [ ] Artefatos `estatisticas_calcadas.txt` e `estatisticas_calcadas.json` gerados na pasta `Outputs/<run>/`.
- [ ] Testes unitários com validação matemática de somatórios aprovados.
