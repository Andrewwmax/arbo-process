"""
Testes unitários para o módulo consolidar_estatisticas_latex.py.
"""

import json
import numpy as np
import pandas as pd

from src.export.consolidar_estatisticas_latex import (
    formatar_numero_br,
    classificar_prioridade_texto,
    find_latest_run_directories,
    extrair_estatisticas_calcadas,
    exportar_csvs_consolidados,
    gerar_tabela_1_latex,
    preencher_documento_latex,
    MUNICIPIOS_PADRAO,
)


def test_formatar_numero_br():
    assert formatar_numero_br(1234.56, casas=2) == "1.234,56"
    assert formatar_numero_br(10057, casas=0, milhar=True) == "10.057"
    assert formatar_numero_br(0.1234, casas=2) == "0,12"
    assert formatar_numero_br(None) == "—"
    assert formatar_numero_br(np.nan) == "—"


def test_classificar_prioridade_texto():
    assert classificar_prioridade_texto(0.55) == "Alta"
    assert classificar_prioridade_texto(0.50) == "Alta"
    assert classificar_prioridade_texto(0.45) == "Moderada"
    assert classificar_prioridade_texto(0.35) == "Moderada"
    assert classificar_prioridade_texto(0.20) == "Baixa"
    assert classificar_prioridade_texto(None) == "—"


def test_find_latest_run_directories(tmp_path):
    # Criar pastas simulando execuções com timestamps diferentes
    (tmp_path / "20261001_100000_colatina_saosilvano").mkdir()
    (tmp_path / "20261008_132025_colatina_saosilvano").mkdir()
    (tmp_path / "20261005_120000_linhares_shell").mkdir()
    (tmp_path / "20261008_132108_linhares_shell").mkdir()

    dirs = find_latest_run_directories(tmp_path)
    assert "colatina_saosilvano" in dirs
    assert dirs["colatina_saosilvano"].name == "20261008_132025_colatina_saosilvano"
    assert "linhares_shell" in dirs
    assert dirs["linhares_shell"].name == "20261008_132108_linhares_shell"


def test_extrair_estatisticas_calcadas_e_gerar_tabela_1(tmp_path):
    run_dirs = {}
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        d = tmp_path / f"run_{slug}"
        d.mkdir()
        json_data = {
            "total_measurements": 1000,
            "total_linear_meters": 2000.0,
            "total_linear_km": 2.0,
            "mean_width": 2.0,
            "median_width": 1.9,
            "min_width": 1.1,
            "max_width": 4.0,
            "std_width": 0.5,
            "less_than_1m_pct": 20.0,
            "less_than_1m_linear_km": 0.4,
            "real_sidewalks_pct": 80.0,
            "real_sidewalks_linear_km": 1.6,
            "accessible_sidewalks_pct": 60.0,
            "accessible_sidewalks_linear_km": 1.2,
        }
        with open(d / "estatisticas_calcadas.json", "w", encoding="utf-8") as f:
            json.dump(json_data, f)
        run_dirs[slug] = d

    df_calc = extrair_estatisticas_calcadas(run_dirs)
    assert len(df_calc) == 4
    assert df_calc["total_measurements"].sum() == 4000
    assert df_calc["total_linear_km"].sum() == 8.0

    tex_tab1 = gerar_tabela_1_latex(df_calc)
    assert r"\label{tab:res_largura_calcadas}" in tex_tab1
    assert "4.000" in tex_tab1
    assert "8.000 m" in tex_tab1


def test_gerar_tabelas_e_preencher_documento():
    df_calc = pd.DataFrame([
        {
            "slug": mun["slug"],
            "col_header": mun["col_header"],
            "total_measurements": 1000,
            "total_linear_meters": 2000.0,
            "total_linear_km": 2.0,
            "mean_width": 2.0,
            "median_width": 2.0,
            "min_width": 1.1,
            "max_width": 4.0,
            "std_width": 0.5,
            "less_than_1m_pct": 10.0,
            "less_than_1m_km": 0.2,
            "real_sidewalks_pct": 90.0,
            "real_sidewalks_km": 1.8,
            "accessible_sidewalks_pct": 70.0,
            "accessible_sidewalks_km": 1.4,
        }
        for mun in MUNICIPIOS_PADRAO
    ])

    df_rad = pd.DataFrame([
        {
            "slug": mun["slug"],
            "col_header": mun["col_header"],
            "msavi_ndvi_medio": 0.25,
            "dossel_denso_pct": 20.0,
            "superficies_sem_vegetacao_pct": 60.0,
            "indice_prioridade_pi_medio": 0.45,
            "prioridade_classe": "Moderada",
        }
        for mun in MUNICIPIOS_PADRAO
    ])

    df_met = pd.DataFrame([
        {
            "slug": mun["slug"],
            "col_header": mun["col_header"],
            "covas_dbscan": 100,
            "me_p_medio": 80.0,
            "me_p_mediano": 85.0,
            "me_p_min": 20.0,
            "me_p_max": 100.0,
            "covas_inaptas": 30,
            "covas_inaptas_pct": 30.0,
            "covas_aptas": 70,
            "covas_aptas_pct": 70.0,
            "colisao_poste": 95,
            "colisao_fiacao": 60,
            "colisao_tubulacao": 90,
            "colisao_gas": 0,
            "colisao_bueiro": 0,
        }
        for mun in MUNICIPIOS_PADRAO
    ])

    df_pivot = pd.DataFrame([
        {
            "nome_cientifico": "Cabralea canjerana",
            "nome_popular": "Canjarana",
            "São Silvano": 70,
            "Shell": 70,
            "Litorâneo": 70,
            "Ilha do Frade": 70,
            "total_geral": 280,
        }
    ])

    template_dummy = r"""
\chapter{RESULTADOS}
A amostragem transversal totalizou $32.891$ seções medidas distribuídas ao longo de $64,619$ quilômetros de passeios públicos.

\begin{table}[htbp]
    \caption{Tabela 1}
    \label{tab:res_largura_calcadas}
    Texto antigo tabela 1
\end{table}

\begin{table}[htbp]
    \caption{Tabela 2}
    \label{tab:res_ndvi_prioridade}
    Texto antigo tabela 2
\end{table}

\begin{table}[htbp]
    \caption{Tabela 3}
    \label{tab:res_metrica_espacial}
    Texto antigo tabela 3
\end{table}

\begin{table}[htbp]
    \caption{Tabela 4}
    \label{tab:res_interferencias_infra}
    Texto antigo tabela 4
\end{table}

\begin{table}[htbp]
    \caption{Tabela 5}
    \label{tab:res_especies_recomendadas}
    Texto antigo tabela 5
\end{table}
"""

    filled = preencher_documento_latex(
        template_tex_content=template_dummy,
        df_calc=df_calc,
        df_rad=df_rad,
        df_met=df_met,
        df_pivot=df_pivot,
    )

    # Verifica se os novos dados foram injetados no parágrafo
    assert "$4.000$ seções medidas" in filled
    assert "$8,000$ quilômetros" in filled
    # Verifica se todas as 5 tabelas foram atualizadas
    assert r"\label{tab:res_largura_calcadas}" in filled
    assert r"\label{tab:res_ndvi_prioridade}" in filled
    assert r"\label{tab:res_metrica_espacial}" in filled
    assert r"\label{tab:res_interferencias_infra}" in filled
    assert r"\label{tab:res_especies_recomendadas}" in filled
    assert "Texto antigo tabela 1" not in filled
    assert "Texto antigo tabela 5" not in filled


def test_exportar_csvs_consolidados(tmp_path):
    df_calc = pd.DataFrame([{"local": "teste"}])
    df_rad = pd.DataFrame([{"local": "teste"}])
    df_met = pd.DataFrame([{"local": "teste"}])
    df_esp = pd.DataFrame([{"local": "teste"}])

    paths = exportar_csvs_consolidados(df_calc, df_rad, df_met, df_esp, tmp_path)
    assert len(paths) == 4
    for p in paths.values():
        assert p.exists()
        assert p.stat().st_size > 0


def test_c4_extrair_estatisticas_metrica_decisao_collision_counts(tmp_path):
    """Garante que a contagem de colisões calcula (col == 0).sum() e inclui gás e bueiro (C4)."""
    import geopandas as gpd
    from shapely.geometry import Point
    from src.export.consolidar_estatisticas_latex import extrair_estatisticas_metrica_decisao

    run_dir = tmp_path / "run_teste"
    met_dir = run_dir / "02_Metrica_Espacial"
    dec_dir = run_dir / "03_Matriz_Decisao"
    met_dir.mkdir(parents=True)
    dec_dir.mkdir(parents=True)

    # 10 centroides avaliados com colisões conhecidas (1=livre, 0=colidido)
    # Poste: 3 colisões (pontos com 0) e 7 livres (pontos com 1)
    # Fiação: 4 colisões (pontos com 0)
    # Tubulação: 2 colisões (pontos com 0)
    # Gás: 1 colisão (ponto com 0)
    # Bueiro: 5 colisões (pontos com 0)
    # ME_p: 6 inaptas (me_p = 0.0), 4 aptas (me_p = 75.0)
    dec_gdf = gpd.GeoDataFrame({
        "me_p": [75.0, 75.0, 75.0, 75.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "colisao_poste": [1, 1, 1, 1, 1, 1, 1, 0, 0, 0],
        "colisao_fiacao": [1, 1, 1, 1, 1, 1, 0, 0, 0, 0],
        "colisao_tubulacao": [1, 1, 1, 1, 1, 1, 1, 1, 0, 0],
        "colisao_gas": [1, 1, 1, 1, 1, 1, 1, 1, 1, 0],
        "colisao_bueiro": [1, 1, 1, 1, 1, 0, 0, 0, 0, 0],
    }, geometry=[Point(i, i) for i in range(10)], crs="EPSG:31984")

    met_gdf = dec_gdf[["me_p", "geometry"]].copy()

    met_file = met_dir / "metrica_saomateus_litoraneo.gpkg"
    dec_file = dec_dir / "matriz_decisao_saomateus_litoraneo.gpkg"

    met_gdf.to_file(met_file, driver="GPKG")
    dec_gdf.to_file(dec_file, driver="GPKG", layer="centroides_avaliados")

    run_dirs = {"saomateus_litoraneo": run_dir}
    df_res = extrair_estatisticas_metrica_decisao(run_dirs)

    assert len(df_res) == 1
    row = df_res[df_res["slug"] == "saomateus_litoraneo"].iloc[0]

    # Validações estritas de C4:
    assert row["covas_dbscan"] == 10
    assert row["covas_inaptas"] == 6
    assert row["covas_aptas"] == 4
    # Contagens de colisões devem ser exatamente a quantidade de zeros (colisões reais):
    assert row["colisao_poste"] == 3
    assert row["colisao_fiacao"] == 4
    assert row["colisao_tubulacao"] == 2
    assert row["colisao_gas"] == 1
    assert row["colisao_bueiro"] == 5


def test_gerar_tabela_4_latex_includes_gas_and_bueiro():
    """Valida se gerar_tabela_4_latex renderiza as linhas de Gás Subterrâneo e Bueiro."""
    from src.export.consolidar_estatisticas_latex import gerar_tabela_4_latex, MUNICIPIOS_PADRAO

    df_met = pd.DataFrame([
        {
            "slug": mun["slug"],
            "col_header": mun["col_header"],
            "covas_dbscan": 100,
            "covas_inaptas": 25,
            "covas_inaptas_pct": 25.0,
            "covas_aptas": 75,
            "covas_aptas_pct": 75.0,
            "colisao_poste": 10,
            "colisao_fiacao": 15,
            "colisao_tubulacao": 5,
            "colisao_gas": 2,
            "colisao_bueiro": 8,
        }
        for mun in MUNICIPIOS_PADRAO
    ])

    tab_latex = gerar_tabela_4_latex(df_met)
    assert r"Colisão com Poste ($D_p < 1,5$m)" in tab_latex
    assert r"Colisão com Fiação ($D_{re} < 1,5$m)" in tab_latex
    assert r"Colisão com Tubulação ($D_t < 1,0$m)" in tab_latex
    assert r"Colisão com Gás Subterrâneo ($D_g < 3,0$m)" in tab_latex
    assert r"Colisão com Bueiro ($D_b < 5,0$m)" in tab_latex


def test_a7_falha_leitura_registra_warning_e_marca_pendente(tmp_path, caplog):
    """Garante que falhas de leitura geram logger.warning e renderizam [PENDENTE] nas tabelas (A7)."""
    import logging
    from src.export.consolidar_estatisticas_latex import (
        extrair_estatisticas_calcadas,
        extrair_estatisticas_radiometricas,
        extrair_estatisticas_metrica_decisao,
        extrair_especies_selecionadas,
        gerar_tabela_1_latex,
        gerar_tabela_2_latex,
        gerar_tabela_3_latex,
        gerar_tabela_4_latex,
        gerar_tabela_5_latex,
    )

    caplog.set_level(logging.WARNING)

    # 1. Pasta com JSON corrompido para calçadas
    d_corrupt = tmp_path / "run_corrupt"
    d_corrupt.mkdir()
    with open(d_corrupt / "estatisticas_calcadas.json", "w", encoding="utf-8") as f:
        f.write("{ INVALID JSON }")

    run_dirs_calc = {"colatina_saosilvano": d_corrupt}
    df_calc = extrair_estatisticas_calcadas(run_dirs_calc)

    assert len(df_calc) == 1
    assert bool(df_calc.iloc[0]["leitura_pendente"]) is True
    assert any("Falha ao ler estatísticas de calçadas" in r.message for r in caplog.records)

    # Tabela 1 deve conter [PENDENTE] para São Silvano e municípios ausentes
    tab1 = gerar_tabela_1_latex(df_calc)
    assert "[PENDENTE]" in tab1

    # 2. Pasta com GPKG corrompido para matriz de decisão
    met_dir = d_corrupt / "02_Metrica_Espacial"
    dec_dir = d_corrupt / "03_Matriz_Decisao"
    met_dir.mkdir()
    dec_dir.mkdir()
    with open(met_dir / "metrica_corrupt.gpkg", "w") as f:
        f.write("NOT A GPKG")
    with open(dec_dir / "decisao_corrupt.gpkg", "w") as f:
        f.write("NOT A GPKG")

    run_dirs_met = {"linhares_shell": d_corrupt}
    df_met = extrair_estatisticas_metrica_decisao(run_dirs_met)

    assert len(df_met) == 1
    assert bool(df_met.iloc[0]["leitura_pendente"]) is True
    assert any("Falha ao ler camada" in r.message for r in caplog.records)

    # Tabela 4 deve conter [PENDENTE] em vez de 0 ou 0.0
    tab4 = gerar_tabela_4_latex(df_met)
    assert "[PENDENTE]" in tab4
    # Nao deve exibir '0 (0,0%)' para o município com falha
    assert "Covas Avaliadas pós-DBSCAN              & [PENDENTE]" in tab4

    # 3. Radiometria com diretório inexistente
    run_dirs_rad = {"saomateus_litoraneo": tmp_path / "diretorio_inexistente"}
    df_rad = extrair_estatisticas_radiometricas(run_dirs_rad)
    assert len(df_rad) == 1
    assert bool(df_rad.iloc[0]["leitura_pendente"]) is True
    tab2 = gerar_tabela_2_latex(df_rad)
    assert "[PENDENTE]" in tab2

    # 4. Tabela 3 com dados pendentes
    tab3 = gerar_tabela_3_latex(df_calc, df_met)
    assert "[PENDENTE]" in tab3

    # 5. Espécies com CSV corrompido
    sp_dir = d_corrupt / "04_Selecao_Especies"
    sp_dir.mkdir()
    with open(sp_dir / "especies_corrupt.csv", "w") as f:
        f.write("\x00\x01\x02BINARY")

    run_dirs_sp = {"vitoria_ilhadofrade": d_corrupt}
    _, df_pivot = extrair_especies_selecionadas(run_dirs_sp)
    tab5 = gerar_tabela_5_latex(df_met, df_pivot)
    assert "[PENDENTE]" in tab5


