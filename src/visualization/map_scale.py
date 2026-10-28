"""
Módulo de Controle e Padronização de Escala Cartográfica Global (map_scale.py).

Garante consistência analítica e comparabilidade visual absoluta entre múltiplos
mapas espaciais e ambientais. Compartilha a mesma transformação de cores (Colormap + Normalize)
entre diferentes recortes geográficos (e.g. Colatina, Linhares, São Mateus e Vitória),
evitando distorções interpretativas decorrentes de normalizações locais isoladas.

Padronização de Saída:
    - Subplots rigorosamente quadrados (proporção 1:1) de tamanho idêntico.
    - Figura formatada no padrão dimensional ISO 216 A4 (Paisagem ou Retrato).
    - Colorbar única compartilhada com indicação explícita de valores mínimo e máximo globais.

Arquitetura:
    - ScaleMode: Enumeração dos modos de cálculo de escala (GLOBAL, FIXED, PERCENTILE).
    - EnvironmentalMapScale: Núcleo matemático de cálculo, normalização e renderização de Colorbar.
    - EnvironmentalMap: Entidade de mapa individual contendo dados (raster/vetor) e metadados.
    - MapCollection: Coleção orquestradora de múltiplos mapas com escala compartilhada e grid comparativo A4.
"""

from __future__ import annotations
import warnings

from enum import Enum
from pathlib import Path
from typing import (
    Dict,
    List,
    Literal,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import matplotlib as mpl
import matplotlib.cm as cm
import matplotlib.colors as mcolors
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from src.config import RANDOM_SEED

try:
    import geopandas as gpd
    import pandas as pd
    HAS_GEOPANDAS = True
except ImportError:
    HAS_GEOPANDAS = False
    gpd = None
    pd = None

try:
    import rasterio
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False
    rasterio = None

try:
    import pyproj
    HAS_PYPROJ = True
except ImportError:
    HAS_PYPROJ = False

try:
    from src.logs.the_logger import get_app_logger
    logger = get_app_logger()
except Exception:
    import logging
    logger = logging.getLogger("map_scale")
    if not logger.handlers:
        logging.basicConfig(level=logging.INFO)

# Dimensões ISO 216 Padrão A4 (em polegadas a 300 DPI)
A4_LANDSCAPE_FIGSIZE = (11.69, 8.27)
A4_PORTRAIT_FIGSIZE = (8.27, 11.69)


class ScaleMode(str, Enum):
    """
    Modos operacionais para determinação dos limites da escala cartográfica.

    Attributes:
        GLOBAL: Mínimo e máximo calculados a partir da união de todos os mapas adicionados.
        FIXED: Escala institucional definida a priori por valores rígidos (ex: 0 a 100).
        PERCENTILE: Limites baseados em percentis agregados (ex: p2 e p98) para mitigar outliers.
    """
    GLOBAL = "global"
    FIXED = "fixed"
    PERCENTILE = "percentile"


# Tipo unificado para entrada de dados em mapas e escalas
DataInputType = Union[
    np.ndarray,
    np.ma.MaskedArray,
    "pd.Series",
    "pd.DataFrame",
    "gpd.GeoDataFrame",
    Path,
    str,
    Sequence[float],
]


class EnvironmentalMapScale:
    """
    Controlador de Escala Cartográfica Global e Normalização Compartilhada.

    Mantém o mapeamento de cores (Colormap), a normalização matemática (Normalize),
    os limites globais (min/max) e a geração de barras de cores (Colorbar) padronizadas
    para estudos ambientais e silviculturais urbanos.
    """

    def __init__(
        self,
        cmap: Union[str, mcolors.Colormap] = "viridis",
        mode: Union[ScaleMode, str] = ScaleMode.GLOBAL,
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
        percentile_range: Tuple[float, float] = (2.0, 98.0),
        name: str = "Escala Ambiental Global",
    ) -> None:
        """
        Inicializa a escala de mapas ambientais.

        Args:
            cmap: Nome do colormap do Matplotlib ou objeto Colormap (ex: 'viridis', 'cividis', 'YlGn').
            mode: Modo de escala ('global', 'fixed', 'percentile').
            vmin: Limite inferior obrigatório no modo 'fixed' ou override manual.
            vmax: Limite superior obrigatório no modo 'fixed' ou override manual.
            percentile_range: Tupla (inferior, superior) para corte no modo 'percentile'. Padrão: (2.0, 98.0).
            name: Nome identificador da escala para fins de rastreabilidade e log.
        """
        self.name = name
        self.cmap = plt.get_cmap(cmap) if isinstance(cmap, str) else cmap
        self.mode = ScaleMode(mode) if isinstance(mode, str) else mode
        self.percentile_range = percentile_range

        # Limites definidos para o modo fixed ou acumulados
        self.fixed_vmin = vmin
        self.fixed_vmax = vmax

        # Limites globais computados
        self.global_min: Optional[float] = None
        self.global_max: Optional[float] = None

        # Objeto de normalização do Matplotlib compartilhado
        self.norm: Optional[mcolors.Normalize] = None

        # Histórico de datasets e valores para percentil
        self.registered_maps: Dict[str, Dict[str, object]] = {}
        self._raw_samples: List[np.ndarray] = []
        self._is_built: bool = False

        if self.mode == ScaleMode.FIXED:
            if vmin is None or vmax is None:
                raise ValueError("Modo 'fixed' requer definição explícita de 'vmin' e 'vmax'.")
            self.global_min = float(vmin)
            self.global_max = float(vmax)
            self.build()

    @staticmethod
    def _extract_clean_array(
        data: DataInputType,
        column: Optional[str] = None,
        nodata: Optional[float] = None,
    ) -> np.ndarray:
        """
        Extrai e sanitiza os dados numéricos de diferentes formatos (Raster, GeoDataFrame, Array).
        Ignora NaNs, infinitos, máscaras de NoData e valores ausentes.
        """
        # Caso 1: Caminho de arquivo (GeoTIFF ou Vetor)
        if isinstance(data, (str, Path)):
            path = Path(data)
            if not path.exists():
                raise FileNotFoundError(f"Arquivo não encontrado para extração de dados: {path}")

            ext = path.suffix.lower()
            if ext in [".tif", ".tiff"]:
                if not HAS_RASTERIO:
                    raise ImportError("rasterio é necessário para ler arquivos GeoTIFF diretamente.")
                with rasterio.open(path) as src:
                    arr = src.read(1)
                    raster_nodata = src.nodata if nodata is None else nodata
                    if raster_nodata is not None:
                        arr = np.ma.masked_equal(arr, raster_nodata)
                    return EnvironmentalMapScale._extract_clean_array(arr)
            elif ext in [".gpkg", ".geojson", ".shp"]:
                if not HAS_GEOPANDAS:
                    raise ImportError("geopandas é necessário para ler camadas vetoriais.")
                gdf = gpd.read_file(path)
                return EnvironmentalMapScale._extract_clean_array(gdf, column=column)
            else:
                raise ValueError(f"Extensão de arquivo não suportada: {ext}")

        # Caso 2: GeoDataFrame ou DataFrame do pandas
        if HAS_GEOPANDAS and isinstance(data, (gpd.GeoDataFrame, pd.DataFrame)):
            if column is None:
                numeric_cols = [c for c in data.columns if pd.api.types.is_numeric_dtype(data[c])]
                if len(numeric_cols) > 0:
                    column = numeric_cols[0]
                else:
                    return np.array([], dtype=np.float64)
            if column not in data.columns:
                return np.array([], dtype=np.float64)
            series = data[column].dropna()
            if not pd.api.types.is_numeric_dtype(series):
                return np.array([], dtype=np.float64)
            vals = series.to_numpy(dtype=np.float64)
            return vals[np.isfinite(vals)]

        # Caso 3: Series do pandas
        if HAS_GEOPANDAS and isinstance(data, pd.Series):
            vals = data.dropna().to_numpy(dtype=np.float64)
            return vals[np.isfinite(vals)]

        # Caso 4: Masked Array do NumPy
        if isinstance(data, np.ma.MaskedArray):
            compressed = data.compressed()
            vals = compressed.astype(np.float64)
            return vals[np.isfinite(vals)]

        # Caso 5: NumPy Array regular ou sequência
        arr = np.asarray(data, dtype=np.float64)
        if nodata is not None:
            arr = arr[arr != nodata]
        return arr[np.isfinite(arr)].flatten()

    def add_data(
        self,
        data: DataInputType,
        name: Optional[str] = None,
        column: Optional[str] = None,
        nodata: Optional[float] = None,
    ) -> "EnvironmentalMapScale":
        """
        Registra um conjunto de dados ou mapa na escala global.

        Args:
            data: Dados do mapa (raster array, GeoDataFrame, GeoTIFF path, etc.).
            name: Nome opcional identificador do mapa (e.g. 'Colatina', 'Linhares').
            column: Coluna numérica alvo caso 'data' seja tabela/GeoDataFrame.
            nodata: Valor de NoData a ser desconsiderado.

        Returns:
            A própria instância (fluent interface).
        """
        map_id = name or f"mapa_{len(self.registered_maps) + 1}"
        arr_clean = self._extract_clean_array(data, column=column, nodata=nodata)
        if len(arr_clean) == 0:
            count = len(data) if hasattr(data, "__len__") else 0
            self.registered_maps[map_id] = {
                "name": map_id,
                "count": count,
                "min": 0.0,
                "max": 1.0,
                "mean": 0.0,
                "std": 0.0,
            }
            logger.debug(f"[EnvironmentalMapScale] '{map_id}' registrado como camada pontual/categórica.")
            return self

        local_min = float(np.min(arr_clean))
        local_max = float(np.max(arr_clean))

        self.registered_maps[map_id] = {
            "name": map_id,
            "count": len(arr_clean),
            "min": local_min,
            "max": local_max,
            "mean": float(np.mean(arr_clean)),
            "std": float(np.std(arr_clean)),
        }

        # Atualiza mínimo e máximo globais imediatamente se em modo global
        if self.global_min is None or local_min < self.global_min:
            self.global_min = local_min
        if self.global_max is None or local_max > self.global_max:
            self.global_max = local_max

        # Armazena amostra para percentis agregados caso necessário
        if self.mode == ScaleMode.PERCENTILE:
            if len(arr_clean) > 500_000:
                sample = np.random.default_rng(RANDOM_SEED).choice(arr_clean, size=200_000, replace=False)
                self._raw_samples.append(sample)
            else:
                self._raw_samples.append(arr_clean)

        self._is_built = False
        return self

    def add_map(
        self,
        name: str,
        data: DataInputType,
        column: Optional[str] = None,
        nodata: Optional[float] = None,
    ) -> "EnvironmentalMapScale":
        """Alias intuitivo para registrar um mapa com nome."""
        return self.add_data(data=data, name=name, column=column, nodata=nodata)

    def calculate_scale(self) -> Tuple[float, float]:
        """
        Calcula os limites e constrói a escala. Retorna (global_min, global_max).

        DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
        """
        warnings.warn(
            "calculate_scale está DEPRECIADO e será removido em versão futura.",
            DeprecationWarning,
            stacklevel=2,
        )
        self.build()
        if self.global_min is None or self.global_max is None:
            return (0.0, 1.0)
        return (self.global_min, self.global_max)

    def build(self) -> "EnvironmentalMapScale":
        """
        Consolida a escala e instancia o objeto de normalização compartilhado.

        Returns:
            A própria instância configurada.
        """
        if self.mode == ScaleMode.FIXED:
            self.global_min = float(self.fixed_vmin) if self.fixed_vmin is not None else 0.0
            self.global_max = float(self.fixed_vmax) if self.fixed_vmax is not None else 100.0

        elif self.mode == ScaleMode.PERCENTILE:
            if not self._raw_samples:
                if self.global_min is None or self.global_max is None:
                    self.global_min, self.global_max = 0.0, 1.0
            else:
                all_vals = np.concatenate(self._raw_samples)
                p_low, p_high = self.percentile_range
                self.global_min = float(np.percentile(all_vals, p_low))
                self.global_max = float(np.percentile(all_vals, p_high))

        elif self.mode == ScaleMode.GLOBAL:
            if self.global_min is None or self.global_max is None:
                self.global_min, self.global_max = 0.0, 1.0

        # Garantir integridade matemática (vmin < vmax)
        if self.global_min == self.global_max:
            delta = 1.0 if self.global_min == 0 else abs(self.global_min) * 0.1
            self.global_min -= delta
            self.global_max += delta

        self.norm = mcolors.Normalize(vmin=self.global_min, vmax=self.global_max)
        self._is_built = True

        logger.info(
            f"[EnvironmentalMapScale] Escala '{self.name}' consolidada: "
            f"Modo={self.mode.value} | MIN={self.global_min:.4f} | MAX={self.global_max:.4f}"
        )
        return self

    def normalize(self, data: object) -> object:
        """Aplica a normalização institucional [0, 1] aos dados fornecidos."""
        if not self._is_built or self.norm is None:
            self.build()
        return self.norm(data)

    def color(self, data: object) -> object:
        """Converte uma matriz ou valor numérico em cores RGBA compatíveis com a escala global."""
        if not self._is_built or self.norm is None:
            self.build()
        return self.cmap(self.norm(data))

    def get_norm(self) -> mcolors.Normalize:
        """Retorna o objeto matplotlib.colors.Normalize compartilhado."""
        if not self._is_built or self.norm is None:
            self.build()
        assert self.norm is not None
        return self.norm

    def get_cmap(self) -> mcolors.Colormap:
        """Retorna o Colormap configurado."""
        return self.cmap

    def get_mappable(self) -> cm.ScalarMappable:
        """Cria e retorna uma instância de ScalarMappable vinculada a esta escala."""
        return cm.ScalarMappable(norm=self.get_norm(), cmap=self.get_cmap())

    @staticmethod
    def _format_value_br(val: float, decimals: int = 2) -> str:
        """Formata número com casas decimais no padrão brasileiro (vírgula)."""
        fmt = f"{{:.{decimals}f}}"
        formatted = fmt.format(val)
        return formatted.replace(".", ",")

    def add_colorbar(
        self,
        ax_or_fig: Union[plt.Axes, plt.Figure],
        ax: Optional[plt.Axes] = None,
        label: str = "Índice Ambiental",
        orientation: Literal["vertical", "horizontal"] = "vertical",
        decimals: int = 2,
        format_pt_br: bool = True,
        num_ticks: int = 6,
        explicit_min_max: bool = True,
        shrink: float = 0.8,
        fraction: float = 0.036,
        pad: float = 0.04,
        aspect: float = 20,
        cax: Optional[plt.Axes] = None,
        **kwargs: object,
    ) -> mpl.colorbar.Colorbar:
        """
        Adiciona uma Colorbar cartográfica elegante e normatizada aos eixos ou à figura.
        """
        if not self._is_built or self.norm is None:
            self.build()

        mappable = self.get_mappable()

        if isinstance(ax_or_fig, plt.Figure):
            fig = ax_or_fig
            target_ax = ax
        else:
            target_ax = ax_or_fig
            fig = target_ax.figure

        cbar_kwargs: Dict[str, object] = {
            "orientation": orientation,
            "shrink": shrink,
            "fraction": fraction,
            "pad": pad,
            "aspect": aspect,
            **kwargs,
        }

        if cax is not None:
            cbar = fig.colorbar(mappable, cax=cax, orientation=orientation, **kwargs)
        else:
            cbar = fig.colorbar(mappable, ax=target_ax, **cbar_kwargs)

        return self.format_colorbar(
            cbar=cbar,
            label=label,
            orientation=orientation,
            decimals=decimals,
            format_pt_br=format_pt_br,
            num_ticks=num_ticks,
            explicit_min_max=explicit_min_max,
        )

    def format_colorbar(
        self,
        cbar: mpl.colorbar.Colorbar,
        label: str = "Índice Ambiental",
        orientation: str = "vertical",
        decimals: int = 2,
        format_pt_br: bool = True,
        num_ticks: int = 6,
        explicit_min_max: bool = True,
    ) -> mpl.colorbar.Colorbar:
        """
        Configura os ticks, rótulos, mínimo e máximo explícitos e tipografia da Colorbar.
        """
        assert self.global_min is not None and self.global_max is not None

        # 1. Definir posições de Ticks
        if num_ticks < 2:
            num_ticks = 2
        tick_values = np.linspace(self.global_min, self.global_max, num_ticks)
        cbar.set_ticks(tick_values)

        # 2. Formatação dos rótulos de texto
        if format_pt_br:
            tick_labels = [self._format_value_br(v, decimals=decimals) for v in tick_values]
        else:
            fmt = f"{{:.{decimals}f}}"
            tick_labels = [fmt.format(v) for v in tick_values]

        cbar.set_ticklabels(tick_labels)
        cbar.ax.tick_params(labelsize=8.5, color="#424242")

        # 3. Rótulo principal da legenda (Título)
        cbar.set_label(label, fontsize=9.5, fontweight="bold", labelpad=10, color="#212121")

        # Configurações estéticas de contorno
        cbar.outline.set_edgecolor("#37474f")
        cbar.outline.set_linewidth(0.8)

        return cbar

    def summary(self) -> Dict[str, object]:
        """Retorna resumo dos parâmetros e dos mapas cadastrados."""
        if not self._is_built:
            self.build()
        return {
            "scale_name": self.name,
            "mode": self.mode.value,
            "colormap": self.cmap.name,
            "global_min": self.global_min,
            "global_max": self.global_max,
            "registered_maps_count": len(self.registered_maps),
            "maps_detail": self.registered_maps,
        }

    def __repr__(self) -> str:
        return (
            f"EnvironmentalMapScale(name='{self.name}', mode={self.mode.value}, "
            f"cmap='{self.cmap.name}', min={self.global_min}, max={self.global_max})"
        )


class EnvironmentalMap:
    """
    Representação de um Mapa Ambiental individual.

    Contém a matriz de dados (raster GeoTIFF ou GeoDataFrame vetorial),
    extensão espacial (bounds), título e metadados contextuais, operando
    de forma acoplada à escala institucional.
    """

    def __init__(
        self,
        name: str,
        data: DataInputType,
        scale: Optional[EnvironmentalMapScale] = None,
        title: Optional[str] = None,
        bounds: Optional[Tuple[float, float, float, float]] = None,
        crs: str = "EPSG:31984",
        column: Optional[str] = None,
        metadata: Optional[Dict[str, object]] = None,
    ) -> None:
        """
        Inicializa o mapa individual.

        Args:
            name: Identificador único (e.g. 'sao_mateus', 'linhares').
            data: Matriz numpy, caminho de raster GeoTIFF ou GeoDataFrame.
            scale: Instância compartilhada de EnvironmentalMapScale.
            title: Título amigável para exibição cartográfica.
            bounds: Limites espaciais (minx, miny, maxx, maxy) em coordenadas de projeto.
            crs: Sistema de Referência de Coordenadas (padrão: EPSG:31984 SIRGAS 2000 UTM 24S).
            column: Coluna numérica caso 'data' seja GeoDataFrame.
            metadata: Dicionário livre com metadados (bairro, município, data_aquisicao, etc.).
        """
        self.name = name
        self.raw_data = data
        self.title = title or name.replace("_", " ").title()
        self.bounds = bounds
        self.crs = crs
        self.column = column
        self.metadata = metadata or {}
        self.scale = scale

        # Extrair matriz numérica limpa para estatísticas locais
        self.clean_array = EnvironmentalMapScale._extract_clean_array(data, column=column)
        self.local_min = float(np.min(self.clean_array)) if len(self.clean_array) > 0 else 0.0
        self.local_max = float(np.max(self.clean_array)) if len(self.clean_array) > 0 else 0.0

        if self.scale is not None:
            self.scale.add_data(self.clean_array, name=self.name)

    def attach_scale(self, scale: EnvironmentalMapScale) -> "EnvironmentalMap":
        """Associa ou atualiza a escala cartográfica do mapa."""
        self.scale = scale
        self.scale.add_data(self.clean_array, name=self.name)
        return self

    def _apply_square_bounds(
        self,
        ax: plt.Axes,
        bounds: Tuple[float, float, float, float],
    ) -> None:
        """
        Ajusta a janela de visualização do eixo para proporção estritamente quadrada (1:1),
        adicionando 5% de margem e eixos em graus geográficos discretos.
        """
        minx, miny, maxx, maxy = bounds
        dx = (maxx - minx) * 0.05
        dy = (maxy - miny) * 0.05
        if dx == 0:
            dx = 10.0
        if dy == 0:
            dy = 10.0

        xlim = [minx - dx, maxx + dx]
        ylim = [miny - dy, maxy + dy]

        width = xlim[1] - xlim[0]
        height = ylim[1] - ylim[0]

        if width > height:
            diff = (width - height) / 2.0
            ylim[0] -= diff
            ylim[1] += diff
        elif height > width:
            diff = (height - width) / 2.0
            xlim[0] -= diff
            xlim[1] += diff

        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
        ax.set_aspect("equal", adjustable="box")

        # Grid discreto
        ax.grid(True, linestyle="--", color="#b0bec5", alpha=0.35, zorder=0)

        # Moldura cartográfica no subplot (Neatline)
        neatline = patches.Rectangle(
            (0, 0),
            1,
            1,
            transform=ax.transAxes,
            linewidth=0.9,
            edgecolor="#263238",
            facecolor="none",
            zorder=10,
            clip_on=False,
        )
        ax.add_patch(neatline)

        # Formatação de coordenadas geográficas se pyproj estiver presente
        if HAS_PYPROJ:
            try:
                transformer = pyproj.Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)
                x_ticks = [xlim[0] + i * (xlim[1] - xlim[0]) / 3 for i in range(4)]
                y_ticks = [ylim[0] + i * (ylim[1] - ylim[0]) / 3 for i in range(4)]

                ax.set_xticks(x_ticks)
                ax.set_yticks(y_ticks)

                x_labels = [f"{transformer.transform(x, (ylim[0] + ylim[1]) / 2)[0]:.2f}°" for x in x_ticks]
                y_labels = [f"{transformer.transform((xlim[0] + xlim[1]) / 2, y)[1]:.2f}°" for y in y_ticks]

                ax.set_xticklabels(x_labels, fontsize=7.5)
                ax.set_yticklabels(y_labels, fontsize=7.5)
            except Exception:
                ax.tick_params(labelsize=7.5)
        else:
            ax.tick_params(labelsize=7.5)

    def plot(
        self,
        ax: plt.Axes,
        fig: Optional[plt.Figure] = None,
        add_colorbar: bool = False,
        cbar_label: Optional[str] = None,
        square_aspect: bool = True,
        **plot_kwargs: object,
    ) -> object:
        """
        Renderiza o mapa nos eixos fornecidos respeitando a normalização global da escala
        e garantindo dimensões e aspecto estritamente quadrados.
        """
        if self.scale is None:
            raise RuntimeError(f"O mapa '{self.name}' não possui uma EnvironmentalMapScale associada.")

        norm = self.scale.get_norm()
        cmap = self.scale.get_cmap()
        bounds = self.bounds

        # Renderização de Raster
        if isinstance(self.raw_data, np.ndarray):
            arr = self.raw_data
            extent = None
            if bounds is not None:
                extent = [bounds[0], bounds[2], bounds[1], bounds[3]]
            else:
                bounds = (0, 0, arr.shape[1], arr.shape[0])
                extent = [bounds[0], bounds[2], bounds[1], bounds[3]]

            im = ax.imshow(arr, cmap=cmap, norm=norm, extent=extent, zorder=1, **plot_kwargs)

        # Renderização via arquivo raster GeoTIFF
        elif isinstance(self.raw_data, (str, Path)) and Path(self.raw_data).suffix.lower() in [".tif", ".tiff"]:
            if not HAS_RASTERIO:
                raise ImportError("rasterio necessário para renderizar raster a partir de arquivo.")
            with rasterio.open(self.raw_data) as src:
                arr = src.read(1)
                bounds = (src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top)
                if src.nodata is not None:
                    arr = np.ma.masked_equal(arr, src.nodata)
                extent = [bounds[0], bounds[2], bounds[1], bounds[3]]
                im = ax.imshow(arr, cmap=cmap, norm=norm, extent=extent, zorder=1, **plot_kwargs)

        # Renderização de GeoDataFrame
        elif HAS_GEOPANDAS and isinstance(self.raw_data, gpd.GeoDataFrame):
            if bounds is None and not self.raw_data.empty:
                bounds = tuple(self.raw_data.total_bounds)
            elif bounds is None:
                bounds = (0, 0, 100, 100)

            vector_kwargs = {
                "markersize": 35,
                "alpha": 0.95,
                "linewidth": 0.5,
                "zorder": 5,
                **plot_kwargs,
            }

            if self.column is not None and self.column in self.raw_data.columns:
                is_numeric = pd.api.types.is_numeric_dtype(self.raw_data[self.column])
                if is_numeric:
                    im = self.raw_data.plot(
                        ax=ax,
                        column=self.column,
                        cmap=cmap,
                        norm=norm,
                        edgecolor=vector_kwargs.pop("edgecolor", "#1b5e20"),
                        **vector_kwargs,
                    )
                else:
                    im = self.raw_data.plot(
                        ax=ax,
                        column=self.column,
                        cmap=cmap,
                        categorical=True,
                        edgecolor=vector_kwargs.pop("edgecolor", "#263238"),
                        **vector_kwargs,
                    )
            else:
                im = self.raw_data.plot(
                    ax=ax,
                    color=vector_kwargs.pop("color", "#2e7d32"),
                    edgecolor=vector_kwargs.pop("edgecolor", "#1b5e20"),
                    **vector_kwargs,
                )

        else:
            raise NotImplementedError(f"Tipo de dado não suportado para renderização direta: {type(self.raw_data)}")

        ax.set_title(self.title, fontsize=10, fontweight="bold", pad=6, color="#212121")

        if square_aspect and bounds is not None:
            self._apply_square_bounds(ax, bounds)

        if add_colorbar:
            target_fig = fig or ax.figure
            self.scale.add_colorbar(
                ax_or_fig=target_fig,
                ax=ax,
                label=cbar_label or self.title,
            )

        return im

    def summary(self) -> Dict[str, object]:
        """Retorna resumo estatístico e metadados do mapa."""
        return {
            "name": self.name,
            "title": self.title,
            "local_min": self.local_min,
            "local_max": self.local_max,
            "crs": self.crs,
            "has_scale": self.scale is not None,
            "metadata": self.metadata,
        }

    def __repr__(self) -> str:
        return f"EnvironmentalMap(name='{self.name}', local_range=[{self.local_min:.2f}, {self.local_max:.2f}])"


class MapCollection:
    """
    Coleção Orquestradora de Múltiplos Mapas Ambientais com Escala Compartilhada.

    Gerencia o cadastro de áreas de estudo (e.g. Bairros de Colatina, Linhares, São Mateus e Vitória),
    unifica o cálculo da escala institucional (MIN/MAX global) e provê renderização comparativa
    em grade (Multi-panel Grid) com padrão dimensional A4 para impressão e subplots quadrados.
    """

    def __init__(
        self,
        name: str = "Coleção de Mapas Ambientais Metropolitanos",
        scale: Optional[EnvironmentalMapScale] = None,
        cmap: Union[str, mcolors.Colormap] = "viridis",
        mode: Union[ScaleMode, str] = ScaleMode.GLOBAL,
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
        percentile_range: Tuple[float, float] = (2.0, 98.0),
    ) -> None:
        """
        Inicializa a coleção de mapas.

        Args:
            name: Título descritivo da coleção.
            scale: Escala preexistente ou None para criar nova.
            cmap: Colormap padrão da coleção caso scale não seja fornecido.
            mode: Modo de escala ('global', 'fixed', 'percentile').
            vmin: Limite mínimo se mode='fixed'.
            vmax: Limite máximo se mode='fixed'.
            percentile_range: Percentis de corte se mode='percentile'.
        """
        self.name = name
        self.scale = scale or EnvironmentalMapScale(
            cmap=cmap,
            mode=mode,
            vmin=vmin,
            vmax=vmax,
            percentile_range=percentile_range,
            name=f"Escala Global ({name})",
        )
        self.maps: Dict[str, EnvironmentalMap] = {}

    def add_map(
        self,
        map_or_name: Union[EnvironmentalMap, str],
        data: Optional[DataInputType] = None,
        title: Optional[str] = None,
        bounds: Optional[Tuple[float, float, float, float]] = None,
        crs: str = "EPSG:31984",
        column: Optional[str] = None,
        metadata: Optional[Dict[str, object]] = None,
    ) -> EnvironmentalMap:
        """
        Adiciona um mapa à coleção e registra seus dados na escala global compartilhada.
        """
        if isinstance(map_or_name, EnvironmentalMap):
            map_obj = map_or_name
            map_obj.attach_scale(self.scale)
        else:
            if data is None:
                raise ValueError("Parâmetro 'data' é obrigatório ao passar o nome do mapa como string.")
            map_obj = EnvironmentalMap(
                name=map_or_name,
                data=data,
                scale=self.scale,
                title=title,
                bounds=bounds,
                crs=crs,
                column=column,
                metadata=metadata,
            )

        self.maps[map_obj.name] = map_obj
        return map_obj

    def build_scale(self) -> EnvironmentalMapScale:
        """Consolida e retorna a escala compartilhada de todos os mapas da coleção."""
        return self.scale.build()

    def get_map(self, name: str) -> Optional[EnvironmentalMap]:
        """
        Recupera um mapa pelo nome.

        DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
        """
        warnings.warn(
            "get_map está DEPRECIADO e será removido em versão futura.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.maps.get(name)

    def plot_grid(
        self,
        ncols: int = 2,
        figsize: Optional[Tuple[float, float]] = None,
        a4_format: bool = True,
        orientation: Literal["landscape", "portrait"] = "landscape",
        main_title: Optional[str] = None,
        shared_colorbar: bool = True,
        cbar_label: str = "Índice de Potencial Ambiental",
        output_path: Optional[Union[str, Path]] = None,
        dpi: int = 300,
        format_pt_br: bool = True,
        decimals: int = 2,
        explicit_min_max: bool = True,
        footer_note: Optional[str] = None,
    ) -> Tuple[plt.Figure, np.ndarray, Optional[mpl.colorbar.Colorbar]]:
        """
        Plota todos os mapas da coleção em uma grade multi-painel comparativa
        formatada para impressão em folha A4 (retangular), onde todos os subplots
        possuem exatamente o mesmo tamanho e são estritamente quadrados (1:1).

        Args:
            ncols: Quantidade de colunas do grid.
            figsize: Dimensões manuais (largura, altura em polegadas). Se None e a4_format=True, usa padrão A4.
            a4_format: Se True, aplica as proporções exatas da folha ISO 216 A4 (297x210mm).
            orientation: 'landscape' (A4 Paisagem: 11.69 x 8.27 pol) ou 'portrait' (A4 Retrato: 8.27 x 11.69 pol).
            main_title: Título institucional do painel comparativo.
            shared_colorbar: Se True, cria uma única Colorbar compartilhada à direita da grade.
            cbar_label: Rótulo da Colorbar.
            output_path: Caminho opcional para exportar a imagem gerada.
            dpi: Resolução de exportação (padrão 300 DPI).
            format_pt_br: Formatação numérica brasileira nos ticks (vírgula decimal).
            decimals: Casas decimais nos ticks.
            explicit_min_max: Garante mínimo e máximo exatos nos extremos da legenda.
            footer_note: Observação adicional para o rodapé cartográfico.

        Returns:
            Tupla (Figure, Array de Axes, Colorbar opcional).
        """
        if not self.maps:
            raise ValueError("Nenhum mapa cadastrado na coleção para renderizar.")

        self.build_scale()

        num_maps = len(self.maps)
        nrows = int(np.ceil(num_maps / ncols))

        if figsize is None:
            if a4_format:
                figsize = A4_LANDSCAPE_FIGSIZE if orientation == "landscape" else A4_PORTRAIT_FIGSIZE
            else:
                figsize = (6.0 * ncols, 5.5 * nrows)

        fig, axes = plt.subplots(nrows=nrows, ncols=ncols, figsize=figsize, dpi=dpi)
        axes_flat = np.atleast_1d(axes).flatten()

        # Configurar fundo da prancha
        fig.patch.set_facecolor("#ffffff")

        # Título principal do painel se especificado
        panel_title = main_title or self.name
        fig.suptitle(
            panel_title,
            fontsize=13,
            fontweight="bold",
            color="#111111",
            y=0.96,
        )

        for idx, (name, map_obj) in enumerate(self.maps.items()):
            ax = axes_flat[idx]
            map_obj.plot(ax=ax, fig=fig, add_colorbar=False, square_aspect=True)

        # Ocultar eixos extras caso existam posições vazias no grid
        for idx in range(num_maps, len(axes_flat)):
            axes_flat[idx].set_visible(False)

        # Ajuste de layout preservando espaço para título, rodapé e colorbar
        cbar = None
        if shared_colorbar:
            if orientation == "landscape":
                fig.subplots_adjust(left=0.06, right=0.88, top=0.90, bottom=0.08, wspace=0.15, hspace=0.22)
                cax = fig.add_axes([0.905, 0.18, 0.022, 0.65])
            else:
                fig.subplots_adjust(left=0.08, right=0.86, top=0.92, bottom=0.08, wspace=0.15, hspace=0.20)
                cax = fig.add_axes([0.885, 0.18, 0.025, 0.65])

            cbar = self.scale.add_colorbar(
                ax_or_fig=fig,
                cax=cax,
                label=cbar_label,
                format_pt_br=format_pt_br,
                decimals=decimals,
                explicit_min_max=explicit_min_max,
            )
        else:
            if orientation == "landscape":
                fig.subplots_adjust(left=0.06, right=0.94, top=0.90, bottom=0.08, wspace=0.15, hspace=0.22)
            else:
                fig.subplots_adjust(left=0.08, right=0.92, top=0.92, bottom=0.08, wspace=0.15, hspace=0.20)

        # Rodapé Cartográfico Normatizado ABNT
        footer_text = "Projeção: SIRGAS 2000 / UTM Zona 24S — EPSG:31984 | Escala Institucional Global Padronizada"
        if footer_note:
            footer_text += f" | {footer_note}"

        fig.text(
            0.47,
            0.02,
            footer_text,
            ha="center",
            va="bottom",
            fontsize=7.5,
            style="italic",
            color="#37474f",
        )

        if output_path:
            out_p = Path(output_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            base_no_ext = out_p.with_suffix("")

            # Exportação nos três formatos (PNG 300 DPI, PDF e SVG)
            fig.savefig(base_no_ext.with_suffix(".png"), dpi=dpi, facecolor="white")
            fig.savefig(base_no_ext.with_suffix(".pdf"), facecolor="white")
            fig.savefig(base_no_ext.with_suffix(".svg"), facecolor="white")
            plt.close(fig)
            logger.info(f"[MapCollection] Grade comparativa A4 exportada em PNG/PDF/SVG: {base_no_ext}.png")

        return fig, axes, cbar

    def summary(self) -> Dict[str, object]:
        """Resumo completo da coleção e escala compartilhada."""
        return {
            "collection_name": self.name,
            "total_maps": len(self.maps),
            "scale": self.scale.summary(),
            "maps": {name: m.summary() for name, m in self.maps.items()},
        }

    def __repr__(self) -> str:
        return f"MapCollection(name='{self.name}', maps={list(self.maps.keys())}, scale={self.scale})"
