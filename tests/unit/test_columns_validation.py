"""
Testes unitários para o módulo de colunas e validação de contratos entre estágios.
"""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from src.columns import (
    COL_COVA_ID,
    COL_D_P,
    COL_D_RE,
    COL_ESPECIE_RECOMENDADA,
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
    COL_ME_P,
    COL_ME_P_BRUTO,
    COL_QTD_ESPECIES_APTAS,
    COL_SP_ALTURA_MAX,
    COL_SP_FORMATO_COPA,
    COL_SP_TIPO_RAIZ,
    SPECIES_DF_MINIMUM_COLUMNS,
    STAGE2_REQUIRED_OUTPUT_COLUMNS,
    STAGE3_REQUIRED_INPUT_COLUMNS,
    STAGE3_REQUIRED_OUTPUT_COLUMNS,
    STAGE4_REQUIRED_INPUT_COLUMNS,
    STAGE4_REQUIRED_OUTPUT_COLUMNS,
    STAGE5_REQUIRED_INPUT_COLUMNS,
    STAGE5_REQUIRED_OUTPUT_COLUMNS,
    validate_stage_columns,
)


def test_column_constants_defined() -> None:
    """Verifica se as constantes essenciais de colunas estão definidas."""
    assert COL_GEOMETRY == "geometry"
    assert COL_LARGURA_CALCADA == "largura_calcada_m"
    assert COL_D_P == "d_p"
    assert COL_D_RE == "d_re"
    assert COL_ME_P == "me_p"
    assert COL_ME_P_BRUTO == "me_p_bruto"
    assert COL_COVA_ID == "cova_id"
    assert COL_QTD_ESPECIES_APTAS == "qtd_especies_aptas"
    assert COL_ESPECIE_RECOMENDADA == "especie_recomendada"


def test_stage_schemas_defined() -> None:
    """Verifica se os schemas de estágio contêm os atributos-chave."""
    assert COL_GEOMETRY in STAGE2_REQUIRED_OUTPUT_COLUMNS
    assert COL_LARGURA_CALCADA in STAGE2_REQUIRED_OUTPUT_COLUMNS

    assert COL_LARGURA_CALCADA in STAGE3_REQUIRED_INPUT_COLUMNS
    assert COL_ME_P in STAGE3_REQUIRED_OUTPUT_COLUMNS

    assert COL_D_P in STAGE4_REQUIRED_INPUT_COLUMNS
    assert COL_ME_P_BRUTO in STAGE4_REQUIRED_OUTPUT_COLUMNS

    assert COL_ME_P in STAGE5_REQUIRED_INPUT_COLUMNS
    assert COL_ESPECIE_RECOMENDADA in STAGE5_REQUIRED_OUTPUT_COLUMNS

    assert COL_SP_ALTURA_MAX in SPECIES_DF_MINIMUM_COLUMNS


def test_validate_stage_columns_success() -> None:
    """Valida execução bem-sucedida de validação de colunas em cada estágio."""
    p = Point(365000, 7920000)

    # Stage 2 Output
    gdf_s2 = gpd.GeoDataFrame(
        {COL_LARGURA_CALCADA: [2.5]},
        geometry=[p],
        crs="EPSG:31984",
    )
    assert validate_stage_columns(
        gdf_s2,
        STAGE2_REQUIRED_OUTPUT_COLUMNS,
        "Etapa 2",
    ) is True

    # Stage 3 Output
    gdf_s3 = gpd.GeoDataFrame(
        {
            COL_LARGURA_CALCADA: [2.5],
            COL_D_P: [5.0],
            COL_D_RE: [3.0],
            COL_ME_P: [85.0],
        },
        geometry=[p],
        crs="EPSG:31984",
    )
    assert validate_stage_columns(
        gdf_s3,
        STAGE3_REQUIRED_OUTPUT_COLUMNS,
        "Etapa 3",
    ) is True

    # Stage 4 Output
    gdf_s4 = gpd.GeoDataFrame(
        {
            COL_LARGURA_CALCADA: [2.5],
            COL_ME_P: [85.0],
            COL_ME_P_BRUTO: [85.0],
        },
        geometry=[p],
        crs="EPSG:31984",
    )
    assert validate_stage_columns(
        gdf_s4,
        STAGE4_REQUIRED_OUTPUT_COLUMNS,
        "Etapa 4",
    ) is True

    # Stage 5 Output
    gdf_s5 = gpd.GeoDataFrame(
        {
            COL_COVA_ID: [1],
            COL_QTD_ESPECIES_APTAS: [3],
            COL_ESPECIE_RECOMENDADA: ["Ipê"],
        },
        geometry=[p],
        crs="EPSG:31984",
    )
    assert validate_stage_columns(
        gdf_s5,
        STAGE5_REQUIRED_OUTPUT_COLUMNS,
        "Etapa 5",
    ) is True

    # Species DF minimum
    df_sp = pd.DataFrame({
        COL_SP_ALTURA_MAX: [10.0],
        COL_SP_TIPO_RAIZ: ["Pivotante"],
        COL_SP_FORMATO_COPA: ["Arredondada"],
    })
    assert validate_stage_columns(
        df_sp,
        SPECIES_DF_MINIMUM_COLUMNS,
        "Base de Espécies",
    ) is True


def test_validate_stage_columns_missing_raises() -> None:
    """Valida que ausência de colunas lança ValueError descritivo com nome da etapa."""
    p = Point(365000, 7920000)
    gdf_incompleto = gpd.GeoDataFrame(
        {COL_LARGURA_CALCADA: [2.5]},
        geometry=[p],
        crs="EPSG:31984",
    )

    with pytest.raises(
        ValueError,
        match=r"\[Etapa 3 Saída\] Inconsistência de colunas:.*d_p",
    ):
        validate_stage_columns(
            gdf_incompleto,
            STAGE3_REQUIRED_OUTPUT_COLUMNS,
            "Etapa 3 Saída",
        )


def test_validate_stage_columns_none_raises() -> None:
    """Valida que GeoDataFrame nulo lança ValueError com identificador da etapa."""
    with pytest.raises(
        ValueError,
        match=r"\[Etapa 2\] Inconsistência de colunas: GeoDataFrame é nulo\.",
    ):
        validate_stage_columns(None, STAGE2_REQUIRED_OUTPUT_COLUMNS, "Etapa 2")
