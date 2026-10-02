import re
from pathlib import Path
from typing import Dict, Optional, List

try:
    from src.config import EXCLUDE_KEYWORDS, LOCATION_PREFIX_MAP
except ImportError:
    from config import EXCLUDE_KEYWORDS, LOCATION_PREFIX_MAP


def find_first_file(directory: Path, pattern: str) -> Optional[Path]:
    """Busca o primeiro arquivo que atenda ao padrão glob dentro do diretório especificado."""
    if not directory.exists():
        return None
    matches = sorted(list(directory.glob(pattern)))
    return matches[0] if matches else None


import unicodedata


def _normalize_text(text: str) -> str:
    """Remove acentos e converte para minúsculas para comparação semântica robusta."""
    return unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8").lower()


def _extract_semantic_keywords(entry: str, ext_clean: str) -> List[str]:
    """Extrai palavras-chave semânticas ignorando wildcards e extensões brutas."""
    ext_clean_bare = ext_clean.lstrip(".").lower()
    parts = [p.strip() for p in entry.split("/") if p.strip()]
    raw_terms: List[str] = []
    if len(parts) == 1:
        raw_terms.append(parts[0])
    elif len(parts) > 1:
        file_pat = parts[1]
        cleaned_file = file_pat.replace("*", "").replace("?", "").strip()
        for ext in (".gpkg", ".csv", ".tif", ".tiff", ".geojson", ".shp", ".xml"):
            if cleaned_file.lower().endswith(ext):
                cleaned_file = cleaned_file[:-len(ext)].strip()
        if cleaned_file:
            raw_terms.append(cleaned_file)
        folder_term = parts[0].strip()
        if folder_term:
            raw_terms.append(folder_term)

    semantic_terms: List[str] = []
    for t in raw_terms:
        norm = _normalize_text(t)
        if norm and norm != ext_clean_bare and norm not in ("gpkg", "csv", "tif", "tiff", "shp", "geojson") and len(norm) > 1:
            if norm not in semantic_terms:
                semantic_terms.append(norm)
    return semantic_terms


def find_matching_file(
    directory: Path,
    keywords: List[str],
    extension: str = "*.gpkg",
    exclude_keywords: Optional[List[str]] = None,
) -> Optional[Path]:
    """
    Busca um arquivo que atenda às especificações informadas (case-insensitive).
    Suporta:
    1. Caminho relativo exato dentro do diretório (ex: 'calcada/calcada_real.gpkg')
    2. Padrões glob em subpastas (ex: 'calcada/*.gpkg', 'postes/*poste*.gpkg')
    3. Subpasta temática com busca por palavra-chave (ex: 'calcada/calcada')
    4. Fallback no diretório raiz e subpastas imediatas por palavra-chave.
    Prioriza arquivos consolidados com 'reproj_norm_merged_valid' e descarta arquivos em exclude_keywords.
    """
    if not directory.exists():
        return None

    if exclude_keywords is None:
        exclude_keywords = EXCLUDE_KEYWORDS

    ext_clean = extension.replace("*", "").lower()

    # 1. Varredura direta dos padrões/caminhos informados
    for entry in keywords:
        entry = entry.strip()
        if not entry:
            continue

        # Caso A: Caminho contém barra (especifica subpasta)
        if "/" in entry:
            # 1.1 Verificação de caminho exato
            exact_path = directory / entry
            if exact_path.is_file():
                if not any(ex.lower() in exact_path.name.lower() for ex in exclude_keywords):
                    return exact_path

            # 1.2 Padrão com subpasta e glob ou substring
            subfolder_name, sub_pattern = entry.split("/", 1)
            sub_dir = directory / subfolder_name
            if sub_dir.is_dir():
                candidates: List[Path] = []
                if any(ch in sub_pattern for ch in ("*", "?")):
                    candidates = sorted(list(sub_dir.glob(sub_pattern)))
                    if not candidates and "*" in sub_pattern:
                        # Fallback na subpasta com normalização para acentos
                        clean_sub = _normalize_text(sub_pattern.replace("*", "").replace("?", ""))
                        if clean_sub and clean_sub != ext_clean:
                            candidates = [
                                f for f in sorted(list(sub_dir.glob(extension)))
                                if clean_sub in _normalize_text(f.name)
                            ]
                elif sub_pattern.lower().endswith(ext_clean) or "." in sub_pattern:
                    target_f = sub_dir / sub_pattern
                    if target_f.is_file():
                        candidates = [target_f]
                else:
                    norm_sub = _normalize_text(sub_pattern)
                    candidates = [
                        f for f in sorted(list(sub_dir.glob(extension)))
                        if norm_sub in _normalize_text(f.name)
                    ]

                valid = [
                    f for f in candidates
                    if not any(ex.lower() in f.name.lower() for ex in exclude_keywords)
                ]
                if valid:
                    # Prioridade: arquivos com reproj_norm_merged_valid
                    for f in valid:
                        if "reproj_norm_merged_valid" in f.name.lower():
                            return f
                    return valid[0]

        # Caso B: Entrada é um nome de subpasta existente (ex: 'calcada')
        sub_dir = directory / entry
        if sub_dir.is_dir():
            matches = sorted(list(sub_dir.glob(extension)))
            valid = [
                f for f in matches
                if not any(ex.lower() in f.name.lower() for ex in exclude_keywords)
            ]
            if valid:
                for f in valid:
                    if "reproj_norm_merged_valid" in f.name.lower():
                        return f
                return valid[0]

    # 2. Fallback: Varredura de arquivos no diretório raiz e em subpastas imediatas
    all_files = sorted(list(directory.glob(extension))) + sorted(list(directory.glob(f"*/{extension}")))
    valid_candidates = [
        f for f in all_files
        if not any(ex.lower() in f.name.lower() for ex in exclude_keywords)
    ]

    # Prioridade 1 no Fallback: arquivos com reproj_norm_merged_valid e palavra-chave semântica
    for entry in keywords:
        semantic_terms = _extract_semantic_keywords(entry, ext_clean)
        for term in semantic_terms:
            for f in valid_candidates:
                name_norm = _normalize_text(f.name)
                if term in name_norm and "reproj_norm_merged_valid" in name_norm:
                    return f

    # Prioridade 2 no Fallback: qualquer arquivo com a palavra-chave semântica
    for entry in keywords:
        semantic_terms = _extract_semantic_keywords(entry, ext_clean)
        for term in semantic_terms:
            for f in valid_candidates:
                name_norm = _normalize_text(f.name)
                if term in name_norm:
                    return f

    return None


def find_base_multispectral_raster(
    directory: Path,
    municipio_slug: str,
    raster_keywords: Optional[List[str]] = None,
) -> Optional[Path]:
    """
    Localiza no diretório (ou subpastas indice/, raster/) o arquivo GeoTIFF multiespectral
    bruto de 4 bandas (sem sufixo de índice derivado).
    Descarta arquivos com sufixos _NDVI, _SAVI, _OSAVI, _MSAVI, _NORMALIZADO ou .aux.xml.
    Para municípios com múltiplas datas, retorna a cena mais recente (baseado no timestamp YYYYMMDD no nome).
    """
    if not directory.exists():
        return None

    prefix = LOCATION_PREFIX_MAP.get(municipio_slug.lower(), municipio_slug.upper())

    exclude_suffixes = (
        "_NDVI.TIF",
        "_SAVI.TIF",
        "_OSAVI.TIF",
        "_MSAVI.TIF",
        "_NORMALIZADO.TIF",
        ".AUX.XML",
    )

    # 1. Se padrões explícitos de raster foram informados (ex: indice/NDVI/*.tif, raster/*.tif)
    if raster_keywords:
        for entry in raster_keywords:
            entry = entry.strip()
            if not entry:
                continue
            candidates = sorted(list(directory.glob(entry)))
            valid = [
                f for f in candidates
                if f.name.upper().startswith(f"{prefix}_")
                and not any(f.name.upper().endswith(ex) for ex in exclude_suffixes)
            ]
            if valid:
                valid.sort(
                    key=lambda x: re.findall(r"20\d{6}", x.stem) or [x.stem],
                    reverse=True,
                )
                return valid[0]

    # 2. Busca recursiva no diretório raiz e em subpastas (como indice/ e raster/)
    search_dirs = [directory]
    indice_dir = directory / "indice"
    if indice_dir.is_dir():
        search_dirs.append(indice_dir)
        search_dirs.extend([d for d in indice_dir.iterdir() if d.is_dir()])
    raster_dir = directory / "raster"
    if raster_dir.is_dir():
        search_dirs.append(raster_dir)

    all_tifs: List[Path] = []
    for d in search_dirs:
        all_tifs.extend(list(d.glob("*.tif")))

    candidates: List[Path] = []
    for f in all_tifs:
        fname = f.name.upper()
        if fname.startswith(f"{prefix}_") and not any(fname.endswith(ex) for ex in exclude_suffixes):
            candidates.append(f)

    if not candidates:
        return None

    # Ordenar por data (YYYYMMDD) decrescente para priorizar a cena mais recente
    candidates.sort(
        key=lambda x: re.findall(r"20\d{6}", x.stem) or [x.stem],
        reverse=True,
    )
    return candidates[0]


