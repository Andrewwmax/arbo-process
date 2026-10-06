# Feature Design: Estatísticas e Contagem Linear de Extensão de Calçadas

**Feature:** `03-estatisticas-extensao-calcadas`  
**Spec:** `spec.md`  

---

## 1. Visão Geral da Arquitetura

```mermaid
graph TD
    subgraph Entrada de Dados da Análise de Calçadas
        WIDTH_RES["analyze_polygon_width()"] --> PTS["pts_gdf (largura_m, sample_distance)"]
        WIDTH_RES --> CENTERLINE["centerline_gdf (comprimento_m)"]
        WIDTH_RES --> POLYS["calcada_gpkg (feições poligonais)"]
        ENV_REAL["ENV: ARBO_SIDEWALK_MIN_REAL_WIDTH (1.0m)"] --> PARAMS["Limiares"]
        ENV_ACC["ENV: ARBO_SIDEWALK_MIN_ACCESSIBLE_WIDTH (1.5m)"] --> PARAMS
        CLI_PARAM["CLI: --min-real-sidewalk-width / min_sidewalk_width"] --> PARAMS
    end

    subgraph Módulo de Estatísticas (src/analysis/sidewalk_statistics.py)
        PTS --> ENGINE["compute_sidewalk_statistics()"]
        CENTERLINE --> ENGINE
        POLYS --> ENGINE
        CLI_PARAM --> ENGINE

        ENGINE --> BUCKET_LESS1["Trecho Inexistente / Virtual: L_c < 1.0m (Filtro Exclusão)"]
        ENGINE --> BUCKET_GE1["Calçada Real Existente: L_c >= 1.0m"]
        ENGINE --> BUCKET_ACCESSIBLE["Calçada Acessível / Apta: L_c >= min_sidewalk_width (1.5m)"]
        
        ENGINE --> METRICS["Cálculo Linear (m, km, %), Contagem de Amostras e Métricas Descritivas"]
    end

    subgraph Relatórios e Exportação
        METRICS --> CONSOLE["logger.runtime() (Tabela formatada no console)"]
        METRICS --> JSON_ART["Outputs/<run>/estatisticas_calcadas.json"]
        METRICS --> TXT_ART["Outputs/<run>/estatisticas_calcadas.txt"]
        METRICS --> PARAMS_TXT["Anexado ao parametros_execucao.txt"]
    end
```

---

## 2. Metodologia de Cálculo Linear e Agrupamento

### 2.1. Racional da Extensão Linear
O vetor `centerline_gdf` contém o traçado do eixo central das calçadas, discretizado a cada `sample_distance` (padrão $2.0\,\text{m}$) em `pts_gdf`.
Para garantir consistência estrita:
1. **Extensão Linear por Amostragem:** Cada ponto de medição $i$ representa uma extensão linear de comprimento $\Delta s_i = \text{sample\_distance}$ (com ajuste proporcional ao comprimento exato de cada ramo da linha central).
2. **Proporcionalidade Direta:**
   $$\text{Extensão}_{(\text{filtro})} = \sum_{p \in \text{filtro}} \Delta s_p = \text{Extensão Total} \times \frac{N_{\text{filtro}}}{N_{\text{total}}}$$
3. **Agrupamentos Obrigatórios:**
   - **$< 1.0\,\text{m}$ (Sem calçada física / artificial):** Segmentos onde o espaço urbano não dispõe de calçada real (desconsiderado na malha caminhável).
   - **$\ge 1.0\,\text{m}$ (Calçadas reais existentes):** Toda calçada física presente no meio urbano.
   - **$\ge \text{min\_sidewalk\_width}$ (padrão $1.5\,\text{m}$, Calçadas acessíveis/regulamentares):** Calçadas que atendem ao gabarito para pedestres e aptidão ao plantio.

---

## 3. Componentes e Estrutura de Dados

### 3.1. Dataclass de Estatísticas (`src/analysis/sidewalk_statistics.py`)

```python
@dataclass
class SidewalkStatsResult:
    total_polygons: int
    total_measurements: int
    total_linear_meters: float
    total_linear_km: float

    # < 1.0m (Descartadas / Não existentes)
    less_than_1m_measurements: int
    less_than_1m_linear_meters: float
    less_than_1m_linear_km: float
    less_than_1m_pct: float

    # >= 1.0m (Calçadas reais existentes)
    real_sidewalks_measurements: int
    real_sidewalks_linear_meters: float
    real_sidewalks_linear_km: float
    real_sidewalks_pct: float

    # >= min_sidewalk_width (Calçadas acessíveis / regulamentares)
    min_width_threshold: float
    accessible_sidewalks_measurements: int
    accessible_sidewalks_linear_meters: float
    accessible_sidewalks_linear_km: float
    accessible_sidewalks_pct: float

    # Métricas descritivas da calçada real (>= 1.0m)
    mean_width: float
    median_width: float
    min_width: float
    max_width: float
    std_width: float
```

### 3.2. Funções de Exportação e Formatação
- `compute_sidewalk_statistics(pts_gdf, centerline_gdf, calcada_gpkg, min_sidewalk_width) -> SidewalkStatsResult`
- `format_statistics_table(stats: SidewalkStatsResult) -> str`
- `export_sidewalk_statistics_artifacts(stats: SidewalkStatsResult, output_dir: Path) -> Tuple[Path, Path]`

### 3.3. Integração no `main.py`
Ao final de `run_pipeline`:
1. Chama `compute_sidewalk_statistics(...)` utilizando os resultados de `width_res`.
2. Emite o bloco no console via `logger.runtime()`.
3. Salva `estatisticas_calcadas.txt` e `estatisticas_calcadas.json` em `run_output_dir`.
4. Anexa a tabela ao final de `parametros_execucao.txt`.

---

## 4. Edge Cases e Resiliência
- Se `pts_gdf` estiver vazio (calçadas não processadas ou vazias): retorna objeto com zeros e mensagem informativa no log sem lançar exceção.
- Se nenhuma calçada for $\ge 1.0\,\text{m}$: valores reais zerados e aviso explícito emitido.
