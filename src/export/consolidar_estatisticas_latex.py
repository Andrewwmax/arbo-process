#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de Consolidação Estatística e Preenchimento Automatizado de LaTeX.

Este módulo realiza:
  1. Identificação dinâmica das últimas execuções de cada município em Outputs/;
  2. Extração resiliente de dados tabulares (calçadas, radiometria, matriz de decisão e espécies);
  3. Exportação padronizada de 4 arquivos CSV de resumo estatístico;
  4. Preenchimento automatizado das tabelas e menções quantitativas no código LaTeX de
     Resultados e Discussão (tabelas.tex -> tabelas_preenchidas.tex).

Autor: Equipe arbo-process / Momentum
Data: 2026-10-09
"""

import re
import glob
import json
import argparse
from pathlib import Path
from typing import Dict, Optional, Tuple, Any

import numpy as np
import pandas as pd
import rasterio
import geopandas as gpd

from src.logs.the_logger import get_app_logger

logger = get_app_logger()

# Configuração dos municípios padrão do estudo
MUNICIPIOS_PADRAO = [
    {
        "slug": "colatina_saosilvano",
        "nome_bairro": "São Silvano",
        "cidade": "Colatina",
        "label": "São Silvano (Colatina)",
        "col_header": "São Silvano",
        "col_sub": "(Colatina)",
        "raster_prefix": "COL_PAN",
    },
    {
        "slug": "linhares_shell",
        "nome_bairro": "Shell",
        "cidade": "Linhares",
        "label": "Shell (Linhares)",
        "col_header": "Shell",
        "col_sub": "(Linhares)",
        "raster_prefix": "LIN_PAN",
    },
    {
        "slug": "saomateus_litoraneo",
        "nome_bairro": "Litorâneo",
        "cidade": "São Mateus",
        "label": "Litorâneo (São Mateus)",
        "col_header": "Litorâneo",
        "col_sub": "(São Mateus)",
        "raster_prefix": "SM_PAN",
    },
    {
        "slug": "vitoria_ilhadofrade",
        "nome_bairro": "Ilha do Frade",
        "cidade": "Vitória",
        "label": "Ilha do Frade (Vitória)",
        "col_header": "Ilha do Frade",
        "col_sub": "(Vitória)",
        "raster_prefix": "VIX_PAN",
    },
]

DEFAULT_OUTPUT_ROOT = Path("/mnt/01969D9544CEF769/GDRIVE/Momentum/Outputs")
DEFAULT_TEMPLATE_TEX = Path(__file__).parent / "tabelas.tex"


def formatar_numero_br(valor: float | int, casas: int = 2, milhar: bool = True) -> str:
    """Formata valor numérico no padrão brasileiro (vírgula decimal, ponto de milhar)."""
    if valor is None or pd.isna(valor):
        return "—"
    if casas == 0:
        val_int = int(round(valor))
        if milhar:
            return f"{val_int:,}".replace(",", ".")
        return str(val_int)
    fmt = f"{valor:,.{casas}f}"
    # Troca americana (1,234.56) por brasileira (1.234,56)
    fmt = fmt.replace(",", "X").replace(".", ",").replace("X", ".")
    return fmt


def classificar_prioridade_texto(pi: float) -> str:
    """Retorna categoria textual do Índice de Prioridade Térmica (PI)."""
    if pi is None or pd.isna(pi):
        return "—"
    if pi >= 0.50:
        return "Alta"
    if pi >= 0.35:
        return "Moderada"
    return "Baixa"


def find_latest_run_directories(
    output_root: Path | str = DEFAULT_OUTPUT_ROOT,
) -> Dict[str, Path]:
    """
    Encontra dinamicamente a pasta de execução mais recente para cada município.

    Retorna dicionário: {slug: Path_diretorio}
    """
    root = Path(output_root)
    if not root.exists():
        raise FileNotFoundError(f"Diretório de outputs não encontrado: {root}")

    latest_dirs: Dict[str, Path] = {}
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        pattern = str(root / f"*_{slug}")
        matches = sorted(glob.glob(pattern))
        if matches:
            latest_dirs[slug] = Path(matches[-1])
        else:
            # Fallback para busca recursiva ou nome direto
            direct_path = root / slug
            if direct_path.exists():
                latest_dirs[slug] = direct_path

    return latest_dirs


def extrair_estatisticas_calcadas(run_dirs: Dict[str, Path]) -> pd.DataFrame:
    """Extrai e consolida métricas de calçadas a partir de estatisticas_calcadas.json."""
    registros = []
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        run_path = run_dirs.get(slug)
        if not run_path or not run_path.exists():
            continue

        json_path = run_path / "estatisticas_calcadas.json"
        if not json_path.exists():
            continue

        with open(json_path, "r", encoding="utf-8") as f:
            d = json.load(f)

        # Campos padronizados
        total_med = int(d.get("total_measurements", 0))
        total_m = float(
            d.get("total_linear_meters", d.get("total_linear_km", 0) * 1000.0)
        )
        total_km = float(d.get("total_linear_km", total_m / 1000.0))

        mean_w = float(d.get("mean_width", 0.0))
        med_w = float(d.get("median_width", 0.0))
        min_w = float(d.get("min_width", 0.0))
        max_w = float(d.get("max_width", 0.0))
        std_w = float(d.get("std_width", 0.0))

        # Classes lineares
        lt_1m_pct = float(d.get("less_than_1m_pct", d.get("less_than_real_pct", 0.0)))
        lt_1m_km = float(
            d.get(
                "less_than_1m_linear_km",
                d.get("less_than_real_linear_km", (total_km * lt_1m_pct / 100.0)),
            )
        )

        real_pct = float(d.get("real_sidewalks_pct", 100.0 - lt_1m_pct))
        real_km = float(
            d.get("real_sidewalks_linear_km", (total_km * real_pct / 100.0))
        )

        acc_pct = float(d.get("accessible_sidewalks_pct", 0.0))
        acc_km = float(
            d.get("accessible_sidewalks_linear_km", (total_km * acc_pct / 100.0))
        )

        registros.append(
            {
                "slug": slug,
                "municipio": mun["label"],
                "col_header": mun["col_header"],
                "total_measurements": total_med,
                "total_linear_meters": total_m,
                "total_linear_km": total_km,
                "mean_width": mean_w,
                "median_width": med_w,
                "min_width": min_w,
                "max_width": max_w,
                "std_width": std_w,
                "less_than_1m_pct": lt_1m_pct,
                "less_than_1m_km": lt_1m_km,
                "real_sidewalks_pct": real_pct,
                "real_sidewalks_km": real_km,
                "accessible_sidewalks_pct": acc_pct,
                "accessible_sidewalks_km": acc_km,
            }
        )

    return pd.DataFrame(registros)


def extrair_estatisticas_radiometricas(run_dirs: Dict[str, Path]) -> pd.DataFrame:
    """Extrai indicadores de vegetação (MSAVI/NDVI) e prioridade térmica (PI)."""
    registros = []
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        pref = mun["raster_prefix"]
        run_path = run_dirs.get(slug)
        if not run_path or not run_path.exists():
            continue

        veg_mean = np.nan
        denso_pct = np.nan
        vagos_pct = np.nan
        prio_mean = np.nan

        # 1. Prioridade: arquivo JSON de estatísticas radiométricas do bairro
        json_file = run_path / "estatisticas_radiometricas.json"
        if json_file.exists():
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    rad_data = json.load(f)
                veg_mean = float(rad_data.get("msavi_ndvi_medio", np.nan))
                denso_pct = float(rad_data.get("dossel_denso_pct", np.nan))
                vagos_pct = float(rad_data.get("superficies_sem_vegetacao_pct", np.nan))
                prio_mean = float(rad_data.get("indice_prioridade_pi_medio", np.nan))
            except Exception:
                pass

        # 2. Se não encontrou ou dados incompletos, busca rasters específicos do bairro ou legados
        if np.isnan(veg_mean) or np.isnan(denso_pct) or np.isnan(vagos_pct):
            bairro_veg_candidates = sorted(
                list(run_path.glob("**/*bairro_estatisticas*.tif"))
            )
            veg_candidates = (
                bairro_veg_candidates
                if bairro_veg_candidates
                else sorted(list(run_path.glob(f"**/*{pref}*.tif")))
            )
            if not veg_candidates:
                veg_candidates = [
                    p
                    for p in run_path.glob("**/*.tif")
                    if "prioridade" not in p.name.lower()
                    and "mascarado" not in p.name.lower()
                ]

            if veg_candidates:
                with rasterio.open(veg_candidates[0]) as src:
                    arr = src.read(1)
                    nodata = src.nodata
                    valid = arr[arr != nodata] if nodata is not None else arr
                    valid = valid[~np.isnan(valid)]
                    if len(valid) > 0:
                        veg_mean = float(valid.mean())
                        denso_pct = float((valid >= 0.50).sum() / len(valid) * 100.0)
                        vagos_pct = float((valid < 0.30).sum() / len(valid) * 100.0)

        if np.isnan(prio_mean):
            bairro_prio_candidates = sorted(
                list(run_path.glob("**/*prioridade*bairro*.tif"))
            )
            prio_candidates = (
                bairro_prio_candidates
                if bairro_prio_candidates
                else sorted(list(run_path.glob("**/*prioridade*.tif")))
            )
            if prio_candidates:
                with rasterio.open(prio_candidates[0]) as src:
                    arr = src.read(1)
                    nodata = src.nodata
                    valid = arr[arr != nodata] if nodata is not None else arr
                    valid = valid[~np.isnan(valid)]
                    if len(valid) > 0:
                        prio_mean = float(valid.mean())

        registros.append(
            {
                "slug": slug,
                "municipio": mun["label"],
                "col_header": mun["col_header"],
                "msavi_ndvi_medio": veg_mean,
                "dossel_denso_pct": denso_pct,
                "superficies_sem_vegetacao_pct": vagos_pct,
                "indice_prioridade_pi_medio": prio_mean,
                "prioridade_classe": classificar_prioridade_texto(prio_mean),
            }
        )

    return pd.DataFrame(registros)


def extrair_estatisticas_metrica_decisao(run_dirs: Dict[str, Path]) -> pd.DataFrame:
    """Extrai distribuição de pontuação ME_p e colisões por infraestrutura cinza."""
    registros = []
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        run_path = run_dirs.get(slug)
        if not run_path or not run_path.exists():
            continue

        met_gpkgs = sorted(list((run_path / "02_Metrica_Espacial").glob("*.gpkg")))
        dec_gpkgs = sorted(list((run_path / "03_Matriz_Decisao").glob("*.gpkg")))

        covas_total = 0
        me_p_mean = np.nan
        me_p_med = np.nan
        me_p_min = np.nan
        me_p_max = np.nan

        inaptas = 0
        aptas = 0
        col_p = 0
        col_f = 0
        col_t = 0
        col_g = 0
        col_b = 0

        if met_gpkgs:
            try:
                gdf_m = gpd.read_file(met_gpkgs[0])
                covas_total = len(gdf_m)
                if "me_p" in gdf_m.columns:
                    me_p_mean = float(gdf_m["me_p"].mean())
                    me_p_med = float(gdf_m["me_p"].median())
                    me_p_min = float(gdf_m["me_p"].min())
                    me_p_max = float(gdf_m["me_p"].max())
            except Exception:
                pass

        if dec_gpkgs:
            try:
                # Especifica explicitamente a camada de centroides avaliados
                gdf_d = gpd.read_file(dec_gpkgs[0], layer="centroides_avaliados")
                if "me_p" in gdf_d.columns:
                    inaptas = int((gdf_d["me_p"] == 0).sum())
                    aptas = int((gdf_d["me_p"] > 0).sum())
                # Em buffers_exclusion, 1 = livre e 0 = colisão. Colisões são pontos com valor 0 (C4).
                if "colisao_poste" in gdf_d.columns:
                    col_p = int((gdf_d["colisao_poste"] == 0).sum())
                if "colisao_fiacao" in gdf_d.columns:
                    col_f = int((gdf_d["colisao_fiacao"] == 0).sum())
                if "colisao_tubulacao" in gdf_d.columns:
                    col_t = int((gdf_d["colisao_tubulacao"] == 0).sum())
                if "colisao_gas" in gdf_d.columns:
                    col_g = int((gdf_d["colisao_gas"] == 0).sum())
                if "colisao_bueiro" in gdf_d.columns:
                    col_b = int((gdf_d["colisao_bueiro"] == 0).sum())
            except Exception:
                pass

        registros.append(
            {
                "slug": slug,
                "municipio": mun["label"],
                "col_header": mun["col_header"],
                "covas_dbscan": covas_total,
                "me_p_medio": me_p_mean,
                "me_p_mediano": me_p_med,
                "me_p_min": me_p_min,
                "me_p_max": me_p_max,
                "covas_inaptas": inaptas,
                "covas_inaptas_pct": (inaptas / covas_total * 100.0)
                if covas_total > 0
                else 0.0,
                "covas_aptas": aptas,
                "covas_aptas_pct": (aptas / covas_total * 100.0)
                if covas_total > 0
                else 0.0,
                "colisao_poste": col_p,
                "colisao_fiacao": col_f,
                "colisao_tubulacao": col_t,
                "colisao_gas": col_g,
                "colisao_bueiro": col_b,
            }
        )

    return pd.DataFrame(registros)


def extrair_especies_selecionadas(
    run_dirs: Dict[str, Path],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Extrai distribuição das espécies nativas recomendadas para cada bairro.

    Retorna:
      - df_long: DataFrame detalhado de espécies por município
      - df_resumo_tabela: DataFrame cruzado formatado para a Tabela 5
    """
    registros = []
    for mun in MUNICIPIOS_PADRAO:
        slug = mun["slug"]
        run_path = run_dirs.get(slug)
        if not run_path or not run_path.exists():
            continue

        csvs = sorted(list((run_path / "04_Selecao_Especies").glob("*.csv")))
        if not csvs:
            continue

        try:
            df_sp = pd.read_csv(csvs[0])
            # Filtrar covas aptas (me_p > 0)
            df_aptas = df_sp[df_sp["me_p"] > 0] if "me_p" in df_sp.columns else df_sp
            total_aptas = len(df_aptas)

            col_rec = (
                "especie_recomendada"
                if "especie_recomendada" in df_aptas.columns
                else "especie_ideal"
            )
            if col_rec in df_aptas.columns:
                counts = df_aptas[col_rec].value_counts()
                for esp, qtd in counts.items():
                    sample = df_aptas[df_aptas[col_rec] == esp].iloc[0]
                    pop = sample.get("nome_popular", esp)
                    sci = sample.get("nome_cientifico", esp)
                    registros.append(
                        {
                            "slug": slug,
                            "municipio": mun["label"],
                            "col_header": mun["col_header"],
                            "especie": esp,
                            "nome_popular": pop,
                            "nome_cientifico": sci,
                            "quantidade": int(qtd),
                            "total_aptas": int(total_aptas),
                            "percentual": float(qtd / total_aptas * 100.0)
                            if total_aptas > 0
                            else 0.0,
                        }
                    )
        except Exception:
            pass

    df_long = pd.DataFrame(registros)
    if df_long.empty:
        return df_long, pd.DataFrame()

    # Montar tabela cruzada por espécie
    pivot_rows = []
    grouped = df_long.groupby(["nome_cientifico", "nome_popular"])
    for (sci, pop), group in grouped:
        row = {
            "nome_cientifico": sci,
            "nome_popular": pop,
            "total_geral": group["quantidade"].sum(),
        }
        for mun in MUNICIPIOS_PADRAO:
            sub = group[group["col_header"] == mun["col_header"]]
            qtd = sub["quantidade"].values[0] if not sub.empty else 0
            row[mun["col_header"]] = qtd
        pivot_rows.append(row)

    df_pivot = pd.DataFrame(pivot_rows).sort_values("total_geral", ascending=False)
    return df_long, df_pivot


def exportar_csvs_consolidados(
    df_calc: pd.DataFrame,
    df_rad: pd.DataFrame,
    df_met: pd.DataFrame,
    df_esp: pd.DataFrame,
    output_dir: Path,
) -> Dict[str, Path]:
    """Salva os 4 DataFrames consolidados em formato CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "calcadas": output_dir / "resumo_estatisticas_calcadas.csv",
        "radiometria": output_dir / "resumo_estatisticas_radiometricas.csv",
        "metrica_decisao": output_dir / "resumo_estatisticas_metrica_decisao.csv",
        "especies": output_dir / "resumo_especies_selecionadas.csv",
    }
    df_calc.to_csv(paths["calcadas"], index=False, encoding="utf-8")
    df_rad.to_csv(paths["radiometria"], index=False, encoding="utf-8")
    df_met.to_csv(paths["metrica_decisao"], index=False, encoding="utf-8")
    df_esp.to_csv(paths["especies"], index=False, encoding="utf-8")
    return paths


def gerar_tabela_1_latex(df_calc: pd.DataFrame) -> str:
    """Gera o bloco LaTeX da Tabela 1 (Métricas de Calçadas)."""
    muns = ["São Silvano", "Shell", "Litorâneo", "Ilha do Frade"]
    data = {row["col_header"]: row for _, row in df_calc.iterrows()}

    # Agregados metropolitanos
    total_secoes = df_calc["total_measurements"].sum()
    total_m = df_calc["total_linear_meters"].sum()
    total_km = df_calc["total_linear_km"].sum()

    # Média ponderada pela extensão
    media_largura = (
        (df_calc["mean_width"] * df_calc["total_linear_meters"]).sum() / total_m
        if total_m > 0
        else 0.0
    )
    mediana_largura = df_calc["median_width"].median()
    min_largura = df_calc["min_width"].min()
    max_largura = df_calc["max_width"].max()

    # Percentuais metropolitanos ponderados
    lt_1m_km_total = df_calc["less_than_1m_km"].sum()
    lt_1m_pct_total = (lt_1m_km_total / total_km * 100.0) if total_km > 0 else 0.0

    real_km_total = df_calc["real_sidewalks_km"].sum()
    real_pct_total = (real_km_total / total_km * 100.0) if total_km > 0 else 0.0

    acc_km_total = df_calc["accessible_sidewalks_km"].sum()
    acc_pct_total = (acc_km_total / total_km * 100.0) if total_km > 0 else 0.0

    lines = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Métricas descritivas e acessibilidade da malha de calçadas urbanas nos bairros analisados.}",
        r"    \label{tab:res_largura_calcadas}",
        r"    \begin{tabular}{lccccc}",
        r"        \hline",
        r"        \textbf{Métrica de Calçada} & \rotatebox{60}{\textbf{São Silvano}} & \rotatebox{60}{\textbf{Shell}} & \rotatebox{60}{\textbf{Litorâneo}} & \rotatebox{60}{\textbf{Ilha do Frade}} & \rotatebox{60}{\textbf{Total / Méd.}}  \\",
        r"        .                           & (Colatina)           & (Linhares)     & (São Mateus)       & (Vitória)              & \textbf{Metropolitano} \\ \hline",
    ]

    # Seções Medidas
    row_sec = [
        formatar_numero_br(data[m]["total_measurements"], 0) if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Seções Medidas (unid.)      & {row_sec[0]:<20} & {row_sec[1]:<14} & {row_sec[2]:<18} & {row_sec[3]:<22} & \\textbf{{{formatar_numero_br(total_secoes, 0)}}}        \\\\"
    )

    # Extensão Linear Total
    row_ext = [
        f"{formatar_numero_br(data[m]['total_linear_meters'], 0)} m"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Extensão Linear Total       & {row_ext[0]:<20} & {row_ext[1]:<14} & {row_ext[2]:<18} & {row_ext[3]:<22} & \\textbf{{{formatar_numero_br(total_m, 0)} m}}      \\\\"
    )

    # Largura Média
    row_med = [
        f"{formatar_numero_br(data[m]['mean_width'], 2)} m" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Largura Média ($L_c$)       & {row_med[0]:<20} & {row_med[1]:<14} & {row_med[2]:<18} & {row_med[3]:<22} & \\textbf{{{formatar_numero_br(media_largura, 2)} m}}        \\\\"
    )

    # Largura Mediana
    row_mdn = [
        f"{formatar_numero_br(data[m]['median_width'], 2)} m" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Largura Mediana             & {row_mdn[0]:<20} & {row_mdn[1]:<14} & {row_mdn[2]:<18} & {row_mdn[3]:<22} & \\textbf{{{formatar_numero_br(mediana_largura, 2)} m}}        \\\\"
    )

    # Largura Mínima
    row_min = [
        f"{formatar_numero_br(data[m]['min_width'], 2)} m" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Largura Mínima              & {row_min[0]:<20} & {row_min[1]:<14} & {row_min[2]:<18} & {row_min[3]:<22} & \\textbf{{{formatar_numero_br(min_largura, 2)} m}}        \\\\"
    )

    # Largura Máxima
    row_max = [
        f"{formatar_numero_br(data[m]['max_width'], 2)} m" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Largura Máxima              & {row_max[0]:<20} & {row_max[1]:<14} & {row_max[2]:<18} & {row_max[3]:<22} & \\textbf{{{formatar_numero_br(max_largura, 2)} m}}        \\\\"
    )

    # Desvio Padrão
    row_std = [
        f"{formatar_numero_br(data[m]['std_width'], 2)} m" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Desvio Padrão               & {row_std[0]:<20} & {row_std[1]:<14} & {row_std[2]:<18} & {row_std[3]:<22} & —                      \\\\ \\hline"
    )

    # Sem Calçada Física (< 1.0m)
    row_lt_p = [
        f"{formatar_numero_br(data[m]['less_than_1m_pct'], 2)}\\%" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Sem Calçada Física          & {row_lt_p[0]:<20} & {row_lt_p[1]:<14} & {row_lt_p[2]:<18} & {row_lt_p[3]:<22} & \\textbf{{{formatar_numero_br(lt_1m_pct_total, 2)}\\%}}        \\\\"
    )
    row_lt_k = [
        f"({formatar_numero_br(data[m]['less_than_1m_km'], 2)} km)"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        ($L_c < 1,0$m)              & {row_lt_k[0]:<20} & {row_lt_k[1]:<14} & {row_lt_k[2]:<18} & {row_lt_k[3]:<22} & \\textbf{{({formatar_numero_br(lt_1m_km_total, 2)} km)}}     \\\\ \\hline"
    )

    # Calçadas Reais (>= 1.0m)
    row_re_p = [
        f"{formatar_numero_br(data[m]['real_sidewalks_pct'], 2)}\\%"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Calçadas Reais              & {row_re_p[0]:<20} & {row_re_p[1]:<14} & {row_re_p[2]:<18} & {row_re_p[3]:<22} & \\textbf{{{formatar_numero_br(real_pct_total, 2)}\\% }}      \\\\"
    )
    row_re_k = [
        f"({formatar_numero_br(data[m]['real_sidewalks_km'], 2)} km)"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        ($L_c \\ge 1,0$m)            & {row_re_k[0]:<20} & {row_re_k[1]:<14} & {row_re_k[2]:<18} & {row_re_k[3]:<22} & \\textbf{{({formatar_numero_br(real_km_total, 2)} km)}}    \\\\ \\hline"
    )

    # Calçadas Acessíveis (>= 1.5m)
    row_ac_p = [
        f"{formatar_numero_br(data[m]['accessible_sidewalks_pct'], 2)}\\%"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Calçadas Acessíveis         & {row_ac_p[0]:<20} & {row_ac_p[1]:<14} & {row_ac_p[2]:<18} & {row_ac_p[3]:<22} & \\textbf{{{formatar_numero_br(acc_pct_total, 2)}\\%}}       \\\\"
    )
    row_ac_k = [
        f"({formatar_numero_br(data[m]['accessible_sidewalks_km'], 2)} km)"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        ($L_c \\ge 1,5$m)            & {row_ac_k[0]:<20} & {row_ac_k[1]:<14} & {row_ac_k[2]:<18} & {row_ac_k[3]:<22} & \\textbf{{({formatar_numero_br(acc_km_total, 2)} km)}}    \\\\ \\hline"
    )

    lines.extend(
        [
            r"    \end{tabular}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def gerar_tabela_2_latex(df_rad: pd.DataFrame) -> str:
    """Gera o bloco LaTeX da Tabela 2 (Indicadores Radiométricos e Prioridade PI)."""
    muns = ["São Silvano", "Shell", "Litorâneo", "Ilha do Frade"]
    data = {row["col_header"]: row for _, row in df_rad.iterrows()}

    # Agregados metropolitanos
    msavi_med = df_rad["msavi_ndvi_medio"].mean()
    denso_med = df_rad["dossel_denso_pct"].mean()
    vagos_med = df_rad["superficies_sem_vegetacao_pct"].mean()
    prio_med = df_rad["indice_prioridade_pi_medio"].mean()
    prio_classe = classificar_prioridade_texto(prio_med)

    lines = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Indicadores radiométricos de MSAVI/NDVI, cobertura vegetal existente e prioridade de arborização ($PI$).}",
        r"    \label{tab:res_ndvi_prioridade}",
        r"    \begin{tabular}{lccccc}",
        r"        \hline",
        r"        \textbf{Parâmetro Radiométrico}            & \textbf{São Silvano} & \textbf{Shell}  & \textbf{Litorâneo} & \textbf{Ilha do Frade} & \textbf{Total / Méd.}    \\",
        r"        .                                          & (Colatina)           & (Linhares)      & (São Mateus)       & (Vitória)              & \textbf{Metropolitano}   \\ \hline",
    ]

    # MSAVI Médio Geral
    r_msavi = [
        formatar_numero_br(data[m]["msavi_ndvi_medio"], 2) if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        MSAVI / NDVI Médio Geral                   & {r_msavi[0]:<20} & {r_msavi[1]:<15} & {r_msavi[2]:<18} & {r_msavi[3]:<22} & \\textbf{{{formatar_numero_br(msavi_med, 2)}}}            \\\\"
    )

    # Dossel Arbóreo Denso
    r_denso = [
        f"{formatar_numero_br(data[m]['dossel_denso_pct'], 2)}\\%" if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Dossel Arbóreo Denso ($MSAVI \\ge 0,50$)    & {r_denso[0]:<20} & {r_denso[1]:<15} & {r_denso[2]:<18} & {r_denso[3]:<22} & \\textbf{{{formatar_numero_br(denso_med, 2)}\\%}}         \\\\"
    )

    # Superfícies sem Vegetação
    r_vagos = [
        f"{formatar_numero_br(data[m]['superficies_sem_vegetacao_pct'], 2)}\\%"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Superfícies sem Vegetação ($MSAVI < 0,30$) & {r_vagos[0]:<20} & {r_vagos[1]:<15} & {r_vagos[2]:<18} & {r_vagos[3]:<22} & \\textbf{{{formatar_numero_br(vagos_med, 2)}\\%}}         \\\\"
    )

    # Prioridade Média
    r_prio = [
        f"{formatar_numero_br(data[m]['indice_prioridade_pi_medio'], 2)} ({data[m]['prioridade_classe']})"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Índice de Prioridade ($PI$) Médio          & {r_prio[0]:<20} & {r_prio[1]:<15} & {r_prio[2]:<18} & {r_prio[3]:<22} & \\textbf{{{formatar_numero_br(prio_med, 2)} ({prio_classe})}} \\\\ \\hline"
    )

    lines.extend(
        [
            r"    \end{tabular}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def gerar_tabela_3_latex(df_calc: pd.DataFrame, df_met: pd.DataFrame) -> str:
    """Gera o bloco LaTeX da Tabela 3 (Métrica Espacial ME_p e DBSCAN)."""
    muns = ["São Silvano", "Shell", "Litorâneo", "Ilha do Frade"]
    d_c = {row["col_header"]: row for _, row in df_calc.iterrows()}
    d_m = {row["col_header"]: row for _, row in df_met.iterrows()}

    tot_sec = df_calc["total_measurements"].sum()
    tot_cov = df_met["covas_dbscan"].sum()
    me_mean_total = (
        (df_met["me_p_medio"] * df_met["covas_dbscan"]).sum() / tot_cov
        if tot_cov > 0
        else 0.0
    )
    me_med_total = df_met["me_p_mediano"].median()
    me_min_total = df_met["me_p_min"].min()
    me_max_total = df_met["me_p_max"].max()

    lines = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Resultados numéricos da Métrica Espacial ($ME_p$) e contagem de covas isoladas por DBSCAN ($\epsilon=20$m).}",
        r"    \label{tab:res_metrica_espacial}",
        r"    \begin{tabular}{lccccc}",
        r"        \hline",
        r"        \textbf{Indicador da Métrica Espacial} & \textbf{São Silvano} & \textbf{Shell} & \textbf{Litorâneo} & \textbf{Ilha do Frade} & \textbf{Total / Méd.}  \\",
        r"        .                                      & (Colatina)           & (Linhares)     & (São Mateus)       & (Vitória)              & \textbf{Metropolitano} \\ \hline",
    ]

    # Seções Mapeadas na Calçada
    r_sec = [
        formatar_numero_br(d_c[m]["total_measurements"], 0) if m in d_c else "—"
        for m in muns
    ]
    lines.append(
        f"        Seções Mapeadas na Calçada             & {r_sec[0]:<20} & {r_sec[1]:<14} & {r_sec[2]:<18} & {r_sec[3]:<22} & \\textbf{{{formatar_numero_br(tot_sec, 0)}}}        \\\\"
    )

    # Covas Isoladas pós-DBSCAN
    r_cov = [
        f"\\textbf{{{formatar_numero_br(d_m[m]['covas_dbscan'], 0)}}}"
        if m in d_m
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Covas Isoladas pós-DBSCAN (20m)        & {r_cov[0]:<20} & {r_cov[1]:<14} & {r_cov[2]:<18} & {r_cov[3]:<22} & \\textbf{{{formatar_numero_br(tot_cov, 0)}}}           \\\\"
    )

    # ME_p Média
    r_mea = [
        formatar_numero_br(d_m[m]["me_p_medio"], 2) if m in d_m else "—" for m in muns
    ]
    lines.append(
        f"        Métrica Espacial Média ($ME_p$)        & {r_mea[0]:<20} & {r_mea[1]:<14} & {r_mea[2]:<18} & {r_mea[3]:<22} & \\textbf{{{formatar_numero_br(me_mean_total, 2)}}}         \\\\"
    )

    # ME_p Mediana
    r_mdn = [
        formatar_numero_br(d_m[m]["me_p_mediano"], 2) if m in d_m else "—" for m in muns
    ]
    lines.append(
        f"        Métrica Espacial Mediana               & {r_mdn[0]:<20} & {r_mdn[1]:<14} & {r_mdn[2]:<18} & {r_mdn[3]:<22} & \\textbf{{{formatar_numero_br(me_med_total, 2)}}}         \\\\"
    )

    # ME_p Mínimo / Máximo
    r_mm = [
        f"{formatar_numero_br(d_m[m]['me_p_min'], 2)} / {formatar_numero_br(d_m[m]['me_p_max'], 2)}"
        if m in d_m
        else "—"
        for m in muns
    ]
    lines.append(
        f"        $ME_p$ Mínimo / $ME_p$ Máximo          & {r_mm[0]:<20} & {r_mm[1]:<14} & {r_mm[2]:<18} & {r_mm[3]:<22} & \\textbf{{{formatar_numero_br(me_min_total, 2)} / {formatar_numero_br(me_max_total, 2)}}} \\\\ \\hline"
    )

    lines.extend(
        [
            r"    \end{tabular}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def gerar_tabela_4_latex(df_met: pd.DataFrame) -> str:
    """Gera o bloco LaTeX da Tabela 4 (Matriz de Decisão e Colisões de Infraestrutura)."""
    muns = ["São Silvano", "Shell", "Litorâneo", "Ilha do Frade"]
    data = {row["col_header"]: row for _, row in df_met.iterrows()}

    tot_cov = df_met["covas_dbscan"].sum()
    tot_inap = df_met["covas_inaptas"].sum()
    tot_inap_pct = (tot_inap / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_apt = df_met["covas_aptas"].sum()
    tot_apt_pct = (tot_apt / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_p = df_met["colisao_poste"].sum()
    tot_p_pct = (tot_p / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_f = df_met["colisao_fiacao"].sum()
    tot_f_pct = (tot_f / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_t = df_met["colisao_tubulacao"].sum() if "colisao_tubulacao" in df_met.columns else 0
    tot_t_pct = (tot_t / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_g = df_met["colisao_gas"].sum() if "colisao_gas" in df_met.columns else 0
    tot_g_pct = (tot_g / tot_cov * 100.0) if tot_cov > 0 else 0.0

    tot_b = df_met["colisao_bueiro"].sum() if "colisao_bueiro" in df_met.columns else 0
    tot_b_pct = (tot_b / tot_cov * 100.0) if tot_cov > 0 else 0.0

    lines = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Avaliação da Matriz de Decisão: covas viáveis vs. inaptas e registro de colisões por infraestrutura.}",
        r"    \label{tab:res_interferencias_infra}",
        r"    \begin{tabular}{lccccc}",
        r"        \hline",
        r"        \textbf{Indicador da Matriz de Decisão} & \textbf{São Silvano} & \textbf{Shell}        & \textbf{Litorâneo}   & \textbf{Ilha do Frade} & \textbf{Total / Méd.}  \\",
        r"                                                & (Colatina)           & (Linhares)            & (São Mateus)         & (Vitória)              & \textbf{Metropolitano} \\ \hline",
    ]

    # Covas Avaliadas
    r_cov = [
        formatar_numero_br(data[m]["covas_dbscan"], 0) if m in data else "—"
        for m in muns
    ]
    lines.append(
        f"        Covas Avaliadas pós-DBSCAN              & {r_cov[0]:<20} & {r_cov[1]:<22} & {r_cov[2]:<21} & {r_cov[3]:<22} & \\textbf{{{formatar_numero_br(tot_cov, 0)}}}           \\\\"
    )

    # Covas Inaptas
    r_inap = [
        f"{formatar_numero_br(data[m]['covas_inaptas'], 0)} ({formatar_numero_br(data[m]['covas_inaptas_pct'], 1)}\\%)"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Covas Inaptas ($ME_p = 0$)              & {r_inap[0]:<20} & {r_inap[1]:<22} & {r_inap[2]:<21} & {r_inap[3]:<22} & \\textbf{{{formatar_numero_br(tot_inap, 0)} ({formatar_numero_br(tot_inap_pct, 1)}\\%)}}  \\\\"
    )

    # Covas Aptas
    r_apt = [
        f"\\textbf{{{formatar_numero_br(data[m]['covas_aptas'], 0)} ({formatar_numero_br(data[m]['covas_aptas_pct'], 1)}\\%)}}"
        if m in data
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Covas Aptas / Viáveis ($ME_p > 0$)      & {r_apt[0]:<20} & {r_apt[1]:<22} & {r_apt[2]:<21} & {r_apt[3]:<22} & \\textbf{{{formatar_numero_br(tot_apt, 0)} ({formatar_numero_br(tot_apt_pct, 1)}\\%)}}  \\\\ \\hline"
    )

    # Colisão com Poste
    r_post = [
        f"{formatar_numero_br(data[m]['colisao_poste'], 0)} ({formatar_numero_br(data[m]['colisao_poste'] / data[m]['covas_dbscan'] * 100.0, 1)}\\%)"
        if m in data and data[m]["covas_dbscan"] > 0 and "colisao_poste" in data[m]
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Colisão com Poste ($D_p < 1,5$m)        & {r_post[0]:<20} & {r_post[1]:<22} & {r_post[2]:<21} & {r_post[3]:<22} & \\textbf{{{formatar_numero_br(tot_p, 0)} ({formatar_numero_br(tot_p_pct, 1)}\\%)}}  \\\\"
    )

    # Colisão com Fiação
    r_fiac = [
        f"{formatar_numero_br(data[m]['colisao_fiacao'], 0)} ({formatar_numero_br(data[m]['colisao_fiacao'] / data[m]['covas_dbscan'] * 100.0, 1)}\\%)"
        if m in data and data[m]["covas_dbscan"] > 0 and "colisao_fiacao" in data[m]
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Colisão com Fiação ($D_{{re}} < 1,5$m)    & {r_fiac[0]:<20} & {r_fiac[1]:<22} & {r_fiac[2]:<21} & {r_fiac[3]:<22} & \\textbf{{{formatar_numero_br(tot_f, 0)} ({formatar_numero_br(tot_f_pct, 1)}\\%)}}  \\\\"
    )

    # Colisão com Tubulação
    r_tubo = [
        f"{formatar_numero_br(data[m]['colisao_tubulacao'], 0)} ({formatar_numero_br(data[m]['colisao_tubulacao'] / data[m]['covas_dbscan'] * 100.0, 1)}\\%)"
        if m in data and data[m]["covas_dbscan"] > 0 and "colisao_tubulacao" in data[m]
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Colisão com Tubulação ($D_t < 1,0$m)    & {r_tubo[0]:<20} & {r_tubo[1]:<22} & {r_tubo[2]:<21} & {r_tubo[3]:<22} & \\textbf{{{formatar_numero_br(tot_t, 0)} ({formatar_numero_br(tot_t_pct, 1)}\\%)}}  \\\\"
    )

    # Colisão com Gás Subterrâneo
    r_gas = [
        f"{formatar_numero_br(data[m]['colisao_gas'], 0)} ({formatar_numero_br(data[m]['colisao_gas'] / data[m]['covas_dbscan'] * 100.0, 1)}\\%)"
        if m in data and data[m]["covas_dbscan"] > 0 and "colisao_gas" in data[m]
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Colisão com Gás Subterrâneo ($D_g < 3,0$m) & {r_gas[0]:<20} & {r_gas[1]:<22} & {r_gas[2]:<21} & {r_gas[3]:<22} & \\textbf{{{formatar_numero_br(tot_g, 0)} ({formatar_numero_br(tot_g_pct, 1)}\\%)}}  \\\\"
    )

    # Colisão com Bueiro
    r_bueiro = [
        f"{formatar_numero_br(data[m]['colisao_bueiro'], 0)} ({formatar_numero_br(data[m]['colisao_bueiro'] / data[m]['covas_dbscan'] * 100.0, 1)}\\%)"
        if m in data and data[m]["covas_dbscan"] > 0 and "colisao_bueiro" in data[m]
        else "—"
        for m in muns
    ]
    lines.append(
        f"        Colisão com Bueiro ($D_b < 5,0$m)       & {r_bueiro[0]:<20} & {r_bueiro[1]:<22} & {r_bueiro[2]:<21} & {r_bueiro[3]:<22} & \\textbf{{{formatar_numero_br(tot_b, 0)} ({formatar_numero_br(tot_b_pct, 1)}\\%)}}  \\\\ \\hline"
    )

    lines.extend(
        [
            r"    \end{tabular}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def gerar_tabela_5_latex(df_met: pd.DataFrame, df_pivot: pd.DataFrame) -> str:
    """Gera o bloco LaTeX da Tabela 5 (Distribuição Quantitativa das Espécies Nativas Recomendadas)."""
    muns = ["São Silvano", "Shell", "Litorâneo", "Ilha do Frade"]
    data_met = {row["col_header"]: row for _, row in df_met.iterrows()}

    tot_aptas = df_met["covas_aptas"].sum()

    lines = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Distribuição quantitativa das espécies nativas capixabas recomendadas para as covas viáveis.}",
        r"    \label{tab:res_especies_recomendadas}",
        r"    \begin{tabular}{llccccc}",
        r"        \hline",
        r"        \textbf{Espécie Nativa Recomendada}       & \textbf{Nome Popular} & \textbf{São Silvano} & \textbf{Shell} & \textbf{Litorâneo} & \textbf{Ilha do Frade} & \textbf{Total / \%}    \\",
        r"                                                  &                       & (Colatina)           & (Linhares)     & (São Mateus)       & (Vitória)              & \textbf{Metropolitano} \\ \hline",
    ]

    for _, row in df_pivot.iterrows():
        sci = row["nome_cientifico"]
        pop = row["nome_popular"]
        tot_sp = row["total_geral"]
        pct_sp = (tot_sp / tot_aptas * 100.0) if tot_aptas > 0 else 0.0

        r_mun = []
        for m in muns:
            qtd = int(row.get(m, 0))
            apt_mun = data_met[m]["covas_aptas"] if m in data_met else 0
            pct_mun = (qtd / apt_mun * 100.0) if apt_mun > 0 else 0.0
            r_mun.append(
                f"{qtd} ({formatar_numero_br(pct_mun, 1)}\\%)"
                if qtd > 0
                else "0 (0\\%)"
            )

        lines.append(
            f"        \\textit{{{sci}}} & {pop:<21} & {r_mun[0]:<20} & {r_mun[1]:<14} & {r_mun[2]:<18} & {r_mun[3]:<22} & \\textbf{{{tot_sp} ({formatar_numero_br(pct_sp, 1)}\\%)}}  \\\\"
        )

    lines.append(r"        \hline")

    # Linha Total Covas Viáveis
    r_apt = [
        f"\\textbf{{{formatar_numero_br(data_met[m]['covas_aptas'], 0)}}}"
        if m in data_met
        else "—"
        for m in muns
    ]
    lines.append(
        f"        \\textbf{{Total Covas Viáveis ($ME_p > 0$)}} &                       & {r_apt[0]:<20} & {r_apt[1]:<14} & {r_apt[2]:<18} & {r_apt[3]:<22} & \\textbf{{{formatar_numero_br(tot_aptas, 0)} (100\\%)}}   \\\\ \\hline"
    )

    lines.extend(
        [
            r"    \end{tabular}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def safe_replace(tex: str, pattern: str, replacement: str, flags: int = 0) -> str:
    """Substitui padrão por replacement de forma segura usando lambda para evitar interpretação de escapes."""
    return re.sub(pattern, lambda _: replacement, tex, flags=flags)


def substituir_todas_tabelas(tex: str, mapa_tabelas: Dict[str, str]) -> str:
    r"""
    Substitui cada ambiente \begin{table}[htbp]...\end{table} pelo seu respectivo novo bloco,
    procurando qual label está contido dentro DAQUELE bloco específico.
    """

    def repl_block(m: re.Match) -> str:
        bloco = m.group(0)
        for label, novo_codigo in mapa_tabelas.items():
            if f"\\label{{{label}}}" in bloco:
                return novo_codigo
        return bloco

    # Padrão estrito que não atravessa outros \begin{table}
    pattern = r"\\begin\{table\}(?:(?!\\begin\{table\}).)*?\\end\{table\}"
    return re.sub(pattern, repl_block, tex, flags=re.DOTALL)


def preencher_documento_latex(
    template_tex_content: str,
    df_calc: pd.DataFrame,
    df_rad: pd.DataFrame,
    df_met: pd.DataFrame,
    df_pivot: pd.DataFrame,
) -> str:
    """
    Substitui as tabelas e os números correspondentes nos parágrafos do texto LaTeX,
    mantendo rigorosamente toda a estrutura e redação textual original.
    """
    tex = template_tex_content

    # Dados indexados
    d_c = {row["col_header"]: row for _, row in df_calc.iterrows()}
    d_r = {row["col_header"]: row for _, row in df_rad.iterrows()}
    d_m = {row["col_header"]: row for _, row in df_met.iterrows()}

    # Agregados
    total_secoes = df_calc["total_measurements"].sum()
    total_km = df_calc["total_linear_km"].sum()
    tot_covas_dbscan = df_met["covas_dbscan"].sum()
    tot_inaptas = df_met["covas_inaptas"].sum()
    tot_aptas = df_met["covas_aptas"].sum()
    tot_inaptas_pct = (
        (tot_inaptas / tot_covas_dbscan * 100.0) if tot_covas_dbscan > 0 else 0.0
    )
    tot_aptas_pct = (
        (tot_aptas / tot_covas_dbscan * 100.0) if tot_covas_dbscan > 0 else 0.0
    )

    # 1. Mapa de substituição das 5 Tabelas
    mapa_tabelas = {
        "tab:res_largura_calcadas": gerar_tabela_1_latex(df_calc),
        "tab:res_ndvi_prioridade": gerar_tabela_2_latex(df_rad),
        "tab:res_metrica_espacial": gerar_tabela_3_latex(df_calc, df_met),
        "tab:res_interferencias_infra": gerar_tabela_4_latex(df_met),
    }
    if not df_pivot.empty:
        mapa_tabelas["tab:res_especies_recomendadas"] = gerar_tabela_5_latex(
            df_met, df_pivot
        )

    tex = substituir_todas_tabelas(tex, mapa_tabelas)

    # --- Atualização dos valores quantitativos nos parágrafos mantendo o texto intacto ---

    # Parágrafo Seção 1 (Amostragem total transversal)
    tex = safe_replace(
        tex,
        r"A amostragem transversal totalizou \$\d+[\.,]?\d*\$ seções medidas distribuídas ao longo de \$\d+[\.,]?\d*\$ quilômetros",
        f"A amostragem transversal totalizou ${formatar_numero_br(total_secoes, 0)}$ seções medidas distribuídas ao longo de ${formatar_numero_br(total_km, 3)}$ quilômetros",
    )

    # Parágrafos da Seção 1 (São Silvano)
    if "São Silvano" in d_c:
        row_ss = d_c["São Silvano"]
        tex = safe_replace(
            tex,
            r"largura média de calçada de apenas \$\d+[\.,]\d+\$ metros \(mediana de \$\d+[\.,]\d+\$ m\)\. Nesse bairro, \d+[\.,]\d+\\% da extensão mapeada \(\$\d+[\.,]\d+\$ km\) correspondem a trechos sem calçada física viável \(\$L_c < 1,0\$ m\) e apenas \d+[\.,]\d+\\% da malha \(\$\d+[\.,]\d+\$ km\) atendem",
            f"largura média de calçada de apenas ${formatar_numero_br(row_ss['mean_width'], 2)}$ metros (mediana de ${formatar_numero_br(row_ss['median_width'], 2)}$ m). Nesse bairro, {formatar_numero_br(row_ss['less_than_1m_pct'], 2)}\\% da extensão mapeada (${formatar_numero_br(row_ss['less_than_1m_km'], 3)}$ km) correspondem a trechos sem calçada física viável ($L_c < 1,0$ m) e apenas {formatar_numero_br(row_ss['accessible_sidewalks_pct'], 2)}\\% da malha (${formatar_numero_br(row_ss['accessible_sidewalks_km'], 3)}$ km) atendem",
        )

    # Parágrafo da Seção 1 (Litorâneo)
    if "Litorâneo" in d_c:
        row_lit = d_c["Litorâneo"]
        tex = safe_replace(
            tex,
            r"Litorâneo \(São Mateus\) apresenta \d+[\.,]\d+\\% de calçadas físicas registradas com largura superior a \$1,0\$ metro, porém mantém uma média reduzida de \$\d+[\.,]\d+\$ metros e mediana de \$\d+[\.,]\d+\$ metros, restringindo a proporção de passeios acessíveis e aptos para arborização a \d+[\.,]\d+\\% \(\$\d+[\.,]\d+\$ km\)",
            f"Litorâneo (São Mateus) apresenta {formatar_numero_br(row_lit['real_sidewalks_pct'], 2)}\\% de calçadas físicas registradas com largura superior a $1,0$ metro, porém mantém uma média reduzida de ${formatar_numero_br(row_lit['mean_width'], 2)}$ metros e mediana de ${formatar_numero_br(row_lit['median_width'], 2)}$ metros, restringindo a proporção de passeios acessíveis e aptos para arborização a {formatar_numero_br(row_lit['accessible_sidewalks_pct'], 2)}\\% (${formatar_numero_br(row_lit['accessible_sidewalks_km'], 3)}$ km)",
        )

    # Parágrafo da Seção 1 (Shell e Ilha do Frade)
    if "Shell" in d_c and "Ilha do Frade" in d_c:
        row_sh = d_c["Shell"]
        row_if = d_c["Ilha do Frade"]
        tex = safe_replace(
            tex,
            r"bairro Shell registra \$\d+[\.,]\d+\$ km de extensão mapeada com largura média de \$\d+[\.,]\d+\$ metros e mediana de \$\d+[\.,]\d+\$ metros, atingindo \d+[\.,]\d+\\% de calçadas acessíveis \(\$\d+[\.,]\d+\$ km\)",
            f"bairro Shell registra ${formatar_numero_br(row_sh['total_linear_km'], 3)}$ km de extensão mapeada com largura média de ${formatar_numero_br(row_sh['mean_width'], 2)}$ metros e mediana de ${formatar_numero_br(row_sh['median_width'], 2)}$ metros, atingindo {formatar_numero_br(row_sh['accessible_sidewalks_pct'], 2)}\\% de calçadas acessíveis (${formatar_numero_br(row_sh['accessible_sidewalks_km'], 3)}$ km)",
        )
        tex = safe_replace(
            tex,
            r"estudo: \d+[\.,]\d+\\% de suas calçadas \(\$\d+[\.,]\d+\$ km\) possuem largura \$\\ge 1,5\$ metros, com largura média de \$\d+[\.,]\d+\$ metros e mediana de \$\d+[\.,]\d+\$ metros",
            f"estudo: {formatar_numero_br(row_if['accessible_sidewalks_pct'], 2)}\\% de suas calçadas (${formatar_numero_br(row_if['accessible_sidewalks_km'], 3)}$ km) possuem largura $\\ge 1,5$ metros, com largura média de ${formatar_numero_br(row_if['mean_width'], 2)}$ metros e mediana de ${formatar_numero_br(row_if['median_width'], 2)}$ metros",
        )

    # Parágrafos da Seção 2 (Radiometria: São Silvano, Shell, Litorâneo, Ilha do Frade)
    if (
        "São Silvano" in d_r
        and "Shell" in d_r
        and "Litorâneo" in d_r
        and "Ilha do Frade" in d_r
    ):
        r_ss = d_r["São Silvano"]
        r_sh = d_r["Shell"]
        r_lit = d_r["Litorâneo"]
        r_if = d_r["Ilha do Frade"]

        tex = safe_replace(
            tex,
            r"registra o menor MSAVI/NDVI médio \(\$\d+[\.,]\d+\$\) e o maior Índice de Prioridade de Arborização \(\$PI = \d+[\.,]\d+\$\), apresentando \$?\d+[\.,]\d+\\?\%?\$? de sua extensão territorial desprovida de vegetação significativa e apenas \$?\d+[\.,]\d+\\?\%?\$? de cobertura de dossel arbóreo denso",
            f"registra o menor MSAVI/NDVI médio (${formatar_numero_br(r_ss['msavi_ndvi_medio'], 2)}$) e o maior Índice de Prioridade de Arborização ($PI = {formatar_numero_br(r_ss['indice_prioridade_pi_medio'], 2)}$), apresentando ${formatar_numero_br(r_ss['superficies_sem_vegetacao_pct'], 2)}\\%$ de sua extensão territorial desprovida de vegetação significativa e apenas ${formatar_numero_br(r_ss['dossel_denso_pct'], 2)}\\%$ de cobertura de dossel arbóreo denso",
        )

        tex = safe_replace(
            tex,
            r"com \$?\d+[\.,]\d+\\?\%?\$? de superfícies desprovidas de cobertura vegetal e prioridade moderada \(\$PI = \d+[\.,]\d+\$\)\. Em contrapartida, os bairros Litorâneo \(São Mateus\) e Ilha do Frade \(Vitória\) demonstram maior presença de vegetação consolidada, com \$?\d+[\.,]\d+\\?\%?\$? e \$?\d+[\.,]\d+\\?\%?\$? de dossel arbóreo denso, respectivamente, resultando nos menores índices de prioridade térmica \(\$PI = \d+[\.,]\d+\$ e \$PI = \d+[\.,]\d+\$\)",
            f"com ${formatar_numero_br(r_sh['superficies_sem_vegetacao_pct'], 2)}\\%$ de superfícies desprovidas de cobertura vegetal e prioridade moderada ($PI = {formatar_numero_br(r_sh['indice_prioridade_pi_medio'], 2)}$). Em contrapartida, os bairros Litorâneo (São Mateus) e Ilha do Frade (Vitória) demonstram maior presença de vegetação consolidada, com ${formatar_numero_br(r_lit['dossel_denso_pct'], 2)}\\%$ e ${formatar_numero_br(r_if['dossel_denso_pct'], 2)}\\%$ de dossel arbóreo denso, respectivamente, resultando nos menores índices de prioridade térmica ($PI = {formatar_numero_br(r_lit['indice_prioridade_pi_medio'], 2)}$ e $PI = {formatar_numero_br(r_if['indice_prioridade_pi_medio'], 2)}$)",
        )

    # Parágrafo da Seção 3 (Redução DBSCAN e covas consolidadas)
    tex = safe_replace(
        tex,
        r"reduziu eficientemente os \$\d+[\.,]?\d*\$ pontos de amostragem inicial para um conjunto consolidado de \$\d+[\.,]?\d*\$ covas vagas estratégicas",
        f"reduziu eficientemente os ${formatar_numero_br(total_secoes, 0)}$ pontos de amostragem inicial para um conjunto consolidado de ${formatar_numero_br(tot_covas_dbscan, 0)}$ covas vagas estratégicas",
    )

    # Médias de ME_p no texto da Seção 3
    if "Shell" in d_m and "Ilha do Frade" in d_m:
        m_sh = d_m["Shell"]
        m_if = d_m["Ilha do Frade"]
        tex = safe_replace(
            tex,
            r"média de \$ME_p\$ para \$\d+[\.,]\d+\$ em Linhares e \$\d+[\.,]\d+\$ em Vitória \(com mediana máxima de \$\d+[\.,]\d+\$ na Ilha do Frade\)",
            f"média de $ME_p$ para ${formatar_numero_br(m_sh['me_p_medio'], 2)}$ em Linhares e ${formatar_numero_br(m_if['me_p_medio'], 2)}$ em Vitória (com mediana máxima de ${formatar_numero_br(m_if['me_p_mediano'], 2)}$ na Ilha do Frade)",
        )

    if "São Silvano" in d_m and "Litorâneo" in d_m:
        m_ss = d_m["São Silvano"]
        m_lit = d_m["Litorâneo"]
        min_faixa = min(m_ss["me_p_medio"], m_lit["me_p_medio"])
        max_faixa = max(m_ss["me_p_medio"], m_lit["me_p_medio"])
        tex = safe_replace(
            tex,
            r"faixa de \$\d+[\.,]\d+\$ a \$\d+[\.,]\d+\$, dependentes primariamente",
            f"faixa de ${formatar_numero_br(min_faixa, 2)}$ a ${formatar_numero_br(max_faixa, 2)}$, dependentes primariamente",
        )

    # Parágrafo da Seção 4 (Matriz de Decisão: total de covas avaliadas)
    tex = safe_replace(
        tex,
        r"cinza nas \$\d+[\.,]?\d*\$ covas avaliadas\.",
        f"cinza nas ${formatar_numero_br(tot_covas_dbscan, 0)}$ covas avaliadas.",
    )

    # Proporção de covas desqualificadas e viáveis na Seção 4
    min_inap_pct = df_met["covas_inaptas_pct"].min()
    max_inap_pct = df_met["covas_inaptas_pct"].max()
    tex = safe_replace(
        tex,
        r"situou-se rigorosamente entre \d+[\.,]\d+\\?% e \d+[\.,]\d+\\?% \(média metropolitana de \d+[\.,]\d+\\?%\)\.",
        f"situou-se rigorosamente entre {formatar_numero_br(min_inap_pct, 1)}\\% e {formatar_numero_br(max_inap_pct, 1)}\\% (média metropolitana de {formatar_numero_br(tot_inaptas_pct, 1)}\\%).",
    )

    # Preservação de covas aptas
    tex = safe_replace(
        tex,
        r"permitindo que \$\d+[\.,]?\d*\$ covas \(\d+[\.,]\d+\\?%\) fossem preservadas e liberadas para arborização\.",
        f"permitindo que ${formatar_numero_br(tot_aptas, 0)}$ covas ({formatar_numero_br(tot_aptas_pct, 1)}\\%) fossem preservadas e liberadas para arborização.",
    )

    # Parágrafo de abertura da Seção 5 (Espécies Nativas)
    tex = safe_replace(
        tex,
        r"As \$\d+[\.,]?\d*\$ covas que mantiveram aptidão física viável \(\$ME_p > 0\$\) foram submetidas",
        f"As ${formatar_numero_br(tot_aptas, 0)}$ covas que mantiveram aptidão física viável ($ME_p > 0$) foram submetidas",
    )

    return tex


def executar_consolidacao(
    output_root: Path | str = DEFAULT_OUTPUT_ROOT,
    template_tex_path: Path | str = DEFAULT_TEMPLATE_TEX,
    export_dir: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Função principal que orquestra a extração, consolidação em CSV e geração de LaTeX.
    """
    out_root = Path(output_root)
    tpl_path = Path(template_tex_path)
    exp_dir = Path(export_dir) if export_dir else out_root

    logger.info("=" * 80)
    logger.info("CONSOLIDAÇÃO ESTATÍSTICA E GERAÇÃO DE LATEX — ARBO-PROCESS")
    logger.info("=" * 80)

    # 1. Resolver pastas mais recentes
    run_dirs = find_latest_run_directories(out_root)
    logger.info(f"Diretórios de execução identificados ({len(run_dirs)}):")
    for slug, p in run_dirs.items():
        logger.info(f"  - {slug}: {p.name}")

    # 2. Extrações
    logger.info("Extraindo dados de calçadas...")
    df_calc = extrair_estatisticas_calcadas(run_dirs)

    logger.info("Extraindo indicadores radiométricos e prioridade...")
    df_rad = extrair_estatisticas_radiometricas(run_dirs)

    logger.info("Extraindo métrica espacial e matriz de decisão...")
    df_met = extrair_estatisticas_metrica_decisao(run_dirs)

    logger.info("Extraindo recomendação botânica multicritério...")
    df_esp, df_pivot = extrair_especies_selecionadas(run_dirs)

    # 3. Exportar CSVs
    logger.info(f"Exportando arquivos CSV em {exp_dir}...")
    csv_paths = exportar_csvs_consolidados(df_calc, df_rad, df_met, df_esp, exp_dir)
    for k, p in csv_paths.items():
        logger.info(f"  [OK] CSV ({k}): {p.name}")

    # 4. Preenchimento de LaTeX
    tex_out_path = exp_dir / "tabelas_preenchidas.tex"
    logger.info(f"Carregando template base: {tpl_path}...")
    if tpl_path.exists():
        with open(tpl_path, "r", encoding="utf-8") as f:
            template_tex = f.read()

        filled_tex = preencher_documento_latex(
            template_tex_content=template_tex,
            df_calc=df_calc,
            df_rad=df_rad,
            df_met=df_met,
            df_pivot=df_pivot,
        )

        with open(tex_out_path, "w", encoding="utf-8") as f:
            f.write(filled_tex)
        logger.info(f"  [OK] Documento LaTeX gerado: {tex_out_path}")

        # Salvar cópia também no diretório src/export para conveniência
        src_export_tex = Path(__file__).parent / "tabelas_preenchidas.tex"
        with open(src_export_tex, "w", encoding="utf-8") as f:
            f.write(filled_tex)
        logger.info(f"  [OK] Cópia em src/export: {src_export_tex}")
    else:
        logger.warning(
            f"  Template base não encontrado em {tpl_path}. Pulo da geração LaTeX."
        )
        filled_tex = ""

    logger.info("=" * 80)
    logger.info("CONSOLIDAÇÃO ESTATÍSTICA E GERAÇÃO DE LATEX FINALIZADAS COM SUCESSO!")
    logger.info("=" * 80)

    return {
        "run_dirs": run_dirs,
        "df_calc": df_calc,
        "df_rad": df_rad,
        "df_met": df_met,
        "df_esp": df_esp,
        "df_pivot": df_pivot,
        "csv_paths": csv_paths,
        "tex_path": tex_out_path,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Consolidação estatística de execuções arbo-process e preenchimento de LaTeX"
    )
    parser.add_argument(
        "--output-root",
        type=str,
        default=str(DEFAULT_OUTPUT_ROOT),
        help=f"Diretório raiz com as execuções (padrão: {DEFAULT_OUTPUT_ROOT})",
    )
    parser.add_argument(
        "--template-tex",
        type=str,
        default=str(DEFAULT_TEMPLATE_TEX),
        help=f"Caminho para o modelo LaTeX base (padrão: {DEFAULT_TEMPLATE_TEX})",
    )
    parser.add_argument(
        "--export-dir",
        type=str,
        default=None,
        help="Diretório onde os CSVs e o LaTeX gerado serão salvos (padrão: output-root)",
    )
    args = parser.parse_args()

    executar_consolidacao(
        output_root=args.output_root,
        template_tex_path=args.template_tex,
        export_dir=args.export_dir,
    )


if __name__ == "__main__":
    main()
