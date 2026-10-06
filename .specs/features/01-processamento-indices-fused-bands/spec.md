# Feature Specification: Incorporação do Processamento de Índices Espectrais a partir de Bandas Fundidas

**Branch:** `feat/incorporar-processamento-indices`  
**Referência:** `src/preprocessing/process_raw_bands_to_indice.py`  
**Status:** In Design  

---

## 1. Problem Statement

Atualmente, o pipeline de arborização urbana pode ler rasters monobanda pré-calculados em `03_Dados_e_Bases/<local>/indice/`. No entanto, o fluxo operacional de sensoriamento remoto gera primariamente o produto fundido multiespectral CBERS-4A de 4 bandas (Vermelho, Verde, Azul e Infravermelho Próximo — RGB+NIR) com 2 metros de resolução, recortado pela Área de Interesse (AOI) do bairro e armazenado em `03_Dados_e_Bases/<local>/raster/*.tif`.

É necessário incorporar o motor de cálculo da classe `Indice` (e subclasses `NDVI`, `SAVI`, `OSAVI`, `MSAVI`) de `src/preprocessing/process_raw_bands_to_indice.py` diretamente ao pipeline, fornecendo um ponto de entrada formal para o arquivo de bandas fundidas e gerando deterministicamente os índices espectrais de entrada.

---

## 2. Goals

- [ ] Disponibilizar um ponto de entrada explícito via CLI (`--fused-raster-path`) e `.env` (`ARBO_FUSED_RASTER_PATH`) para a imagem de 4 bandas fundidas (RGB + NIR) recortada pela AOI.
- [ ] Incorporar a hierarquia de classes `Indice` de `process_raw_bands_to_indice.py` para processar bandas brutas com tratamento robusto de NoData, NaNs, divisões por zero e limitação ao intervalo $[-1.0, 1.0]$.
- [ ] Implementar resolução automática transparente: se `--fused-raster-path` não for passado, resolver automaticamente o arquivo em `03_Dados_e_Bases/<local>/raster/*.tif`.
- [ ] Alimentar as etapas seguintes do pipeline (Etapa 2: extração de pixels vagos) com o raster de índice gerado.

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Algoritmo de fusão pancromática (Pansharpening/Gram-Schmidt) | A fusão e o recorte por AOI já são realizados previamente via QGIS/GDAL, gerando a imagem de 4 bandas com 2m de resolução. |
| Novos índices não botânicos (ex: NDWI hídrico, NDBI urbano) | O escopo do projeto restringe-se estritamente aos índices de vegetação: NDVI, SAVI, OSAVI e MSAVI. |

---

## 4. Assumptions & Open Questions

| Decisão / Premissa | Padrão Adotado | Racional | Confirmado? |
|---|---|---|---|
| Mapeamento padrão de bandas CBERS-4A | Banda 3 = Red, Banda 4 = NIR | Padrão dos produtos WPM CBERS-4A (B1=Azul, B2=Verde, B3=Vermelho, B4=NIR). | Sim |
| Valor de NoData nos rasters gerados | -9999.0 | Padrão já estabelecido em `process_raw_bands_to_indice.py`. | Sim |
| Diretório de saída dos índices gerados | `Outputs/<run_dir>/01_Indices_Vegetacao/` | Isolamento por execução datetime + slug. | Sim |

---

## 5. User Stories

### P1: Entrada de Raster Fundido e Cálculo Automatizado de Índices ⭐ MVP

**User Story**: Como pesquisador/operador do pipeline, quero fornecer uma imagem CBERS-4A de 4 bandas fundidas (RGB+NIR) recortada pela AOI para que o pipeline calcule o índice de vegetação selecionado (NDVI, SAVI, OSAVI, MSAVI) automaticamente usando a classe `Indice`.

**Why P1**: Elimina a necessidade de pré-gerar manualmente arquivos monobanda fora do pipeline, tornando o fluxo 100% integrado a partir da cena de 4 bandas.

**Acceptance Criteria (EARS)**:
1. The system SHALL accept a 4-band GeoTIFF file containing RGB + NIR bands fused and clipped to AOI via CLI flag `--fused-raster-path` or environment variable `ARBO_FUSED_RASTER_PATH`.
2. WHERE `--fused-raster-path` is not explicitly provided, the system SHALL automatically search and resolve the fused 4-band GeoTIFF in `03_Dados_e_Bases/<local>/raster/*.tif`.
3. WHEN a 4-band fused raster is processed, the system SHALL compute the specified spectral index using the `Indice` classes (`NDVI`, `SAVI`, `OSAVI`, `MSAVI`) from `src/preprocessing/process_raw_bands_to_indice.py`.
4. The system SHALL mask NoData pixels, zero values and division singularities, restricting valid index values strictly to $[-1.0, 1.0]$ with `NODATA_VALUE = -9999.0`.
5. IF the input GeoTIFF has fewer bands than required for Red and NIR, THEN the system SHALL raise a descriptive `ValueError` and log an error message before stopping.
6. The system SHALL export the computed index GeoTIFF with EPSG:31984 CRS, original geotransform, and LZW compression to the execution output directory.

---

## 6. Requirement Traceability

| Requirement ID | Story | Componente | Status |
|---|---|---|---|
| IND-01 | P1 | CLI & Config (`--fused-raster-path`, `ARBO_FUSED_RASTER_PATH`) | Pending |
| IND-02 | P1 | Resolução de caminhos (`resolve_municipality_data_paths`) | Pending |
| IND-03 | P1 | Integração da classe `Indice` (`src/indices/`) | Pending |
| IND-04 | P1 | Processamento matricial com NoData seguro e clipping $[-1, 1]$ | Pending |
| IND-05 | P1 | Validação de quantidade de bandas e exceções | Pending |
| IND-06 | P1 | Exportação GeoTIFF e integração com a Etapa 2 | Pending |

---

## 7. Success Criteria

- [ ] Execução com `python main.py --local colatina_saosilvano --spectral-index NDVI` calcula o NDVI diretamente de `COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif`.
- [ ] Estatísticas de pixels válidos (mínimo, máximo, média) reportadas no log.
- [ ] 100% dos testes unitários e de integração aprovados.
