# Project Memory: Decisions Log & Handoff Snapshot

## 1. Architectural Decisions Log (AD-NNN)

### AD-001: Incorporação do Processamento de Índices Espectrais a partir de Bandas Fundidas
- **Status:** Approved
- **Data:** 2026-10-05
- **Contexto:** Atualmente, a Etapa 1 recebe opcionalmente rasters monobanda pré-calculados de índices. Há necessidade de integrar diretamente a classe `Indice` de `src/preprocessing/process_raw_bands_to_indice.py` para calcular NDVI, SAVI, OSAVI e MSAVI a partir da cena de 4 bandas (RGB + NIR) fundida com a banda pancromática e recortada pela AOI.
- **Decisão:** Integrar as subclasses de `Indice` (`NDVI`, `SAVI`, `OSAVI`, `MSAVI`) em `src/indices/`, adicionar entrada explícita `--fused-raster-path` e resolução automática por subpasta `raster/*.tif`.
- **Consequências:** Processamento desacoplado, rastreável e compatível com imagens brutas 4 bandas recortadas pela AOI do bairro.

### AD-002: Camada de Limites do Bairro como Fundo Cartográfico das Etapas
- **Status:** Approved
- **Data:** 2026-10-05
- **Contexto:** Os mapas das Etapas 1 a 5 eram renderizados sem o contexto territorial do limite do bairro ao fundo, dificultando a percepção dos limites da AOI em relação às manchas de vegetação e covas.
- **Decisão:** Incorporar a camada vetorial `bairro_gpkg` (`bairro_real.gpkg`) como plano de fundo (`bg_bairro_gdf`) em todos os mapas de etapas (Etapas 1 a 5) com estilo neutro de contorno e preenchimento sutil.
- **Consequências:** Mapas mais legíveis, contexto espacial imediato e total aderência cartográfica.

### AD-003: Estatísticas de Extensão Linear e Contagem de Calçadas
- **Status:** Approved
- **Data:** 2026-10-05
- **Contexto:** O vetor de calçadas foi ajustado para ter no mínimo 1m mesmo onde não há calçada física. É necessário mensurar a extensão linear real das calçadas e quantificar os segmentos $< 1.0\text{m}$, $> 1.0\text{m}$ e $\ge \text{min\_sidewalk\_width}$.
- **Decisão:** Criar módulo de cálculo estatístico linear ao final do pipeline (`sidewalk_statistics.py`) gerando métricas quantitativas e de extensão linear (metros e quilômetros), exibindo nos logs e exportando em TXT e JSON nos outputs da execução.
- **Consequências:** Transparência nos relatórios, quantificação exata de calçadas acessíveis e suporte a decisões de planejamento urbano.

---

## 2. Handoff Snapshot

- **Branch Base:** `dev-arbo` (commit `8f7f12d`)
- **Branches de Features e Status:**
  - `feat/incorporar-processamento-indices` — **CONCLUÍDA** (Pipeline de 4 bandas RGB+NIR, classes Indice, normalização NoData, suporte CLI/ENV).
  - `feat/background-limite-bairro-mapas` — **CONCLUÍDA** (Contorno de bairro renderizado como fundo zorder=2 em todos os mapas de etapas 1 a 5, legenda integrada).
  - `feat/estatisticas-extensao-calcadas` — **CONCLUÍDA** (Módulo `sidewalk_statistics.py`, contagem e extensão m/km categorizada, exibição no `logger.runtime`, artefatos TXT e JSON e anexo aos parâmetros).
- **Status Geral:** Todas as 3 features especificadas sob metodologia `/tlc-spec-driven` foram 100% implementadas, testadas com gates unitários/integração (100 testes aprovados) e commitadas em suas respectivas branches.
