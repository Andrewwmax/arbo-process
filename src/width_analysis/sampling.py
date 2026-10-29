"""
Módulo sampling.py: Discretização do eixo central e cálculo da geometria local (Tangentes e Normais).
"""

from typing import List, Tuple
import numpy as np
from shapely.geometry import LineString, Point
from src.logs.the_logger import get_app_logger
from src.width_analysis.utils import TANGENT_WINDOW

logger = get_app_logger()


def sample_centerline(centerline: LineString, step: float = 1.0) -> List[Point]:
    """
    Amostra pontos ao longo da LineString do eixo central em passos fixos de distância.
    """
    if centerline is None or centerline.is_empty:
        return []

    total_len = centerline.length
    if total_len == 0:
        return [Point(centerline.coords[0])]

    distances = np.arange(0, total_len, step)
    if not np.isclose(distances[-1], total_len):
        distances = np.append(distances, total_len)

    samples = [centerline.interpolate(d) for d in distances]
    return samples


def compute_tangent(centerline: LineString, distance: float, window: float = TANGENT_WINDOW) -> Tuple[float, float]:
    """
    Calcula a direção local do vetor tangente unitário (dx, dy) em uma determinada distância ao longo do eixo.
    Utiliza uma janela móvel [distance - window, distance + window] para suavizar o ângulo em curvas.
    """
    total_len = centerline.length
    
    d1 = max(0.0, distance - window)
    d2 = min(total_len, distance + window)
    
    if np.isclose(d1, d2):
        d1 = max(0.0, distance - 0.01)
        d2 = min(total_len, distance + 0.01)

    p1 = centerline.interpolate(d1)
    p2 = centerline.interpolate(d2)

    dx = p2.x - p1.x
    dy = p2.y - p1.y

    norm = np.hypot(dx, dy)
    if norm == 0:
        return (1.0, 0.0)

    return (dx / norm, dy / norm)


def compute_normal(tangent: Tuple[float, float]) -> Tuple[float, float]:
    """
    Calcula a normal perpendicular unitária normalizada (-dy, dx).
    """
    dx, dy = tangent
    nx = -dy
    ny = dx
    
    norm = np.hypot(nx, ny)
    if norm == 0:
        return (0.0, 1.0)

    return (nx / norm, ny / norm)
