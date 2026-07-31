# 🛠️ Referência da API e Estrutura de Módulos (`API_REFERENCE.md`)

Este documento fornece a especificação completa de todos os módulos Python em `src/` e a estrutura dos artefatos de saída gerados no diretório `04_Codigo_e_Processamento/02_Outputs_Produtos/`.

---

## 📂 1. Estrutura de Pacotes (`src/`)

### 🔹 `src/config.py` — Configuração Global e Variáveis de Ambiente
- `get_env(key: str, default: T, cast_type: Type[T]) -> T`: Leitura tipo-segura de variáveis de ambiente (`ARBO_*`).
- `validate_weights(w1: float, w2: float, w3: float) -> None`: Validação estrita da soma dos pesos ($\sum w_i = 1.0$).
- `get_output_dir(subfolder: str) -> Path`: Resolução e criação de diretórios de saída em `02_Outputs_Produtos/`.

---

### 🔹 `src/validation/schema_validator.py` — Integridade Cartográfica
- `validate_geodataframe_crs(gdf: gpd.GeoDataFrame, target_crs: str = DEFAULT_CRS) -> gpd.GeoDataFrame`: Garante e reprojeta vetores para SIRGAS 2000 / UTM zone 24S (`EPSG:31984`).
- `sanitize_geometry_topologies(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame`: Corrige topologia vetorial via `make_valid()`.

---

### 🔹 `src/width_analysis/` — Análise Transversal da Largura de Calçadas
- `geometry.py`:
  - `load_all_polygons(gpkg_path: str) -> List[Polygon]`: Carrega todas as feições individuais de calçada do arquivo GeoPackage sem truncamento de bordas.
- `skeleton.py`:
  - `extract_skeleton(polygon: Polygon) -> MultiLineString`: Extrai o eixo central via Voronoi Medial Axis.
  - `simplify_skeleton(skeleton: MultiLineString, tolerance: float) -> LineString`: Simplifica o eixo e remove ramificações espiculadas.
- `sampling.py`:
  - `sample_skeleton_points(skeleton_line: LineString, step: float) -> List[Point]`: Amostra pontos a cada $2.0$m.
  - `compute_normal_line(line: LineString, point: Point, length: float) -> LineString`: Calcula a linha perpendicular à tangente local.
- `measurement.py`:
  - `measure_sidewalk_width(polygon: Polygon, normal_line: LineString) -> float`: Calcula a distância $L_c$ em metros entre as interseções da normal com a calçada.
- `main.py`:
  - `analyze_polygon_width(input_path: str, ...) -> Dict[str, Any]`: Orquestra a análise em todas as calçadas e exporta artefatos vetoriais e CSV.

---

### 🔹 `src/preprocessing/` — Processamento NDVI e Agrupamento
- `candidate_mask.py`:
  - `process_ndvi_candidate_centroids(...) -> gpd.GeoDataFrame`: Filtra pixels vagos ($NDVI < 0.3$) sobre calçadas e associa a largura local $L_c$ via `cKDTree`.
  - `export_masked_ndvi_tif(...) -> str`: Exporta o GeoTIFF mascarado `ndvi_mascarado_<municipio>.tif` mantendo projeção e nodata.
  - `filter_vacant_centroids(...) -> gpd.GeoDataFrame`: Filtra centroides atendendo aos critérios de corte.
- `spatial_clustering.py`:
  - `cluster_vacant_centroids(gdf: gpd.GeoDataFrame, eps_meters: float = 20.0) -> gpd.GeoDataFrame`: Aplica o algoritmo DBSCAN para agrupar pontos em raio de $20.0$m.
  - `consolidate_cluster_representatives(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame`: Seleciona estritamente 1 representante representativo por cluster.

---

### 🔹 `src/analysis/priority_heatmap.py` — Mapa Diagnóstico de Prioridade
- `calculate_exposure_index(ndvi_array: np.ndarray) -> np.ndarray`: Calcula o índice de exposição urbana ($EI = 1.0 - NDVI$).
- `compute_focal_priority_index(...) -> np.ndarray`: Aplica filtro de estatística focal de vizinhança (`scipy.ndimage`) e normaliza $PI \in [0.0, 1.0]$.
- `generate_priority_heatmap_raster(...) -> str`: Gera o raster GeoTIFF `mapa_prioridade_arborizacao_<municipio>.tif`.
- `export_priority_heatmap_vector(...) -> str`: Amostra valores nos centroides e exporta `mapa_prioridade_arborizacao_<municipio>.gpkg`.

---

### 🔹 `src/metrics/spatial_metric.py` — Métrica Espacial ($ME_p$)
- `normalize_linear(value: float, min_val: float, ideal_val: float) -> float`: Normalização linear contínua entre 0.0 e 1.0.
- `compute_nearest_distance(points: np.ndarray, target_gdf: gpd.GeoDataFrame) -> np.ndarray`: Busca de vizinho mais próximo via `cKDTree`.
- `calculate_spatial_metric_value(...) -> float`: Calcula a pontuação final ponderada de $ME_p \in [0, 100]$.

---

### 🔹 `src/decision_matrix/` — Buffers e Motor Botânico
- `buffers_exclusion.py`:
  - `generate_exclusion_buffers(...) -> Dict[str, gpd.GeoDataFrame]`: Gera buffers de exclusão 2D/3D (Poste, Fiação, Tubulações, Bueiros).
  - `apply_decision_matrix_exclusions(...) -> gpd.GeoDataFrame`: Aplica `gpd.sjoin()` e zera $ME_p = 0$ em caso de interseção.
- `botanical_engine.py`:
  - `run_botanical_species_selection(...) -> gpd.GeoDataFrame`: Aplica as 5 regras de decisão botânica e atribui a **Espécie Ideal** nativa regional a cada cova viável.

---

### 🔹 `src/visualization/` — Exportação de Imagens em PNG (300 DPI)
- `map_styles.py`:
  - Centraliza `MAP_RENDER_CONFIG` (DPI 300, tamanhos), `COLOR_PALETTES` (`YlGn`, `YlOrRd`, `viridis`, `tab20`) e `VECTOR_STYLES`.
- `map_exporter.py`:
  - `export_vector_gdf_to_image(...) -> str`: Renderiza GeoDataFrames em PNG com suporte a anotação de parâmetros na parte inferior.
  - `export_raster_to_image(...) -> str`: Renderiza rasters GeoTIFF em PNG.
  - `export_all_pipeline_stage_maps(...) -> Dict[str, str]`: Orquestra a geração dos 6 mapas em imagem da pipeline.

---

## 📦 2. Estrutura de Artefatos Gerados (`02_Outputs_Produtos/`)

Ao final da execução da pipeline, os artefatos são salvos organizados nas seguintes subpastas:

```text
02_Outputs_Produtos/
├── 01_Pixels_Vagos/
│   ├── pixels_vagos_<municipio>.gpkg            # Centroides de cova vagos pós-DBSCAN
│   ├── ndvi_mascarado_<municipio>.tif           # GeoTIFF de NDVI mascarado em calçadas
│   ├── mapa_prioridade_arborizacao_<municipio>.tif  # Raster de prioridade térmica (PI 0.0 a 1.0)
│   └── mapa_prioridade_arborizacao_<municipio>.gpkg # Vetor com amostragem de prioridade
├── 02_Metrica_Espacial/
│   └── metrica_espacial_<municipio>.gpkg        # Pontuação contínua ME_p (0 a 100)
├── 03_Matriz_Decisao/
│   └── matriz_decisao_<municipio>.gpkg          # Zonas de exclusão rígida e avaliação de aptidão
├── 04_Selecao_Especies/
│   ├── especies_selecionadas_<municipio>.gpkg   # Vetor final com espécies nativas ideais atribuídas
│   └── especies_selecionadas_<municipio>.csv    # Tabela consolidada com atributos botânicos
└── 05_Imagens_Artefatos/                        # Mapas cartográficos em imagem PNG (300 DPI)
    ├── <municipio>_etapa2_pixels_vagos.png
    ├── <municipio>_etapa2_ndvi_mascarado.png
    ├── <municipio>_prioridade_termica.png
    ├── <municipio>_etapa3_metrica_espacial.png
    ├── <municipio>_etapa4_matriz_decisao.png
    └── <municipio>_etapa5_especies_selecionadas.png # Inclui anotação inferior dos parâmetros
```
