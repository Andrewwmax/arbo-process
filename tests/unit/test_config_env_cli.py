import os
import pytest
from src.config import get_env, MAX_NDVI_THRESHOLD, DBSCAN_RADIUS_M, MIN_SIDEWALK_WIDTH


def test_get_env_type_conversion_and_fallback():
    """Testa se get_env realiza a conversão de tipo e fallback corretamente."""
    # Teste de fallback quando a variável de ambiente não existe
    val_str = get_env("ARBO_TEST_NON_EXISTENT", "default_val", str)
    assert val_str == "default_val"

    val_float = get_env("ARBO_TEST_NON_EXISTENT", 3.14, float)
    assert val_float == 3.14

    val_int = get_env("ARBO_TEST_NON_EXISTENT", 42, int)
    assert val_int == 42


def test_get_env_reads_environment_variable(monkeypatch):
    """Testa se get_env lê o valor sobrescrito na variável de ambiente."""
    monkeypatch.setenv("ARBO_TEST_VAR", "0.25")
    val = get_env("ARBO_TEST_VAR", 0.50, float)
    assert val == 0.25

    monkeypatch.setenv("ARBO_TEST_INT", "30")
    val_int = get_env("ARBO_TEST_INT", 15, int)
    assert val_int == 30


def test_default_config_values_exist():
    """Garante que todas as variáveis padrão existem em src.config."""
    assert isinstance(MAX_NDVI_THRESHOLD, float)
    assert isinstance(DBSCAN_RADIUS_M, float)
    assert isinstance(MIN_SIDEWALK_WIDTH, float)


def test_extra_analises_env_variables(monkeypatch):
    """Garante que as variáveis com prefixo ARBO_EXTRA_ANALISES_* funcionam corretamente."""
    monkeypatch.setenv("ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH", "150.0")
    val_cross = get_env("ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH", 100.0, float)
    assert val_cross == 150.0

    monkeypatch.setenv("ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE", "0.10")
    val_tol = get_env("ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE", 0.05, float)
    assert val_tol == 0.10
