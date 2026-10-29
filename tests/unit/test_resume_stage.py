"""
Testes unitários para retomada por estágio e flags CLI (Item 3.08 / A5).
"""

from pathlib import Path
import subprocess
import sys
import geopandas as gpd
from shapely.geometry import Point
import pytest

from main import create_cli_parser
from src.io.artifact_store import ArtifactStore
from src.pipeline.exceptions import MissingInputError, PipelineExecutionError
from src.pipeline.orchestrator import build_run_context, run_pipeline


def test_cli_parser_resume_and_overwrite_flags():
    """Testa que as flags --from-stage, --resume-run e --no-overwrite são reconhecidas."""
    parser = create_cli_parser()

    # Padrão
    args_default = parser.parse_args(["--local", "colatina"])
    assert args_default.from_stage == 1
    assert args_default.resume_run is None
    assert args_default.overwrite is True

    # Customizado
    args_custom = parser.parse_args([
        "--local", "colatina",
        "--from-stage", "3",
        "--resume-run", "/tmp/teste_run",
        "--no-overwrite",
    ])
    assert args_custom.from_stage == 3
    assert args_custom.resume_run == "/tmp/teste_run"
    assert args_custom.overwrite is False


def test_build_run_context_with_resume_run(tmp_path: Path):
    """Testa reaproveitamento de pasta de execução existente e atualização de parâmetros."""
    base_dir = tmp_path / "dados"
    loc_dir = base_dir / "vitoria"
    loc_dir.mkdir(parents=True)
    (loc_dir / "raster.tif").touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "especies.csv").touch()

    # Cria pasta prévia de execução com parametros_execucao.txt
    prev_run = tmp_path / "outputs" / "20261028_100000_vitoria_ilhadofrade"
    prev_run.mkdir(parents=True)
    p_file = prev_run / "parametros_execucao.txt"
    p_file.write_text("PARAMETROS INICIAIS\n", encoding="utf-8")

    ctx = build_run_context(
        municipio_slug="vitoria",
        base_dir=base_dir,
        resume_run_dir=prev_run,
        params_for_txt={"from_stage": 3, "overwrite": False},
    )

    assert ctx.run_output_dir == prev_run
    content = p_file.read_text(encoding="utf-8")
    assert "PARAMETROS INICIAIS" in content
    assert "[RETOMADA DE EXECUÇÃO]" in content
    assert "A partir da etapa: 3" in content


def test_build_run_context_invalid_resume_run(tmp_path: Path):
    """Testa erro amigável ao tentar retomar de pasta inexistente."""
    base_dir = tmp_path / "dados"
    loc_dir = base_dir / "vitoria"
    loc_dir.mkdir(parents=True)
    (loc_dir / "raster.tif").touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "especies.csv").touch()

    invalid_dir = tmp_path / "pasta_fantasma"
    with pytest.raises(MissingInputError) as exc_info:
        build_run_context(
            municipio_slug="vitoria",
            base_dir=base_dir,
            resume_run_dir=invalid_dir,
        )
    assert "Diretório de retomada (--resume-run) não encontrado" in str(exc_info.value)


def test_run_pipeline_resume_stage_missing_artifact(tmp_path: Path):
    """Testa falha com PipelineExecutionError quando artefato anterior da retomada não existe."""
    base_dir = tmp_path / "dados"
    loc_dir = base_dir / "vitoria"
    loc_dir.mkdir(parents=True)
    (loc_dir / "raster.tif").touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "especies.csv").write_text("nome_cientifico,nome_popular\nSp1,Pop1\n", encoding="utf-8")

    prev_run = tmp_path / "outputs" / "20261028_110000_vitoria_ilhadofrade"
    prev_run.mkdir(parents=True)

    with pytest.raises(PipelineExecutionError) as exc_info:
        run_pipeline(
            municipio_slug="vitoria",
            custom_vegetation_raster_path=str(loc_dir / "raster.tif"),
            custom_sidewalk_vector_path=str(loc_dir / "calcada.gpkg"),
            custom_species_csv_path=str(loc_dir / "especies.csv"),
            from_stage=3,
            resume_run=str(prev_run),
            export_maps=False,
            export_statistics=False,
        )
    assert "Não foi possível carregar artefato da Etapa 2" in str(exc_info.value)


def test_run_pipeline_resume_stage_success(tmp_path: Path):
    """Testa retomada com sucesso a partir da etapa 3 com artefato prévio da etapa 2."""
    from src.config import DEFAULT_CRS

    base_dir = tmp_path / "dados"
    loc_dir = base_dir / "vitoria"
    loc_dir.mkdir(parents=True)
    (loc_dir / "raster.tif").touch()
    (loc_dir / "calcada.gpkg").touch()

    # Espécies com colunas mínimas
    species_content = (
        "identificacao_nome_popular,identificacao_especie_cientifico,"
        "dimensoes_altura_maxima_comum_m,infraestrutura_tipo_de_raiz,morfologia_formato_da_copa\n"
        "Ipe Amarelo,Handroanthus chrysotrichus,8.0,Pivotante profunda,Arredondada\n"
    )
    (loc_dir / "especies.csv").write_text(species_content, encoding="utf-8")

    prev_run = tmp_path / "outputs" / "20261028_110000_vitoria_ilhadofrade"
    prev_run.mkdir(parents=True)

    # Cria artefato sintético da etapa 2 via ArtifactStore
    store = ArtifactStore(base_dir=prev_run)
    vagos_gdf = gpd.GeoDataFrame(
        {"largura_calcada_m": [2.5], "indice_vegetacao": [0.15]},
        geometry=[Point(300000, 7800000)],
        crs=DEFAULT_CRS,
    )
    store.save_gdf(vagos_gdf, stage="vagos", municipio_slug="vitoria_ilhadofrade", spectral_index="NDVI")

    result = run_pipeline(
        municipio_slug="vitoria",
        custom_vegetation_raster_path=str(loc_dir / "raster.tif"),
        custom_sidewalk_vector_path=str(loc_dir / "calcada.gpkg"),
        custom_species_csv_path=str(loc_dir / "especies.csv"),
        from_stage=3,
        resume_run=str(prev_run),
        export_maps=False,
        export_statistics=False,
    )

    assert result is not None
    assert result.final_gdf is not None
    assert len(result.final_gdf) == 1
    assert result.aptos_count == 1

