"""
Testes unitários para o motor de classificação e seleção botânica (src/species_selection/botanical_engine.py).
"""

import pandas as pd
import numpy as np

from src.species_selection.botanical_engine import (
    parse_numeric_value,
    parse_fruit_length_mm,
    parse_bifurcation_height_m,
    parse_dap_cm,
    parse_tree_height_m,
    parse_boolean_flag,
    parse_pruning_tolerance,
)


def test_parse_numeric_value_ranges():
    """Valida extração determinística de valores numéricos escalares e faixas."""
    assert parse_numeric_value("18 a 43", take_max=True) == 43.0
    assert parse_numeric_value("18 a 43", take_max=False) == 18.0
    assert parse_numeric_value("5 a 7", take_max=True) == 7.0
    assert parse_numeric_value("5 a 7", take_max=False) == 5.0
    assert parse_numeric_value("130 - 250", take_max=True) == 250.0
    assert parse_numeric_value("25", take_max=True) == 25.0
    assert parse_numeric_value("2,5", take_max=True) == 2.5
    assert parse_numeric_value(25.0, take_max=True) == 25.0
    assert parse_numeric_value(None) is None
    assert parse_numeric_value(np.nan) is None
    assert parse_numeric_value("Não descrita") is None
    assert parse_numeric_value("") is None


def test_parse_fruit_length_mm():
    """Valida extração do comprimento máximo de frutos em milímetros."""
    assert parse_fruit_length_mm("130 a 250") == 250.0
    assert parse_fruit_length_mm("25") == 25.0
    assert parse_fruit_length_mm("18 a 43") == 43.0
    assert parse_fruit_length_mm(None) is None
    assert parse_fruit_length_mm("Não descrito") is None


def test_parse_bifurcation_height_m():
    """Valida extração da altura mínima de primeira bifurcação."""
    assert parse_bifurcation_height_m("5 a 7") == 5.0
    assert parse_bifurcation_height_m("8.0") == 8.0
    assert parse_bifurcation_height_m("12.0") == 12.0
    assert parse_bifurcation_height_m(None) is None
    assert parse_bifurcation_height_m(np.nan) is None


def test_parse_dap_cm():
    """Valida extração de DAP em centímetros."""
    assert parse_dap_cm("30.0") == 30.0
    assert parse_dap_cm(60) == 60.0
    assert parse_dap_cm("40 a 60") == 60.0
    assert parse_dap_cm(None) is None


def test_parse_tree_height_m():
    """Valida extração da altura máxima da árvore em metros."""
    assert parse_tree_height_m("13.0") == 13.0
    assert parse_tree_height_m(4.5) == 4.5
    assert parse_tree_height_m("10 a 15") == 15.0
    assert parse_tree_height_m(None) is None


def test_parse_boolean_flag():
    """Valida conversão de sinalizadores booleanos textuais e nativos."""
    assert parse_boolean_flag(True) is True
    assert parse_boolean_flag(False) is False
    assert parse_boolean_flag("True") is True
    assert parse_boolean_flag("False") is False
    assert parse_boolean_flag("sim") is True
    assert parse_boolean_flag("não") is False
    assert parse_boolean_flag("nao") is False
    assert parse_boolean_flag(1) is True
    assert parse_boolean_flag(0) is False
    assert parse_boolean_flag(None) is False
    assert parse_boolean_flag(np.nan) is False


def test_parse_pruning_tolerance():
    """Valida normalização da tolerância à poda para escala numérica."""
    assert parse_pruning_tolerance(3.0) == 3.0
    assert parse_pruning_tolerance(1) == 1.0
    assert parse_pruning_tolerance("Alta") == 3.0
    assert parse_pruning_tolerance("Média") == 2.0
    assert parse_pruning_tolerance("Media") == 2.0
    assert parse_pruning_tolerance("Baixa") == 1.0
    assert parse_pruning_tolerance("Nao descrita") == 0.0
    assert parse_pruning_tolerance(None) == 0.0


def test_rule_1_accessibility_narrow_sidewalk():
    """Regra 1: Calçadas com largura < 1.50m não recebem nenhuma espécie."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Species A"],
        "dimensoes_altura_maxima_comum_m": [4.0],
    })
    site = {"largura_calcada_m": 1.2}
    res = classify_compliant_species_for_site(df, site)
    assert len(res) == 0


def test_rule_4_canopy_shape_by_sidewalk_width():
    """Regra 4: Calçadas estreitas (< 2.0m) rejeitam copas arredondadas e admitem copas compactas."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Árvore Copa Arredondada", "Árvore Copa Colunar"],
        "morfologia_formato_da_copa": ["Arredondada", "Colunar"],
    })
    # Calçada estreita (1.8m)
    site_estreito = {"largura_calcada_m": 1.8}
    res_estreito = classify_compliant_species_for_site(df, site_estreito)
    assert len(res_estreito) == 1
    assert res_estreito.iloc[0]["identificacao_especie_cientifico"] == "Árvore Copa Colunar"

    # Calçada média (2.5m)
    site_largo = {"largura_calcada_m": 2.5}
    res_largo = classify_compliant_species_for_site(df, site_largo)
    assert len(res_largo) == 2


def test_rule_5_trunk_dap_limits():
    """Regra 5: Limites de DAP máximo conforme gabarito da calçada (40cm < 2m; 60cm < 3m)."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["DAP Pequeno", "DAP Médio", "DAP Gigante"],
        "dimensoes_dap_maximo_diametro_cm": [30.0, 50.0, 80.0],
    })
    # Calçada 1.8m: DAP <= 40cm
    res_1 = classify_compliant_species_for_site(df, {"largura_calcada_m": 1.8})
    assert list(res_1["identificacao_especie_cientifico"]) == ["DAP Pequeno"]

    # Calçada 2.5m: DAP <= 60cm
    res_2 = classify_compliant_species_for_site(df, {"largura_calcada_m": 2.5})
    assert list(res_2["identificacao_especie_cientifico"]) == ["DAP Pequeno", "DAP Médio"]

    # Calçada 3.5m: DAP liberado
    res_3 = classify_compliant_species_for_site(df, {"largura_calcada_m": 3.5})
    assert len(res_3) == 3


def test_rule_6_bifurcation_height():
    """Regra 6: Bifurcação mínima >= 1.80m a menos que tenha alta tolerância a poda de condução."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Bif Alta", "Bif Baixa Sem Poda", "Bif Baixa Com Poda"],
        "infraestrutura_altura_da_primeira_bifurcacao_m": ["2.0", "1.2", "1.2"],
        "manejo_urbano_tolerancia_a_poda": [1.0, 1.0, 4.0],
    })
    res = classify_compliant_species_for_site(df, {"largura_calcada_m": 2.5})
    assert "Bif Alta" in list(res["identificacao_especie_cientifico"])
    assert "Bif Baixa Sem Poda" not in list(res["identificacao_especie_cientifico"])
    assert "Bif Baixa Com Poda" in list(res["identificacao_especie_cientifico"])


def test_rule_7_safety_thorns_toxicity_and_fruits():
    """Regra 7: Exclusão estrita de espinhos, toxicidade alta e frutos > 50mm."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Com Espinhos", "Fruto Gigante", "Toxica", "Segura"],
        "seguranca_presenca_de_espinhos_aculeos": [True, False, False, False],
        "fruto_comprimento_do_fruto_mm": ["20", "130 a 250", "20", "25"],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa", "Alta", "Baixa"],
    })
    res = classify_compliant_species_for_site(df, {"largura_calcada_m": 2.5})
    assert list(res["identificacao_especie_cientifico"]) == ["Segura"]


def test_rule_8_drainage_near_manhole():
    """Regra 8: Próximo a bueiros (< 5m), espécies caducifólias são descartadas."""
    from src.species_selection.botanical_engine import classify_compliant_species_for_site

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Caduca", "Perene"],
        "morfologia_tipo_de_folhagem": ["Caducifolia", "Perenifolia"],
    })
    # Perto de bueiro: descarta Caduca
    res_perto = classify_compliant_species_for_site(df, {"largura_calcada_m": 2.5, "bueiro_proximo": True})
    assert list(res_perto["identificacao_especie_cientifico"]) == ["Perene"]

    # Longe de bueiro: mantém ambas
    res_longe = classify_compliant_species_for_site(df, {"largura_calcada_m": 2.5, "bueiro_proximo": False})
    assert len(res_longe) == 2


def test_select_best_species_for_centroids_enrichment():
    """Valida enriquecimento de cova com qtd_especies_aptas, lista_especies_aptas, opcao_1 a 5, porte e recomendada."""
    import geopandas as gpd
    from shapely.geometry import Point
    from src.species_selection.botanical_engine import select_best_species_for_centroids

    species_data = pd.DataFrame({
        "identificacao_especie_cientifico": [f"Spec Cient {i}" for i in range(1, 8)],
        "identificacao_nome_popular": [f"Popular {i}" for i in range(1, 8)],
        "dimensoes_altura_maxima_comum_m": [4.0, 5.0, 8.0, 10.0, 14.0, 15.0, 16.0],
        "dimensoes_dap_maximo_diametro_cm": [20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante"] * 7,
        "morfologia_formato_da_copa": ["Colunar"] * 7,
        "morfologia_tipo_de_folhagem": ["Perenifolia"] * 7,
        "seguranca_presenca_de_espinhos_aculeos": [False] * 7,
        "seguranca_alergenicidade_toxicidade": ["Baixa"] * 7,
        "fruto_comprimento_do_fruto_mm": ["20"] * 7,
        "ecologia_local_atracao_de_fauna": ["Passaros", "Polinizadores", "Passaros", "Mamiferos", "Passaros", "Insetos", "Nenhum"],
        "manejo_urbano_ritmo_de_crescimento": ["Rapido", "Lento", "Medio", "Rapido", "Lento", "Rapido", "Lento"],
        "estetica_valor_ornamental": ["Alto", "Medio", "Alto", "Medio", "Alto", "Medio", "Baixo"],
    })

    centroids = gpd.GeoDataFrame({
        "me_p": [85.0, 0.0],
        "largura_calcada_m": [2.5, 2.5],
        "colisao_fiacao": [1, 1],
        "d_re": [10.0, 10.0],
        "d_tubulacao": [10.0, 10.0],
        "d_bueiro": [10.0, 10.0],
    }, geometry=[Point(0, 0), Point(10, 10)], crs="EPSG:31984")

    res = select_best_species_for_centroids(centroids, species_data)

    # Cova viável (me_p = 85.0)
    cova1 = res.iloc[0]
    assert cova1["qtd_especies_aptas"] == 7
    assert "Popular 1" in cova1["lista_especies_aptas"]
    assert "Spec Cient 1" in cova1["lista_especies_aptas"]
    assert cova1["especie_opcao_1"] is not None
    assert cova1["especie_opcao_2"] is not None
    assert cova1["especie_opcao_3"] is not None
    assert cova1["especie_opcao_4"] is not None
    assert cova1["especie_opcao_5"] is not None
    assert cova1["especie_recomendada"] == cova1["especie_opcao_1"]
    assert cova1["nome_popular"] == cova1["especie_opcao_1"]
    assert cova1["nome_cientifico"] is not None
    assert cova1["porte_recomendado"] in ("Pequeno", "Médio", "Grande")

    # Cova inviável (me_p = 0.0)
    cova2 = res.iloc[1]
    assert cova2["qtd_especies_aptas"] == 0
    assert cova2["lista_especies_aptas"] == ""
    assert cova2["especie_opcao_1"] is None
    assert cova2["especie_recomendada"] is None


def test_safe_distance_and_sentinels():
    from src.species_selection.botanical_engine import _safe_distance, classify_compliant_species_for_site
    from src.config import SENTINEL_BOTANICAL_DISTANCE

    # Safe distance handles None, NaN, inf, valid floats
    assert _safe_distance(None) == SENTINEL_BOTANICAL_DISTANCE
    assert _safe_distance(np.nan) == SENTINEL_BOTANICAL_DISTANCE
    assert _safe_distance(float("nan")) == SENTINEL_BOTANICAL_DISTANCE
    assert _safe_distance(np.inf) == np.inf
    assert _safe_distance(12.5) == 12.5
    assert _safe_distance("invalid") == SENTINEL_BOTANICAL_DISTANCE

    # classify_compliant_species_for_site handles missing or NaN largura_calcada_m via fallback
    sp_df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Spec 1"],
        "identificacao_nome_popular": ["Pop 1"],
        "dimensoes_altura_maxima_comum_m": [4.0],
        "dimensoes_dap_maximo_diametro_cm": [20.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante"],
        "morfologia_formato_da_copa": ["Colunar"],
        "morfologia_tipo_de_folhagem": ["Perenifolia"],
        "seguranca_presenca_de_espinhos_aculeos": [False],
        "seguranca_alergenicidade_toxicidade": ["Baixa"],
        "fruto_comprimento_do_fruto_mm": ["20"],
    })
    # Sem largura informada: adota IDEAL_SIDEWALK_WIDTH (2.5) e não descarta
    res = classify_compliant_species_for_site(sp_df, {"fiacao_presente": False})
    assert len(res) == 1


def test_c3_wiring_pipe_drainage_rules_triggered_on_viable_centroids():
    """Garante que as regras 2 (fiação), 3 (tubulação) e 8 (bueiro) são acionadas em centroides viáveis (C3)."""
    import geopandas as gpd
    from shapely.geometry import Point
    from src.species_selection.botanical_engine import select_best_species_for_centroids

    species = pd.DataFrame({
        "identificacao_especie_cientifico": ["Pequena Pivotante Perene", "Grande Superficial Caduca"],
        "identificacao_nome_popular": ["Árvore A", "Árvore B"],
        "dimensoes_altura_maxima_comum_m": [4.0, 15.0],
        "dimensoes_dap_maximo_diametro_cm": [20.0, 30.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante", "Superficial"],
        "morfologia_formato_da_copa": ["Colunar", "Colunar"],
        "morfologia_tipo_de_folhagem": ["Perenifolia", "Caducifolia"],
        "seguranca_presenca_de_espinhos_aculeos": [False, False],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa"],
        "fruto_comprimento_do_fruto_mm": ["20", "20"],
    })

    # Centroide viável (me_p > 0), sem colisão direta (colisao_* = 1), mas dentro do raio de influência:
    # d_re = 2.0 (<= RAIO_PRESENCA_FIACAO_M=3.0) -> ativa regra 2 (porte <= 5m)
    # d_tubulacao = 1.5 (< DIST_MIN_TUBULACAO_RAIZ_M=2.0) -> ativa regra 3 (raiz pivotante)
    # d_bueiro = 3.0 (< BUFFER_BUEIRO_M=5.0) -> ativa regra 8 (perenifólia)
    centroids = gpd.GeoDataFrame({
        "me_p": [70.0],
        "largura_calcada_m": [2.5],
        "colisao_fiacao": [1],
        "colisao_tubulacao": [1],
        "colisao_bueiro": [1],
        "d_re": [2.0],
        "d_tubulacao": [1.5],
        "d_bueiro": [3.0],
        "fiacao_presente": [True],
        "tubulacao_proxima": [True],
        "bueiro_proximo": [True],
    }, geometry=[Point(0, 0)], crs="EPSG:31984")

    res = select_best_species_for_centroids(centroids, species)
    assert res.iloc[0]["qtd_especies_aptas"] == 1
    assert res.iloc[0]["especie_recomendada"] == "Árvore A"
    assert "Grande Superficial Caduca" not in res.iloc[0]["lista_especies_aptas"]

    # Caso em que apenas as distâncias numéricas são passadas (sem as colunas booleanas pré-calculadas)
    centroids_dist_only = gpd.GeoDataFrame({
        "me_p": [70.0],
        "largura_calcada_m": [2.5],
        "colisao_fiacao": [1],
        "colisao_tubulacao": [1],
        "colisao_bueiro": [1],
        "d_re": [2.0],
        "d_tubulacao": [1.5],
        "d_bueiro": [3.0],
    }, geometry=[Point(0, 0)], crs="EPSG:31984")

    res2 = select_best_species_for_centroids(centroids_dist_only, species)
    assert res2.iloc[0]["qtd_especies_aptas"] == 1
    assert res2.iloc[0]["especie_recomendada"] == "Árvore A"
    assert "Grande Superficial Caduca" not in res2.iloc[0]["lista_especies_aptas"]


def test_filter_null_rule_attributes_discards_only_rule_nulls():
    """Valida que apenas nulos nas colunas de regras são descartados, preservando colunas secundárias."""
    from src.species_selection.botanical_engine import filter_null_rule_attributes

    df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Espécie Perfeita", "Espécie Altura Nula", "Espécie Raiz Nula", "Espécie Secundária Nula"],
        "identificacao_nome_popular": ["Perfeita", "Sem Altura", "Sem Raiz", "Com Secundária Nula"],
        "dimensoes_altura_maxima_comum_m": [5.0, None, 4.0, 6.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante", "Pivotante", None, "Pivotante"],
        "morfologia_formato_da_copa": ["Colunar", "Colunar", "Colunar", "Colunar"],
        "dimensoes_dap_maximo_diametro_cm": [30.0, 30.0, 30.0, 30.0],
        "seguranca_presenca_de_espinhos_aculeos": [False, False, False, False],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa", "Baixa", "Baixa"],
        "morfologia_tipo_de_folhagem": ["Perenifolia", "Perenifolia", "Perenifolia", "Perenifolia"],
        # Coluna secundária não usada para regras (não deve causar descarte)
        "fenologia_periodo_floracao_norte": ["março", "abril", "maio", None],
    })

    res = filter_null_rule_attributes(df)
    assert len(res) == 2
    assert list(res["identificacao_especie_cientifico"]) == ["Espécie Perfeita", "Espécie Secundária Nula"]


def test_select_best_species_for_centroids_prohibits_null_rule_species():
    """Valida que select_best_species_for_centroids filtra previamente espécies com nulos em regras."""
    from src.species_selection.botanical_engine import select_best_species_for_centroids
    from shapely.geometry import Point
    import geopandas as gpd

    species_df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Espécie Valida", "Espécie Corrompida", "Espécie Sentinela Nula"],
        "identificacao_nome_popular": ["Valida", "Corrompida", "Sentinela"],
        "dimensoes_altura_maxima_comum_m": [4.5, np.nan, 5.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante", "Pivotante", "nan"],
        "morfologia_formato_da_copa": ["Colunar", "Colunar", "Colunar"],
        "dimensoes_dap_maximo_diametro_cm": [25.0, 25.0, 25.0],
        "seguranca_presenca_de_espinhos_aculeos": [False, False, False],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa", "Baixa"],
        "morfologia_tipo_de_folhagem": ["Perenifolia", "Perenifolia", "Perenifolia"],
        "ecologia_local_atracao_de_fauna": ["Passaros", "Passaros", "Passaros"],
        "manejo_urbano_ritmo_de_crescimento": ["Rapido", "Rapido", "Rapido"],
        "estetica_valor_ornamental": ["Alto", "Alto", "Alto"],
        "manejo_urbano_residuos_frutos_sujeira": ["Leve", "Leve", "Leve"],
    })

    centroids = gpd.GeoDataFrame({
        "me_p": [80.0],
        "largura_calcada_m": [2.5],
        "colisao_fiacao": [1],
        "colisao_tubulacao": [1],
        "colisao_bueiro": [1],
        "d_re": [10.0],
        "d_tubulacao": [10.0],
        "d_bueiro": [10.0],
    }, geometry=[Point(0, 0)], crs="EPSG:31984")

    res = select_best_species_for_centroids(centroids, species_df)
    assert res.iloc[0]["qtd_especies_aptas"] == 1
    assert res.iloc[0]["especie_recomendada"] == "Valida"
    assert "Corrompida" not in res.iloc[0]["lista_especies_aptas"]
    assert "Sentinela" not in res.iloc[0]["lista_especies_aptas"]


def test_select_best_species_assigns_analysis_label_when_no_rules_match():
    """Valida que cova viável (me_p > 0) sem espécies compatíveis recebe 'Espécie em análise'."""
    from src.species_selection.botanical_engine import select_best_species_for_centroids
    from src.columns import LABEL_ESPECIE_EM_ANALISE, LABEL_PORTE_EM_ANALISE
    from shapely.geometry import Point
    import geopandas as gpd

    # Base com apenas 1 espécie de grande porte (15m)
    species_df = pd.DataFrame({
        "identificacao_especie_cientifico": ["Arvore Gigante"],
        "identificacao_nome_popular": ["Gigante"],
        "dimensoes_altura_maxima_comum_m": [15.0],
        "infraestrutura_tipo_de_raiz": ["Pivotante"],
        "morfologia_formato_da_copa": ["Colunar"],
        "dimensoes_dap_maximo_diametro_cm": [50.0],
        "seguranca_presenca_de_espinhos_aculeos": [False],
        "seguranca_alergenicidade_toxicidade": ["Baixa"],
        "morfologia_tipo_de_folhagem": ["Perenifolia"],
    })

    # Cova 0: viável (me_p = 70.0), mas sob fiação ativa (d_re = 1.0m <= 3.0m)
    # Como a única espécie tem 15m (> 5m), nenhuma espécie será aprovada.
    # Cova 1: inviável (me_p = 0.0)
    centroids = gpd.GeoDataFrame({
        "me_p": [70.0, 0.0],
        "largura_calcada_m": [2.5, 2.5],
        "colisao_fiacao": [1, 0],
        "colisao_tubulacao": [1, 1],
        "colisao_bueiro": [1, 1],
        "d_re": [1.0, 10.0],
        "d_tubulacao": [10.0, 10.0],
        "d_bueiro": [10.0, 10.0],
    }, geometry=[Point(0, 0), Point(10, 10)], crs="EPSG:31984")

    res = select_best_species_for_centroids(centroids, species_df)

    # Cova 0: viável em análise
    cova_analise = res.iloc[0]
    assert cova_analise["qtd_especies_aptas"] == 0
    assert cova_analise["especie_recomendada"] == LABEL_ESPECIE_EM_ANALISE
    assert cova_analise["nome_popular"] == LABEL_ESPECIE_EM_ANALISE
    assert cova_analise["nome_cientifico"] == LABEL_ESPECIE_EM_ANALISE
    assert cova_analise["especie_ideal"] == LABEL_ESPECIE_EM_ANALISE
    assert cova_analise["porte_recomendado"] == LABEL_PORTE_EM_ANALISE
    assert cova_analise["lista_especies_aptas"] == LABEL_ESPECIE_EM_ANALISE

    # Cova 1: inviável
    cova_inviavel = res.iloc[1]
    assert cova_inviavel["qtd_especies_aptas"] == 0
    assert cova_inviavel["especie_recomendada"] is None
    assert cova_inviavel["nome_popular"] is None






