import re
from pathlib import Path
import pytest
from src.config import (
    WEIGHT_SIDEWALK_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    LIMIAR_MIN_CALCADA,
    LIMIAR_IDEAL_CALCADA,
    LIMIAR_MIN_POSTE,
    LIMIAR_IDEAL_POSTE,
    LIMIAR_MIN_FIACAO,
    LIMIAR_IDEAL_FIACAO,
    BUFFER_POSTE_M,
    BUFFER_FIACAO_M,
    BUFFER_TUBULACAO_M,
    BUFFER_BUEIRO_M,
    DEFAULT_CRS,
    validate_weights,
)


def test_weights_sum_to_one():
    total_weight = WEIGHT_SIDEWALK_WIDTH + WEIGHT_POST_DISTANCE + WEIGHT_POWERLINE_DIST
    assert pytest.approx(total_weight, abs=1e-6) == 1.0
    assert validate_weights() is True


def test_thresholds_values():
    assert LIMIAR_MIN_CALCADA == 1.5
    assert LIMIAR_IDEAL_CALCADA == 2.5
    assert LIMIAR_MIN_POSTE == 1.5
    assert LIMIAR_IDEAL_POSTE == 5.0
    assert LIMIAR_MIN_FIACAO == 1.5
    assert LIMIAR_IDEAL_FIACAO == 3.0


def test_buffer_radii():
    assert BUFFER_POSTE_M == 1.5
    assert BUFFER_FIACAO_M == 1.5
    assert BUFFER_TUBULACAO_M == 1.0
    assert BUFFER_BUEIRO_M == 5.0


def test_default_crs():
    assert DEFAULT_CRS == "EPSG:31984"


def test_run_output_context_isolation(tmp_path):
    from src.config import (
        OUTPUT_DIR,
        get_output_dir,
        set_run_output_context,
        get_current_run_output_dir,
    )

    # 1. Sem contexto ativo: usa OUTPUT_DIR padrão
    set_run_output_context(None)
    assert get_current_run_output_dir() is None
    default_dir = get_output_dir("01_Pixels_Vagos")
    assert default_dir == OUTPUT_DIR / "01_Pixels_Vagos"

    # 2. Com contexto ativo (ex: datetime_location): usa pasta isolada
    custom_run = tmp_path / "20261002_190000_colatina_saosilvano"
    set_run_output_context(custom_run)
    assert get_current_run_output_dir() == custom_run

    isolated_dir = get_output_dir("01_Pixels_Vagos")
    assert isolated_dir == custom_run / "01_Pixels_Vagos"
    assert isolated_dir.exists()

    # 3. Reseta contexto
    set_run_output_context(None)
    assert get_current_run_output_dir() is None
    assert get_output_dir("01_Pixels_Vagos") == OUTPUT_DIR / "01_Pixels_Vagos"


def test_config_env_example_parity():
    """
    Testa se todas as chaves ARBO_* usadas em src/config.py estão documentadas no .env.example
    e vice-versa, prevenindo deriva silenciosa de configuração (M11).
    """
    root_dir = Path(__file__).resolve().parent.parent.parent
    config_file = root_dir / "src" / "config.py"
    env_example_file = root_dir / ".env.example"

    assert config_file.exists(), f"Arquivo config.py não encontrado em {config_file}"
    assert env_example_file.exists(), f"Arquivo .env.example não encontrado em {env_example_file}"

    config_text = config_file.read_text(encoding="utf-8")
    env_example_text = env_example_file.read_text(encoding="utf-8")

    config_keys = set(re.findall(r'[\"\'](ARBO_[A-Z0-9_]+)[\"\']', config_text))
    env_keys = set(re.findall(r'^[#\s]*(ARBO_[A-Z0-9_]+)\s*=', env_example_text, re.MULTILINE))

    missing_in_env = config_keys - env_keys
    missing_in_config = env_keys - config_keys

    assert not missing_in_env, (
        f"Chaves ARBO_* presentes em src/config.py mas ausentes no .env.example: {sorted(missing_in_env)}"
    )
    assert not missing_in_config, (
        f"Chaves ARBO_* presentes no .env.example mas não referenciadas em src/config.py: {sorted(missing_in_config)}"
    )

