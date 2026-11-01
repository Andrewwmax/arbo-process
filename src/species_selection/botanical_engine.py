"""
Módulo de Seleção e Ranqueamento Botânico Automatizado por Município.

Foco na Etapa 5: Realiza a filtragem lógica relacional entre os centroides viáveis (ME_p > 0)
e a tabela de espécies nativas do município correspondente, aplicando as 5 regras de decisão
e ranqueando a Espécie Ideal.
"""

import warnings
import re
from typing import Dict, Optional, Tuple
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd

from src.io.artifact_store import get_artifact_path
from src.config import (
    MIN_SIDEWALK_WIDTH,
    MAX_TREE_HEIGHT_UNDER_WIRING,
    VALID_ROOT_TYPES,
    EXCLUDED_TOXICITY,
    EXCLUDED_FOLIAGE_NEAR_DRAIN,
    SCORE_BONUS_FAUNA,
    SCORE_BONUS_GROWTH,
    LIMIAR_MIN_FIACAO,
    RAIO_PRESENCA_FIACAO_M,
    BUFFER_BUEIRO_M,
    DIST_MIN_TUBULACAO_RAIZ_M,
    SENTINEL_BOTANICAL_DISTANCE,
    IDEAL_SIDEWALK_WIDTH,
)
from src.logs.the_logger import get_app_logger
from src.columns import (
    BOTANICAL_RULE_REQUIRED_COLUMNS,
    LABEL_ESPECIE_EM_ANALISE,
    LABEL_PORTE_EM_ANALISE,
)

logger = get_app_logger()


def _safe_distance(val: object, default: float = SENTINEL_BOTANICAL_DISTANCE) -> float:
    """Extrai distância de forma segura tratando None, NaN e inf."""
    if val is None:
        return default
    try:
        fval = float(val)
        return default if np.isnan(fval) else fval
    except (ValueError, TypeError):
        return default


def parse_numeric_value(val: object, take_max: bool = True) -> Optional[float]:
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


def parse_fruit_length_mm(val: object) -> Optional[float]:
    """Extrai o comprimento máximo do fruto em milímetros."""
    return parse_numeric_value(val, take_max=True)


def parse_bifurcation_height_m(val: object) -> Optional[float]:
    """Extrai a altura mínima da primeira bifurcação em metros."""
    return parse_numeric_value(val, take_max=False)


def parse_dap_cm(val: object) -> Optional[float]:
    """Extrai o diâmetro máximo do tronco (DAP) em centímetros."""
    return parse_numeric_value(val, take_max=True)


def parse_tree_height_m(val: object) -> Optional[float]:
    """Extrai a altura máxima comum da árvore em metros."""
    return parse_numeric_value(val, take_max=True)


def parse_boolean_flag(val: object) -> bool:
    """Converte valores booleanos, numéricos ou textuais para booleano seguro."""
    if val is None or pd.isna(val):
        return False
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, float, np.number)):
        return bool(val != 0)
    s = str(val).strip().lower()
    return s in ("true", "1", "sim", "s", "yes", "t", "presente")


def parse_pruning_tolerance(val: object) -> float:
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



def filter_null_rule_attributes(df_species: pd.DataFrame) -> pd.DataFrame:
    """
    Descarta linearmente espécies com valores nulos (NaN, None ou strings sentinelas vazias)
    nos atributos utilizados pelas regras de associação silvicultural e de infraestrutura urbana.

    Otimizado de forma totalmente vetorizada (tempo linear O(N)) sem iteração por linha.
    """
    if df_species is None or df_species.empty:
        return df_species

    cols_to_check = [c for c in BOTANICAL_RULE_REQUIRED_COLUMNS if c in df_species.columns]
    if not cols_to_check:
        return df_species

    sub = df_species[cols_to_check]
    is_na = sub.isna()
    obj_cols = sub.select_dtypes(include=["object", "string"]).columns
    if len(obj_cols) > 0:
        str_sentinels = sub[obj_cols].apply(
            lambda s: s.astype(str).str.strip().str.lower().isin(["", "nan", "none", "null"])
        )
        is_bad = is_na.copy()
        is_bad[obj_cols] = is_na[obj_cols] | str_sentinels
        valid_mask = ~is_bad.any(axis=1)
    else:
        valid_mask = ~is_na.any(axis=1)

    discarded = int((~valid_mask).sum())
    if discarded > 0:
        logger.info(
            f"Filtro de integridade botânica: {discarded} espécie(s) descartada(s) por valores nulos em atributos de regras."
        )

    return df_species.loc[valid_mask].copy()


def classify_compliant_species_for_site(
    df_species: pd.DataFrame,
    site_params: Dict[str, object],
    filter_nulls: bool = True,
) -> pd.DataFrame:
    """
    Classificador multicritério botânico que avalia integralmente as 8 regras
    de compatibilidade silvicultural e de infraestrutura urbana:
    1. Acessibilidade da calçada (L_c >= 1.50m - NBR 9050)
    2. Conflito com fiação aérea (H_max <= 5.0m sob fiação)
    3. Redes subterrâneas e raízes (elimina Superficial/Agressiva)
    4. Gabarito de copa vs. largura da calçada (restringe copas amplas se L_c < 2.0m)
    5. Diâmetro do tronco DAP vs. calçada (40cm para <2m; 60cm para 2-3m)
    6. Altura da 1ª bifurcação (>= 1.80m para passagem livre de pedestres)
    7. Segurança urbana (exclusão de espinhos, toxicidade alta e frutos > 50mm)
    8. Drenagem pluvial (exclusão de caducifólias próximo a bueiros)
    """
    if df_species.empty:
        return df_species

    if filter_nulls:
        df_species = filter_null_rule_attributes(df_species)
        if df_species.empty:
            return df_species

    largura_val = site_params.get("largura_calcada_m")
    if largura_val is None or (isinstance(largura_val, float) and np.isnan(largura_val)):
        logger.warning(
            f"largura_calcada_m não fornecida em site_params; adotando fallback IDEAL_SIDEWALK_WIDTH ({IDEAL_SIDEWALK_WIDTH}m)."
        )
        largura_calcada = IDEAL_SIDEWALK_WIDTH
    else:
        largura_calcada = float(largura_val)

    # 1. Regra 1: Acessibilidade Mínima da Calçada (NBR 9050: faixa livre de pedestres >= 1.50m)
    # Calçadas abaixo de MIN_SIDEWALK_WIDTH são inaptas a qualquer plantio para assegurar trânsito livre.
    if largura_calcada < MIN_SIDEWALK_WIDTH:
        return pd.DataFrame(columns=df_species.columns)

    # Parâmetros de contexto físico do sítio
    # d_re <= RAIO_PRESENCA_FIACAO_M (3.0m): raio de influência onde a rede aérea restringe o porte vertical
    d_re_val = _safe_distance(site_params.get("d_re", SENTINEL_BOTANICAL_DISTANCE))
    fiacao = bool(
        site_params.get("fiacao_presente", False)
        or site_params.get("colisao_fiacao", 1) == 0
        or d_re_val <= RAIO_PRESENCA_FIACAO_M
    )
    # d_tub < DIST_MIN_TUBULACAO_RAIZ_M (2.0m): proximidade a tubulações subterrâneas que restringe raízes agressivas
    d_tub_val = _safe_distance(site_params.get("d_tubulacao", SENTINEL_BOTANICAL_DISTANCE))
    tubulacao = bool(
        site_params.get("tubulacao_proxima", False)
        or site_params.get("colisao_tubulacao", 1) == 0
        or site_params.get("colisao_gas", 1) == 0
        or d_tub_val < DIST_MIN_TUBULACAO_RAIZ_M
    )
    # d_bueiro < BUFFER_BUEIRO_M (1.5m / 5.0m macro): proximidade a dispositivos de drenagem pluvial
    d_bueiro_val = _safe_distance(site_params.get("d_bueiro", SENTINEL_BOTANICAL_DISTANCE))
    bueiro = bool(
        site_params.get("bueiro_proximo", False)
        or d_bueiro_val < BUFFER_BUEIRO_M
    )

    keep_indices = []

    for idx, row in df_species.iterrows():
        # 2. Regra 2: Conflito com Fiação Aérea (NBR 15688 / Concessionárias: altura máxima 5.0m sob condutores)
        if fiacao:
            h_max = parse_tree_height_m(row.get("dimensoes_altura_maxima_comum_m"))
            if h_max is not None and h_max > MAX_TREE_HEIGHT_UNDER_WIRING:
                continue

        # 3. Regra 3: Redes Subterrâneas e Agressividade Radicular (restringe a VALID_ROOT_TYPES: pivotantes/profundas)
        if tubulacao and "infraestrutura_tipo_de_raiz" in row:
            tipo_raiz = str(row.get("infraestrutura_tipo_de_raiz", "")).strip()
            if tipo_raiz and tipo_raiz not in VALID_ROOT_TYPES:
                continue

        # 4. Regra 4: Gabarito e Formato da Copa
        if "morfologia_formato_da_copa" in row and pd.notna(row.get("morfologia_formato_da_copa")):
            formato_copa = str(row.get("morfologia_formato_da_copa", "")).strip().lower()
            if largura_calcada < 2.0:
                copas_largas = ["umbeliforme", "arredondada", "globosa", "larga"]
                if any(c in formato_copa for c in copas_largas):
                    continue

        # 5. Regra 5: Diâmetro Máximo do Tronco (DAP)
        if "dimensoes_dap_maximo_diametro_cm" in row:
            dap = parse_dap_cm(row.get("dimensoes_dap_maximo_diametro_cm"))
            if dap is not None:
                if largura_calcada < 2.0 and dap > 40.0:
                    continue
                elif 2.0 <= largura_calcada < 3.0 and dap > 60.0:
                    continue

        # 6. Regra 6: Altura da 1ª Bifurcação (Passagem Livre de Pedestres)
        if "infraestrutura_altura_da_primeira_bifurcacao_m" in row:
            bifurc = parse_bifurcation_height_m(row.get("infraestrutura_altura_da_primeira_bifurcacao_m"))
            if bifurc is not None and bifurc < 1.80:
                poda = parse_pruning_tolerance(row.get("manejo_urbano_tolerancia_a_poda"))
                if poda < 3.0:
                    continue

        # 7. Regra 7: Segurança Urbana (Espinhos, Toxicidade, Frutos)
        if "seguranca_presenca_de_espinhos_aculeos" in row:
            if parse_boolean_flag(row.get("seguranca_presenca_de_espinhos_aculeos")):
                continue
        if "seguranca_alergenicidade_toxicidade" in row:
            tox = str(row.get("seguranca_alergenicidade_toxicidade", "")).strip().lower()
            if tox == EXCLUDED_TOXICITY.lower() or tox == "alta":
                continue
        if "fruto_comprimento_do_fruto_mm" in row:
            fruto_mm = parse_fruit_length_mm(row.get("fruto_comprimento_do_fruto_mm"))
            if fruto_mm is not None and fruto_mm > 50.0:
                continue

        # 8. Regra 8: Drenagem e Bueiros Pluviais
        if bueiro and "morfologia_tipo_de_folhagem" in row:
            folhagem = str(row.get("morfologia_tipo_de_folhagem", "")).strip().lower()
            if (
                EXCLUDED_FOLIAGE_NEAR_DRAIN.lower() in folhagem
                or "caducifolia" in folhagem
                or "caducifólia" in folhagem
            ):
                continue

        keep_indices.append(idx)

    return df_species.loc[keep_indices].copy()


def filter_species_for_site(df_species: pd.DataFrame, site_params: Dict[str, object]) -> pd.DataFrame:
    """
    Aplica as regras de associação lógica para selecionar espécies aptas a um local específico.
    Mantido para total retrocompatibilidade, delegando ao classificador multicritério.

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "filter_species_for_site está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    return classify_compliant_species_for_site(df_species, site_params)


def infer_species_porte(altura_m: Optional[float]) -> str:
    """Classifica o porte da espécie arbórea com base na altura máxima comum."""
    if altura_m is None or pd.isna(altura_m):
        return "Médio"
    if altura_m <= 5.0:
        return "Pequeno"
    elif altura_m <= 12.0:
        return "Médio"
    return "Grande"


def format_species_name_item(row: pd.Series) -> str:
    """Formata o nome da espécie para listagem completa: 'Nome Popular (Nome Científico)'."""
    pop = str(row.get("identificacao_nome_popular", "")).strip()
    cient = str(row.get("identificacao_especie_cientifico", "")).strip()
    has_pop = bool(pop and pop.lower() not in ("nan", "none", "não descrita"))
    has_cient = bool(cient and cient.lower() not in ("nan", "none", "não descrita"))
    if has_pop and has_cient:
        return f"{pop.title()} ({cient})"
    if has_pop:
        return pop.title()
    if has_cient:
        return cient
    return "Espécie Arbórea"


def get_species_popular_or_scientific(row: pd.Series) -> str:
    """Retorna preferencialmente o nome popular formatado, com fallback para o científico."""
    pop = str(row.get("identificacao_nome_popular", "")).strip()
    cient = str(row.get("identificacao_especie_cientifico", "")).strip()
    if pop and pop.lower() not in ("nan", "none", "não descrita"):
        return pop.title()
    if cient and cient.lower() not in ("nan", "none", "não descrita"):
        return cient
    return "Espécie Arbórea"


def rank_species(df_species: pd.DataFrame) -> pd.DataFrame:
    """
    Ranquear a lista de espécies aptas utilizando critérios ecológicos e de manejo:
    1. Atratividade para avifauna (contém Pássaros / Mamíferos) -> +SCORE_BONUS_FAUNA pontos
    2. Ritmo de crescimento (Médio ou Rápido) -> +SCORE_BONUS_GROWTH ponto
    3. Valor ornamental / estética (Alto) -> +1 ponto
    4. Baixa necessidade de manutenção (resíduos leves) -> +1 ponto
    """
    if df_species.empty:
        return df_species

    ranked = df_species.copy()
    scores = []

    for idx, row in ranked.iterrows():
        score = 0
        fauna = str(row.get("ecologia_local_atracao_de_fauna", ""))
        ritmo = str(row.get("manejo_urbano_ritmo_de_crescimento", ""))
        valor_ornamental = str(row.get("estetica_valor_ornamental", "")).strip().lower()
        residuos_frutos = str(row.get("manejo_urbano_residuos_frutos_sujeira", "")).strip().lower()

        if "Passaros" in fauna or "Mamiferos" in fauna or "pássaros" in fauna.lower() or "aves" in fauna.lower():
            score += SCORE_BONUS_FAUNA
        if "Rapido" in ritmo or "Medio" in ritmo or "rápido" in ritmo.lower() or "médio" in ritmo.lower():
            score += SCORE_BONUS_GROWTH
        if "alto" in valor_ornamental:
            score += 1
        if residuos_frutos in ("leve", "pouco", "baixo", "moderado"):
            score += 1

        scores.append(score)

    ranked["score_ranking"] = scores
    ranked = ranked.sort_values(by="score_ranking", ascending=False)
    return ranked


def select_best_species_for_centroids(
    centroids_gdf: gpd.GeoDataFrame,
    species_df: pd.DataFrame,
) -> gpd.GeoDataFrame:
    """
    Associa a lista completa de espécies aptas, total de aptas e as 5 melhores opções
    (Top 5) ranqueadas a cada centroide viável (ME_p > 0).
    Utiliza memoização por combinação de restrições do sítio para alta performance.
    """
    result_gdf = centroids_gdf.copy()

    # Filtra linearmente espécies com atributos de regras nulos uma única vez (upfront O(N))
    clean_species_df = (
        filter_null_rule_attributes(species_df)
        if species_df is not None and not species_df.empty
        else species_df
    )

    if "cova_id" not in result_gdf.columns:
        result_gdf["cova_id"] = range(1, len(result_gdf) + 1)

    result_gdf["qtd_especies_aptas"] = 0
    result_gdf["lista_especies_aptas"] = ""
    result_gdf["especie_opcao_1"] = None
    result_gdf["especie_opcao_2"] = None
    result_gdf["especie_opcao_3"] = None
    result_gdf["especie_opcao_4"] = None
    result_gdf["especie_opcao_5"] = None
    result_gdf["especie_recomendada"] = None
    result_gdf["nome_popular"] = None
    result_gdf["nome_cientifico"] = None
    result_gdf["porte_recomendado"] = None

    # Retrocompatibilidade
    result_gdf["especie_ideal"] = None
    result_gdf["especie_segunda_opcao"] = None
    result_gdf["score_ranking_especie"] = 0

    cache: Dict[Tuple[bool, bool, bool, float], Dict[str, object]] = {}

    for idx, row in result_gdf.iterrows():
        if row.get("me_p", 0.0) <= 0.0:
            continue

        d_re_val = _safe_distance(row.get("d_re", SENTINEL_BOTANICAL_DISTANCE))
        fiacao = bool(
            row.get("fiacao_presente", False)
            or row.get("colisao_fiacao", 1) == 0
            or d_re_val <= RAIO_PRESENCA_FIACAO_M
        )
        d_tub_val = _safe_distance(row.get("d_tubulacao", SENTINEL_BOTANICAL_DISTANCE))
        tubulacao = bool(
            row.get("tubulacao_proxima", False)
            or row.get("colisao_tubulacao", 1) == 0
            or row.get("colisao_gas", 1) == 0
            or d_tub_val < DIST_MIN_TUBULACAO_RAIZ_M
        )
        d_bueiro_val = _safe_distance(row.get("d_bueiro", SENTINEL_BOTANICAL_DISTANCE))
        bueiro = bool(
            row.get("bueiro_proximo", False)
            or d_bueiro_val < BUFFER_BUEIRO_M
        )

        calcada_val = row.get("largura_calcada_m")
        if calcada_val is None or (isinstance(calcada_val, float) and np.isnan(calcada_val)):
            calcada_w = IDEAL_SIDEWALK_WIDTH
        else:
            calcada_w = round(float(calcada_val), 1)

        cache_key = (fiacao, tubulacao, bueiro, calcada_w)

        if cache_key not in cache:
            site_params = {
                "fiacao_presente": fiacao,
                "tubulacao_proxima": tubulacao,
                "bueiro_proximo": bueiro,
                "largura_calcada_m": calcada_w,
            }
            apt_df = classify_compliant_species_for_site(
                clean_species_df, site_params, filter_nulls=False
            )
            ranked_df = rank_species(apt_df)

            qtd_aptas = len(ranked_df)
            if qtd_aptas > 0:
                lista_aptas = "; ".join([format_species_name_item(r) for _, r in ranked_df.iterrows()])
                opcoes = []
                for i in range(5):
                    if i < qtd_aptas:
                        opcoes.append(get_species_popular_or_scientific(ranked_df.iloc[i]))
                    else:
                        opcoes.append(None)

                top_row = ranked_df.iloc[0]
                rec_popular = get_species_popular_or_scientific(top_row)
                rec_cientifico = str(top_row.get("identificacao_especie_cientifico", "")).strip()
                score = int(top_row.get("score_ranking", 0))
                h_max = parse_tree_height_m(top_row.get("dimensoes_altura_maxima_comum_m"))
                porte = infer_species_porte(h_max)
                segunda = opcoes[1] if qtd_aptas > 1 else None

                cache[cache_key] = {
                    "qtd": qtd_aptas,
                    "lista": lista_aptas,
                    "opcoes": opcoes,
                    "recomendada": rec_popular,
                    "cientifico": rec_cientifico,
                    "porte": porte,
                    "score": score,
                    "segunda": segunda,
                }
            else:
                cache[cache_key] = {
                    "qtd": 0,
                    "lista": LABEL_ESPECIE_EM_ANALISE,
                    "opcoes": [LABEL_ESPECIE_EM_ANALISE, None, None, None, None],
                    "recomendada": LABEL_ESPECIE_EM_ANALISE,
                    "cientifico": LABEL_ESPECIE_EM_ANALISE,
                    "porte": LABEL_PORTE_EM_ANALISE,
                    "score": 0,
                    "segunda": None,
                }

        cached_info = cache[cache_key]
        result_gdf.loc[idx, "qtd_especies_aptas"] = cached_info["qtd"]
        result_gdf.loc[idx, "lista_especies_aptas"] = cached_info["lista"]
        result_gdf.loc[idx, "especie_opcao_1"] = cached_info["opcoes"][0]
        result_gdf.loc[idx, "especie_opcao_2"] = cached_info["opcoes"][1]
        result_gdf.loc[idx, "especie_opcao_3"] = cached_info["opcoes"][2]
        result_gdf.loc[idx, "especie_opcao_4"] = cached_info["opcoes"][3]
        result_gdf.loc[idx, "especie_opcao_5"] = cached_info["opcoes"][4]
        result_gdf.loc[idx, "especie_recomendada"] = cached_info["recomendada"]
        result_gdf.loc[idx, "nome_popular"] = cached_info["recomendada"]
        result_gdf.loc[idx, "nome_cientifico"] = cached_info["cientifico"]
        result_gdf.loc[idx, "porte_recomendado"] = cached_info["porte"]
        result_gdf.loc[idx, "especie_ideal"] = cached_info["cientifico"] or cached_info["recomendada"]
        result_gdf.loc[idx, "especie_segunda_opcao"] = cached_info["segunda"]
        result_gdf.loc[idx, "score_ranking_especie"] = cached_info["score"]

    return result_gdf


def save_species_selection_artifact(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: Optional[str] = None,
    spectral_index: str = "NDVI",
) -> str:
    """
    Salva os artefatos físicos GeoPackage (.gpkg) e CSV (.csv) para a Etapa 5.
    """
    gpkg_path = get_artifact_path(
        stage="especies",
        municipio_slug=municipio_slug,
        spectral_index=spectral_index,
        ext=".gpkg",
        base_dir=output_dir,
    )
    csv_path = get_artifact_path(
        stage="especies",
        municipio_slug=municipio_slug,
        spectral_index=spectral_index,
        ext=".csv",
        base_dir=output_dir,
    )
    
    gdf.to_file(gpkg_path, driver="GPKG", layer="covas_especies_recomendadas")
    
    df_export = pd.DataFrame(gdf.drop(columns=["geometry"]))
    df_export.to_csv(csv_path, index=False, encoding="utf-8-sig")
    if output_dir is not None:
        direct_csv = Path(output_dir) / csv_path.name
        if direct_csv != csv_path:
            df_export.to_csv(direct_csv, index=False, encoding="utf-8-sig")
    
    logger.info(f"Artefatos finais de Seleção de Espécies salvos: {gpkg_path} e {csv_path}")
    return str(gpkg_path)

