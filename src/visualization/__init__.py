"""
Pacote de Visualização e Renderização Cartográfica (src.visualization).
"""

from src.visualization.map_styles import (
    MAP_RENDER_CONFIG,
    NEATLINE_CONFIG,
    COLOR_PALETTES,
    VECTOR_STYLES,
    CRS_FOOTER_STRING,
    OUTPUT_FORMATS,
    ZORDER,
)
from src.visualization.carto_elements import (
    adicionar_neatline,
    formatar_eixos_geograficos,
    adicionar_escala,
    adicionar_rosa_dos_ventos,
    adicionar_minimapa_contexto,
    adicionar_rodape_cartografico,
)
from src.visualization.map_scale import (
    ScaleMode,
    EnvironmentalMapScale,
    EnvironmentalMap,
    MapCollection,
)
from src.visualization.map_exporter import (
    configurar_figura,
    salvar_figura,
    plotar_raster,
    plotar_vetores,
    adicionar_colorbar,
    formatar_eixos,
    export_vector_gdf_to_image,
    export_raster_to_image,
    export_all_pipeline_stage_maps,
    export_comparative_multiarea_metric_map,
    export_comparative_multiarea_map,
    export_all_comparative_stage_maps,
    STAGE_COMPARATIVE_CONFIGS,
)

__all__ = [
    # Escala e Normalização Global
    "ScaleMode",
    "EnvironmentalMapScale",
    "EnvironmentalMap",
    "MapCollection",
    # Estilos e Configurações
    "MAP_RENDER_CONFIG",
    "NEATLINE_CONFIG",
    "COLOR_PALETTES",
    "VECTOR_STYLES",
    "CRS_FOOTER_STRING",
    "OUTPUT_FORMATS",
    "ZORDER",
    # Elementos Cartográficos
    "adicionar_neatline",
    "formatar_eixos_geograficos",
    "adicionar_escala",
    "adicionar_rosa_dos_ventos",
    "adicionar_minimapa_contexto",
    "adicionar_rodape_cartografico",
    # Exportação
    "configurar_figura",
    "salvar_figura",
    "plotar_raster",
    "plotar_vetores",
    "adicionar_colorbar",
    "formatar_eixos",
    "export_vector_gdf_to_image",
    "export_raster_to_image",
    "export_all_pipeline_stage_maps",
    "export_comparative_multiarea_metric_map",
    "export_comparative_multiarea_map",
    "export_all_comparative_stage_maps",
    "STAGE_COMPARATIVE_CONFIGS",
]
