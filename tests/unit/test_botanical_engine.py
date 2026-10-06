"""
Testes unitários para o motor de classificação e seleção botânica (src/species_selection/botanical_engine.py).
"""

import pytest
import pandas as pd
import numpy as np

from src.species_selection.botanical_engine import (
    parse_numeric_value,
    parse_fruit_length_mm,
    parse_bifurcation_height_m,
    parse_dap_cm,
    parse_tree_height_m,
    parse_boolean_flag,
    parse_pruning_tolerance,
)


def test_parse_numeric_value_ranges():
    """Valida extração determinística de valores numéricos escalares e faixas."""
    assert parse_numeric_value("18 a 43", take_max=True) == 43.0
    assert parse_numeric_value("18 a 43", take_max=False) == 18.0
    assert parse_numeric_value("5 a 7", take_max=True) == 7.0
    assert parse_numeric_value("5 a 7", take_max=False) == 5.0
    assert parse_numeric_value("130 - 250", take_max=True) == 250.0
    assert parse_numeric_value("25", take_max=True) == 25.0
    assert parse_numeric_value("2,5", take_max=True) == 2.5
    assert parse_numeric_value(25.0, take_max=True) == 25.0
    assert parse_numeric_value(None) is None
    assert parse_numeric_value(np.nan) is None
    assert parse_numeric_value("Não descrita") is None
    assert parse_numeric_value("") is None


def test_parse_fruit_length_mm():
    """Valida extração do comprimento máximo de frutos em milímetros."""
    assert parse_fruit_length_mm("130 a 250") == 250.0
    assert parse_fruit_length_mm("25") == 25.0
    assert parse_fruit_length_mm("18 a 43") == 43.0
    assert parse_fruit_length_mm(None) is None
    assert parse_fruit_length_mm("Não descrito") is None


def test_parse_bifurcation_height_m():
    """Valida extração da altura mínima de primeira bifurcação."""
    assert parse_bifurcation_height_m("5 a 7") == 5.0
    assert parse_bifurcation_height_m("8.0") == 8.0
    assert parse_bifurcation_height_m("12.0") == 12.0
    assert parse_bifurcation_height_m(None) is None
    assert parse_bifurcation_height_m(np.nan) is None


def test_parse_dap_cm():
    """Valida extração de DAP em centímetros."""
    assert parse_dap_cm("30.0") == 30.0
    assert parse_dap_cm(60) == 60.0
    assert parse_dap_cm("40 a 60") == 60.0
    assert parse_dap_cm(None) is None


def test_parse_tree_height_m():
    """Valida extração da altura máxima da árvore em metros."""
    assert parse_tree_height_m("13.0") == 13.0
    assert parse_tree_height_m(4.5) == 4.5
    assert parse_tree_height_m("10 a 15") == 15.0
    assert parse_tree_height_m(None) is None


def test_parse_boolean_flag():
    """Valida conversão de sinalizadores booleanos textuais e nativos."""
    assert parse_boolean_flag(True) is True
    assert parse_boolean_flag(False) is False
    assert parse_boolean_flag("True") is True
    assert parse_boolean_flag("False") is False
    assert parse_boolean_flag("sim") is True
    assert parse_boolean_flag("não") is False
    assert parse_boolean_flag("nao") is False
    assert parse_boolean_flag(1) is True
    assert parse_boolean_flag(0) is False
    assert parse_boolean_flag(None) is False
    assert parse_boolean_flag(np.nan) is False


def test_parse_pruning_tolerance():
    """Valida normalização da tolerância à poda para escala numérica."""
    assert parse_pruning_tolerance(3.0) == 3.0
    assert parse_pruning_tolerance(1) == 1.0
    assert parse_pruning_tolerance("Alta") == 3.0
    assert parse_pruning_tolerance("Média") == 2.0
    assert parse_pruning_tolerance("Media") == 2.0
    assert parse_pruning_tolerance("Baixa") == 1.0
    assert parse_pruning_tolerance("Nao descrita") == 0.0
    assert parse_pruning_tolerance(None) == 0.0
