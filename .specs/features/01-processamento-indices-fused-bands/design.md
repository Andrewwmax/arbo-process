# Feature Design: Incorporação do Processamento de Índices a partir de Bandas Fundidas

**Feature:** `01-processamento-indices-fused-bands`  
**Spec:** `spec.md`  

---

## 1. Visão Geral da Arquitetura

```mermaid
graph TD
    subgraph Entrada de Dados
        CLI["CLI: --fused-raster-path"]
        ENV["ENV: ARBO_FUSED_RASTER_PATH"]
        AUTO["Busca Automática: 03_Dados_e_Bases/local/raster/*.tif"]
        CLI --> RESOLVE["resolve_municipality_data_paths()"]
        ENV --> RESOLVE
        AUTO --> RESOLVE
    end

    subgraph Motor de Cálculo (Classe Indice)
        RESOLVE -->|Caminho do Raster 4 Bandas| PIPELINE["preprocess_and_calculate_index()"]
        PIPELINE --> READER["rasterio.open(4 bandas)"]
        READER --> EXTRACT["Extrai Banda 3 (Red) e Banda 4 (NIR)"]
        EXTRACT --> ENGINE["Indice.processar(red, nir)"]
        
        ENGINE --> NDVI["NDVI: (nir - red) / (nir + red)"]
        ENGINE --> SAVI["SAVI: ((nir - red) * 1.5) / (nir + red + 0.5)"]
        ENGINE --> OSAVI["OSAVI: (nir - red) / (nir + red + 0.16)"]
        ENGINE --> MSAVI["MSAVI: (2*nir + 1 - sqrt((2*nir+1)^2 - 8*(nir-red))) / 2"]
    end

    subgraph Tratamento e Exportação
        NDVI --> POST["NoData (-9999.0) + Clip [-1.0, 1.0]"]
        SAVI --> POST
        OSAVI --> POST
        MSAVI --> POST
        POST --> GEOEXPORT["Exporta GeoTIFF Monocanal Float32 (LZW, EPSG:31984)"]
        GEOEXPORT --> ETAPA2["Etapa 2: Extração de Pixels Vagos e Mascaramento"]
    end
```

---

## 2. Componentes e Interfaces

### 2.1. Unificação das Classes de Cálculo (`src/indices/`)
Reutilizar a classe abstrata `Indice` e suas especializações (`NDVI`, `SAVI`, `OSAVI`, `MSAVI`) de `src/preprocessing/process_raw_bands_to_indice.py`, tornando-a o backend padrão de cálculo em `src/indices/spectral.py`.

```python
class Indice(ABC):
    NODATA_VALUE: float = -9999.0

    @abstractmethod
    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        pass

    def processar(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        # Validação NoData, clipping [-1.0, 1.0], tratamento de NaN/Inf
```

### 2.2. Configuração e Variáveis de Ambiente (`src/config.py`)
- Adicionar:
  - `FUSED_RASTER_PATH: str = get_env("ARBO_FUSED_RASTER_PATH", "", str)`
  - `KEYWORDS_FUSED_RASTER: List[str] = _parse_list(get_env("ARBO_KEYWORDS_FUSED_RASTER", "raster/*.tif,*.tif", str))`

### 2.3. Resolução de Caminhos (`main.py` & `src/utils.py`)
Em `resolve_municipality_data_paths`:
1. Verificar se `custom_fused_raster_path` ou `ARBO_FUSED_RASTER_PATH` foi especificado e existe.
2. Caso contrário, buscar na subpasta `location_dir / "raster"` por arquivos `.tif` com 4 bandas.
3. Se encontrado, adicionar em `paths["fused_raster_tif"]`.
4. Adicionar log `logger.trace("[resolve_data_paths] fused_raster_tif: ...")`.

### 2.4. Integração na Etapa 1 do Pipeline (`main.py`)
Na Etapa 1 de `run_pipeline`:
- Se `paths["fused_raster_tif"]` estiver presente e for 4 bandas:
  - Invoca o cálculo via `Indice.processar()`.
  - Salva o arquivo de índice monocanal Float32 gerado em `Outputs/<run_dir>/01_Indices_Vegetacao/`.
  - Alimenta as etapas 2 a 5 com o raster gerado.
- Se o usuário fornecer diretamente um raster monobanda de índice (compatibilidade retroativa), continua operando sem quebra.

---

## 3. Segurança e Tratamento de Erros

1. **Validação de Bandas:** Se `src.count < 4`, registrar mensagem de erro claro com as bandas presentes e interromper com `ValueError`.
2. **Prevenção de Divisão por Zero:** `np.errstate(divide="ignore", invalid="ignore")` com máscara de denominadores nulos e NoData.
3. **Preservação de Metadados Cartográficos:** O perfil raster (CRS, transform, nodata, dimensões) é estritamente herdado da imagem de entrada.
