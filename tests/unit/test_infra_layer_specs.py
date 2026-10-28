"""
Testes unitários para o Registro Declarativo de Infraestrutura (Item 3.06 / A8).
"""

from src.infrastructure.specs import (
    INFRA_LAYER_SPECS,
    InfraLayerSpec,
    get_infra_spec,
)
from src.infrastructure.loader import load_infrastructure


def test_infra_layer_specs_uniqueness():
    """Garante unicidade das chaves e das chaves de caminho."""
    keys = [spec.key for spec in INFRA_LAYER_SPECS]
    path_keys = [spec.path_key for spec in INFRA_LAYER_SPECS]

    assert len(keys) == len(set(keys)), "Existem chaves duplicadas em INFRA_LAYER_SPECS"
    assert len(path_keys) == len(set(path_keys)), "Existem path_keys duplicadas em INFRA_LAYER_SPECS"


def test_infra_layer_specs_validity():
    """Valida tipos geométricos, categorias e preenchimento de metadados."""
    valid_geoms = {"point", "line"}
    valid_categories = {"eletrica", "tubulacao", "gas", "drenagem"}

    for spec in INFRA_LAYER_SPECS:
        assert isinstance(spec, InfraLayerSpec)
        assert spec.geometry_type in valid_geoms, f"Geometria inválida: {spec.geometry_type}"
        assert spec.category in valid_categories, f"Categoria inválida: {spec.category}"
        assert len(spec.keywords) > 0, f"Lista de keywords vazia para {spec.key}"
        assert len(spec.description) > 0, f"Descrição vazia para {spec.key}"
        if spec.geometry_type == "point":
            assert spec.tipo_elemento is not None, f"tipo_elemento obrigatório para ponto ({spec.key})"
        elif spec.geometry_type == "line":
            assert spec.tipo_rede is not None, f"tipo_rede obrigatório para linha ({spec.key})"


def test_get_infra_spec():
    """Testa recuperação de spec por chave."""
    spec_poste = get_infra_spec("postes")
    assert spec_poste is not None
    assert spec_poste.key == "postes"
    assert spec_poste.path_key == "postes_gpkg"
    assert spec_poste.buffer_key == "poste"
    assert spec_poste.geometry_type == "point"

    spec_bt = get_infra_spec("tensao_bt")
    assert spec_bt is not None
    assert spec_bt.buffer_key == "fiacao"
    assert spec_bt.geometry_type == "line"

    assert get_infra_spec("camada_inexistente") is None


def test_load_infrastructure_empty_dict():
    """Testa carregamento quando nenhuma camada está presente."""
    infra = load_infrastructure({})
    assert infra.postes is None
    assert infra.fiacao is None
    assert infra.all_pipes is None
    assert infra.bueiro is None
    assert infra.get_summary_counts()["postes"] == 0
