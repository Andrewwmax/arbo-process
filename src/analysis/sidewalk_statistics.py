"""
Módulo de Estatísticas e Análise Quantitativa de Calçadas Urbanas (sidewalk_statistics.py).

Calcula a extensão linear e o quantitativo amostral de calçadas a partir dos resultados
da análise geométrica (width_analysis), discriminando:
1. Trechos sem calçada física (< min_real_width, padrão 1.0m);
2. Calçadas reais existentes (>= min_real_width, padrão 1.0m);
3. Calçadas regulamentares / acessíveis (>= min_accessible_width, padrão 1.5m).
"""

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Union, Any, Dict
import geopandas as gpd
import numpy as np

from src.config import (
    SIDEWALK_MIN_REAL_WIDTH,
    SIDEWALK_MIN_ACCESSIBLE_WIDTH,
    SAMPLE_DISTANCE,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


@dataclass
class SidewalkStatsResult:
    """Consolida as métricas lineares, contagens e estatísticas descritivas de calçadas."""
    total_polygons: int
    total_measurements: int
    total_linear_meters: float
    total_linear_km: float

    min_real_width: float
    min_accessible_width: float

    # < min_real_width (Trecho virtual / sem calçada física)
    less_than_real_measurements: int
    less_than_real_linear_meters: float
    less_than_real_linear_km: float
    less_than_real_pct: float

    # >= min_real_width (Calçadas reais existentes)
    real_sidewalks_measurements: int
    real_sidewalks_linear_meters: float
    real_sidewalks_linear_km: float
    real_sidewalks_pct: float

    # >= min_accessible_width (Calçadas acessíveis / regulamentares)
    accessible_sidewalks_measurements: int
    accessible_sidewalks_linear_meters: float
    accessible_sidewalks_linear_km: float
    accessible_sidewalks_pct: float

    # Métricas descritivas da calçada real (>= min_real_width)
    mean_width: float
    median_width: float
    min_width: float
    max_width: float
    std_width: float

    # Propriedades de compatibilidade com nomes de design
    @property
    def less_than_1m_measurements(self) -> int:
        return self.less_than_real_measurements

    @property
    def less_than_1m_linear_meters(self) -> float:
        return self.less_than_real_linear_meters

    @property
    def less_than_1m_linear_km(self) -> float:
        return self.less_than_real_linear_km

    @property
    def less_than_1m_pct(self) -> float:
        return self.less_than_real_pct

    def to_dict(self) -> Dict[str, Any]:
        """Converte a dataclass em dicionário serializável."""
        d = asdict(self)
        d["less_than_1m_measurements"] = self.less_than_1m_measurements
        d["less_than_1m_linear_meters"] = self.less_than_1m_linear_meters
        d["less_than_1m_linear_km"] = self.less_than_1m_linear_km
        d["less_than_1m_pct"] = self.less_than_1m_pct
        return d


def compute_sidewalk_statistics(
    pts_gdf: Optional[gpd.GeoDataFrame],
    centerline_gdf: Optional[gpd.GeoDataFrame] = None,
    calcada_gdf: Optional[Union[gpd.GeoDataFrame, str, Path, int]] = None,
    min_real_width: float = SIDEWALK_MIN_REAL_WIDTH,
    min_accessible_width: float = SIDEWALK_MIN_ACCESSIBLE_WIDTH,
    sample_distance: float = SAMPLE_DISTANCE,
) -> SidewalkStatsResult:
    """
    Computa a extensão linear e o quantitativo amostral de calçadas categorizadas por largura.

    Parâmetros:
    -----------
    pts_gdf : GeoDataFrame dos pontos medidos (saída de width_analysis com coluna 'largura_m').
    centerline_gdf : GeoDataFrame dos eixos centrais das calçadas (com 'comprimento_m' ou geometry.length).
    calcada_gdf : GeoDataFrame original, caminho GPKG ou contagem de feições poligonais de calçada.
    min_real_width : Limiar mínimo em metros para considerar calçada real existente (padrão: 1.0m).
    min_accessible_width : Limiar mínimo em metros para considerar calçada regulamentar/acessível (padrão: 1.5m).
    sample_distance : Passo de amostragem em metros utilizado no traçado (padrão: 2.0m).
    """
    # 1. Resolver contagem de polígonos
    total_polygons = 0
    if isinstance(calcada_gdf, int):
        total_polygons = calcada_gdf
    elif isinstance(calcada_gdf, gpd.GeoDataFrame):
        total_polygons = len(calcada_gdf)
    elif isinstance(calcada_gdf, (str, Path)):
        p = Path(calcada_gdf)
        if p.exists():
            try:
                poly_data = gpd.read_file(p)
                total_polygons = len(poly_data)
            except Exception as e:
                logger.warning(f"[sidewalk_statistics] Falha ao ler vetor de calçadas ({p}): {e}")

    # 2. Verificar se pontos de medição existem e são válidos
    if pts_gdf is None or pts_gdf.empty or "largura_m" not in pts_gdf.columns:
        logger.warning("[sidewalk_statistics] Nenhum ponto de medição válido fornecido para estatísticas.")
        return SidewalkStatsResult(
            total_polygons=total_polygons,
            total_measurements=0,
            total_linear_meters=0.0,
            total_linear_km=0.0,
            min_real_width=min_real_width,
            min_accessible_width=min_accessible_width,
            less_than_real_measurements=0,
            less_than_real_linear_meters=0.0,
            less_than_real_linear_km=0.0,
            less_than_real_pct=0.0,
            real_sidewalks_measurements=0,
            real_sidewalks_linear_meters=0.0,
            real_sidewalks_linear_km=0.0,
            real_sidewalks_pct=0.0,
            accessible_sidewalks_measurements=0,
            accessible_sidewalks_linear_meters=0.0,
            accessible_sidewalks_linear_km=0.0,
            accessible_sidewalks_pct=0.0,
            mean_width=0.0,
            median_width=0.0,
            min_width=0.0,
            max_width=0.0,
            std_width=0.0,
        )

    total_measurements = len(pts_gdf)
    widths = pts_gdf["largura_m"].dropna()

    # 3. Determinar extensão linear total
    if centerline_gdf is not None and not centerline_gdf.empty:
        if "comprimento_m" in centerline_gdf.columns:
            total_linear_meters = float(centerline_gdf["comprimento_m"].sum())
        else:
            total_linear_meters = float(centerline_gdf.geometry.length.sum())
    else:
        total_linear_meters = float(total_measurements * sample_distance)

    # Fallback se extensão calculada for nula ou inválida
    if total_linear_meters <= 0:
        total_linear_meters = float(total_measurements * sample_distance)

    total_linear_km = round(total_linear_meters / 1000.0, 4)
    total_linear_meters = round(total_linear_meters, 2)

    # 4. Segmentação por categorias de largura
    # Categoria 1: < min_real_width (sem calçada física / artificial)
    mask_less = widths < min_real_width
    less_count = int(mask_less.sum())
    less_pct = round((less_count / total_measurements) * 100.0, 2) if total_measurements > 0 else 0.0
    less_meters = round(total_linear_meters * (less_count / total_measurements), 2) if total_measurements > 0 else 0.0
    less_km = round(less_meters / 1000.0, 4)

    # Categoria 2: >= min_real_width (calçadas reais existentes)
    mask_real = widths >= min_real_width
    real_count = int(mask_real.sum())
    real_pct = round((real_count / total_measurements) * 100.0, 2) if total_measurements > 0 else 0.0
    real_meters = round(total_linear_meters * (real_count / total_measurements), 2) if total_measurements > 0 else 0.0
    real_km = round(real_meters / 1000.0, 4)

    # Categoria 3: >= min_accessible_width (calçadas acessíveis / regulamentares)
    mask_acc = widths >= min_accessible_width
    acc_count = int(mask_acc.sum())
    acc_pct = round((acc_count / total_measurements) * 100.0, 2) if total_measurements > 0 else 0.0
    acc_meters = round(total_linear_meters * (acc_count / total_measurements), 2) if total_measurements > 0 else 0.0
    acc_km = round(acc_meters / 1000.0, 4)

    # 5. Métricas descritivas da calçada real (>= min_real_width)
    if real_count > 0:
        real_widths = widths[mask_real]
        mean_w = round(float(real_widths.mean()), 2)
        median_w = round(float(real_widths.median()), 2)
        min_w = round(float(real_widths.min()), 2)
        max_w = round(float(real_widths.max()), 2)
        std_w = round(float(real_widths.std()), 2) if real_count > 1 else 0.0
    else:
        mean_w = median_w = min_w = max_w = std_w = 0.0

    return SidewalkStatsResult(
        total_polygons=total_polygons,
        total_measurements=total_measurements,
        total_linear_meters=total_linear_meters,
        total_linear_km=total_linear_km,
        min_real_width=min_real_width,
        min_accessible_width=min_accessible_width,
        less_than_real_measurements=less_count,
        less_than_real_linear_meters=less_meters,
        less_than_real_linear_km=less_km,
        less_than_real_pct=less_pct,
        real_sidewalks_measurements=real_count,
        real_sidewalks_linear_meters=real_meters,
        real_sidewalks_linear_km=real_km,
        real_sidewalks_pct=real_pct,
        accessible_sidewalks_measurements=acc_count,
        accessible_sidewalks_linear_meters=acc_meters,
        accessible_sidewalks_linear_km=acc_km,
        accessible_sidewalks_pct=acc_pct,
        mean_width=mean_w,
        median_width=median_w,
        min_width=min_w,
        max_width=max_w,
        std_width=std_w,
    )


def format_statistics_table(
    stats: SidewalkStatsResult,
    municipio_slug: Optional[str] = None,
) -> str:
    """
    Formata o resultado estatístico em uma tabela de texto estruturada.
    """
    local_str = f" — {municipio_slug.upper()}" if municipio_slug else ""
    lines = [
        "========================================================================================",
        f"ESTATÍSTICAS DA MALHA DE CALÇADAS URBANAS (EXTENSÃO E LARGURA){local_str}",
        "========================================================================================",
        f"Total de feições (polígonos): {stats.total_polygons}",
        f"Total de seções medidas:      {stats.total_measurements}",
        f"Extensão linear total:        {stats.total_linear_meters:,.2f} m ({stats.total_linear_km:.3f} km)",
        "----------------------------------------------------------------------------------------",
        f"{'Categoria':<38} | {'Medições':>8} | {'Extensão (m)':>12} | {'Extensão (km)':>13} | {'Proporção':>9}",
        "----------------------------------------------------------------------------------------",
        (
            f"{f'Sem calçada física (< {stats.min_real_width:.1f}m)':<38} | "
            f"{stats.less_than_real_measurements:>8} | "
            f"{stats.less_than_real_linear_meters:>12.2f} | "
            f"{stats.less_than_real_linear_km:>13.3f} | "
            f"{stats.less_than_real_pct:>8.2f}%"
        ),
        (
            f"{f'Calçadas reais (>= {stats.min_real_width:.1f}m)':<38} | "
            f"{stats.real_sidewalks_measurements:>8} | "
            f"{stats.real_sidewalks_linear_meters:>12.2f} | "
            f"{stats.real_sidewalks_linear_km:>13.3f} | "
            f"{stats.real_sidewalks_pct:>8.2f}%"
        ),
        (
            f"{f'  Acessíveis / Aptas (>= {stats.min_accessible_width:.1f}m)':<38} | "
            f"{stats.accessible_sidewalks_measurements:>8} | "
            f"{stats.accessible_sidewalks_linear_meters:>12.2f} | "
            f"{stats.accessible_sidewalks_linear_km:>13.3f} | "
            f"{stats.accessible_sidewalks_pct:>8.2f}%"
        ),
        "----------------------------------------------------------------------------------------",
        f"Métricas descritivas das calçadas reais (>= {stats.min_real_width:.1f}m):",
        f"  Largura média:   {stats.mean_width:.2f} m",
        f"  Largura mediana: {stats.median_width:.2f} m",
        f"  Largura mínima:  {stats.min_width:.2f} m",
        f"  Largura máxima:  {stats.max_width:.2f} m",
        f"  Desvio padrão:   {stats.std_width:.2f} m",
        "========================================================================================",
    ]
    return "\n".join(lines)


def export_sidewalk_statistics_artifacts(
    stats: SidewalkStatsResult,
    output_dir: Union[str, Path],
    municipio_slug: Optional[str] = None,
) -> tuple[Path, Path]:
    """
    Exporta os artefatos de estatísticas em formatos TXT formatado e JSON estruturado.

    Retorna:
    --------
    Tuple contendo (txt_path, json_path).
    """
    import json

    out_d = Path(output_dir)
    out_d.mkdir(parents=True, exist_ok=True)

    txt_path = out_d / "estatisticas_calcadas.txt"
    json_path = out_d / "estatisticas_calcadas.json"

    formatted_text = format_statistics_table(stats, municipio_slug=municipio_slug)
    txt_path.write_text(formatted_text, encoding="utf-8")

    json_payload = stats.to_dict()
    if municipio_slug:
        json_payload["municipio_slug"] = municipio_slug

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_payload, f, indent=2, ensure_ascii=False)

    logger.info(
        f"[sidewalk_statistics] Artefatos salvos em {out_d}: "
        f"{txt_path.name}, {json_path.name}"
    )
    return txt_path, json_path
