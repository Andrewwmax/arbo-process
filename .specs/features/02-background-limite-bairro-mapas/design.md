# Feature Design: Fundo dos Limites do Bairro nos Mapas das Etapas

**Feature:** `02-background-limite-bairro-mapas`  
**Spec:** `spec.md`  

---

## 1. Visão Geral da Arquitetura

```mermaid
graph TD
    subgraph Resolução no Pipeline
        PATHS["resolve_municipality_data_paths()"] --> BAIRRO_FILE["bairro_gpkg (bairro_real.gpkg)"]
        BAIRRO_FILE --> GDF_LOAD["gpd.read_file(bairro_gpkg).to_crs(EPSG:31984)"]
    end

    subgraph Repasse Cartográfico
        GDF_LOAD --> EXPORT_ALL["export_all_pipeline_stage_maps(bairro_gdf=...)"]
        EXPORT_ALL --> E1["Etapa 1: Cobertura Vegetal (Raster + Bairro BG)"]
        EXPORT_ALL --> E2_VAGOS["Etapa 2: Pixels Vagos (Pontos + Bairro BG)"]
        EXPORT_ALL --> E2_MASC["Etapa 2: Índice Mascarado (Raster + Bairro BG)"]
        EXPORT_ALL --> E2_PRIO["Etapa 2: Prioridade Térmica (Raster + Bairro BG)"]
        EXPORT_ALL --> E3["Etapa 3: Métrica Espacial (Pontos ME_p + Bairro BG)"]
        EXPORT_ALL --> E4["Etapa 4: Matriz de Decisão (Pontos + Buffers + Bairro BG)"]
        EXPORT_ALL --> E5["Etapa 5: Espécies Selecionadas (Pontos + Bairro BG)"]
    end

    subgraph Renderização Matplotlib
        E1 --> PLOT_RASTER["export_raster_to_image(bg_bairro_gdf=...)"]
        E2_VAGOS --> PLOT_VECTOR["export_vector_gdf_to_image(bg_bairro_gdf=...)"]
        PLOT_RASTER --> AX["ax.plot(bairro_gdf, zorder=background)"]
        PLOT_VECTOR --> AX
        AX --> LEGEND["Adiciona item 'Limite do Bairro' à legenda"]
    end
```

---

## 2. Componentes e Modificações Detalhadas

### 2.1. Estilos Cartográficos (`src/visualization/map_styles.py`)
Adicionar em `VECTOR_STYLES`:
```python
VECTOR_STYLES["bairro_boundary"] = {
    "color": "#333333",
    "edgecolor": "#444444",
    "facecolor": "none",
    "linewidth": 1.4,
    "linestyle": "--",
    "alpha": 0.85,
    "label": "Limite do Bairro",
    "zorder": 2,  # Logo acima do raster (zorder 1) e abaixo de calçadas (zorder 3) e pontos (zorder 4)
}
```

### 2.2. Funções de Renderização (`src/visualization/map_exporter.py`)
1. **Em `export_raster_to_image`:**
   - Adicionar parâmetro `bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None`.
   - Se `bg_bairro_gdf` for fornecido e não estiver vazio:
     Plotar o polígono com `VECTOR_STYLES["bairro_boundary"]`.
     Adicionar à legenda de elementos.
2. **Em `export_vector_gdf_to_image`:**
   - Adicionar parâmetro `bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None`.
   - Em `plotar_vetores`:
     Renderizar `bg_bairro_gdf` antes dos pontos temáticos.
     Adicionar `Line2D` correspondente na legenda.
3. **Em `export_all_pipeline_stage_maps`:**
   - Receber `bairro_gpkg_path: Optional[str] = None` ou extrair de `pipeline_params["bairro_gpkg"]`.
   - Carregar e garantir CRS:
     ```python
     bairro_gdf = gpd.read_file(bairro_path).to_crs(DEFAULT_CRS) if bairro_path and Path(bairro_path).exists() else None
     ```
   - Repassar `bg_bairro_gdf=bairro_gdf` para todas as chamadas de exportação das etapas 1 a 5.

### 2.3. Acoplamento no `main.py`
Na chamada de `export_all_pipeline_stage_maps`:
```python
active_params["bairro_gpkg_path"] = str(paths["bairro_gpkg"]) if paths.get("bairro_gpkg") else None
export_all_pipeline_stage_maps(
    ...,
    bairro_gpkg_path=paths.get("bairro_gpkg"),
)
```

---

## 3. Comportamento com Falhas / Edge Cases
- Se o arquivo do bairro não existir ou for nulo: o mapa renderiza normalmente sem a camada de contorno (zero exceptions).
- Se o polígono do bairro for maior que a área do raster/calçada: os eixos cartográficos mantêm o enquadramento principal ou ajustam o bounding box de forma harmoniosa com 5% de margem.
