# Feature Design: Classificador Multicritério de Espécies Arbóreas e Listagem Completa de Opções (Etapa 5)

**Feature:** `05-classificador-multicriterio-especies`  
**Spec:** `spec.md`  

---

## 1. Visão Geral da Arquitetura

```mermaid
graph TD
    subgraph Insumos do Local e da Silvicultura
        CENTROIDES["Centroides Viáveis (ME_p > 0) com d_re, L_c, d_tubo, d_bueiro"]
        BASE_ESPECIES["Base de Espécies Nativas (especies_real.csv - 45 colunas)"]
    end

    subgraph Classificador Multicritério (src/species_selection/botanical_engine.py)
        PARSER["Parser Robusto de Atributos Botânicos<br/>(DAP, Altura, Copa, Fruto, Bifurcação)"]
        BASE_ESPECIES --> PARSER

        FILTER_SITE["classify_compliant_species_for_site()<br/>1. Acessibilidade (L_c >= 1.5m)<br/>2. Fiação aérea (Altura <= 5m)<br/>3. Redes subterrâneas (Raiz pivotante/profunda)<br/>4. Copa vs. Calçada (Diâmetro e Formato)<br/>5. DAP vs. Calçada (40cm / 60cm)<br/>6. Bifurcação (>= 1.8m ou poda)<br/>7. Segurança (Espinhos=False, Fruto<=50mm, Tox!=Alta)<br/>8. Drenagem (Não caducifolia perto de bueiro)"]

        CENTROIDES & PARSER --> FILTER_SITE
        FILTER_SITE --> LISTA_APTAS["Lista Completa de Espécies Aceitas por Cova"]
        
        RANKER["rank_species_multicriteria()<br/>Score: Fauna (+2) + Crescimento (+1) + Estética (+1)"]
        LISTA_APTAS --> RANKER

        TOP5["Seleção Top 5 Opções + Espécie Recomendada<br/>(opcao_1 .. opcao_5, recomendada)"]
        RANKER --> TOP5
    end

    subgraph Persistência de Dados e Cartografia
        GPKG["especies_selecionadas.gpkg<br/>- qtd_especies_aptas<br/>- lista_especies_aptas (todas)<br/>- especie_opcao_1 a 5<br/>- especie_recomendada"]
        CSV["especies_selecionadas.csv (100% dos dados)"]
        MAPA["Prancha A4 (Etapa 5)<br/>Top 5 espécies dominantes + Outras espécies"]

        TOP5 --> GPKG & CSV
        GPKG --> MAPA
    end
```

---

## 2. Regras Matemáticas e Lógicas do Classificador Multicritério

Para cada cova viável $p$ caracterizada por $(L_c, D_{re}, D_{tubo}, D_{bueiro})$, uma espécie $e$ é **APTA** se e somente se satisfizer **todos** os seguintes critérios:

### 2.1. Regra 1: Acessibilidade Mínima da Calçada
$$ L_c \ge 1{,}50\text{ m} $$
Se $L_c < 1{,}50\text{ m}$, nenhuma espécie pode ser plantada para preservar a faixa livre de pedestres (NBR 9050).

### 2.2. Regra 2: Conflito com Fiação Aérea
$$ \text{Se } D_{re} < 1{,}50\text{ m} \lor \text{colisao\_fiacao} == 0 \implies H_{\text{max}} \le 5{,}0\text{ m} $$
Onde $H_{\text{max}}$ é `dimensoes_altura_maxima_comum_m`. Se não houver fiação ativa próxima, espécies de médio e grande porte são liberadas.

### 2.3. Regra 3: Redes Subterrâneas e Agressividade Radicular
$$ \text{Se } D_{tubo} < 2{,}00\text{ m} \lor \text{colisao\_tubulacao} == 0 \lor \text{colisao\_gas} == 0 \implies \text{Raiz} \in \{\text{'Pivotante'}, \text{'Profunda'}, \text{'Mista'}\} $$
Espécies com raiz exclusivamente `Superficial` são eliminadas para mitigar o arrebentamento de dutos e pavimentação.

### 2.4. Regra 4: Gabarito e Formato da Copa
* **Calçadas Estreitas ($1{,}50\text{ m} \le L_c < 2{,}00\text{ m}$):**
  - Formato de copa restrito a `Cônica`, `Colunar`, `Pequena` ou `Irregular Pouco Densa`, com diâmetro projetado $\le 5{,}0\text{ m}$.
* **Calçadas Médias e Largas ($L_c \ge 2{,}00\text{ m}$):**
  - Copas `Arredondada`, `Globosa`, `Umbeliforme` ou `Densa` são admitidas.

### 2.5. Regra 5: Diâmetro Máximo do Tronco (DAP)
* Se $L_c < 2{,}00\text{ m} \implies \text{DAP}_{\text{max}} \le 40\text{ cm}$.
* Se $2{,}00\text{ m} \le L_c < 3{,}00\text{ m} \implies \text{DAP}_{\text{max}} \le 60\text{ cm}$.
* Se $L_c \ge 3{,}00\text{ m} \implies \text{DAP}_{\text{max}} > 60\text{ cm}$ liberado.

### 2.6. Regra 6: Altura da 1ª Bifurcação (Passagem de Pedestres)
$$ \text{Bifurcação} \ge 1{,}80\text{ m} \lor (\text{Bifurcação é Nula} \land \text{Tolerância à Poda} \in \{\text{'Alta'}, \text{'Media'}, \text{'3'}\}) $$

### 2.7. Regra 7: Segurança Urbana (Espinhos, Acúleos e Frutos)
* `seguranca_presenca_de_espinhos_aculeos == False` (exclusão absoluta de espinhos em calçadas).
* `seguranca_alergenicidade_toxicidade != 'Alta'`.
* `fruto_comprimento_do_fruto_mm \le 50\text{ mm}` (evita frutos pesados que possam ferir pedestres ou quebrar pára-brisas de veículos).

### 2.8. Regra 8: Drenagem e Bueiros
$$ \text{Se } D_{bueiro} < 5{,}00\text{ m} \implies \text{Folhagem} \ne \text{'Caducifolia'} $$

---

## 3. Schema de Atributos dos Artefatos de Saída

No GeoPackage (`especies_selecionadas.gpkg`) e CSV (`especies_selecionadas.csv`):

| Atributo | Tipo | Descrição |
|---|---|---|
| `cova_id` | int | Identificador único da cova/centroide |
| `largura_calcada_m` | float | Largura local aferida da calçada |
| `me_p` | float | Nota final da Métrica Espacial |
| `qtd_especies_aptas` | int | Número total de espécies que atenderam a todos os critérios |
| `lista_especies_aptas` | string | Nomes populares e científicos de todas as espécies aptas (separados por `;` ou JSON) |
| `especie_opcao_1` | string | Top 1 espécie ranqueada |
| `especie_opcao_2` | string | Top 2 espécie ranqueada (ou None) |
| `especie_opcao_3` | string | Top 3 espécie ranqueada (ou None) |
| `especie_opcao_4` | string | Top 4 espécie ranqueada (ou None) |
| `especie_opcao_5` | string | Top 5 espécie ranqueada (ou None) |
| `especie_recomendada` | string | Nome popular da espécie recomendada para mapeamento |
| `nome_cientifico` | string | Nome científico da espécie recomendada |
| `porte_recomendado` | string | Pequeno, Médio ou Grande |

---

## 4. Lógica de Mapeamento Cartográfico da Prancha A4 (Etapa 5)

Para evitar legendas ilegíveis de 15 a 20 cores na prancha A4:
1. O exportador analisa a coluna `especie_recomendada` no GeoDataFrame de toda a área de estudo.
2. Identifica as **Top 5 espécies mais frequentes** no bairro (ex: Ipê-Amarelo, Oiti, Caixeta, Quaresmeira, Pau-Ferro).
3. Atribui uma cor fixa distinta da paleta qualitativa a cada uma dessas 5 espécies.
4. Qualquer cova cuja espécie recomendada não pertença ao Top 5 recebe a categoria `"Outras espécies nativas recomendadas"` com cor neutra distinta (ex: cinza-ardósia `#78909C`).
5. A legenda exibe exatamente 6 categorias de espécies + contorno do bairro + calçadas, garantindo legibilidade imediata de alto nível editorial.
