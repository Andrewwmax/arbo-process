# ==============================================================================
# ARBO-PROCESS — MAKEFILE DE AUTOMAÇÃO E GERENCIAMENTO DOCKER
# ==============================================================================
# Facilita a execução reproduzível do pipeline em computadores de pesquisadores,
# professores e avaliadores.
#
# Uso rápido:
#   make build                      -> Constrói a imagem Docker
#   make run                        -> Executa com as configurações padrão
#   make run LOCAL=colatina         -> Executa para um município específico
#   make run LOCAL=linhares INDEX=SAVI -> Executa com parâmetros customizados
#   make run-all                    -> Executa as 4 áreas de estudo em sequência
#   make test                       -> Executa os testes no container
#   make shell                      -> Abre um terminal bash interativo no container
#   make help                       -> Exibe todas as opções disponíveis
# ==============================================================================

.PHONY: help setup build run run-colatina run-linhares run-saomateus run-vitoria \
        run-all run-comparatives run-statistics test shell clean-output

.DEFAULT_GOAL := help

# ------------------------------------------------------------------------------
# 1. CONFIGURAÇÕES DO DOCKER E AMBIENTE
# ------------------------------------------------------------------------------
IMAGE_NAME ?= arbo-process
TAG ?= latest
DOCKER ?= docker
ENV_FILE ?= .env

# Diretório raiz absoluto garantido pelo GNU Make (funciona em qualquer ambiente)
ROOT_DIR ?= $(CURDIR)

# Caminhos no Host (absolutos, garantindo mapeamento correto de volumes)
HOST_INPUTS ?= $(ROOT_DIR)/inputs
HOST_OUTPUT ?= $(ROOT_DIR)/output

# Caminhos no Container
CONTAINER_INPUTS ?= /app/inputs
CONTAINER_OUTPUT ?= /app/output

# Detecção de TTY e permissões de usuário
DOCKER_IT ?= $(shell [ -t 0 ] && echo "-it" || echo "-i")
DOCKER_USER ?= $(shell id -u 2>/dev/null || echo 1000):$(shell id -g 2>/dev/null || echo 1000)

# Resolução dinâmica do arquivo de variáveis (.env) via Make nativo
ENV_ARG = $(if $(wildcard $(ENV_FILE)),--env-file $(ENV_FILE))

# Comando base de execução do Docker com volumes compartilhados e variáveis do .env
DOCKER_RUN_BASE = $(DOCKER) run --rm $(DOCKER_IT) \
    --user $(DOCKER_USER) \
    $(ENV_ARG) \
    -v "$(HOST_INPUTS):$(CONTAINER_INPUTS)" \
    -v "$(HOST_OUTPUT):$(CONTAINER_OUTPUT)"

# ------------------------------------------------------------------------------
# 2. VARIÁVEIS DE EXECUÇÃO PADRÃO (VALORES DEFAULT)
# ------------------------------------------------------------------------------
LOCAL ?= saomateus_litoraneo
INDEX ?= NDVI
FROM_STAGE ?= 1
OVERWRITE ?= true
EXPORT_MAPS ?= true
EXPORT_COMPARATIVES ?= false
EXPORT_STATISTICS ?= false
ONLY_COMPARATIVES ?= false
ONLY_STATISTICS ?= false

# Parâmetros opcionais (vazios por padrão; adicionados ao CLI apenas se definidos)
RESUME_RUN ?=
MAX_INDEX_THRESHOLD ?=
MIN_SIDEWALK_WIDTH ?=
DBSCAN_RADIUS ?=
SAMPLE_DISTANCE ?=
CUSTOM_RASTER ?=
CUSTOM_FUSED_RASTER ?=
CUSTOM_SIDEWALK ?=
CUSTOM_SPECIES ?=
ARGS ?=

# ------------------------------------------------------------------------------
# 3. MONTAGEM DINÂMICA DAS OPÇÕES DE LINHA DE COMANDO (CLI)
# ------------------------------------------------------------------------------
CLI_OPTS := --local $(LOCAL) --spectral-index $(INDEX) --from-stage $(FROM_STAGE)

ifeq ($(OVERWRITE),true)
    CLI_OPTS += --overwrite
else
    CLI_OPTS += --no-overwrite
endif

ifeq ($(EXPORT_MAPS),false)
    CLI_OPTS += --no-export
endif

ifeq ($(EXPORT_COMPARATIVES),true)
    CLI_OPTS += --export-comparatives
endif

ifeq ($(EXPORT_STATISTICS),true)
    CLI_OPTS += --export-statistics
endif

ifeq ($(ONLY_COMPARATIVES),true)
    CLI_OPTS += --only-comparatives
endif

ifeq ($(ONLY_STATISTICS),true)
    CLI_OPTS += --only-statistics
endif

ifneq ($(strip $(RESUME_RUN)),)
    CLI_OPTS += --resume-run $(RESUME_RUN)
endif

ifneq ($(strip $(MAX_INDEX_THRESHOLD)),)
    CLI_OPTS += --max-index-threshold $(MAX_INDEX_THRESHOLD)
endif

ifneq ($(strip $(MIN_SIDEWALK_WIDTH)),)
    CLI_OPTS += --min-sidewalk-width $(MIN_SIDEWALK_WIDTH)
endif

ifneq ($(strip $(DBSCAN_RADIUS)),)
    CLI_OPTS += --dbscan-radius $(DBSCAN_RADIUS)
endif

ifneq ($(strip $(SAMPLE_DISTANCE)),)
    CLI_OPTS += --sample-distance $(SAMPLE_DISTANCE)
endif

ifneq ($(strip $(CUSTOM_RASTER)),)
    CLI_OPTS += --custom-vegetation-raster-path $(CUSTOM_RASTER)
endif

ifneq ($(strip $(CUSTOM_FUSED_RASTER)),)
    CLI_OPTS += --fused-raster-path $(CUSTOM_FUSED_RASTER)
endif

ifneq ($(strip $(CUSTOM_SIDEWALK)),)
    CLI_OPTS += --custom-sidewalk-vector-path $(CUSTOM_SIDEWALK)
endif

ifneq ($(strip $(CUSTOM_SPECIES)),)
    CLI_OPTS += --custom-species-csv-path $(CUSTOM_SPECIES)
endif

ifneq ($(strip $(ARGS)),)
    CLI_OPTS += $(ARGS)
endif

# ------------------------------------------------------------------------------
# 4. ALVOS PRINCIPAIS
# ------------------------------------------------------------------------------

## Inicializa a estrutura de pastas compartilhadas e arquivo .env
setup:
	@mkdir -p inputs output
	@if [ ! -f .env ] && [ -f .env.docker ]; then \
		echo "Criando .env a partir do template .env.docker..."; \
		cp .env.docker .env; \
	fi
	@touch inputs/.gitkeep output/.gitkeep

## Constrói a imagem Docker com o uv
build:
	@echo "Construindo imagem Docker $(IMAGE_NAME):$(TAG)..."
	$(DOCKER) build -t $(IMAGE_NAME):$(TAG) .

## Executa o pipeline com os parâmetros configurados ou passados via CLI
run: setup
	@echo "=========================================================================="
	@echo "ARBO-PROCESS DOCKER: Executando pipeline"
	@echo "Local:          $(LOCAL)"
	@echo "Índice:         $(INDEX)"
	@echo "Estágio Inicial: $(FROM_STAGE)"
	@echo "Env File:       $(ENV_FILE)"
	@echo "Comando montado: python main.py $(CLI_OPTS)"
	@echo "=========================================================================="
	$(DOCKER_RUN_BASE) $(IMAGE_NAME):$(TAG) $(CLI_OPTS)

# ------------------------------------------------------------------------------
# 5. ATALHOS POR LOCALIDADE (MUNICÍPIOS DE ESTUDO)
# ------------------------------------------------------------------------------

## Executa o pipeline para São Mateus (Bairro Litorâneo)
run-saomateus:
	@$(MAKE) run LOCAL=saomateus_litoraneo

## Executa o pipeline para Colatina (Bairro São Silvano)
run-colatina:
	@$(MAKE) run LOCAL=colatina_saosilvano

## Executa o pipeline para Linhares (Bairro Shell)
run-linhares:
	@$(MAKE) run LOCAL=linhares_shell

## Executa o pipeline para Vitória (Ilha do Frade)
run-vitoria:
	@$(MAKE) run LOCAL=vitoria_ilhadofrade

## Executa as 4 áreas de estudo em sequência
run-all:
	@echo ">>> [1/4] Executando São Mateus (Bairro Litorâneo)..."
	@$(MAKE) run LOCAL=saomateus_litoraneo
	@echo ">>> [2/4] Executando Colatina (Bairro São Silvano)..."
	@$(MAKE) run LOCAL=colatina_saosilvano
	@echo ">>> [3/4] Executando Linhares (Bairro Shell)..."
	@$(MAKE) run LOCAL=linhares_shell
	@echo ">>> [4/4] Executando Vitória (Ilha do Frade)..."
	@$(MAKE) run LOCAL=vitoria_ilhadofrade
	@echo ">>> Todas as 4 áreas foram processadas com sucesso!"

# ------------------------------------------------------------------------------
# 6. ATALHOS PARA COMPARATIVOS E ESTATÍSTICAS
# ------------------------------------------------------------------------------

## Gera exclusivamente os painéis comparativos multi-área
run-comparatives:
	@$(MAKE) run ONLY_COMPARATIVES=true

## Gera exclusivamente a consolidação estatística e tabelas LaTeX
run-statistics:
	@$(MAKE) run ONLY_STATISTICS=true

# ------------------------------------------------------------------------------
# 7. DIAGNÓSTICO, TESTES E UTILITÁRIOS
# ------------------------------------------------------------------------------

## Executa a suíte de testes (pytest) dentro do container Docker
test: setup
	@echo "Executando suite de testes dentro do container Docker..."
	$(DOCKER_RUN_BASE) --entrypoint uv $(IMAGE_NAME):$(TAG) run pytest -q -W ignore

## Abre uma sessão de terminal interativa (bash) no container
shell: setup
	@echo "Abrindo terminal interativo no container Docker..."
	$(DOCKER_RUN_BASE) --entrypoint bash $(IMAGE_NAME):$(TAG) -l

## Remove os artefatos gerados na pasta output mantendo .gitkeep
clean-output:
	@echo "Limpando artefatos da pasta output/..."
	@find output/ -mindepth 1 -not -name ".gitkeep" -delete 2>/dev/null || true
	@echo "Pasta output/ limpa."

# ------------------------------------------------------------------------------
# 8. AJUDA E DOCUMENTAÇÃO CLI
# ------------------------------------------------------------------------------

## Exibe este menu de ajuda detalhado
help:
	@echo "=========================================================================="
	@echo "ARBO-PROCESS — GERENCIAMENTO DE EXECUÇÃO VIA DOCKER & MAKE"
	@echo "=========================================================================="
	@echo "Comandos Principais:"
	@echo "  make build                     Constrói a imagem Docker com o uv"
	@echo "  make setup                     Cria as pastas inputs/ e output/ e .env"
	@echo "  make run                       Executa o pipeline com os valores default"
	@echo "  make test                      Roda a suíte completa de testes no container"
	@echo "  make shell                     Abre um terminal bash dentro do container"
	@echo "  make clean-output              Limpa arquivos gerados na pasta output/"
	@echo ""
	@echo "Atalhos por Município:"
	@echo "  make run-saomateus             Executa São Mateus (saomateus_litoraneo)"
	@echo "  make run-colatina              Executa Colatina (colatina_saosilvano)"
	@echo "  make run-linhares              Executa Linhares (linhares_shell)"
	@echo "  make run-vitoria               Executa Vitória (vitoria_ilhadofrade)"
	@echo "  make run-all                   Executa os 4 municípios em lote"
	@echo ""
	@echo "Atalhos de Pós-Processamento:"
	@echo "  make run-comparatives          Gera apenas painéis comparativos multi-área"
	@echo "  make run-statistics            Gera apenas consolidação estatística e LaTeX"
	@echo ""
	@echo "Exemplos de Customização via Linha de Comando:"
	@echo "  make run LOCAL=colatina INDEX=SAVI"
	@echo "  make run LOCAL=linhares FROM_STAGE=4"
	@echo "  make run OVERWRITE=false EXPORT_MAPS=false"
	@echo "  make run ARGS=\"--help\""
	@echo ""
	@echo "Variáveis Suportadas no Make:"
	@echo "  LOCAL                  Município/local (default: saomateus_litoraneo)"
	@echo "  INDEX                  Índice espectral (NDVI, SAVI, OSAVI, MSAVI)"
	@echo "  FROM_STAGE             Estágio inicial (1 a 5, default: 1)"
	@echo "  OVERWRITE              Sobrescrever rasters (true/false, default: true)"
	@echo "  EXPORT_MAPS            Exportar mapas PNG/PDF/SVG (true/false, default: true)"
	@echo "  EXPORT_COMPARATIVES    Exportar comparativos (true/false, default: false)"
	@echo "  EXPORT_STATISTICS      Exportar estatísticas LaTeX (true/false, default: false)"
	@echo "  ONLY_COMPARATIVES      Executar apenas comparativos e sair (true/false)"
	@echo "  ONLY_STATISTICS        Executar apenas consolidação e sair (true/false)"
	@echo "  ENV_FILE               Arquivo de ambiente customizado (default: .env)"
	@echo "  ARGS                   Argumentos extras livres repassados ao main.py"
	@echo "=========================================================================="
