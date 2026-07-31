# 📘 Guia do Usuário e Operação via CLI (`USER_GUIDE.md`)

Este guia detalha como instalar, configurar e executar o **arbo-process** para qualquer um dos municípios atendidos, customizar parâmetros via variáveis de ambiente (`.env`) ou linha de comando (CLI) e gerar visualizações em alta resolução.

---

## 💻 1. Requisitos e Instalação

### Pré-requisitos
- Python `>= 3.12`
- Gerenciador de ambiente e dependências `uv` (recomendado)

### Instalação das Dependências

Clone o repositório e sincronize o ambiente virtual isolado:

```bash
cd 04_Codigo_e_Processamento/01_Scripts/arbo-process
uv sync --extra dev
```

---

## 🛠️ 2. Execução via Linha de Comando (CLI)

O orquestrador principal é executado a partir de `main.py`.

### Comandos Básicos por Município

```bash
# Processar São Mateus (padrão)
uv run python main.py --municipio saomateus

# Processar Colatina
uv run python main.py --municipio colatina

# Processar Linhares
uv run python main.py --municipio linhares

# Processar Vitória (Ilha do Frade)
uv run python main.py --municipio vitoria
```

---

## ⚙️ 3. Opções do CLI e Precedência Hierárquica

O sistema adota uma precedência estrita para a configuração de parâmetros:

$$\text{CLI Override} > \text{Variável de Ambiente (ARBO\_*)} > \text{Padrão em } \texttt{src/config.py}$$

### Tabela de Flags do CLI (`main.py`)

| Flag CLI | Tipo | Valor Padrão | Descrição |
| :--- | :---: | :---: | :--- |
| `--municipio` | `str` | `"saomateus"` | Município a processar (`saomateus`, `colatina`, `linhares`, `vitoria`) |
| `--max-ndvi` | `float` | `0.3` | Corte máximo de NDVI para cova vaga ($NDVI < 0{,}3$) |
| `--min-sidewalk-width` | `float` | `1.5`m | Largura mínima de calçada transitável ($L_c \ge 1{,}5\text{m}$) |
| `--sample-distance` | `float` | `2.0`m | Passo de amostragem na calçada (`width_analysis`) |
| `--dbscan-radius` | `float` | `20.0`m | Raio do DBSCAN em metros para agrupamento de covas |
| `--focal-window` | `int` | `15` px | Janela focal para o mapa de calor de prioridade |
| `--weight-sidewalk` | `float` | `0.40` | Peso $w_1$ da largura da calçada na Métrica Espacial |
| `--weight-post` | `float` | `0.30` | Peso $w_2$ da distância ao poste na Métrica Espacial |
| `--weight-powerline` | `float` | `0.30` | Peso $w_3$ da distância à fiação na Métrica Espacial |
| `--buffer-poste` | `float` | `1.5`m | Raio do buffer de exclusão rígida ao redor de postes |
| `--buffer-fiacao` | `float` | `1.5`m | Raio do buffer de exclusão sob linhas elétricas aéreas |
| `--buffer-tubulacao` | `float` | `1.0`m | Raio do buffer de exclusão sobre redes subterrâneas |
| `--buffer-bueiro` | `float` | `5.0`m | Raio de exclusão para espécies caducifólias próximo a bueiros |
| `--no-export` | `flag` | `False` | Desativa a exportação automática de mapas em imagem PNG |

### Exemplo de Execução com Parâmetros Customizados no CLI

```bash
uv run python main.py \
  --municipio saomateus \
  --max-ndvi 0.25 \
  --dbscan-radius 15.0 \
  --sample-distance 1.5 \
  --weight-sidewalk 0.50 \
  --weight-post 0.25 \
  --weight-powerline 0.25
```

---

## 🗃️ 4. Variáveis de Ambiente (`.env`)

Você pode definir padrões persistentes criando ou editando o arquivo `.env` na raiz do projeto. O sistema lê automaticamente as variáveis de ambiente utilizando a skill `env-master` e a biblioteca `python-dotenv`.

### Exemplo do arquivo `.env`:

```env
# Referencial Geodésico
ARBO_DEFAULT_CRS=EPSG:31984

# Filtros e Agrupamento
ARBO_MAX_NDVI=0.3
ARBO_MIN_SIDEWALK_WIDTH=1.5
ARBO_SAMPLE_DISTANCE=2.0
ARBO_DBSCAN_RADIUS=20.0
ARBO_FOCAL_WINDOW_SIZE=15

# Pesos da Métrica Espacial (Soma = 1.0)
ARBO_WEIGHT_SIDEWALK_WIDTH=0.40
ARBO_WEIGHT_POST_DISTANCE=0.30
ARBO_WEIGHT_POWERLINE_DIST=0.30

# Raios de Exclusão Rígida (Metros)
ARBO_BUFFER_POSTE=1.5
ARBO_BUFFER_FIACAO=1.5
ARBO_BUFFER_TUBULACAO=1.0
ARBO_BUFFER_BUEIRO=5.0

# Parâmetros Específicos do Módulo width_analysis
ARBO_EXTRA_ANALISES_SAMPLE_DISTANCE=2.0
ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH=100.0
ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE=0.05
ARBO_EXTRA_ANALISES_TANGENT_WINDOW=0.25
ARBO_EXTRA_ANALISES_MINIMUM_BRANCH_LENGTH=3.0
```

---

## 🖼️ 5. Personalização da Exportação de Imagens (`map_styles.py`)

Ao término do pipeline, 6 imagens cartográficas em alta resolução (**300 DPI**) são salvas automaticamente em:
`04_Codigo_e_Processamento/02_Outputs_Produtos/05_Imagens_Artefatos/`

As configurações visuais (paletas de cores, fontes, DPI, margens) podem ser facilmente editadas no arquivo **[`src/visualization/map_styles.py`](file:///mnt/01969D9544CEF769/GDRIVE/Momentum/04_Codigo_e_Processamento/01_Scripts/arbo-process/src/visualization/map_styles.py)**.

### Desativando a Geração de Imagens
Caso queira rodar simulações rápidas em lote sem salvar imagens, basta utilizar a flag `--no-export`:

```bash
uv run python main.py --municipio saomateus --no-export
```
