# Feature Specification: Classificador Multicritério de Espécies Arbóreas e Listagem Completa de Opções (Etapa 5)

**Branch:** `feat/classificador-multicriterio-especies`  
**Referência:** `src/species_selection/`, `src/visualization/`, `main.py`  
**Status:** Completed  

---

## 1. Problem Statement

Atualmente, na Etapa 5 (Seleção e Ranqueamento Botânico), o motor botânico aplica filtros booleanos simplificados e atribui exatamente a mesma espécie do topo do ranking (`iloc[0]`) para todas as covas com restrições similares. Isso gera uma **monocultura estrita** no bairro analisado (ex: centenas de covas recebendo uma única espécie), contrariando as boas práticas de silvicultura urbana e a resiliência ecológica da cidade.

Além disso, o planejador urbano ou técnico de campo necessita conhecer **todas as espécies botânicas nativas que são aceitas e compatíveis** com as limitações daquele ponto específico (tamanho e formato da copa, diâmetro do tronco DAP, altura da primeira bifurcação, agressividade radicular, ausência de espinhos e toxicidade), oferecendo um rol de opções para diversificação do plantio.

---

## 2. Goals

- [x] Desenvolver um **Classificador Multicritério Botânico** que avalie integralmente os atributos morfológicos, de infraestrutura e de segurança da base de dados (45 colunas dos 5 volumes):
  - Proporção e diâmetro de copa vs. largura da calçada ($L_c$);
  - Altura máxima vs. presença de fiação aérea BT/MT;
  - Diâmetro máximo do tronco (DAP) vs. gabarito do calçamento;
  - Tipo de raiz (pivotante/profunda) vs. proximidade de tubulações subterrâneas;
  - Altura da 1ª bifurcação ($\ge 1.8\text{m}$) para passagem de pedestres;
  - Exclusão estrita de espinhos/acúleos, toxicidade alta e frutos grandes/pesados ($> 50\text{mm}$);
  - Exclusão de espécies caducifólias próximo a bueiros de drenagem pluvial.
- [x] Para cada ponto/cova com $ME_p > 0$, identificar e registrar a **lista completa de espécies aceitas/aptas** naquele local.
- [x] Expor no GPKG e CSV final:
  - `qtd_especies_aptas`: total inteiro de espécies compatíveis;
  - `lista_especies_aptas`: relação completa formatada de todas as espécies aptas;
  - `especie_opcao_1` a `especie_opcao_5`: as 5 melhores espécies ranqueadas por pontuação ecológica e de manejo;
  - `especie_recomendada`: espécie principal designada para representação visual.
- [x] Atualizar a prancha cartográfica da Etapa 5:
  - Destacar individualmente na legenda as **Top 5 espécies mais recomendadas** no bairro com cores distintas fixas;
  - Agrupar eventuais espécies adicionais sob a classe `"Outras espécies nativas recomendadas"`;
  - Preservar 100% dos dados detalhados nos atributos do GeoPackage e na tabela CSV.

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Inclusão de canteiros centrais e praças | O estudo delimita-se estritamente às calçadas urbanas de pedestres. |
| Modelagem de podas corretivas em tempo real | O classificador baseia-se em parâmetros biométricos objetivos e documentados. |

---

## 4. Assumptions & Open Questions

| Decisão / Premissa | Padrão Adotado | Racional | Confirmado? |
|---|---|---|---|
| Relação Copa vs. Calçada | Calçadas $< 2.0\text{m}$: copas $\le 5.0\text{m}$ (ou colunar/cônica); Calçadas $\ge 2.0\text{m}$: copas arredondadas e médias/grandes | Evita que copas largas invadam fachadas ou leito carroçável em calçadas estreitas. | Sim (Opção A) |
| Restrição de DAP do Tronco | $< 2.0\text{m}$: DAP $\le 40\text{cm}$; $2.0 \le L_c < 3.0\text{m}$: DAP $\le 60\text{cm}$; $\ge 3.0\text{m}$: DAP $> 60\text{cm}$ | Impede o arrebentamento do calçamento e bloqueio da faixa livre de pedestres. | Sim (Opção A) |
| Altura da 1ª Bifurcação | Bifurcação $\ge 1.8\text{m}$ (ou boa tolerância a poda se nulo) | Garante desimpedimento mínimo para passagem de transeuntes. | Sim (Opção A) |
| Segurança Urbana | Exclusão de espinhos (`True`), frutos $> 50\text{mm}$ e toxicidade `Alta` | Protege a integridade física de pedestres e da fauna doméstica. | Sim (Opção A) |
| Listagem de opções por ponto | Todas as espécies aptas listadas + Top 5 ranqueadas em colunas dedicadas | Oferece flexibilidade operacional ao técnico municipal sem perder a recomendação direta. | Sim (Opção C/Ajustada) |
| Visualização em Mapa | Top 5 espécies no mapa com cores fixas + "Outras espécies" | Mantém a prancha A4 limpa e legível sem criar legendas sobrecarregadas de 20 cores. | Sim (Opção A) |

---

## 5. User Stories

### P1: Avaliação Multicritério e Listagem Completa de Espécies Aptas ⭐ MVP

**User Story**: Como gestor ambiental ou pesquisador, quero avaliar todos os requisitos botânicos e espaciais para obter a relação de todas as espécies compatíveis com cada cova, além das 5 melhores opções, para diversificar o plantio urbano com segurança.

**Acceptance Criteria (EARS)**:
1. The system SHALL evaluate each viable centroid against the full botanical criteria matrix (canopy width, trunk DAP, wiring height, root type, bifurcation height, thorns, toxicity, fruit size).
2. The system SHALL compute the total count of compliant species (`qtd_especies_aptas`) for each centroid.
3. The system SHALL store the complete list of accepted species names in `lista_especies_aptas`.
4. The system SHALL rank the compliant species and export `especie_opcao_1` through `especie_opcao_5` in the GPKG and CSV outputs.
5. The system SHALL designate the top-ranked species as `especie_recomendada` for cartographic display.
6. The system SHALL plot the Top 5 most frequent recommended species with distinct colors in the Stage 5 map, categorizing any remaining species as "Outras espécies nativas recomendadas".
7. The system SHALL preserve 100% of species data in the output GeoPackage and CSV.

---

## 6. Requirement Traceability

| Requirement ID | Story | Componente | Status |
|---|---|---|---|
| SPEC-01 | P1 | Classificador Multicritério (`src/species_selection/botanical_engine.py`) | Implemented |
| SPEC-02 | P1 | Listagem completa de espécies aceitas (`lista_especies_aptas`, `qtd_especies_aptas`) | Implemented |
| SPEC-03 | P1 | Ranqueamento e colunas Top 5 (`especie_opcao_1` a `especie_opcao_5`) | Implemented |
| SPEC-04 | P1 | Enriquecimento dos artefatos GPKG e CSV (`save_species_selection_artifact`) | Implemented |
| SPEC-05 | P1 | Cartografia da Etapa 5 com Top 5 espécies + Outras (`src/visualization/map_exporter.py`) | Implemented |
| SPEC-06 | P1 | Testes unitários do classificador multicritério (`tests/unit/test_botanical_engine.py`) | Implemented |

---

## 7. Success Criteria

- [x] Cada cova viável no CSV/GPKG final possui `qtd_especies_aptas > 0` e lista formatada de todas as espécies compatíveis.
- [x] Colunas `especie_opcao_1` até `especie_opcao_5` preenchidas com as melhores alternativas ranqueadas.
- [x] Prancha da Etapa 5 exibe as 5 espécies dominantes com cores distintas e claras na legenda.
- [x] Nenhuma espécie com espinhos ou frutos pesados perigosos é atribuída a calçadas comuns.
- [x] 100% dos testes da suíte passam sem regressões.
