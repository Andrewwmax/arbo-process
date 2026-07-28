from pathlib import Path
from typing import Dict, Optional, List

def find_first_file(directory: Path, pattern: str) -> Optional[Path]:
    """Busca o primeiro arquivo que atenda ao padrão glob dentro do diretório especificado."""
    if not directory.exists():
        return None
    matches = sorted(list(directory.glob(pattern)))
    return matches[0] if matches else None


def find_matching_file(directory: Path, keywords: List[str], extension: str = "*.gpkg") -> Optional[Path]:
    """Busca um arquivo que contenha qualquer uma das palavras-chave (case-insensitive)."""
    if not directory.exists():
        return None
    for f in sorted(list(directory.glob(extension))):
        name_lower = f.name.lower()
        for kw in keywords:
            if kw.lower() in name_lower:
                return f
    return None
