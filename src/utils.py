from pathlib import Path
from typing import Dict, Optional, List

def find_first_file(directory: Path, pattern: str) -> Optional[Path]:
    """Busca o primeiro arquivo que atenda ao padrão glob dentro do diretório especificado."""
    if not directory.exists():
        return None
    matches = sorted(list(directory.glob(pattern)))
    return matches[0] if matches else None


def find_matching_file(
    directory: Path,
    keywords: List[str],
    extension: str = "*.gpkg",
    exclude_keywords: Optional[List[str]] = None,
) -> Optional[Path]:
    """
    Busca um arquivo que contenha qualquer uma das palavras-chave (case-insensitive),
    ignorando arquivos em construção/temporários (_new) e priorizando arquivos consolidados
    reproj_norm_merged_valid.
    """
    if not directory.exists():
        return None

    if exclude_keywords is None:
        exclude_keywords = ["_new", " - new"]

    all_files = sorted(list(directory.glob(extension)))
    valid_candidates = [
        f for f in all_files
        if not any(ex.lower() in f.name.lower() for ex in exclude_keywords)
    ]

    # Prioridade 1: arquivos com keyword e reproj_norm_merged_valid
    for kw in keywords:
        for f in valid_candidates:
            name_lower = f.name.lower()
            if kw.lower() in name_lower and "reproj_norm_merged_valid" in name_lower:
                return f

    # Prioridade 2: arquivos gerais que atendam a keyword
    for kw in keywords:
        for f in valid_candidates:
            if kw.lower() in f.name.lower():
                return f

    return None



def find_base_multispectral_raster(
    directory: Path,
    municipio_slug: str,
) -> Optional[Path]:
    """
    Localiza no diretório o arquivo GeoTIFF multiespectral bruto de 4 bandas (sem sufixo de índice derivado).
    Descarta arquivos com sufixos _NDVI, _SAVI, _OSAVI, _MSAVI, _NORMALIZADO ou .aux.xml.
    Para municípios com múltiplas datas, retorna a cena mais recente (baseado no timestamp YYYYMMDD no nome).
    """
    if not directory.exists():
        return None

    prefix_map = {
        "saomateus": "SM",
        "sao_mateus": "SM",
        "colatina": "COL",
        "linhares": "LIN",
        "vitoria": "VIX",
    }
    prefix = prefix_map.get(municipio_slug.lower(), municipio_slug.upper())

    exclude_suffixes = (
        "_NDVI.TIF",
        "_SAVI.TIF",
        "_OSAVI.TIF",
        "_MSAVI.TIF",
        "_NORMALIZADO.TIF",
        ".AUX.XML",
    )

    candidates: List[Path] = []
    for f in directory.glob("*.tif"):
        fname = f.name.upper()
        if fname.startswith(f"{prefix}_") and not any(fname.endswith(ex) for ex in exclude_suffixes):
            candidates.append(f)

    if not candidates:
        return None

    import re
    # Ordenar por data (YYYYMMDD) decrescente para priorizar a cena mais recente
    candidates.sort(
        key=lambda x: re.findall(r"20\d{6}", x.stem) or [x.stem],
        reverse=True,
    )
    return candidates[0]

