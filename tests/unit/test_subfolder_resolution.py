"""
Testes unitários para resolução de insumos com especificidade de subpastas,
padrões no .env e logging com trace.
"""

from pathlib import Path
import tempfile
import pytest

from src.utils import find_matching_file, find_base_multispectral_raster
from main import resolve_municipality_data_paths


def test_find_matching_file_exact_subfolder_path(tmp_path):
    calcada_dir = tmp_path / "calcada"
    calcada_dir.mkdir()
    real_file = calcada_dir / "calcada_real.gpkg"
    real_file.touch()
    draft_file = calcada_dir / "calcada_draft.gpkg"
    draft_file.touch()

    # Busca exatamente calcada/calcada_real.gpkg
    res = find_matching_file(tmp_path, ["calcada/calcada_real.gpkg"])
    assert res == real_file

    # Busca exatamente calcada/calcada_draft.gpkg
    res_draft = find_matching_file(tmp_path, ["calcada/calcada_draft.gpkg"])
    assert res_draft == draft_file


def test_find_matching_file_glob_in_subfolder(tmp_path):
    agua_dir = tmp_path / "agua"
    agua_dir.mkdir()
    agua_real = agua_dir / "agua_rede_real_reproj_norm_merged_valid.gpkg"
    agua_real.touch()
    agua_old = agua_dir / "agua_old.gpkg"
    agua_old.touch()

    # Busca padrão glob com subpasta
    res = find_matching_file(tmp_path, ["agua/*real*.gpkg"])
    assert res == agua_real


def test_find_matching_file_subfolder_name_with_reproj_priority(tmp_path):
    esgoto_dir = tmp_path / "esgoto"
    esgoto_dir.mkdir()
    esgoto_base = esgoto_dir / "esgoto_rede.gpkg"
    esgoto_base.touch()
    esgoto_valid = esgoto_dir / "esgoto_reproj_norm_merged_valid.gpkg"
    esgoto_valid.touch()

    # Passa apenas o nome da subpasta
    res = find_matching_file(tmp_path, ["esgoto"])
    assert res == esgoto_valid


def test_find_matching_file_fallback_to_root(tmp_path):
    # Arquivo solto na raiz (caso de transição / locais sem subpasta criada)
    root_postes = tmp_path / "Colatina - Bairro - Postes_reproj_norm_merged_valid.gpkg"
    root_postes.touch()

    res = find_matching_file(tmp_path, ["postes/postes_real.gpkg", "postes/*.gpkg", "poste", "postes"])
    assert res == root_postes


def test_find_base_multispectral_raster_in_indice_subfolder(tmp_path):
    indice_dir = tmp_path / "indice" / "NDVI"
    indice_dir.mkdir(parents=True)

    # Imagens brutas de 4 bandas com prefixo
    old_raster = indice_dir / "COL_PAN_CBERS_4A_WPM_20240729_196_138_L4.tif"
    old_raster.touch()
    recent_raster = indice_dir / "COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif"
    recent_raster.touch()

    # Arquivo derivado que deve ser descartado
    derived_ndvi = indice_dir / "COL_PAN_CBERS_4A_WPM_20260207_195_138_L4_NDVI.tif"
    derived_ndvi.touch()

    res = find_base_multispectral_raster(tmp_path, "colatina")
    assert res == recent_raster


def test_resolve_municipality_data_paths_logs_trace(tmp_path, monkeypatch):
    from main import logger

    # Criar subpasta do local e arquivos fictícios
    loc_dir = tmp_path / "colatina_saosilvano"
    loc_dir.mkdir()
    (loc_dir / "COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif").touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "colatina_especies.csv").touch()

    trace_calls = []
    monkeypatch.setattr(logger, "trace", lambda msg: trace_calls.append(msg))

    paths = resolve_municipality_data_paths(
        base_dir=tmp_path,
        municipio_slug="colatina_saosilvano",
    )

    assert len(trace_calls) >= 10
    assert any("raster_tif" in call for call in trace_calls)
    assert any("calcada_gpkg" in call for call in trace_calls)
    assert any("species_csv" in call for call in trace_calls)


def test_resolve_fused_raster_path(tmp_path):
    loc_dir = tmp_path / "linhares_shell"
    loc_dir.mkdir()
    raster_sub = loc_dir / "raster"
    raster_sub.mkdir()
    fused_tif = raster_sub / "LIN_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif"
    fused_tif.touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "linhares_especies.csv").touch()

    # 1. Resolução automática na subpasta raster/
    paths = resolve_municipality_data_paths(
        base_dir=tmp_path,
        municipio_slug="linhares_shell",
    )
    assert paths["fused_raster_tif"] == fused_tif

    # 2. Resolução via override custom_fused_raster_path
    custom_fused = tmp_path / "my_custom_fused.tif"
    custom_fused.touch()
    paths_custom = resolve_municipality_data_paths(
        base_dir=tmp_path,
        municipio_slug="linhares_shell",
        custom_fused_raster_path=str(custom_fused),
    )
    assert paths_custom["fused_raster_tif"] == custom_fused


def test_resolve_gas_gpkg(tmp_path):
    from src.config import BUFFER_GAS_M

    assert BUFFER_GAS_M == 3.0

    loc_dir = tmp_path / "linhares_shell"
    loc_dir.mkdir()
    ruas_dir = loc_dir / "ruas"
    ruas_dir.mkdir()
    gas_file = ruas_dir / "Linhares - Subterraneo Gas.gpkg"
    gas_file.touch()
    (loc_dir / "calcada.gpkg").touch()
    (loc_dir / "linhares_especies.csv").touch()

    paths = resolve_municipality_data_paths(
        base_dir=tmp_path,
        municipio_slug="linhares_shell",
    )
    assert paths["gas_gpkg"] == gas_file

    # Sem arquivo de gás em outro local
    other_dir = tmp_path / "colatina_saosilvano"
    other_dir.mkdir()
    (other_dir / "calcada.gpkg").touch()
    (other_dir / "colatina_especies.csv").touch()
    paths_other = resolve_municipality_data_paths(
        base_dir=tmp_path,
        municipio_slug="colatina_saosilvano",
    )
    assert paths_other["gas_gpkg"] is None

