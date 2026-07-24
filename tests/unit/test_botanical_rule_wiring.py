import pytest
import pandas as pd
from src.species_selection.botanical_engine import filter_species_for_site


def test_rule_wiring_limits_tree_height():
    df_species = pd.DataFrame({
        "identificacao_especie_cientifico": ["Espécie Pequena", "Espécie Grande"],
        "dimensoes_altura_maxima_comum_m": [4.5, 15.0],
        "morfologia_tipo_de_folhagem": ["Perenifolia", "Perenifolia"],
        "infraestrutura_tipo_de_raiz": ["Pivotante", "Pivotante"],
        "seguranca_alergenicidade_toxicidade": ["Baixa", "Baixa"],
        "ecologia_local_atracao_de_fauna": ["Passaros", "Passaros"],
        "manejo_urbano_ritmo_de_crescimento": ["Medio", "Medio"],
    })

    site_with_wiring = {
        "fiacao_presente": True,
        "tubulacao_proxima": False,
        "bueiro_proximo": False,
        "largura_calcada_m": 2.5,
    }

    apt_species = filter_species_for_site(df_species, site_with_wiring)
    
    assert len(apt_species) == 1
    assert apt_species.iloc[0]["identificacao_especie_cientifico"] == "Espécie Pequena"
