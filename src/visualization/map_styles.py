"""
Módulo de Estilos Cartográficos e Temas Visuais (map_styles).

Centraliza todas as configurações visuais, paletas de cores, parâmetros de plotagem,
DPI, tamanhos de marcadores, zorders e layout de mapas exportados em PNG, PDF e SVG.
"""

from typing import Dict, List

# Configurações de Renderização Geral e Layout
MAP_RENDER_CONFIG: Dict[str, object] = {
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
NEATLINE_CONFIG: Dict[str, object] = {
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

# Paleta Fixa Determinística para o Top 5 de Espécies Recomendadas (Etapa 5)
SPECIES_TOP5_COLORS: List[str] = [
    "#2E7D32",  # Verde floresta (Top 1)
    "#1565C0",  # Azul royal (Top 2)
    "#E65100",  # Laranja âmbar (Top 3)
    "#6A1B9A",  # Roxo profundo (Top 4)
    "#00838F",  # Ciano escuro / Teal (Top 5)
]
SPECIES_OTHER_COLOR: str = "#78909C"  # Cinza-ardósia neutro para demais espécies recomendadas

# Configuração Visual para Covas Aptas com Espécie em Análise (Etapa 5)
SPECIES_ANALYSIS_COLOR: str = "#CFD8DC"       # Cinza claro suave (Material Blue Grey 100)
SPECIES_ANALYSIS_EDGECOLOR: str = "#90A4AE"   # Contorno suave (Material Blue Grey 300)
SPECIES_ANALYSIS_ALPHA: float = 0.35          # Quase transparente, revelando a calçada
SPECIES_ANALYSIS_LABEL: str = "Espécie em análise"

# Paleta Canônica Fixa de Infraestrutura e Restrições (Etapa 4)
INFRASTRUCTURE_COLORS: Dict[str, str] = {
    "poste": "#333333",
    "tensao_bt": "#E65100",
    "tensao_mt": "#B71C1C",
    "fiacao": "#E65100",
    "agua": "#1976D2",
    "esgoto": "#5D4037",
    "tubulacao": "#1976D2",
    "gas": "#8E24AA",
    "bueiro": "#0097A7",
    "centroide_apto": "#2E7D32",
    "centroide_inapto": "#D32F2F",
}

# Estilos de Camadas Vetoriais e Infraestrutura Cinza
VECTOR_STYLES: Dict[str, Dict[str, object]] = {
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
        "color": INFRASTRUCTURE_COLORS["poste"],
        "alpha": 0.25,
        "label": "Buffer de Poste (1.5m)",
        "zorder": ZORDER["buffers"],
    },
    "powerline_buffer": {
        "color": INFRASTRUCTURE_COLORS["fiacao"],
        "alpha": 0.25,
        "label": "Buffer de Fiação Aérea (1.5m)",
        "zorder": ZORDER["buffers"],
    },
    "pipe_buffer": {
        "color": INFRASTRUCTURE_COLORS["tubulacao"],
        "alpha": 0.25,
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

# Estilos Detalhados para Plotagem Multicamada de Restrições (Etapa 4)
INFRASTRUCTURE_STYLES: Dict[str, Dict[str, object]] = {
    "poste": {
        "color": INFRASTRUCTURE_COLORS["poste"],
        "markersize": 16,
        "marker": "o",
        "alpha": 1.0,
        "label": "Poste de Energia",
        "zorder": 7,
    },
    "buffer_poste": {
        "color": INFRASTRUCTURE_COLORS["poste"],
        "edgecolor": INFRASTRUCTURE_COLORS["poste"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "linestyle": "--",
        "label": "Buffer de Poste (1.5m)",
        "zorder": 4,
    },
    "tensao_bt": {
        "color": INFRASTRUCTURE_COLORS["tensao_bt"],
        "linewidth": 0.8,
        "linestyle": "-",
        "alpha": 1.0,
        "label": "Fiação Baixa Tensão (BT)",
        "zorder": 6,
    },
    "tensao_mt": {
        "color": INFRASTRUCTURE_COLORS["tensao_mt"],
        "linewidth": 1.0,
        "linestyle": "-",
        "alpha": 1.0,
        "label": "Fiação Média Tensão (MT)",
        "zorder": 6,
    },
    "buffer_fiacao": {
        "color": INFRASTRUCTURE_COLORS["fiacao"],
        "edgecolor": INFRASTRUCTURE_COLORS["fiacao"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Fiação Aérea (1.5m)",
        "zorder": 4,
    },
    "buffer_tensao_bt": {
        "color": INFRASTRUCTURE_COLORS["tensao_bt"],
        "edgecolor": INFRASTRUCTURE_COLORS["tensao_bt"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Fiação BT (1.5m)",
        "zorder": 4,
    },
    "buffer_tensao_mt": {
        "color": INFRASTRUCTURE_COLORS["tensao_mt"],
        "edgecolor": INFRASTRUCTURE_COLORS["tensao_mt"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Fiação MT (3.0m)",
        "zorder": 4,
    },
    "agua": {
        "color": INFRASTRUCTURE_COLORS["agua"],
        "linewidth": 0.8,
        "linestyle": "-",
        "alpha": 1.0,
        "label": "Rede de Água",
        "zorder": 5,
    },
    "buffer_agua": {
        "color": INFRASTRUCTURE_COLORS["agua"],
        "edgecolor": INFRASTRUCTURE_COLORS["agua"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Água (1.0m)",
        "zorder": 4,
    },
    "esgoto": {
        "color": INFRASTRUCTURE_COLORS["esgoto"],
        "linewidth": 0.8,
        "linestyle": "-",
        "alpha": 1.0,
        "label": "Rede de Esgoto",
        "zorder": 5,
    },
    "buffer_esgoto": {
        "color": INFRASTRUCTURE_COLORS["esgoto"],
        "edgecolor": INFRASTRUCTURE_COLORS["esgoto"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Esgoto (1.0m)",
        "zorder": 4,
    },
    "buffer_tubulacao": {
        "color": INFRASTRUCTURE_COLORS["tubulacao"],
        "edgecolor": INFRASTRUCTURE_COLORS["tubulacao"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Tubulação Subterrânea (1.0m)",
        "zorder": 4,
    },
    "gas": {
        "color": INFRASTRUCTURE_COLORS["gas"],
        "linewidth": 0.9,
        "linestyle": "-",
        "alpha": 1.0,
        "label": "Rede de Gás Subterrâneo",
        "zorder": 5,
    },
    "buffer_gas": {
        "color": INFRASTRUCTURE_COLORS["gas"],
        "edgecolor": INFRASTRUCTURE_COLORS["gas"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Gás Subterrâneo (3.0m)",
        "zorder": 4,
    },
    "bueiro": {
        "color": INFRASTRUCTURE_COLORS["bueiro"],
        "markersize": 16,
        "marker": "s",
        "alpha": 1.0,
        "label": "Bueiro / Drenagem",
        "zorder": 7,
    },
    "buffer_bueiro": {
        "color": INFRASTRUCTURE_COLORS["bueiro"],
        "edgecolor": INFRASTRUCTURE_COLORS["bueiro"],
        "alpha": 0.25,
        "linewidth": 0.6,
        "label": "Buffer de Bueiro (5.0m)",
        "zorder": 4,
    },
    "centroide_apto": {
        "color": INFRASTRUCTURE_COLORS["centroide_apto"],
        "markersize": 24,
        "marker": "o",
        "edgecolor": "#1B5E20",
        "linewidth": 0.6,
        "alpha": 0.95,
        "label": "Cova Apta (ME_p > 0)",
        "zorder": 9,
    },
    "centroide_inapto": {
        "color": INFRASTRUCTURE_COLORS["centroide_inapto"],
        "markersize": 20,
        "marker": "X",
        "edgecolor": "#7F0000",
        "linewidth": 0.6,
        "alpha": 0.85,
        "label": "Cova Inapta / Colisão (ME_p = 0)",
        "zorder": 8,
    },
}

# Estilo dos Minimapas de Contexto (Estado ES e Município)
INSET_MAP_CONFIG: Dict[str, object] = {
    "state_bg_color": "#eceff1",
    "state_edge_color": "#b0bec5",
    "municipality_bg_color": "#cfd8dc",
    "municipality_edge_color": "#78909c",
    "study_area_fill": "#d32f2f",
    "study_area_edge": "#9a0007",
    "alpha": 0.85,
    "border_linewidth": 0.8,
}
