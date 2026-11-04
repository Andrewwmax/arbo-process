# ==============================================================================
# Dockerfile para arbo-process (Ambiente Isolado de Execução Científica)
# ==============================================================================
# Permite a execução reprodutível em computadores de terceiros (pesquisadores,
# avaliadores, docentes), sem necessidade de instalação local de dependências
# geoespaciais C/C++ ou Python.
# ==============================================================================

FROM python:3.12-slim

# Metadados informativos
LABEL maintainer="Projeto Arborização Urbana"
LABEL description="Pipeline arbo-process para seleção arbórea urbana e análise geoespacial"

# Instalação do gerenciador uv oficial
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Configurações de ambiente para Python e UV
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH" \
    ARBO_DATA_DIR=/app/inputs \
    ARBO_OUTPUT_DIR=/app/output

# Dependências mínimas de sistema para bibliotecas geoespaciais e relatórios
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    libgomp1 \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Diretório de trabalho na raiz do container
WORKDIR /app

# Copia as especificações de dependências para aproveitar cache de build
COPY pyproject.toml uv.lock ./

# Instala as dependências do projeto no ambiente virtual gerenciado pelo uv
RUN uv sync --frozen --no-cache

# Copia todo o código-fonte da aplicação
COPY . /app

# Cria os pontos de montagem para as pastas compartilhadas com o host
RUN mkdir -p /app/inputs /app/output

# Ponto de entrada padrão: executa main.py gerenciado pelo uv
ENTRYPOINT ["uv", "run", "python", "main.py"]
CMD ["--help"]
