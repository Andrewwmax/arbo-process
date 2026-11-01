"""
Módulo de cálculo e exportação do Funil de Descarte Espacial (Refs: 2.16, M10).
Rastreia a perda e seleção de candidatos ao longo das etapas do pipeline:
1. Pixels vagos no raster
2. Interseção com calçadas
3. Largura mínima de calçada (L_c >= MIN_SIDEWALK_WIDTH)
4. Agrupamento DBSCAN
5. Bloqueios por infraestrutura (total e exclusivo por elemento)
6. Covas aptas (ME_p > 0)
7. Covas com espécies aptas recomendadas
"""

from pathlib import Path
from typing import Dict, Optional, List
import pandas as pd
import geopandas as gpd

from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def calculate_funnel_statistics(
    evaluated_gdf: gpd.GeoDataFrame,
    final_gdf: Optional[gpd.GeoDataFrame] = None,
    initial_counts: Optional[Dict[str, int]] = None,
) -> pd.DataFrame:
    """
    Calcula as estatísticas estruturadas do funil de descarte.
    """
    counts = initial_counts or {}
    total_pixels = counts.get("pixels_vagos", len(evaluated_gdf))
    sobre_calcada = counts.get("sobre_calcada", len(evaluated_gdf))
    lc_min = counts.get("lc_min", len(evaluated_gdf))
    total_covas = len(evaluated_gdf)

    records: List[Dict[str, object]] = [
        {
            "etapa": "pixels_vagos_raster",
            "categoria": "deteccao_inicial",
            "quantidade": total_pixels,
            "pct_total_pixels": 100.0,
            "pct_covas_dbscan": round(total_pixels / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
            "bloqueio_exclusivo": 0,
            "observacao": "Pixels do raster com índice de vegetação abaixo do limiar máximo",
        },
        {
            "etapa": "sobre_calcada",
            "categoria": "filtro_espacial",
            "quantidade": sobre_calcada,
            "pct_total_pixels": round(sobre_calcada / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
            "pct_covas_dbscan": round(sobre_calcada / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
            "bloqueio_exclusivo": 0,
            "observacao": "Pixels vagos contidos no polígono de calçadas urbanas",
        },
        {
            "etapa": "largura_calcada_minima",
            "categoria": "acessibilidade",
            "quantidade": lc_min,
            "pct_total_pixels": round(lc_min / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
            "pct_covas_dbscan": round(lc_min / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
            "bloqueio_exclusivo": 0,
            "observacao": "Centroides em calçadas com largura L_c >= limiar mínimo regulamentar",
        },
        {
            "etapa": "covas_consolidadas_dbscan",
            "categoria": "agrupamento",
            "quantidade": total_covas,
            "pct_total_pixels": round(total_covas / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
            "pct_covas_dbscan": 100.0 if total_covas > 0 else 0.0,
            "bloqueio_exclusivo": 0,
            "observacao": "Covas consolidadas com espaçamento mínimo via DBSCAN",
        },
    ]

    # Analisa bloqueios de infraestrutura (colisao_<chave> == 0 indica colisão)
    col_cols = sorted([c for c in evaluated_gdf.columns if c.startswith("colisao_")])
    for col in col_cols:
        elem_name = col.replace("colisao_", "")
        is_blocked = (evaluated_gdf[col] == 0)
        blocked_total = int(is_blocked.sum())

        other_cols = [c for c in col_cols if c != col]
        if other_cols:
            all_others_free = (evaluated_gdf[other_cols] == 1).all(axis=1)
            blocked_exclusive = int((is_blocked & all_others_free).sum())
        else:
            blocked_exclusive = blocked_total

        pct_covas = round(blocked_total / total_covas * 100.0, 2) if total_covas > 0 else 0.0
        records.append({
            "etapa": f"bloqueio_{elem_name}",
            "categoria": "colisao_infraestrutura",
            "quantidade": blocked_total,
            "pct_total_pixels": round(blocked_total / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
            "pct_covas_dbscan": pct_covas,
            "bloqueio_exclusivo": blocked_exclusive,
            "observacao": f"Bloqueados por {elem_name} (exclusivo: {blocked_exclusive})",
        })

    # Covas aptas (me_p > 0)
    aptas_total = int((evaluated_gdf["me_p"] > 0).sum()) if "me_p" in evaluated_gdf.columns else 0
    records.append({
        "etapa": "covas_aptas_finais",
        "categoria": "aptidao",
        "quantidade": aptas_total,
        "pct_total_pixels": round(aptas_total / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
        "pct_covas_dbscan": round(aptas_total / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
        "bloqueio_exclusivo": 0,
        "observacao": "Covas viáveis livres de colisão rígida com ME_p > 0",
    })

    # Covas com espécies aptas
    if final_gdf is not None and "qtd_especies_aptas" in final_gdf.columns:
        com_especies = int((final_gdf["qtd_especies_aptas"] > 0).sum())
    else:
        com_especies = aptas_total

    records.append({
        "etapa": "covas_com_especies_aptas",
        "categoria": "selecao_botanica",
        "quantidade": com_especies,
        "pct_total_pixels": round(com_especies / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
        "pct_covas_dbscan": round(com_especies / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
        "bloqueio_exclusivo": 0,
        "observacao": "Covas viáveis que receberam recomendação de espécie nativa",
    })

    # Covas aptas com espécie em análise (quando ME_p > 0 mas qtd_especies_aptas == 0)
    if final_gdf is not None and "qtd_especies_aptas" in final_gdf.columns and "me_p" in final_gdf.columns:
        em_analise = int(((final_gdf["me_p"] > 0) & (final_gdf["qtd_especies_aptas"] == 0)).sum())
    else:
        em_analise = max(0, aptas_total - com_especies)

    records.append({
        "etapa": "covas_especie_em_analise",
        "categoria": "selecao_botanica",
        "quantidade": em_analise,
        "pct_total_pixels": round(em_analise / total_pixels * 100.0, 2) if total_pixels > 0 else 0.0,
        "pct_covas_dbscan": round(em_analise / total_covas * 100.0, 2) if total_covas > 0 else 0.0,
        "bloqueio_exclusivo": 0,
        "observacao": "Covas viáveis sem espécie compatível com restrições locais (em análise)",
    })

    return pd.DataFrame(records)


def export_funil_descarte(
    evaluated_gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: Path,
    final_gdf: Optional[gpd.GeoDataFrame] = None,
    initial_counts: Optional[Dict[str, int]] = None,
) -> Path:
    """
    Gera o relatório do funil de descarte, loga no formato de funil textual (M10)
    e exporta funil_<slug>.csv na pasta de execução.
    """
    df_funnel = calculate_funnel_statistics(
        evaluated_gdf=evaluated_gdf,
        final_gdf=final_gdf,
        initial_counts=initial_counts,
    )

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / f"funil_{municipio_slug}.csv"
    df_funnel.to_csv(csv_path, index=False, encoding="utf-8")

    etapas_dict = dict(zip(df_funnel["etapa"], df_funnel["quantidade"]))
    bloqueios = [
        f"{row['etapa'].replace('bloqueio_', '')} {row['quantidade']} ({row['pct_covas_dbscan']}%, exc: {row['bloqueio_exclusivo']})"
        for _, row in df_funnel[df_funnel["categoria"] == "colisao_infraestrutura"].iterrows()
    ]
    bloqueios_str = ", ".join(bloqueios) if bloqueios else "nenhum"

    logger.info(
        f"[Funil de Descarte - {municipio_slug.upper()}] "
        f"pixels vagos {etapas_dict.get('pixels_vagos_raster', 0)} → "
        f"sobre calçada {etapas_dict.get('sobre_calcada', 0)} → "
        f"L_c ≥ MIN {etapas_dict.get('largura_calcada_minima', 0)} → "
        f"DBSCAN {etapas_dict.get('covas_consolidadas_dbscan', 0)} "
        f"→ bloqueados: {bloqueios_str} "
        f"→ aptos {etapas_dict.get('covas_aptas_finais', 0)} "
        f"→ com espécie apta {etapas_dict.get('covas_com_especies_aptas', 0)} "
        f"→ espécie em análise {etapas_dict.get('covas_especie_em_analise', 0)}"
    )

    return csv_path
