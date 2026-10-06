"""
Módulo de Estilos Cartográficos e Temas Visuais (map_styles).

Centraliza todas as configurações visuais, paletas de cores, parâmetros de plotagem,
DPI, tamanhos de marcadores, zorders e layout de mapas exportados em PNG, PDF e SVG.
"""

from typing import Dict, Any

# Configurações de Renderização Geral e Layout
MAP_RENDER_CONFIG: Dict[str, Any] = {
    "dpi": 300,
    "figsize": (10, 10),
    "bg_color": "#ffffff",
    "grid_color": "#b0bec5",
    "grid_alpha": 0.35,
    "grid_linestyle": "--",
    "title_fontsize": 14,
    "subtitle_fontsize": 11,
    "font_family": "sans-serif",
}

# Referencial Cartográfico no Rodapé
CRS_FOOTER_STRING: str = "SIRGAS 2000 / UTM Zona 24S — EPSG:31984"

# Formatos de Exportação Multi-Artefato
OUTPUT_FORMATS = [".png", ".pdf", ".svg"]

# Ordenação de Camadas Cartográficas (zorder)
ZORDER: Dict[str, int] = {
    "raster": 1,
    "bairro": 2,
    "sidewalk": 3,
    "buffers": 4,
    "lines": 5,
    "centroids": 6,
    "labels": 7,
    "north_arrow": 8,
    "scalebar": 8,
    "legend": 9,
    "inset_map": 10,
    "neatline": 11,
}

# Moldura Cartográfica (Neatline)
NEATLINE_CONFIG: Dict[str, Any] = {
    "color": "#111111",
    "linewidth": 1.0,
}

# Paletas de Cores por Tipo de Camada Cartográfica (Cientificamente Aprovadas)
COLOR_PALETTES: Dict[str, str] = {
    "ndvi": "YlGn",                  # Verde contínuo para cobertura de vegetação
    "savi": "YlGn",
    "osavi": "YlGn",
    "msavi": "YlGn",
    "etapa1": "RdYlGn",              # Vermelho (baixo) -> Amarelo -> Verde (alto) para índice de referência
    "priority": "YlOrRd",            # Amarelo -> Laranja -> Vermelho para prioridade térmica
    "spatial_metric": "viridis",     # Viridis contínuo para nota ME_p (0 a 100)
    "species_qualitative": "tab20",  # Paleta categórica para espécies nativas
}

# Estilos de Camadas Vetoriais e Infraestrutura Cinza
VECTOR_STYLES: Dict[str, Dict[str, Any]] = {
    "bairro_boundary": {
        "color": "#444444",
        "edgecolor": "#444444",
        "facecolor": "none",
        "linewidth": 1.2,
        "linestyle": "--",
        "alpha": 0.85,
        "label": "Limite do Bairro",
        "zorder": ZORDER["bairro"],
    },
    "sidewalk": {
        "color": "#607d8b",
        "linewidth": 0.9,
        "alpha": 0.7,
        "label": "Alinhamento de Calçada",
        "zorder": ZORDER["sidewalk"],
    },
    "vacant_centroid": {
        "color": "#2e7d32",
        "markersize": 30,
        "edgecolor": "#1b5e20",
        "linewidth": 0.6,
        "alpha": 0.95,
        "label": "Cova Vaga Candidata",
        "zorder": ZORDER["centroids"],
    },
    "post_buffer": {
        "color": "#d32f2f",
        "alpha": 0.35,
        "label": "Buffer de Poste (1.5m)",
        "zorder": ZORDER["buffers"],
    },
    "powerline_buffer": {
        "color": "#f57c00",
        "alpha": 0.35,
        "label": "Buffer de Fiação Aérea (1.5m)",
        "zorder": ZORDER["buffers"],
    },
    "pipe_buffer": {
        "color": "#1976d2",
        "alpha": 0.35,
        "label": "Buffer de Tubulação Subterrânea (1.0m)",
        "zorder": ZORDER["buffers"],
    },
    "selected_trees": {
        "markersize": 40,
        "edgecolor": "#263238",
        "linewidth": 0.7,
        "alpha": 0.95,
        "zorder": ZORDER["centroids"],
    },
}

# Estilo dos Minimapas de Contexto (Estado ES e Município)
INSET_MAP_CONFIG: Dict[str, Any] = {
    "state_bg_color": "#eceff1",
    "state_edge_color": "#b0bec5",
    "municipality_bg_color": "#cfd8dc",
    "municipality_edge_color": "#78909c",
    "study_area_fill": "#d32f2f",
    "study_area_edge": "#9a0007",
    "alpha": 0.85,
    "border_linewidth": 0.8,
}
