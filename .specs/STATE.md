# Project Memory: Decisions Log & Handoff Snapshot

## 1. Architectural Decisions Log (AD-NNN)

### AD-001: Incorporação do Processamento de Índices Espectrais a partir de Bandas Fundidas
- **Status:** Implemented (Merged in dev-arbo)
- **Data:** 2026-10-05
- **Contexto:** Atualmente, a Etapa 1 recebe opcionalmente rasters monobanda pré-calculados de índices. Há necessidade de integrar diretamente a classe `Indice` de `src/preprocessing/process_raw_bands_to_indice.py` para calcular NDVI, SAVI, OSAVI e MSAVI a partir da cena de 4 bandas (RGB + NIR) fundida com a banda pancromática e recortada pela AOI.
- **Decisão:** Integrar as subclasses de `Indice` (`NDVI`, `SAVI`, `OSAVI`, `MSAVI`) em `src/indices/`, adicionar entrada explícita `--fused-raster-path` e resolução automática por subpasta `raster/*.tif`.
- **Consequências:** Processamento desacoplado, rastreável e compatível com imagens brutas 4 bandas recortadas pela AOI do bairro.

### AD-002: Camada de Limites do Bairro como Fundo Cartográfico das Etapas
- **Status:** Implemented (Merged in dev-arbo)
- **Data:** 2026-10-05
- **Contexto:** Os mapas das Etapas 1 a 5 eram renderizados sem o contexto territorial do limite do bairro ao fundo, dificultando a percepção dos limites da AOI em relação às manchas de vegetação e covas.
- **Decisão:** Incorporar a camada vetorial `bairro_gpkg` (`bairro_real.gpkg`) como plano de fundo (`bg_bairro_gdf`) em todos os mapas de etapas (Etapas 1 a 5) com estilo neutro de contorno e preenchimento sutil.
- **Consequências:** Mapas mais legíveis, contexto espacial imediato e total aderência cartográfica.

### AD-003: Estatísticas de Extensão Linear e Contagem de Calçadas
- **Status:** Implemented (Merged in dev-arbo)
- **Data:** 2026-10-05
- **Contexto:** O vetor de calçadas foi ajustado para ter no mínimo 1m mesmo onde não há calçada física. É necessário mensurar a extensão linear real das calçadas e quantificar os segmentos $< 1.0\text{m}$, $> 1.0\text{m}$ e $\ge \text{min\_sidewalk\_width}$.
- **Decisão:** Criar módulo de cálculo estatístico linear ao final do pipeline (`sidewalk_statistics.py`) gerando métricas quantitativas e de extensão linear (metros e quilômetros), exibindo nos logs e exportando em TXT e JSON nos outputs da execução.
- **Consequências:** Transparência nos relatórios, quantificação exata de calçadas acessíveis e suporte a decisões de planejamento urbano.

### AD-004: Plotagem Completa de Restrições e Infraestrutura na Matriz de Decisão (Etapa 4)
- **Status:** Implemented
- **Data:** 2026-10-06
- **Contexto:** A prancha da Etapa 4 renderizava apenas os centroides avaliados, omitindo as feições físicas da infraestrutura (postes, fiação BT/MT, água, esgoto, gás, bueiros) e seus buffers de exclusão rígida ($C_i = 0$), impedindo a auditabilidade visual das inaptidões. Além disso, a rede de gás não possuía buffer no pipeline.
- **Decisão:** 
  1. Integrar camada de gás (`KEYWORDS_GAS`, buffer padrão `BUFFER_GAS_M=3.0` no `.env` e CLI).
  2. Plotar infraestrutura física com linhas/pontos finos ($lw=0.8$) e buffers como polígonos translúcidos ($\alpha=0.25$) com cores fixas determinísticas (Postes `#333333`, BT `#E65100`, MT `#B71C1C`, Água `#1976D2`, Esgoto `#5D4037`, Gás `#8E24AA`, Bueiros `#0097A7`).
  3. Renderizar centroides com classificação binária (Apto `#2E7D32` vs. Inapto `#D32F2F`).
  4. Persistir no GeoPackage `matriz_decisao_<local>.gpkg` as camadas físicas e buffers poligonais além dos centroides.
  5. Tratamento resiliente/condicional para camadas ausentes em diferentes municípios.
- **Consequências:** Visualização cartográfica compreensível, auditabilidade direta dos conflitos espaciais e exportação GPKG multifinalitária com 7 camadas vetoriais.

### AD-005: Classificador Multicritério de Espécies Arbóreas e Listagem Completa de Opções (Etapa 5)
- **Status:** Implemented (Merged in dev-arbo)
- **Data:** 2026-10-06
- **Contexto:** A Etapa 5 atribuía uma única espécie (`iloc[0]`) para perfis idênticos, gerando monocultura extrema no bairro e sem fornecer ao planejador a lista de todas as espécies compatíveis com as restrições de cada ponto.
- **Decisão:**
  1. Desenvolver classificador multicritério completo avaliando as 45 variáveis da obra *Espécies Arbóreas Brasileiras* (regras de copa vs calçada, altura vs fiação, DAP vs calçada, raiz vs tubulações, bifurcação $\ge 1.8\text{m}$, tolerância a podas, exclusão estrita de espinhos, frutos $> 50\text{mm}$, toxicidade e caducifólia perto de bueiros).
  2. Registrar para cada ponto a contagem (`qtd_especies_aptas`) e a relação completa formatada (`lista_especies_aptas`).
  3. Ranquear e salvar em colunas dedicadas do GPKG/CSV as 5 melhores alternativas (`especie_opcao_1` a `especie_opcao_5`), designando a principal como `especie_recomendada`.
  4. Atualizar prancha cartográfica da Etapa 5 para mapear as Top 5 espécies com cores fixas distintas, agregando eventuais excedentes como "Outras espécies nativas recomendadas", preservando 100% dos dados no GPKG e CSV.
- **Consequências:** Fim da monocultura arbitrária, diversificação ecológica informada e flexibilidade operacional para gestores públicos.

### AD-006: Consolidação Automática de Estatísticas em CSV e Preenchimento de LaTeX
- **Status:** Implemented
- **Data:** 2026-10-09
- **Contexto:** Os resultados empíricos das 4 áreas de estudo encontram-se dispersos nas pastas de execução em `Outputs/`. É indispensável dispor de um consolidador em CSV e gerador automatizado de documento LaTeX preenchido a partir do modelo textual `tabelas.tex` para alimentar o manuscrito científico, acionável via CLI sem alterar códigos pré-existentes.
- **Decisão:** Criar módulo `src/export/consolidar_estatisticas_latex.py` que detecta as últimas execuções de cada município, extrai indicadores das 4 dimensões analíticas, exporta 4 CSVs e realiza o preenchimento cirúrgico das tabelas e menções numéricas em `tabelas_preenchidas.tex`, integrando flags `--export-statistics` e `--only-statistics` em `main.py`.
- **Consequências:** Rastreabilidade estrita, reprodutibilidade científica e integração perfeita dos dados empíricos no documento LaTeX.

---

## 2. Handoff Snapshot

- **Branch Base:** `dev-arbo`
- **Branch Atual:** `feat/exportar-estatisticas-consolidacao-latex`
- **Status da Feature:** Concluída e validada (136/136 testes passando, geração de 4 CSVs e `tabelas_preenchidas.tex` em Outputs/ e src/export/, flags `--export-statistics` e `--only-statistics` operacionais). Pronta para merge em `dev-arbo`.
- **Status Geral:** Features 1 a 6 concluídas com sucesso.
