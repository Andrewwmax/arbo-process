#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de Extração e Consolidação Estatística dos Resultados do arbo-process.

Este script processa os artefatos gerados nas execuções reais em Outputs/:
  1. Geometria e acessibilidade de calçadas (estatisticas_calcadas.json);
  2. Indicadores radiométricos de vegetação e prioridade térmica (Rasters GeoTIFF via rasterio);
  3. Amostragem de covas e Métrica Espacial (ME_p pós-DBSCAN 20m via geopandas);
  4. Matriz de Decisão e exclusões por buffers rígidos (2D/3D);
  5. Recomendação automatizada de espécies nativas (CSVs).

Autor: Equipe arbo-process / Momentum
Data: 2026-10-06
"""

import os
import glob
import json
import argparse
import numpy as np
import pandas as pd
import rasterio
import geopandas as gpd

from src.logs.the_logger import get_app_logger

logger = get_app_logger()

# Diretórios padrão das execuções reais
DEFAULT_RUN_DIRS = {
    "Colatina (São Silvano)": "/mnt/01969D9544CEF769/GDRIVE/Momentum/Outputs/20261006_105936_colatina_saosilvano",
    "Linhares (Shell)": "/mnt/01969D9544CEF769/GDRIVE/Momentum/Outputs/20261006_110005_linhares_shell",
    "São Mateus (Litorâneo)": "/mnt/01969D9544CEF769/GDRIVE/Momentum/Outputs/20261006_110038_saomateus_litoraneo",
    "Vitória (Ilha do Frade)": "/mnt/01969D9544CEF769/GDRIVE/Momentum/Outputs/20261006_110104_vitoria_ilhadofrade",
}

RASTER_PREFIXES = {
    "Colatina (São Silvano)": "COL_PAN",
    "Linhares (Shell)": "LIN_PAN",
    "São Mateus (Litorâneo)": "SM_PAN",
    "Vitória (Ilha do Frade)": "VIX_PAN",
}


def extrair_estatisticas_calcadas(run_dirs: dict[str, str]) -> pd.DataFrame:
    """Lê estatisticas_calcadas.json e monta DataFrame consolidado."""
    registros = []
    for nome, d in run_dirs.items():
        json_path = os.path.join(d, "estatisticas_calcadas.json")
        if not os.path.exists(json_path):
            logger.warning(f"Arquivo não encontrado: {json_path}")
            continue
        with open(json_path, "r", encoding="utf-8") as f:
            dados = json.load(f)
        dados["local"] = nome
        registros.append(dados)
    return pd.DataFrame(registros)


def extrair_estatisticas_radiometricas(run_dirs: dict[str, str], prefixes: dict[str, str]) -> pd.DataFrame:
    """Lê rasters GeoTIFF de vegetação e prioridade térmica calculando métricas e classes."""
    registros = []
    for nome, d in run_dirs.items():
        pref = prefixes.get(nome, "")
        msavi_mean = np.nan
        dossel_denso_pct = np.nan
        vagos_pct = np.nan
        prio_mean = np.nan

        # 1. Prioridade: arquivo JSON de estatísticas radiométricas do bairro
        json_file = os.path.join(d, "estatisticas_radiometricas.json")
        if os.path.exists(json_file):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    rad_data = json.load(f)
                msavi_mean = float(rad_data.get("msavi_ndvi_medio", np.nan))
                dossel_denso_pct = float(rad_data.get("dossel_denso_pct", np.nan))
                vagos_pct = float(rad_data.get("superficies_sem_vegetacao_pct", np.nan))
                prio_mean = float(rad_data.get("indice_prioridade_pi_medio", np.nan))
            except (OSError, json.JSONDecodeError, KeyError, ValueError) as e:
                logger.warning(f"Falha ao ler JSON radiométrico em {json_file}: {e}")

        # 2. Se necessário, busca rasters específicos do bairro ou legados
        if np.isnan(msavi_mean) or np.isnan(dossel_denso_pct) or np.isnan(vagos_pct):
            bairro_veg = glob.glob(os.path.join(d, "**/*bairro_estatisticas*.tif"), recursive=True)
            tifs_veg = bairro_veg if bairro_veg else glob.glob(os.path.join(d, f"**/*{pref}*.tif"), recursive=True)

            if tifs_veg:
                try:
                    with rasterio.open(tifs_veg[0]) as src:
                        arr = src.read(1)
                        nodata = src.nodata
                        valid = arr[arr != nodata] if nodata is not None else arr
                        valid = valid[~np.isnan(valid)]
                        if len(valid) > 0:
                            msavi_mean = float(valid.mean())
                            dossel_denso_pct = float((valid >= 0.50).sum() / len(valid) * 100.0)
                            vagos_pct = float((valid < 0.30).sum() / len(valid) * 100.0)
                except (rasterio.errors.RasterioError, OSError, ValueError) as e:
                    logger.warning(f"Falha ao ler raster de vegetação em {tifs_veg[0]}: {e}")

        if np.isnan(prio_mean):
            bairro_prio = glob.glob(os.path.join(d, "**/*prioridade*bairro*.tif"), recursive=True)
            tifs_prio = bairro_prio if bairro_prio else glob.glob(os.path.join(d, "**/*prioridade*.tif"), recursive=True)
            if tifs_prio:
                try:
                    with rasterio.open(tifs_prio[0]) as src:
                        arr = src.read(1)
                        nodata = src.nodata
                        valid = arr[arr != nodata] if nodata is not None else arr
                        valid = valid[~np.isnan(valid)]
                        if len(valid) > 0:
                            prio_mean = float(valid.mean())
                except (rasterio.errors.RasterioError, OSError, ValueError) as e:
                    logger.warning(f"Falha ao ler raster de prioridade em {tifs_prio[0]}: {e}")

        registros.append({
            "local": nome,
            "msavi_ndvi_medio": msavi_mean,
            "dossel_denso_pct": dossel_denso_pct,
            "superficies_sem_vegetacao_pct": vagos_pct,
            "indice_prioridade_pi_medio": prio_mean
        })
    return pd.DataFrame(registros)


def extrair_estatisticas_metrica_decisao(run_dirs: dict[str, str]) -> pd.DataFrame:
    """Extrai covas pós-DBSCAN, pontuação ME_p, colisões e viabilidade da Matriz de Decisão."""
    registros = []
    for nome, d in run_dirs.items():
        # Métrica espacial
        metrica_tifs = glob.glob(os.path.join(d, "02_Metrica_Espacial", "*.gpkg"))
        decisao_tifs = glob.glob(os.path.join(d, "03_Matriz_Decisao", "*.gpkg"))

        total_covas = 0
        me_p_mean = np.nan
        me_p_median = np.nan
        me_p_min = np.nan
        me_p_max = np.nan

        inaptas = 0
        aptas = 0
        colisao_p = 0
        colisao_f = 0
        colisao_t = 0

        if metrica_tifs:
            try:
                gdf_m = gpd.read_file(metrica_tifs[0])
                total_covas = len(gdf_m)
                if "me_p" in gdf_m.columns:
                    me_p_mean = float(gdf_m["me_p"].mean())
                    me_p_median = float(gdf_m["me_p"].median())
                    me_p_min = float(gdf_m["me_p"].min())
                    me_p_max = float(gdf_m["me_p"].max())
            except Exception as e:
                logger.warning(f"Falha ao ler métrica espacial de {nome} em {metrica_tifs[0]}: {e}")

        if decisao_tifs:
            try:
                gdf_d = gpd.read_file(decisao_tifs[0])
                if "me_p" in gdf_d.columns:
                    inaptas = int((gdf_d["me_p"] == 0).sum())
                    aptas = int((gdf_d["me_p"] > 0).sum())
                if "colisao_poste" in gdf_d.columns:
                    colisao_p = int((gdf_d["colisao_poste"] == 0).sum())
                if "colisao_fiacao" in gdf_d.columns:
                    colisao_f = int((gdf_d["colisao_fiacao"] == 0).sum())
                if "colisao_tubulacao" in gdf_d.columns:
                    colisao_t = int((gdf_d["colisao_tubulacao"] == 0).sum())
                colisao_g = int((gdf_d["colisao_gas"] == 0).sum()) if "colisao_gas" in gdf_d.columns else 0
                colisao_b = int((gdf_d["colisao_bueiro"] == 0).sum()) if "colisao_bueiro" in gdf_d.columns else 0
            except Exception as e:
                logger.warning(f"Falha ao ler matriz de decisão de {nome} em {decisao_tifs[0]}: {e}")

        registros.append({
            "local": nome,
            "covas_dbscan": total_covas,
            "me_p_medio": me_p_mean,
            "me_p_mediano": me_p_median,
            "me_p_min": me_p_min,
            "me_p_max": me_p_max,
            "covas_inaptas": inaptas,
            "covas_inaptas_pct": (inaptas / total_covas * 100.0) if total_covas > 0 else 0,
            "covas_aptas": aptas,
            "covas_aptas_pct": (aptas / total_covas * 100.0) if total_covas > 0 else 0,
            "colisao_poste": colisao_p,
            "colisao_fiacao": colisao_f,
            "colisao_tubulacao": colisao_t,
            "colisao_gas": colisao_g,
            "colisao_bueiro": colisao_b,
        })
    return pd.DataFrame(registros)


def extrair_especies_selecionadas(run_dirs: dict[str, str]) -> pd.DataFrame:
    """Extrai distribuição de espécies dos CSVs finais de recomendação."""
    registros = []
    for nome, d in run_dirs.items():
        csvs = glob.glob(os.path.join(d, "04_Selecao_Especies", "*.csv"))
        if not csvs:
            continue
        try:
            df_sp = pd.read_csv(csvs[0])
            total = len(df_sp)
            if "especie_ideal" in df_sp.columns:
                contagem = df_sp["especie_ideal"].value_counts()
                for sp, qtd in contagem.items():
                    registros.append({
                        "local": nome,
                        "especie_ideal": sp,
                        "quantidade": int(qtd),
                        "percentual": float(qtd / total * 100.0)
                    })
        except Exception as e:
            logger.warning(f"Falha ao ler CSV de espécies de {nome} em {csvs[0]}: {e}")
    return pd.DataFrame(registros)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extração das estatísticas reais do pipeline arbo-process")
    parser.add_argument("--output-csv", action="store_true", help="Salva resumos em formato CSV no diretório atual")
    args = parser.parse_args()

    logger.info("=" * 80)
    logger.info("EXTRAÇÃO E CONSOLIDAÇÃO DOS DADOS REAIS — PIPELINE ARBO-PROCESS")
    logger.info("=" * 80)

    # 1. Calçadas
    logger.info("--- 1. METRICA DE CALÇADAS URBANAS (estatisticas_calcadas.json) ---")
    df_calc = extrair_estatisticas_calcadas(DEFAULT_RUN_DIRS)
    colunas_calc = [
        "local", "total_measurements", "total_linear_km", "mean_width",
        "median_width", "min_width", "max_width", "std_width",
        "less_than_1m_pct", "real_sidewalks_pct", "accessible_sidewalks_pct"
    ]
    logger.info("\n" + df_calc[colunas_calc].to_string(index=False))

    # 2. Radiometria e Vegetação
    logger.info("--- 2. INDICADORES RADIOMÉTRICOS E PRIORIDADE (Rasters GeoTIFF) ---")
    df_rad = extrair_estatisticas_radiometricas(DEFAULT_RUN_DIRS, RASTER_PREFIXES)
    logger.info("\n" + df_rad.to_string(index=False))

    # 3. Métrica Espacial e Matriz de Decisão
    logger.info("--- 3. MÉTRICA ESPACIAL (ME_p) E MATRIZ DE DECISÃO ---")
    df_met = extrair_estatisticas_metrica_decisao(DEFAULT_RUN_DIRS)
    logger.info("\n" + df_met.to_string(index=False))

    # 4. Seleção de Espécies
    logger.info("--- 4. RECOMENDAÇÃO AUTOMATIZADA DE ESPÉCIES NATIVAS ---")
    df_esp = extrair_especies_selecionadas(DEFAULT_RUN_DIRS)
    logger.info("\n" + df_esp.to_string(index=False))

    if args.output_csv:
        df_calc.to_csv("resumo_estatisticas_calcadas.csv", index=False)
        df_rad.to_csv("resumo_estatisticas_radiometricas.csv", index=False)
        df_met.to_csv("resumo_estatisticas_metrica_decisao.csv", index=False)
        df_esp.to_csv("resumo_especies_selecionadas.csv", index=False)
        logger.info("Arquivos CSV exportados com sucesso!")

    logger.info("=" * 80)
    logger.info("PROCESSAMENTO FINALIZADO.")
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
