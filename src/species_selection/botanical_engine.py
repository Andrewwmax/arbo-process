"""
Módulo de Seleção e Ranqueamento Botânico Automatizado por Município.

Foco na Etapa 5: Realiza a filtragem lógica relacional entre os centroides viáveis (ME_p > 0)
e a tabela de espécies nativas do município correspondente, aplicando as 5 regras de decisão
e ranqueando a Espécie Ideal.
"""

import re
from typing import Dict, Any, List, Optional, Tuple, Union
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd

from src.config import (
    get_output_dir,
    MIN_SIDEWALK_WIDTH,
    MAX_TREE_HEIGHT_UNDER_WIRING,
    VALID_ROOT_TYPES,
    EXCLUDED_TOXICITY,
    EXCLUDED_FOLIAGE_NEAR_DRAIN,
    SCORE_BONUS_FAUNA,
    SCORE_BONUS_GROWTH,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def parse_numeric_value(val: Any, take_max: bool = True) -> Optional[float]:
    """
    Extrai determinísticamente um valor numérico de strings, faixas ou números escalares.
    Exemplos:
      - "18 a 43" -> 43.0 (se take_max=True) ou 18.0 (se take_max=False)
      - "5 a 7" -> 7.0 (ou 5.0)
      - "130 - 250" -> 250.0 (ou 130.0)
      - "25" -> 25.0
      - "2,5" -> 2.5
      - 25.0 -> 25.0
      - None / "Não descrita" / NaN -> None
    """
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (int, float, np.number)):
        return float(val)
    val_str = str(val).strip()
    if not val_str:
        return None
    # Substitui vírgula decimal entre dígitos por ponto
    normalized = re.sub(r'(\d+),(\d+)', r'\1.\2', val_str)
    numbers = [float(n) for n in re.findall(r'\d+(?:\.\d+)?', normalized)]
    if not numbers:
        return None
    return max(numbers) if take_max else min(numbers)


def parse_fruit_length_mm(val: Any) -> Optional[float]:
    """Extrai o comprimento máximo do fruto em milímetros."""
    return parse_numeric_value(val, take_max=True)


def parse_bifurcation_height_m(val: Any) -> Optional[float]:
    """Extrai a altura mínima da primeira bifurcação em metros."""
    return parse_numeric_value(val, take_max=False)


def parse_dap_cm(val: Any) -> Optional[float]:
    """Extrai o diâmetro máximo do tronco (DAP) em centímetros."""
    return parse_numeric_value(val, take_max=True)


def parse_tree_height_m(val: Any) -> Optional[float]:
    """Extrai a altura máxima comum da árvore em metros."""
    return parse_numeric_value(val, take_max=True)


def parse_boolean_flag(val: Any) -> bool:
    """Converte valores booleanos, numéricos ou textuais para booleano seguro."""
    if val is None or pd.isna(val):
        return False
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, float, np.number)):
        return bool(val != 0)
    s = str(val).strip().lower()
    return s in ("true", "1", "sim", "s", "yes", "t", "presente")


def parse_pruning_tolerance(val: Any) -> float:
    """Normaliza a tolerância à poda para um valor numérico de 0 a 5."""
    if val is None or pd.isna(val):
        return 0.0
    if isinstance(val, (int, float, np.number)):
        return float(val)
    s = str(val).strip().lower()
    mapping = {
        "alta": 3.0,
        "muito alta": 4.0,
        "media": 2.0,
        "média": 2.0,
        "moderada": 2.0,
        "baixa": 1.0,
        "nenhuma": 0.0,
    }
    for k, v in mapping.items():
        if k in s:
            return v
    nums = [float(n) for n in re.findall(r'\d+(?:\.\d+)?', s)]
    return nums[0] if nums else 0.0



def filter_species_for_site(df_species: pd.DataFrame, site_params: Dict[str, Any]) -> pd.DataFrame:
    """
    Aplica as regras de associação lógica para selecionar espécies aptas a um local específico.
    """
    filtered = df_species.copy()
    
    if site_params.get("largura_calcada_m", 0.0) < MIN_SIDEWALK_WIDTH:
        return pd.DataFrame(columns=df_species.columns)
        
    if site_params.get("fiacao_presente", False):
        filtered = filtered[filtered["dimensoes_altura_maxima_comum_m"] <= MAX_TREE_HEIGHT_UNDER_WIRING]
        
    if site_params.get("tubulacao_proxima", False):
        filtered = filtered[filtered["infraestrutura_tipo_de_raiz"].isin(VALID_ROOT_TYPES)]
        
    if "seguranca_alergenicidade_toxicidade" in filtered.columns:
        filtered = filtered[filtered["seguranca_alergenicidade_toxicidade"] != EXCLUDED_TOXICITY]
        
    if site_params.get("bueiro_proximo", False):
        filtered = filtered[filtered["morfologia_tipo_de_folhagem"] != EXCLUDED_FOLIAGE_NEAR_DRAIN]
        
    return filtered


def rank_species(df_species: pd.DataFrame) -> pd.DataFrame:
    """
    Ranquear a lista de espécies aptas utilizando critérios ecológicos e de manejo:
    1. Atratividade para avifauna (contém Passaros / Mamiferos) -> +SCORE_BONUS_FAUNA pontos
    2. Ritmo de crescimento (Medio ou Rapido) -> +SCORE_BONUS_GROWTH ponto
    """
    if df_species.empty:
        return df_species
        
    ranked = df_species.copy()
    scores = []
    
    for idx, row in ranked.iterrows():
        score = 0
        fauna = str(row.get("ecologia_local_atracao_de_fauna", ""))
        ritmo = str(row.get("manejo_urbano_ritmo_de_crescimento", ""))
        
        if "Passaros" in fauna or "Mamiferos" in fauna:
            score += SCORE_BONUS_FAUNA
        if "Rapido" in ritmo or "Medio" in ritmo:
            score += SCORE_BONUS_GROWTH
            
        scores.append(score)
        
    ranked["score_ranking"] = scores
    ranked = ranked.sort_values(by="score_ranking", ascending=False)
    return ranked


def select_best_species_for_centroids(
    centroids_gdf: gpd.GeoDataFrame,
    species_df: pd.DataFrame,
) -> gpd.GeoDataFrame:
    """
    Associa a Espécie Ideal (e a segunda opção) a cada centroide viável (ME_p > 0).
    Utiliza memoização por combinação de parâmetros para alta performance.
    """
    result_gdf = centroids_gdf.copy()
    
    result_gdf["especie_ideal"] = None
    result_gdf["especie_segunda_opcao"] = None
    result_gdf["score_ranking_especie"] = 0
    
    cache = {}
    
    for idx, row in result_gdf.iterrows():
        if row.get("me_p", 0.0) <= 0.0:
            continue
            
        fiacao = bool(row.get("colisao_fiacao", 1) == 0 or row.get("d_re", 99.0) < 1.5)
        tubulacao = bool(row.get("d_tubulacao", 99.0) < 2.0)
        bueiro = bool(row.get("d_bueiro", 99.0) < 5.0)
        calcada_w = round(float(row.get("largura_calcada_m", 2.5)), 1)
        
        cache_key = (fiacao, tubulacao, bueiro, calcada_w)
        
        if cache_key not in cache:
            site_params = {
                "fiacao_presente": fiacao,
                "tubulacao_proxima": tubulacao,
                "bueiro_proximo": bueiro,
                "largura_calcada_m": calcada_w,
            }
            apt_df = filter_species_for_site(species_df, site_params)
            ranked_df = rank_species(apt_df)
            
            if not ranked_df.empty:
                ideal = ranked_df.iloc[0]["identificacao_especie_cientifico"]
                score = int(ranked_df.iloc[0].get("score_ranking", 0))
                segunda = ranked_df.iloc[1]["identificacao_especie_cientifico"] if len(ranked_df) > 1 else None
                cache[cache_key] = (ideal, segunda, score)
            else:
                cache[cache_key] = (None, None, 0)
                
        ideal, segunda, score = cache[cache_key]
        result_gdf.loc[idx, "especie_ideal"] = ideal
        result_gdf.loc[idx, "especie_segunda_opcao"] = segunda
        result_gdf.loc[idx, "score_ranking_especie"] = score
                
    return result_gdf


def save_species_selection_artifact(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: str = None,
    spectral_index: str = "NDVI",
) -> str:
    """
    Salva os artefatos físicos GeoPackage (.gpkg) e CSV (.csv) para a Etapa 5.
    """
    idx_suffix = f"_{spectral_index.lower()}" if spectral_index else ""
    output_dir_path = Path(output_dir) if output_dir else get_output_dir("04_Selecao_Especies")
    
    gpkg_path = output_dir_path / f"especies_selecionadas_{municipio_slug}{idx_suffix}.gpkg"
    csv_path = output_dir_path / f"especies_selecionadas_{municipio_slug}{idx_suffix}.csv"
    
    gdf.to_file(gpkg_path, driver="GPKG", layer="covas_especies_recomendadas")
    
    df_export = pd.DataFrame(gdf.drop(columns=["geometry"]))
    df_export.to_csv(csv_path, index=False, encoding="utf-8-sig")
    
    logger.info(f"Artefatos finais de Seleção de Espécies salvos: {gpkg_path} e {csv_path}")
    return str(gpkg_path)

