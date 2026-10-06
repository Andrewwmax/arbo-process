# Feature Specification: Fundo dos Limites do Bairro nos Mapas das Etapas

**Branch:** `feat/background-limite-bairro-mapas`  
**Referência:** `src/visualization/map_exporter.py`, `src/visualization/map_styles.py`  
**Status:** In Design  

---

## 1. Problem Statement

Atualmente, os mapas das etapas do pipeline (Etapa 1: Cobertura de Referência, Etapa 2: Pixels Vagos e Máscara, Etapa 3: Métrica Espacial, Etapa 4: Matriz de Decisão e Etapa 5: Seleção de Espécies) plotam os elementos temáticos (calçadas, centroides, buffers de exclusão e rasters) sem a camada vetorial de delimitação territorial do bairro ao fundo.

A ausência do contorno perimétrico do bairro dificulta a compreensão cartográfica imediata do recorte espacial e da área de abrangência do estudo pelos leitores de artigos, comitês técnicos e órgãos municipais. É necessário incorporar a camada vetorial `bairro_real.gpkg` como fundo cartográfico em todas as pranchas das etapas.

---

## 2. Goals

- [ ] Incorporar o vetor de limites do bairro (`bairro_gpkg` / `bairro_real.gpkg`) como plano de fundo (`bg_bairro_gdf`) em todas as etapas do pipeline (Etapas 1, 2, 3, 4 e 5).
- [ ] Aplicar estilo cartográfico neutro, discreto e elegante (contorno nítido, preenchimento sutil ou transparente, `zorder` apropriado) para não ofuscar calçadas e covas.
- [ ] Incluir a legenda do "Limite do Bairro" nas pranchas cartográficas geradas.
- [ ] Garantir resiliência caso o vetor de bairro não esteja disponível para determinada área (fallback gracioso).

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Vetores externos de cidades vizinhas ou estado | O escopo do mapa focaliza a escala do bairro; minimapas de contexto regional já cobrem a escala estadual. |
| Alteração na lógica dos buffers de exclusão | O vetor de bairro é apenas um elemento visual de fundo cartográfico. |

---

## 4. Assumptions & Open Questions

| Decisão / Premissa | Padrão Adotado | Racional | Confirmado? |
|---|---|---|---|
| Estilo visual do limite do bairro | Borda sólida/tracejada cinza-escura (`#333333` ou `#555555`), `lw=1.2`, preenchimento `None` ou `#f8f9fa` suave com `alpha=0.3`. | Garante alto contraste sem competir com a paleta de aptidão ME_p e espécies. | Sim |
| CRS do vetor de limite | `EPSG:31984` (SIRGAS 2000 / UTM 24S) | Padrão de todo o projeto; `to_crs(DEFAULT_CRS)` aplicado automaticamente. | Sim |
| Z-order de renderização | Abaixo dos centroides e calçadas, acima do raster base | Evita que o polígono cubra os pontos de plantio. | Sim |

---

## 5. User Stories

### P1: Renderização dos Limites do Bairro como Fundo Cartográfico nas Etapas 1 a 5 ⭐ MVP

**User Story**: Como usuário/pesquisador visualizando os mapas gerados, quero ver o polígono de limite do bairro ao fundo das pranchas para contextualizar espacialmente as áreas de plantio e calçadas dentro do território oficial.

**Acceptance Criteria (EARS)**:
1. The system SHALL receive the neighborhood boundary GeoDataFrame (`bairro_gdf`) in `export_all_pipeline_stage_maps`.
2. WHEN generating map images for Stage 1, Stage 2 (pixels vagos e mascarado), Stage 3, Stage 4 and Stage 5, the system SHALL plot the neighborhood boundary polygon with background z-order.
3. The system SHALL style the boundary with a clean outline (`color="#444444"`, `linewidth=1.2`, `fill=False` ou preenchimento translúcido sutil) so as not to obscure foreground vectors.
4. The system SHALL include "Limite do Bairro" in the map legend elements.
5. IF `bairro_gpkg` is not found or empty, THEN the system SHALL skip boundary plotting gracefully without throwing exceptions.

---

## 6. Requirement Traceability

| Requirement ID | Story | Componente | Status |
|---|---|---|---|
| BGD-01 | P1 | Pipeline & Orchestrator (`main.py` repassa `bairro_gpkg`) | Pending |
| BGD-02 | P1 | Exportador de Mapas (`map_exporter.py` recebe `bairro_gdf`) | Pending |
| BGD-03 | P1 | Estilos Cartográficos (`map_styles.py` define `bairro_boundary`) | Pending |
| BGD-04 | P1 | Legendas das Pranchas (`plotar_vetores` e legendas com item Bairro) | Pending |
| BGD-05 | P1 | Fallback e Resiliência (tolerância a `bairro_gdf=None`) | Pending |

---

## 7. Success Criteria

- [ ] Todas as 7 pranchas cartográficas geradas em `Outputs/<run>/05_Imagens_Artefatos/` exibem o contorno do bairro.
- [ ] A legenda cartográfica inclui "Limite do Bairro".
- [ ] 100% dos testes unitários do visualizador aprovados.
