import pytest
import pandas as pd
from src.species_selection.botanical_engine import filter_species_for_site


def test_rule_pipes_discards_superficial_roots():
    df_species = pd.DataFrame({
        "identificacao_especie_cientifico": ["Espécie Raiz Pivotante", "Espécie Raiz Superficial"],
        "dimensoes_altura_maxima_comum_m": [4.0, 4.0],
        "morfologia_tipo_de_folhagem": ["Perenifolia", "Perenifolia"],
        "infraestrutura_tipo_de_raiz": ["Pivotante", "Superficial"],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa"],
        "ecologia_local_atracao_de_fauna": ["Passaros", "Passaros"],
        "manejo_urbano_ritmo_de_crescimento": ["Medio", "Medio"],
    })

    site_with_pipes = {
        "fiacao_presente": False,
        "tubulacao_proxima": True,
        "bueiro_proximo": False,
        "largura_calcada_m": 2.5,
    }

    apt_species = filter_species_for_site(df_species, site_with_pipes)
    
    assert len(apt_species) == 1
    assert apt_species.iloc[0]["identificacao_especie_cientifico"] == "Espécie Raiz Pivotante"
