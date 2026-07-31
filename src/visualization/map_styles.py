"""
Módulo de Estilos Cartográficos e Temas Visuais (map_styles).

Centraliza todas as configurações visuais, paletas de cores, parâmetros de plotagem,
DPI, tamanhos de marcadores e layout de mapas exportados em imagens PNG.
"""

from typing import Dict, Any

# Configurações de Renderização Geral
MAP_RENDER_CONFIG: Dict[str, Any] = {
    "dpi": 300,
    "figsize": (12, 10),
    "bg_color": "#f8f9fa",
    "grid_color": "#e0e0e0",
    "grid_alpha": 0.5,
    "title_fontsize": 14,
    "subtitle_fontsize": 11,
    "font_family": "sans-serif",
}

# Paletas de Cores por Tipo de Camada Cartográfica
COLOR_PALETTES: Dict[str, str] = {
    "ndvi": "YlGn",                  # Verde contínuo para cobertura de vegetação
    "priority": "YlOrRd",            # Amarelo -> Laranja -> Vermelho para prioridade térmica
    "spatial_metric": "viridis",     # Viridis contínuo para nota ME_p (0 a 100)
    "species_qualitative": "tab20",  # Paleta categórica para espécies nativas
}

# Estilos de Camadas Vetoriais e Infraestrutura Cinza
VECTOR_STYLES: Dict[str, Dict[str, Any]] = {
    "sidewalk": {
        "color": "#7f8c8d",
        "linewidth": 0.8,
        "alpha": 0.6,
        "label": "Alinhamento de Calçada",
    },
    "vacant_centroid": {
        "color": "#27ae60",
        "markersize": 25,
        "edgecolor": "#1e8449",
        "linewidth": 0.5,
        "alpha": 0.9,
        "label": "Cova Vaga Candidata",
    },
    "post_buffer": {
        "color": "#e74c3c",
        "alpha": 0.3,
        "label": "Buffer de Poste (1.5m)",
    },
    "powerline_buffer": {
        "color": "#f39c12",
        "alpha": 0.3,
        "label": "Buffer de Fiação Aérea (1.5m)",
    },
    "pipe_buffer": {
        "color": "#2980b9",
        "alpha": 0.3,
        "label": "Buffer de Tubulação Subterrânea (1.0m)",
    },
    "selected_trees": {
        "markersize": 35,
        "edgecolor": "#2c3e50",
        "linewidth": 0.6,
        "alpha": 0.95,
    },
}
