#!/usr/bin/env python3
"""
Módulo para cálculo de índices espectrais de vegetação (NDVI, SAVI, OSAVI, MSAVI).
Compatível com imagens multiespectrais CBERS-4A / CBERS-4 (B3=Red, B4=NIR).
"""

import argparse
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Type

import numpy as np
import rasterio

# Configuração de Logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


class Indice(ABC):
    """Classe base abstrata para cálculo de índices de vegetação."""

    NODATA_VALUE: float = -9999.0

    @abstractmethod
    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """Executa a fórmula matemática específica do índice."""
        pass

    def processar(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """
        Aplica validação de máscaras, executa o cálculo e restringe os valores entre -1 e 1.
        """
        # Máscara de pixels inválidos (NoData = 0 e valores espúrios negativos comuns em DN corrigido)
        invalid_mask = (red <= 0) | (nir <= 0)

        with np.errstate(divide="ignore", invalid="ignore"):
            resultado = self.calcular(red, nir)

        # Trata divisões inválidas, NaNs e infinitos
        invalid_calc = np.isnan(resultado) | np.isinf(resultado)
        mask_total = invalid_mask | invalid_calc

        # Limita os valores estritamente no intervalo [-1.0, 1.0]
        resultado = np.clip(resultado, -1.0, 1.0)

        # Aplica o NoData
        resultado[mask_total] = self.NODATA_VALUE

        return resultado


class NDVI(Indice):
    """Normalized Difference Vegetation Index."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red
        with np.errstate(divide="ignore", invalid="ignore"):
            res = (nir - red) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class SAVI(Indice):
    """Soil-Adjusted Vegetation Index (Huete, 1988) com L padrão = 0.5."""

    def __init__(self, l_factor: float = 0.5):
        self.l_factor = l_factor

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red + self.l_factor
        with np.errstate(divide="ignore", invalid="ignore"):
            res = ((nir - red) * (1.0 + self.l_factor)) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class OSAVI(Indice):
    """Optimized Soil-Adjusted Vegetation Index (Rondeaux et al., 1996)."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red + 0.16
        with np.errstate(divide="ignore", invalid="ignore"):
            res = (nir - red) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class MSAVI(Indice):
    """Modified Soil-Adjusted Vegetation Index 2 (Qi et al., 1994)."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        termo = (2.0 * nir + 1.0) ** 2 - 8.0 * (nir - red)
        # Evita raízes de números negativos
        termo_seguro = np.maximum(termo, 0.0)
        res = (2.0 * nir + 1.0 - np.sqrt(termo_seguro)) / 2.0
        res[termo < 0] = self.NODATA_VALUE
        return res


# Mapeamento dos índices registrados
INDICES_REGISTRADOS: Dict[str, Type[Indice]] = {
    "NDVI": NDVI,
    "SAVI": SAVI,
    "OSAVI": OSAVI,
    "MSAVI": MSAVI,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Processamento de Índices Espectrais de Vegetação para CBERS."
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Caminho do arquivo GeoTIFF de entrada (4 bandas).",
    )
    parser.add_argument(
        "-i",
        "--indice",
        type=str.upper,
        choices=list(INDICES_REGISTRADOS.keys()),
        default="NDVI",
        help="Índice de vegetação a ser calculado (Padrão: NDVI).",
    )
    parser.add_argument(
        "-b-red",
        "--band-red",
        type=int,
        default=3,
        help="Índice da banda Vermelha (1-based, padrão CBERS: 3).",
    )
    parser.add_argument(
        "-b-nir",
        "--band-nir",
        type=int,
        default=4,
        help="Índice da banda NIR (1-based, padrão CBERS: 4).",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    logger.info("Iniciando processo de cálculo de índice de vegetação.")
    logger.info(f"Arquivo de entrada: {args.input}")
    logger.info(f"Índice selecionado: {args.indice}")

    if not args.input.exists():
        logger.error(f"Arquivo '{args.input}' não encontrado no disco.")
        raise FileNotFoundError(f"Arquivo {args.input} não existe.")

    output_path = args.input.with_name(f"{args.input.stem}_{args.indice}.tif")

    # Leitura do Raster
    logger.info(f"Lendo bandas {args.band_red} (Red) e {args.band_nir} (NIR)...")
    with rasterio.open(args.input) as src:
        if src.count < max(args.band_red, args.band_nir):
            logger.error(
                f"A imagem possui {src.count} bandas, mas foram requisitadas "
                f"as bandas {args.band_red} e {args.band_nir}."
            )
            return

        red = src.read(args.band_red).astype("float32")
        nir = src.read(args.band_nir).astype("float32")
        profile = src.profile.copy()

    # Instanciação e cálculo
    logger.info(f"Processando matriz para {args.indice}...")
    calculador = INDICES_REGISTRADOS[args.indice]()
    raster_resultado = calculador.processar(red, nir)

    # Estatísticas (ignorando pixels NoData)
    valid_pixels = raster_resultado[raster_resultado != calculador.NODATA_VALUE]
    if valid_pixels.size > 0:
        val_min = float(valid_pixels.min())
        val_max = float(valid_pixels.max())
        val_mean = float(valid_pixels.mean())
        logger.info(
            f"Estatísticas de {args.indice} [Válidos: {valid_pixels.size} px] -> "
            f"Mín: {val_min:.4f} | Máx: {val_max:.4f} | Média: {val_mean:.4f}"
        )
    else:
        logger.warning("Nenhum pixel válido foi encontrado após o processamento.")

    # Gravação do arquivo de saída
    logger.info(f"Salvando resultado em: {output_path}")
    profile.update(
        dtype=rasterio.float32,
        count=1,
        nodata=calculador.NODATA_VALUE,
        compress="lzw",
    )

    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(raster_resultado, 1)

    logger.info("Processamento finalizado com sucesso.")


if __name__ == "__main__":
    main()


# import sys
# from pathlib import Path
# import numpy as np
# import rasterio


# def main():
#     if len(sys.argv) < 2:
#         print("Uso: python calc_ndvi.py <caminho_para_imagem.tif>")
#         sys.exit(1)

#     input_path = Path(sys.argv[1])
#     if not input_path.exists():
#         print(f"Erro: Arquivo '{input_path}' não encontrado.")
#         sys.exit(1)

#     output_path = input_path.with_name(f"{input_path.stem}_NDVI.tif")

#     with rasterio.open(input_path) as src:
#         # Bandas CBERS: 3 = Vermelho (Red), 4 = Infravermelho Próximo (NIR)
#         red = src.read(3).astype("float32")
#         nir = src.read(4).astype("float32")
#         profile = src.profile.copy()

#     # Mascarar NoData original (0) e valores negativos espúrios
#     invalid_mask = (red <= 0) | (nir <= 0)

#     # Cálculo seguro do NDVI
#     denominator = nir + red

#     # Evita divisão por zero ou valores inválidos
#     with np.errstate(divide="ignore", invalid="ignore"):
#         ndvi = (nir - red) / denominator

#     # Define NoData onde a soma foi zero ou os dados de entrada eram inválidos
#     ndvi[denominator == 0] = -9999.0
#     ndvi[invalid_mask] = -9999.0
#     ndvi[np.isnan(ndvi) | np.isinf(ndvi)] = -9999.0

#     # Atualiza o perfil para salvar como raster monocanal Float32
#     profile.update(dtype=rasterio.float32, count=1, nodata=-9999.0, compress="lzw")

#     with rasterio.open(output_path, "w", **profile) as dst:
#         dst.write(ndvi, 1)

#     print(f"NDVI gerado com sucesso: {output_path}")


# if __name__ == "__main__":
#     main()
