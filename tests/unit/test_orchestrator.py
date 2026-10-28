"""
Testes unitários para o Orquestrador e Exceções do Pipeline (Item 3.07 / A4).
"""

from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
import pytest

from src.context import RunContext
from src.pipeline.exceptions import (
    MissingInputError,
    PipelineError,
    PipelineExecutionError,
)
from src.pipeline.orchestrator import (
    PipelineResult,
    build_run_context,
    run_pipeline,
)
from src.pipeline.stages import Stage4Result


def test_pipeline_exceptions_hierarchy():
    """Valida hierarquia de exceções de domínio."""
    assert issubclass(MissingInputError, PipelineError)
    assert issubclass(PipelineExecutionError, PipelineError)
    assert issubclass(PipelineError, Exception)


def test_build_run_context_missing_inputs(tmp_path: Path):
    """Garante que build_run_context lança MissingInputError com mensagens descritivas."""
    empty_base = tmp_path / "dados"
    empty_base.mkdir()

    # Sem pasta do local nem arquivos
    with pytest.raises(MissingInputError) as exc_info:
        build_run_context("local_inexistente", base_dir=empty_base, output_dir=tmp_path)
    assert "não encontrado" in str(exc_info.value)

    # Cria pasta com raster, mas sem calçada
    loc_dir = empty_base / "local_teste"
    loc_dir.mkdir()
    (loc_dir / "raster.tif").touch()

    with pytest.raises(MissingInputError) as exc_info:
        build_run_context("local_teste", base_dir=empty_base, output_dir=tmp_path)
    assert "calçada" in str(exc_info.value)

    # Adiciona calçada, mas sem espécies
    (loc_dir / "calcada.gpkg").touch()
    with pytest.raises(MissingInputError) as exc_info:
        build_run_context("local_teste", base_dir=empty_base, output_dir=tmp_path)
    assert "espécies" in str(exc_info.value)


def test_build_run_context_success(tmp_path: Path):
    """Testa construção bem-sucedida do contexto e geração de parametros_execucao.txt."""
    base_dir = tmp_path / "dados"
    loc_dir = base_dir / "vitoria"
    loc_dir.mkdir(parents=True)
    (loc_dir / "raster.tif").touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "especies.csv").touch()

    out_dir = tmp_path / "outputs"
    ctx = build_run_context(
        municipio_slug="vitoria",
        spectral_index="NDVI",
        base_dir=base_dir,
        output_dir=out_dir,
        run_timestamp="20261028_120000",
    )

    assert isinstance(ctx, RunContext)
    assert ctx.municipio_slug == "vitoria_ilhadofrade" or "vitoria" in ctx.municipio_slug
    assert ctx.run_output_dir.exists()
    assert (ctx.run_output_dir / "parametros_execucao.txt").exists()


def test_pipeline_result_properties(tmp_path: Path):
    """Testa propriedades computadas do objeto PipelineResult."""
    ctx = RunContext(run_output_dir=tmp_path, municipio_slug="teste")
    res = PipelineResult(context=ctx)

    assert res.output_dir == tmp_path
    assert res.aptos_count == 0
    assert res.evaluated_gdf is None

    # Com GeoDataFrames
    p1 = Point(0, 0)
    p2 = Point(1, 1)
    df_eval = gpd.GeoDataFrame({"me_p": [85.0, 0.0]}, geometry=[p1, p2])
    stage4 = Stage4Result(evaluated_gdf=df_eval, buffers_dict={}, camadas_usadas={})
    res.stage4_result = stage4
    assert res.evaluated_gdf is not None
    assert len(res.evaluated_gdf) == 2

    res.final_gdf = gpd.GeoDataFrame({"me_p": [85.0, 0.0, 50.0]}, geometry=[p1, p2, p1])
    assert res.aptos_count == 2


def test_run_pipeline_raises_missing_input_without_sys_exit(tmp_path: Path):
    """Testa que run_pipeline lança MissingInputError em vez de terminar com sys.exit."""
    empty_dir = tmp_path / "vazio"
    empty_dir.mkdir()

    with pytest.raises(MissingInputError):
        run_pipeline(
            municipio_slug="local_inexistente",
            custom_vegetation_raster_path=None,
            custom_sidewalk_vector_path=None,
            custom_species_csv_path=None,
        )
