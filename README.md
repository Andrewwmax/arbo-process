# 🌳 arbo-process: Seleção Automatizada de Espécies Arbóreas Urbanas

O **arbo-process** é uma suíte computacional em Python desenvolvida para a seleção automatizada e spatially-explicit de espécies arbóreas nativas em calçadas urbanas. O sistema integra dados de Processamento Digital de Imagens (PDI / satélite CBERS-4A), cartografia vetorial de infraestrutura urbana cinza e atributos ecológicos da literatura botânica brasileira (*Espécies Arbóreas Brasileiras*, 5 Volumes).

---

## 📚 Documentação Completa do Projeto

Acesse os guias detalhados da documentação técnica e de usuário na pasta **[docs/](docs/)**:

* 🗂️ **[Índice Geral (`docs/INDEX.md`)](docs/INDEX.md)** — Sumário executivo e visão geral das etapas.
* 📘 **[Guia do Usuário e CLI (`docs/USER_GUIDE.md`)](docs/USER_GUIDE.md)** — Instalação, flags CLI e variáveis de ambiente.
* 📐 **[Arquitetura e Formulação Matemática (`docs/ARCHITECTURE.md`)](docs/ARCHITECTURE.md)** — Equações de NDVI, $ME_p$, $PI$, DBSCAN e motor botânico.
* 🛠️ **[Referência de API (`docs/API_REFERENCE.md`)](docs/API_REFERENCE.md)** — Módulos, funções e artefatos de saída em `02_Outputs_Produtos/`.

---

## 🔗 Projetos Relacionados e Insumos do Ecossistema

O desenvolvimento do **arbo-process** compõe um ecossistema integrado para arborização urbana, consumindo e complementando dados de outros projetos que estruturam as bases taxonômicas e biológicas:

### **`extrair-info-especies-arboreas`**

* 🐙 **Repositório Git:** [github.com/Andrewwmax/extrair-info-especies-arboreas](https://github.com/Andrewwmax/extrair-info-especies-arboreas.git)
* 📦 **Assets e Dados Gerados:** [Google Drive Folder](https://drive.google.com/drive/folders/1Hv-LE6Nx3OiGdXFiP9NKCNjLZ-5SO7tQ?usp=sharing)
* 📝 *Pipeline de extração e estruturação detalhada de atributos botânicos via LLM e modelos Pydantic a partir dos 5 volumes de "Espécies Arbóreas Brasileiras".*

### **`extrair-especies-arboreas`**

* 🐙 **Repositório Git:** [github.com/Andrewwmax/extrair-especies-arboreas](https://github.com/Andrewwmax/extrair-especies-arboreas.git)
* 📦 **Assets e Dados Gerados:** [Google Drive Folder](https://drive.google.com/drive/folders/1U6UMFkXV6XFq6WE5ZU5pYQZo-w0qZJ9q?usp=sharing)
* 📝 *Módulo complementar de extração, processamento e catalogação do acervo de espécies arbóreas.*

---

## 📐 Estrutura do Projeto

```text
arbo-process/
├── pyproject.toml              # Dependências gerenciadas via UV
├── main.py                     # CLI e Orquestrador Principal do Pipeline (Etapas 2 a 5)
├── src/
│   ├── config.py               # Configurações globais, CRS e pesos configuráveis (w1, w2, w3)
│   ├── logs/
│   │   └── the_logger.py       # Gerenciador unificado de logs (padrão /logging-master)
│   ├── validation/
│   │   └── schema_validator.py # Validação de integridade e reprojeção cartográfica (EPSG:31984)
│   ├── width_analysis/         # Módulo para cálculo automático da largura local de calçadas
│   │   ├── geometry.py         # Carregamento e limpeza de feições individuais (load_all_polygons)
│   │   ├── skeleton.py         # Extração do eixo central via Voronoi Medial Axis e simplificação
│   │   ├── sampling.py         # Amostragem em intervalos fixos, tangentes e normais perpendiculares
│   │   ├── measurement.py      # Seções transversais, interseções e classe WidthMeasurement
│   │   ├── export.py           # Exportação das camadas de pontos, linhas e tabela CSV
│   │   ├── utils.py            # Parâmetros padrão (passo = 1.0m, seção = 100m)
│   │   └── main.py             # CLI do módulo width_analysis
│   ├── preprocessing/
│   │   └── candidate_mask.py   # Ingestão de GeoTIFF NDVI (.tif), mascaramento e centroides de cova
│   ├── metrics/
│   │   └── spatial_metric.py   # Cálculo da Métrica Espacial (ME_p) e distâncias euclidianas via cKDTree
│   ├── decision_matrix/
│   │   └── buffers_exclusion.py# Buffers de exclusão 2D/3D e descarte rígido (ME_p = 0) via sjoin
│   ├── species_selection/
│   │   └── botanical_engine.py # Motor de regras botânicas com memoização de alta performance
│   └── export/
│       └── gpkg_writer.py      # Consolidação e gravação dos artefatos GeoPackage e CSV
└── tests/                      # Suíte completa de testes unitários e de integração (TDD)
    ├── unit/
    └── integration/
```

---

## 📖 Rastreabilidade das Especificações Técnicas (Specs por Etapa)

O desenvolvimento do **arbo-process** é guiado pelas especificações formais mantidas no repositório ( `.specs/` ):

### 🔹 Etapa 1 — Ingestão e Validação Cartográfica

* **Especificações:** `REQ-001` e `REQ-007` (`.specs/project/` e `.specs/features/etapas_3_4_5/spec.md`).
* **Módulos:** `src/config.py`, `src/validation/schema_validator.py`.
* **Descrição:** Garante o uso do sistema geodésico **SIRGAS 2000 / UTM zone 24S (EPSG:31984)**, sanitização topológica com `make_valid()` e consistência dos atributos de entrada.

### 🔹 Etapa 2 — Processamento de NDVI, Mascaramento Raster, Agrupamento DBSCAN e Mapa de Prioridade ( `priority_heatmap` )

* **Especificações:** `REQ-001` a `REQ-007` (`.specs/features/width_analysis/spec.md`),  `REQ-INT-001` a `REQ-INT-004`,  `REQ-NDVI-001` a `REQ-NDVI-004`,  `REQ-DBSCAN-001` a `REQ-DBSCAN-004` e `REQ-HEAT-001` a `REQ-HEAT-005` (`.specs/features/priority_heatmap/spec.md`).
* **Módulos:** `src/width_analysis/`,                `src/preprocessing/candidate_mask.py`,  `src/preprocessing/spatial_clustering.py` e `src/analysis/priority_heatmap.py`.
* **Descrição:**
  1. Processa **todas as feições individuais de polígono de calçada** presentes no GeoPackage (`load_all_polygons`), sem omitir trecho algum do bairro.
  2. Extrai o eixo central por *Voronoi Medial Axis* (`extract_skeleton`), simplificando espículas secundárias (`simplify_skeleton`).
  3. Projeta seções transversais perpendiculares e calcula a largura local $L_c$ em metros.
  4. Ingere o raster GeoTIFF de NDVI (`.tif`) do CBERS-4A via `rasterio`, filtra pixels vagos ($NDVI < 0{,}3$) e associa a largura local exata $L_c$ a cada centroide de cova via `cKDTree`.
  5. **Agrupamento DBSCAN e Supressão Espacial de Vizinhança (`spatial_clustering.py`)**: Aplica o algoritmo de agrupamento por densidade DBSCAN (`cluster_vacant_centroids`) em um raio ajustável (padrão `eps = 20.0` m) e consolida estritamente **1 centroide representativo de cova por cluster** (`consolidate_cluster_representatives`), garantindo um espaçamento mínimo regular entre árvores e eliminando sobreposições.
  6. **Geração da Imagem GeoTIFF Mascarada (`export_masked_ndvi_tif`)**: Exporta o arquivo raster `ndvi_mascarado_<municipio>.tif` contendo os pixels vagos de calçada com seus valores de NDVI originais mantidos e metadados geográficos preservados (`EPSG:31984`).
  7. **Mapa Diagnóstico de Prioridade Arbórea e Déficit Vegetal (`priority_heatmap.py`)**: Módulo complementar (não-bloqueante) que calcula o Índice de Exposição Urbana ($EI = 1.0 - NDVI$), aplica filtros de estatística focal de vizinhança ($EI_{mean}$ e $EI_{std}$) via `scipy.ndimage` e gera os mapas de calor diagnósticos `mapa_prioridade_arborizacao_<municipio>.tif` e `.gpkg` (camada `zonas_prioritarias`), servindo de embasamento acadêmico e justificativa visual em apresentações. Tamanho da janela focal configurável via variável de ambiente `FOCAL_WINDOW_SIZE` (padrão `15` pixels $\approx 30\text{m} \times 30\text{m}$) ou CLI (`--focal-window`).

### 🔹 Etapa 3 — Cálculo da Métrica Espacial ($ME_p$)

* **Especificações:** `REQ-003`,  `REQ-004` e `REQ-INT-003`.
* **Módulos:** `src/metrics/spatial_metric.py`.
* **Descrição:** Calcula as distâncias euclidianas para o poste mais próximo ($D_p$) e fiação mais próxima ($D_{re}$) via `cKDTree` e aplica a fórmula ponderada:
  $$ ME_p = (w_1 \cdot Norm(L_c) + w_2 \cdot Norm(D_p) + w_3 \cdot Norm(D_{re})) \times \prod C_i $$
  Onde os pesos padrão são $w_1 = 0{, }40$ (largura), $w_2 = 0{, }30$ (poste) e $w_3 = 0{, }30$ (fiação), sendo $w_1 + w_2 + w_3 = 1{, }0$.

### 🔹 Etapa 4 — Matriz de Decisão por Buffers de Exclusão Rígida (2D/3D)

* **Especificações:** `REQ-007` e `REQ-INT-004`.
* **Módulos:** `src/decision_matrix/buffers_exclusion.py`.
* **Descrição:** Aplica a sobreposição vetorial de alta velocidade via `gpd.sjoin()` com buffers de exclusão rígida (Poste: 1, 5m; Fiação: 1, 5m; Tubulações: 1, 0m; Bueiros: 5, 0m). Se houver colisão, o operador binário zera a pontuação ($ME_p = 0$).

### 🔹 Etapa 5 — Motor de Regras Botânicas e Seleção de Espécies

* **Especificações:** `REQ-006` e `REQ-INT-005`.
* **Módulos:** `src/species_selection/botanical_engine.py`,   `src/export/gpkg_writer.py`.
* **Descrição:** Cruza os atributos espaciais de cada cova viável ($ME_p > 0$) com a base de 89 espécies nativas regionais (*Espécies Arbóreas Brasileiras*), selecionando a espécie nativa ideal compatível com a largura da calçada, presença de fiação e distância de tubulações subterrâneas.

### 🔹 Exportação de Artefatos em Imagem PNG ( `image_exporter` )

* **Especificações:** `REQ-IMG-001` a `REQ-IMG-004` (`.specs/features/image_exporter/spec.md`).
* **Módulos:** `src/visualization/map_styles.py` e `src/visualization/map_exporter.py`.
* **Descrição:** Módulo **não-intrusivo e independente** que exporta automaticamente imagens PNG de alta resolução (300 DPI) para cada etapa do modelo no diretório - 05_Imagens_Artefatos/
* `<municipio>_etapa2_pixels_vagos.png`
* `<municipio>_etapa2_ndvi_mascarado.png`
* `<municipio>_prioridade_termica.png`
* `<municipio>_etapa3_metrica_espacial.png`
* `<municipio>_etapa4_matriz_decisao.png`
* `<municipio>_etapa5_especies_selecionadas.png`

**Personalização Visual Facilitada**: Todas as paletas de cores ( `YlGn` , `YlOrRd` , `viridis` , `tab20` ), DPI e layouts de figuras são facilmente editáveis em `src/visualization/map_styles.py` .
**Controle por CLI**: A exportação de imagens está **habilitada por padrão**. Para desativar em execuções rápidas sem salvar imagens, utilize a flag `--no-export` :

```bash
  uv run python main.py --municipio saomateus --no-export
  ```

---

## 🪵 Padrão de Logging Centralizado ( `/logging-master` )

O projeto segue estritamente o padrão do skill **`/logging-master`**:

* Implementado em `src/logs/the_logger.py` através da classe `LoggerManager`.
* Ausência total de chamadas `print()`.
* Logs formatados com cores no console e gravados com rotação automatizada em `src/logs/info.log` e `src/logs/trace.log`.
* Níveis suportados: `DEBUG`,                `INFO`,                `WARNING`,                `ERROR`,  `TRACE` e `RUNTIME`.

---

## 🛠️ Preparação do Ambiente (Instalação do UV)

Para executar o **arbo-process** de forma simples, rápida e reproduzível, utilizamos o gerenciador moderno **`uv`**.

### Por que utilizamos o UV?

* **Sem dor de cabeça com ambientes virtuais:** Você **não precisa** criar (`python -m venv .venv`), ativar (`source .venv/bin/activate` ou `.venv\Scripts\activate`) ou gerenciar virtual environments manualmente. O `uv` cuida de todo o ciclo de vida do ambiente isolado de forma automática e transparente por debaixo dos panos.
* **Gerenciamento completo de pacotes:** Ele gerencia todas as bibliotecas do projeto (definidas em `pyproject.toml` e travadas no `uv.lock`), garantindo que qualquer membro da equipe ou pesquisador execute as mesmas versões sem conflitos de dependências.
* **Gerenciamento automático do Python:** Se você não tiver a versão do Python necessária instalada no sistema operacional, o próprio `uv` faz o download e a configuração automaticamente.
* **Ultrarrápido:** Desenvolvido em Rust, o `uv` é até dezenas de vezes mais rápido que o `pip` tradicional na instalação e sincronização de pacotes.

### Como instalar o UV

* **Linux / macOS:**
  

```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

* **Windows (PowerShell):**
  

```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

* **Alternativa universal (via pip):**
  

```bash
  pip install uv
  ```

Após a instalação, feche e reabra o terminal para que o comando `uv` esteja disponível.

> [! TIP]
> Caso prefira executar o pipeline em um ambiente 100% conteinerizado sem instalar nada na máquina local além do Docker, consulte o nosso **[Manual de Execução Docker ( `MANUAL_DOCKER.md` )](MANUAL_DOCKER.md)** com suporte ao `Makefile` .

---

## 🚀 Como Executar

### 1. Sincronizar as Dependências

Na raiz do projeto ( `arbo-process` ), sincronize todas as dependências em um único comando:

```bash
uv sync
```

*(O `uv` preparará o ambiente isolado automaticamente, sem necessidade de ativação manual).*

### 2. Execução da Pipeline Principal

Para rodar a seleção automatizada em um dos 4 municípios de estudo com agrupamento DBSCAN e espaçamento de 20 metros (padrão):

```bash
uv run python main.py --municipio saomateus --index MSAVI
uv run python main.py --municipio colatina --index MSAVI
uv run python main.py --municipio linhares --index MSAVI
uv run python main.py --municipio vitoria --index MSAVI
```

### 3. Execução Isolada do Módulo `width_analysis`

Para calcular a largura local e gerar seções transversais de qualquer arquivo vetorial de calçadas:

```bash
uv run python -m src.width_analysis.main --input "/caminho/para/calcadas.gpkg" --step 1.0
```

---

## 🧪 Execução da Suíte de Testes (TDD)

Para validar a integridade de todos os módulos unitários e de integração:

```bash
uv run pytest
```

---

## 📊 Artefatos Físicos Gerados

Todos os produtos cartográficos, imagens raster e tabelas alfanuméricas são gravados em `04_Codigo_e_Processamento/02_Outputs_Produtos/` :

* `01_Pixels_Vagos/mapa_prioridade_arborizacao_<municipio>.tif` e `.gpkg` (Mapa de calor e vetor diagnóstico de prioridade de intervenção arbórea $PI$ normalizado de `0.0` a `1.0`)
* `01_Pixels_Vagos/ndvi_mascarado_<municipio>.tif` (Imagem GeoTIFF raster mascarada preservando georreferenciamento e valores de NDVI)
* `01_Pixels_Vagos/pixels_vagos_<municipio>.gpkg` (Centroides e largura local $L_c$)
* `01_Pixels_Vagos/largura_poligono_<calçada>.gpkg` e `.csv` (Seções transversais e eixos centrais)
* `02_Metrica_Espacial/metrica_espacial_<municipio>.gpkg` (Pontuação de aptidão $ME_p$)
* `03_Matriz_Decisao/matriz_decisao_<municipio>.gpkg` (Buffers de exclusão e centroides avaliados)
* `04_Selecao_Especies/especies_selecionadas_<municipio>.gpkg` e `.csv` (Recomendação final de espécies nativas)
