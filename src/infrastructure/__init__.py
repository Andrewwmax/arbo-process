"""
Subpacote de Infraestrutura Urbana e Restrições Espaciais.
"""

from src.infrastructure.loader import (
    InfraLayers,
    load_infrastructure,
    load_layer_safely,
)
from src.infrastructure.specs import (
    INFRA_LAYER_SPECS,
    InfraLayerSpec,
    get_infra_spec,
)

__all__ = [
    "INFRA_LAYER_SPECS",
    "InfraLayerSpec",
    "InfraLayers",
    "get_infra_spec",
    "load_infrastructure",
    "load_layer_safely",
]
