# Manual de Execução com Docker e Makefile — arbo-process

Este manual foi elaborado para orientar pesquisadores, professores e avaliadores na execução do modelo **arbo-process** em qualquer computador (Linux, Windows ou macOS), garantindo isolamento completo e reprodutibilidade científica sem a necessidade de instalar Python, GDAL, GEOS, PROJ ou bibliotecas nativas de geoprocessamento no sistema operacional hospedeiro.

---

## 1. Visão Geral da Arquitetura do Container

O ambiente é gerenciado internamente pelo **uv** (gerenciador moderno e ultrarrápido de dependências Python) dentro de uma imagem base `python:3.12-slim`.

A comunicação de dados entre a sua máquina (host) e o container acontece através de duas pastas compartilhadas:

```
arbo-process/
├── inputs/                <-- Pasta compartilhada de ENTRADA (seus dados brutos)
│   ├── colatina_saosilvano/
│   ├── linhares_shell/
│   ├── saomateus_litoraneo/
│   └── vitoria_ilhadofrade/
├── output/                <-- Pasta compartilhada de SAÍDA (resultados gerados)
│   └── <timestamp>_<local>/
├── .env                   <-- Arquivo de configuração de variáveis de ambiente
├── .env.docker            <-- Template com caminhos relativos padronizados
├── Dockerfile             <-- Receita de build do container com uv
├── Makefile               <-- Automação de comandos e montagem das opções de CLI
└── MANUAL_DOCKER.md       <-- Este manual de instruções
```

> [!NOTE]
> Os caminhos no arquivo de variáveis `.env` seguem o padrão relativo à raiz:
> - `ARBO_DATA_DIR=./inputs`
> - `ARBO_OUTPUT_DIR=./output`
>
> Assim, o mesmo arquivo `.env` funciona de maneira idêntica dentro do container e no host.

---

## 2. Pré-requisitos

1. **Docker instalado e rodando:**
   - **Windows / macOS:** [Docker Desktop](https://www.docker.com/products/docker-desktop/)
   - **Linux:** Docker Engine (`sudo apt install docker.io` ou equivalente)
2. **GNU Make (Recomendado):**
   - **Linux / macOS:** Já vem instalado por padrão (ou `sudo apt install make`).
   - **Windows:** Disponível via Git Bash, WSL2, ou Chocolatey (`choco install make`).
   *(Caso não possua o `make`, consulte a Seção 6 para comandos Docker diretos).*

---

## 3. Início Rápido em 3 Passos (com `make`)

### Passo 1: Construir a imagem Docker
No terminal, dentro da pasta do projeto, execute:
```bash
make build
```
O Docker irá baixar a imagem base, configurar o `uv`, resolver e instalar todas as dependências do projeto e criar a imagem local `arbo-process:latest`.

### Passo 2: Copiar os dados para a pasta `inputs/`
Coloque as pastas dos municípios que deseja processar dentro da pasta `inputs/`. Exemplo:
```
inputs/
└── saomateus_litoraneo/
    ├── calcada/
    ├── fiacao/
    ├── postes/
    ├── raster/
    └── especies/
```
*(Caso ainda não tenha o arquivo `.env`, o comando `make run` criará um automaticamente a partir de `.env.docker`).*

### Passo 3: Executar o processamento
Para rodar com a configuração padrão (São Mateus, NDVI, Estágios 1 a 5 ponta a ponta):
```bash
make run
```
Ao final da execução, todos os mapas (PNG, PDF, SVG), tabelas de espécies recomendadas (GPKG, CSV) e o funil de descarte estarão salvos na pasta `output/` da sua máquina!

---

## 4. Atalhos Úteis por Município

O `Makefile` oferece comandos diretos para cada uma das quatro áreas de estudo do projeto:

| Comando | Município / Bairro |
| :--- | :--- |
| `make run-saomateus` | São Mateus (Bairro Litorâneo) |
| `make run-colatina` | Colatina (Bairro São Silvano) |
| `make run-linhares` | Linhares (Bairro Shell) |
| `make run-vitoria` | Vitória (Ilha do Frade) |
| `make run-all` | Executa os 4 municípios em lote sequencial |

---

## 5. Customização de Parâmetros de Linha de Comando via `make`

Você pode sobrescrever qualquer parâmetro passando variáveis diretamente na invocação do `make run`:

### Exemplos Práticos:

* **Mudar município e índice espectral:**
  ```bash
  make run LOCAL=colatina_saosilvano INDEX=SAVI
  ```

* **Retomar a partir de um estágio específico (ex: Etapa 4 - Matriz de Decisão):**
  ```bash
  make run LOCAL=linhares_shell FROM_STAGE=4
  ```

* **Não recalcular rasters existentes (reutilização rápida):**
  ```bash
  make run LOCAL=saomateus_litoraneo OVERWRITE=false
  ```

* **Desativar a exportação de imagens de mapas:**
  ```bash
  make run LOCAL=vitoria_ilhadofrade EXPORT_MAPS=false
  ```

* **Gerar exclusivamente painéis comparativos multi-área consolidados:**
  ```bash
  make run-comparatives
  ```

* **Gerar exclusivamente consolidação estatística e tabelas preenchidas em LaTeX:**
  ```bash
  make run-statistics
  ```

* **Passar qualquer argumento adicional livre aceito pelo `main.py`:**
  ```bash
  make run ARGS="--max-index-threshold 0.25 --buffer-poste 2.0"
  ```

### Tabela de Variáveis Suportadas no `make run`:

| Variável | Valores Aceitos | Valor Padrão (Default) | Descrição |
| :--- | :--- | :--- | :--- |
| `LOCAL` | `saomateus`, `colatina`, `linhares`, `vitoria` | `saomateus_litoraneo` | Local/bairro a processar |
| `INDEX` | `NDVI`, `SAVI`, `OSAVI`, `MSAVI` | `NDVI` | Índice espectral de vegetação |
| `FROM_STAGE` | `1`, `2`, `3`, `4`, `5` | `1` | Estágio inicial de processamento |
| `OVERWRITE` | `true`, `false` | `true` | Sobrescrever rasters pré-processados |
| `EXPORT_MAPS` | `true`, `false` | `true` | Exportar pranchas cartográficas |
| `EXPORT_COMPARATIVES` | `true`, `false` | `false` | Exportar comparativos multi-área |
| `EXPORT_STATISTICS` | `true`, `false` | `false` | Exportar tabelas consolidadas LaTeX |
| `ONLY_COMPARATIVES` | `true`, `false` | `false` | Gerar apenas comparativos e sair |
| `ONLY_STATISTICS` | `true`, `false` | `false` | Gerar apenas estatísticas e sair |
| `ENV_FILE` | Caminho do arquivo | `.env` | Arquivo de variáveis de ambiente a carregar |
| `ARGS` | Texto livre | *(vazio)* | Argumentos extras repassados diretamente ao CLI |

---

## 6. Execução com Docker Puro (Sem `make`)

Caso o usuário esteja no Windows (PowerShell ou CMD) sem o `make` instalado, todos os comandos podem ser executados diretamente via Docker:

### 1. Construir a imagem:
```bash
docker build -t arbo-process .
```

### 2. Executar no Linux / macOS (Bash/Zsh):
```bash
docker run --rm -it \
  --user $(id -u):$(id -g) \
  --env-file .env \
  -v "$(pwd)/inputs:/app/inputs" \
  -v "$(pwd)/output:/app/output" \
  arbo-process \
  --local saomateus_litoraneo --spectral-index NDVI
```

### 3. Executar no Windows (PowerShell):
```powershell
docker run --rm -it `
  --env-file .env `
  -v "${PWD}/inputs:/app/inputs" `
  -v "${PWD}/output:/app/output" `
  arbo-process `
  --local saomateus_litoraneo --spectral-index NDVI
```

### 4. Executar no Windows (Prompt de Comando CMD):
```cmd
docker run --rm -it --env-file .env -v "%cd%/inputs:/app/inputs" -v "%cd%/output:/app/output" arbo-process --local saomateus_litoraneo --spectral-index NDVI
```

---

## 7. Diagnóstico e Testes no Container

Para dar total segurança a pesquisadores e avaliadores de que o ambiente está matematicamente e funcionalmente íntegro:

* **Executar a suíte completa de testes automatizados dentro do container:**
  ```bash
  make test
  ```
  *(Executa `uv run pytest`, validando todos os 202 testes unitários e de integração).*

* **Abrir um terminal interativo (Bash) dentro do container:**
  ```bash
  make shell
  ```
  *(Útil para inspecionar arquivos, testar comandos avulsos com `python` ou verificar dados).*

* **Limpar a pasta de saída:**
  ```bash
  make clean-output
  ```

---

## 8. Dúvidas Frequentes e Resolução de Problemas

### 1. Erro de diretório de local não encontrado:
> `Diretório do local de estudo não encontrado: /app/inputs/colatina_saosilvano`

**Causa:** A pasta `inputs/` do host não contém a subpasta com os dados do município selecionado.  
**Solução:** Verifique se os arquivos do município estão presentes em `inputs/<municipio_slug>/` conforme o padrão de nomes (ex: `inputs/colatina_saosilvano`, `inputs/linhares_shell`, etc.).

### 2. Permissão de arquivos criados no Linux:
O `Makefile` injeta automaticamente a flag `--user $(id -u):$(id -g)` no Docker, garantindo que os arquivos gerados em `output/` pertençam ao seu próprio usuário no host e possam ser abertos ou excluídos sem necessidade de `sudo`.

### 3. Como usar um arquivo `.env` personalizado:
Você pode apontar para outro arquivo de variáveis utilizando `ENV_FILE`:
```bash
make run ENV_FILE=meu_ambiente.env LOCAL=linhares
```
