# 🌳 Agent Memory & Guia de Desenvolvimento: arbo-process

> **Projeto:** Seleção Automatizada de Espécies Arbóreas Urbanas em Calçadas  
> **Módulo:** `arbo-process` (Pipeline de Processamento Espacial, Métricas e Seleção)  
> **Sistema Geodésico Padrão:** `SIRGAS 2000 / UTM zone 24S` (`EPSG:31984`)  
> **Resolução Espacial:** 2,0 metros (CBERS-4A WPM fundido)  
> **Status de Testes:** 137/137 testes aprovados (100% passing) ✅  

---

## 1. 🎯 Visão Geral e Escopo do Projeto

O **arbo-process** é a suíte computacional em Python responsável por implementar a metodologia espacial do projeto de arborização urbana metropolitana no Espírito Santo (iniciativa acadêmica sob orientação do Prof. Dr. Faimison).

### Objetivo Central
Automatizar a identificação de **pixels vagos** (espaços viáveis para plantio em calçadas) através de sensoriamento remoto e cartografia vetorial, calcular a **Métrica Espacial de Aptidão ($ME_p$)**, aplicar uma **Matriz de Decisão** com buffers de exclusão de infraestrutura cinza e selecionar a **Espécie Ideal** nativa regional (Mata Atlântica) extraída da obra *Espécies Arbóreas Brasileiras* (5 Volumes).

### Recortes Espaciais Oficiais (Município + Bairro)
1. `colatina_saosilvano` — Bairro São Silvano (Colatina - ES)
2. `linhares_shell` — Bairro Shell (Linhares - ES)
3. `saomateus_litoraneo` — Bairro Litorâneo (São Mateus - ES)
4. `vitoria_ilhadofrade` — Ilha do Frade (Vitória - ES)

---

## 2. 🏛️ Arquitetura das 5 Etapas do Pipeline

O pipeline opera de forma modular, sequencial e determinística através do entrypoint [`main.py`](main.py):

```
                      ┌──────────────────────────────────────────────┐
                      │             main.py (CLI / Orchestrator)      │
                      │  --local <slug> [--export-comparatives]       │
                      └──────────────────────┬───────────────────────┘
                                             │
      ┌──────────────────────────────────────┼──────────────────────────────────────┐
      │                                      │                                      │
┌─────▼──────────────────┐         ┌─────────▼──────────────┐            ┌──────────▼───────────────┐
│ Etapa 1: PDI Espectral │         │ Etapa 2: Calçadas &    │            │ Etapa 3: Métrica         │
│ CBERS-4A (Bandas 3 e 4)│         │ Pixels Vagos (DBSCAN)  │            │ Espacial (ME_p: 0 a 100) │
│ - Cálculo de NDVI/SAVI │         │ - width_analysis (L_c) │            │ - Distâncias Euclidianas │
│ - Normalização [0, 1]  │         │ - Filtro NDVI < 0.3    │            │   (cKDTree: postes/fios) │
│                        │         │ - DBSCAN (raio = 20.0m)│            │ - Fórmula Ponderada      │
└────────────────────────┘         └─────────┬──────────────┘            └──────────┬───────────────┘
                                             │                                      │
                                             └───────────────────┬──────────────────┘
                                                                 │
                                                   ┌─────────────▼──────────────┐
                                                   │ Etapa 4: Matriz de Decisão │
                                                   │ Buffers de Exclusão Rígida │
                                                   │ - Postes (1.5m), Fios(1.5m)│
                                                   │ - Água/Esgoto (1.0m)       │
                                                   │ - Se colisão: ME_p = 0     │
                                                   └─────────────┬──────────────┘
                                                                 │
                                                   ┌─────────────▼──────────────┐
                                                   │ Etapa 5: Seleção Botânica  │
                                                   │ botanical_engine           │
                                                   │ - Cruza ME_p > 0 com 103   │
                                                   │   espécies nativas da base │
                                                   │ - Porte vs. Fiação aérea   │
                                                   │ - Raiz vs. Tubulações      │
                                                   └─────────────┬──────────────┘
                                                                 │
                                                   ┌─────────────▼──────────────┐
                                                   │ Etapa 6: Cartografia A4    │
                                                   │ map_exporter               │
                                                   │ - Mapas PNG/PDF/SVG Etapas │
                                                   │ - Minimapa Regional ES     │
                                                   │ - Comparativos Multi-área  │
                                                   └────────────────────────────┘
```

### Detalhamento das Etapas

1. **Etapa 1 — Ingestão Multiespectral e Pré-processamento:**
   - Lê o GeoTIFF bruto do satélite CBERS-4A (WPM fundido, 2m de resolução).
   - Calcula índices de vegetação suportados: `NDVI`, `SAVI`, `OSAVI`, `MSAVI`.
   - Aplica normalização linear teórica `[0.0, 1.0]`.

2. **Etapa 2 — Calçadas, Pixels Vagos e Consolidação Espacial:**
   - **Largura Contínua (`width_analysis`):** Extrai o esqueleto da calçada via *Voronoi Medial Axis*, projeta seções transversais a cada 2,0m e calcula a largura real $L_c$.
   - **Detecção de Pixels Vagos:** Isola pixels de calçada com índice de vegetação $< 0{,}3$ (superfície sem cobertura vegetal densa).
   - **Consolidação DBSCAN (`spatial_clustering.py`):** Agrupa os milhares de pixels vagos e consolida covas com espaçamento mínimo estrito de 20,0m entre árvores.
   - **Mapa de Prioridade (`priority_heatmap.py`):** Gera mapa de calor com estatística focal de vizinhança ($15 \times 15$ pixels $\approx 30\text{m} \times 30\text{m}$) indicando ilhas de calor e déficit vegetal.

3. **Etapa 3 — Métrica Espacial de Aptidão ($ME_p$):**
   - Calcula distâncias euclidianas via `scipy.spatial.cKDTree` aos postes ($D_p$) e à fiação elétrica ($D_{re}$).
   - Aplica a fórmula matemática ponderada:
     $$ ME_p = (w_1 \cdot Norm(L_c) + w_2 \cdot Norm(D_p) + w_3 \cdot Norm(D_{re})) \times \prod C_i $$
     Onde:
     - $w_1 = 0{,}40$ (largura da calçada), $w_2 = 0{,}30$ (distância ao poste), $w_3 = 0{,}30$ (distância à fiação).
     - Escala final: 0 a 100 (adimensional).

4. **Etapa 4 — Matriz de Decisão e Buffers de Exclusão Rígida:**
   - Buffers de exclusão 2D/3D via `gpd.sjoin`:
     - Postes: 1,5m
     - Fiação aérea BT/MT: 1,5m
     - Redes subterrâneas (água/esgoto): 1,0m
     - Bueiros/drenagem: 5,0m
     - Calçada estreita: $L_c < 1{,}5$m
   - Qualquer colisão resulta em $C_i = 0$, zerando a aptidão ($ME_p = 0$, ponto *Inapto*).

5. **Etapa 5 — Motor de Seleção Botânica (`botanical_engine.py`):**
   - Cruza cada ponto apto ($ME_p > 0$) com a tabela de espécies nativas regionais (Mata Atlântica do ES).
   - Critérios de descarte botânico:
     - Presença de fiação $\rightarrow$ limita porte $\le 5{,}0$m.
     - Proximidade de tubulações ($< 2{,}0$m) $\rightarrow$ exige raiz pivotante profunda de baixa agressividade mecânica.
     - Calçada estreita ou alto fluxo de pedestres $\rightarrow$ elimina espécies tóxicas ou com frutos grandes/pesados.
   - Ranqueia e atribui a melhor espécie candidata para cada cova.

6. **Etapa 6 — Visualização e Exportação Cartográfica (`map_exporter.py`):**
   - Exporta pranchas cartográficas A4 em **PNG, PDF e SVG** para cada uma das etapas do pipeline.
   - Insere minimapa institucional de localização regional do Espírito Santo (`carto_elements.py`).
   - Painéis comparativos multi-área são desacoplados e gerados somente sob demanda.

---

## 3. 📦 Estrutura de Diretórios de Insumos (Primeiro Nível por Local)

Todos os dados brutos e vetores de infraestrutura residem em `ARBO_DATA_DIR` (`03_Dados_e_Bases/`), separados por pastas de primeiro nível no formato `<cidade>_<bairro>`:

```text
03_Dados_e_Bases/
├── colatina_saosilvano/
│   ├── calcada/            # Vetores de calçada (calcada_real.gpkg, etc.)
│   ├── postes/             # Vetor de postes (postes_real.gpkg)
│   ├── fiacao/             # Redes elétricas aérea (baixa_tensao.gpkg, media_tensao.gpkg)
│   ├── esgoto/             # Redes subterrâneas de esgoto (esgoto_real.gpkg)
│   ├── agua/               # Redes subterrâneas de água (agua_real.gpkg)
│   ├── bairro/             # Polígono delimitador do bairro (bairro_real.gpkg)
│   ├── ruas/               # Eixos e caixas de rua (ruas_real.gpkg)
│   ├── aoi/                # Área de interesse / recorte geral (aoi_colatina.gpkg)
│   ├── quadra/             # Malha de quadras urbanas (colatina_quadras.gpkg)
│   ├── especies/           # Tabela CSV de atributos botânicos (especies_real.csv)
│   ├── raster/             # GeoTIFF multiespectral bruto CBERS-4A de 4 bandas
│   └── indice/             # Rasters derivados pré-calculados
│       ├── NDVI/           # Cenas de NDVI (*_NDVI.tif)
│       ├── SAVI/           # Cenas de SAVI (*_SAVI.tif)
│       ├── OSAVI/          # Cenas de OSAVI (*_OSAVI.tif)
│       └── MSAVI/          # Cenas de MSAVI (*_MSAVI.tif)
├── linhares_shell/
├── saomateus_litoraneo/
├── vitoria_ilhadofrade/
└── contexto_regional/      # Malha estadual do ES para minimapas (07_Divisa_Estado)
```

> [!IMPORTANT]
> **Regra de Integridade dos Insumos:**
> Ao organizar pastas de localidades, os arquivos devem ser **apenas copiados**, mantendo os originais intactos no diretório raiz para não romper históricos ou ferramentas legadas.

---

## 4. 📅 Isolamento de Saídas e Rastreabilidade (`Outputs/`)

Para evitar arquivos dispersos no diretório de saída:
1. **Pastas Isoladas por Execução:** Cada execução do pipeline cria uma pasta única com timestamp:
   `Outputs/<YYYYMMDD_HHMMSS>_<arbo_location>/` (ex: `Outputs/20261002_203706_colatina_saosilvano/`).
2. **Registro de Parâmetros e CLI (`parametros_execucao.txt`):** Gravado automaticamente na raiz de cada pasta de execução com:
   - Data, hora e diretórios de entrada/saída.
   - Tabela completa de todos os parâmetros usados (mesmo valores padrão).
   - Comando CLI equivalente pronto para reprodução exata.
   - Caminhos absolutos de cada camada resolvida.
3. **Comparativos Multi-Área:** Ao rodar com `--only-comparatives`, as figuras consolidadas são gravadas diretamente na pasta base `Outputs/05_Imagens_Artefatos/`.

---

## 5. 🛠️ Stack Tecnológica

| Componente | Ferramenta / Biblioteca | Finalidade Principal |
|---|---|---|
| **Linguagem** | Python 3.12+ | Linguagem base |
| **Gerenciador** | `uv` | Resolução e execução ultra-rápida de dependências e venv |
| **GIS Vetorial** | `geopandas`, `shapely`, `fiona` | Geometrias, interseções, buffers e I/O GeoPackage |
| **Sensoriamento Remoto** | `rasterio` | Leitura, reprojeção e mascaramento de GeoTIFF multiespectral |
| **Análise Espacial** | `scipy.spatial.cKDTree` | Cálculo de vizinho mais próximo e distâncias euclidianas em $O(\log N)$ |
| **Filtro Focal** | `scipy.ndimage` | Estatística focal de vizinhança para o mapa de prioridade |
| **Clustering** | `scikit-learn` (`DBSCAN`) | Agrupamento por densidade de pixels vagos e consolidação de covas |
| **Cartografia** | `matplotlib` | Renderização institucional de mapas e diagramas em PNG, PDF e SVG |
| **Ambiente** | `python-dotenv` | Gestão centralizada de variáveis em `.env` |
| **Testes** | `pytest` | Suíte de testes automatizados com cobertura TDD |

---

## 6. 🚨 Regras Mandatórias para Agentes de Código e IA

Ao trabalhar no repositório `arbo-process`, você **DEVE SEGUIR ESTRITAMENTE** as seguintes diretrizes:

1. **Python no `.venv`:**
   - Utilize sempre o ambiente virtual do projeto: `.venv/bin/python` e `.venv/bin/pytest`.
   - Se utilizar comandos do sistema, prefira `uv run pytest`.

2. **Proibido Código Hardcoded de Caminhos:**
   - **NUNCA** insira caminhos absolutos no código-fonte Python.
   - Qualquer caminho raiz deve ser obtido via [`.env`](.env) e exposto por [`src/config.py`](src/config.py).
   - Valores padrão devem constar em [`.env.example`](.env.example).

3. **Logs com `the_logger` e Nível `TRACE`:**
   - Utilize exclusivamente o logger centralizado: `from src.logs.the_logger import logger`.
   - No resolvedor de caminhos (`resolve_municipality_data_paths`), preserve chamadas `logger.trace()` para auditar cada insumo resolvido.

4. **Comparativos Apenas sob Demanda:**
   - **NUNCA** execute a geração de mapas comparativos multi-área nas execuções normais do pipeline.
   - A geração comparativa deve ocorrer somente quando as flags `--export-comparatives` ou `--only-comparatives` forem passadas explicitamente.

5. **Robustez a Diacríticos e Casos Extremos:**
   - Toda busca de arquivos e camadas deve suportar normalização semântica (remover acentos para que `calçada` case com `calcada`).
   - Módulos de exportação de dados (como `width_analysis/export.py`) devem tratar listas de medições vazias sem lançar exceções de ausência de coluna de geometria.

6. **Conservação de Testes e Não-Invenção de Dados:**
   - Todos os 137 testes da suíte devem continuar passando (`137 passed`).
   - Não invente dados de campo ou redes subterrâneas. Se um dado não estiver disponível na localidade, resolva como `None` e adote regras seguras de fallback.

---

## 7. 💻 Guia Rápido de Comandos (CLI)

### Processar uma localidade no pipeline principal:
```bash
.venv/bin/python main.py --local colatina_saosilvano
.venv/bin/python main.py --local linhares_shell
.venv/bin/python main.py --local saomateus_litoraneo
.venv/bin/python main.py --local vitoria_ilhadofrade
```

### Processar localidade com índice espectral alternativo (ex: SAVI ou MSAVI):
```bash
.venv/bin/python main.py --local colatina_saosilvano --spectral-index SAVI
```

### Gerar apenas os painéis comparativos multi-área (após processar os locais):
```bash
.venv/bin/python main.py --only-comparatives
```

### Processar localidade e ativar exportação de comparativos ao final:
```bash
.venv/bin/python main.py --local colatina_saosilvano --export-comparatives
```

### Executar pipeline auxiliar de múltiplos índices:
```bash
.venv/bin/python run_indices.py
```

### Executar a suíte de testes:
```bash
.venv/bin/pytest tests/
```
