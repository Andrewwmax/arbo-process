"""
Testes unitários para o módulo consolidar_estatisticas_latex.py.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from src.export.consolidar_estatisticas_latex import (
    formatar_numero_br,
    classificar_prioridade_texto,
    find_latest_run_directories,
    extrair_estatisticas_calcadas,
    exportar_csvs_consolidados,
    gerar_tabela_1_latex,
    gerar_tabela_2_latex,
    gerar_tabela_3_latex,
    gerar_tabela_4_latex,
    gerar_tabela_5_latex,
    substituir_todas_tabelas,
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
