# 🌳 Documentação Geral do Projeto — arbo-process

> **Modelo de Seleção Automatizada e Spatially-Explicit de Espécies Arbóreas Nativas em Calçadas Urbanas**

O **arbo-process** é um sistema de informação geográfica e modelagem espacial desenvolvido em Python (com suporte a `GeoPandas`, `Rasterio`, `SciPy`, `Shapely` e `Matplotlib`). Ele resolve o problema metodológico de identificação de covas vagas em calçadas urbanas, cálculo contínuo da aptidão física espacial, análise diagnóstica de prioridade térmica e atribuição automatizada de espécies nativas regionais sem conflitos com a infraestrutura cinza.

---

## 📚 Estrutura da Documentação

Para facilitar a navegação e o aprofundamento acadêmico e técnico, a documentação está organizada nos seguintes guias:

1. 📘 **[Guia do Usuário e CLI (`USER_GUIDE.md`)](file:///mnt/01969D9544CEF769/GDRIVE/Momentum/04_Codigo_e_Processamento/01_Scripts/arbo-process/docs/USER_GUIDE.md)**
   - Instruções de instalação via `uv`.
   - Execução das pipelines municipais (`saomateus`, `colatina`, `linhares`, `vitoria`).
   - Centralização de variáveis de ambiente (`ARBO_*` e `ARBO_EXTRA_ANALISES_*`).
   - Flags opcionais no CLI (`main.py`) e controle da exportação de imagens (`--no-export`).

2. 📐 **[Arquitetura do Sistema e Equações (`ARCHITECTURE.md`)](file:///mnt/01969D9544CEF769/GDRIVE/Momentum/04_Codigo_e_Processamento/01_Scripts/arbo-process/docs/ARCHITECTURE.md)**
   - Fluxo de dados ponta a ponta (Etapas 1 a 5 + Diagnóstico e Imagens).
   - Formulação matemática detalhada:
     - NDVI e corte vegetal ($NDVI < 0{,}3$).
     - Medial Axis Skeleton e amostragem transversal de largura ($L_c$).
     - Agrupamento espacial por densidade DBSCAN e supressão de vizinhança ($20\text{m}$).
     - Índice de Prioridade de Arborização ($PI \in [0.0, 1.0]$).
     - Métrica Espacial de Aptidão ($ME_p \in [0, 100]$).
     - Matriz de Decisão e exclusões rígidas 2D/3D (Buffers).
     - Motor de regras botânicas de seleção de espécies nativas do ES (*Espécies Arbóreas Brasileiras*).

3. 🛠️ **[Referência da API e Módulos (`API_REFERENCE.md`)](file:///mnt/01969D9544CEF769/GDRIVE/Momentum/04_Codigo_e_Processamento/01_Scripts/arbo-process/docs/API_REFERENCE.md)**
   - Descrição detalhada das funções de cada pacote (`src/config.py`, `src/preprocessing`, `src/width_analysis`, `src/metrics`, `src/analysis`, `src/decision_matrix`, `src/species_selection`, `src/visualization`).
   - Especificação dos artefatos salvos em `04_Codigo_e_Processamento/02_Outputs_Produtos/`.

---

## 🚀 Visão Geral das Etapas do Modelo

```mermaid
graph TD
    A["🛰️ Satélite CBERS-4A (Raster NDVI 2m)"] --> B["Etapa 2:candidate_mask.py"]
    C["🗺️ Vetores de Calçada (GPKG)"] --> D["width_analysis"]
    D -->|"Largura L_c (m)"| B
    B -->|"Pixels Vagos (NDVI < 0.3)"| E["spatial_clustering.py (DBSCAN 20m)"]
    E --> F["📍 Covas Consolidadas"]
    
    A --> G["priority_heatmap.py"]
    G -->|"Estatística Focal"| H["🔥 Mapa de Prioridade PI (0.0 a 1.0)"]

    F --> I["Etapa 3: spatial_metric.py"]
    J["⚡ Postes / Fiação / Redes"] --> I
    I -->|"ME_p (0 a 100)"| K["Etapa 4: buffers_exclusion.py"]
    J -->|"Buffers de Exclusão"| K
    
    K -->|"Covas Viáveis (ME_p > 0)"| L["Etapa 5: botanical_engine.py"]
    M["🌳 Base Botânica 89 Espécies Nativas ES"] --> L
    L --> N["🏆 Espécie Ideal Selecionada (GPKG + CSV)"]

    N --> O["🖼️ image_exporter.py (Mapas PNG 300 DPI)"]
```

---

## 🎯 Municípios Atendidos no Espírito Santo

O modelo está calibrado e pronto para processamento nos 4 recortes geográficos do projeto:

- `saomateus`: Bairro Litorâneo (São Mateus - ES)
- `colatina`: Bairro São Silvano (Colatina - ES)
- `linhares`: Bairro Shell (Linhares - ES)
- `vitoria`: Ilha do Frade (Vitória - ES)
