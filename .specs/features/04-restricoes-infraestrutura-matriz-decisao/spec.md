# Feature Specification: Plotagem Completa de Restrições e Infraestrutura na Matriz de Decisão (Etapa 4)

**Branch:** `feat/plotar-restricoes-infraestrutura-matriz-decisao`  
**Referência:** `src/decision_matrix/`, `src/visualization/`, `main.py`  
**Status:** Completed  

---

## 1. Problem Statement

Atualmente, na Etapa 4 (Matriz de Decisão e Restrições Físicas), o mapa cartográfico gerado renderiza apenas os pontos dos centroides avaliados (com nota de métrica espacial ME_p). As feições físicas da infraestrutura cinza urbana (postes, fiação aérea de baixa e média tensão, redes subterrâneas de água, esgoto e gás, além de bueiros) e seus respectivos polígonos de buffer de exclusão rígida ($C_i = 0$) não são exibidos na prancha cartográfica.

Isso impossibilita a compreensão visual das causas reais de inaptidão de cada cova (por que um ponto recebeu ME_p = 0), prejudicando a auditabilidade técnica, a validação de conflitos espaciais e a clareza do produto para órgãos municipais e publicação científica. Além disso, a rede de gás subterrâneo (`Linhares - Subterraneo Gas.gpkg`), presente em áreas como Linhares e Vitória, não está formalmente integrada ao pipeline com buffer de exclusão próprio.

---

## 2. Goals

- [ ] Integrar a camada de **Gás Subterrâneo** (`gas_gpkg`, `KEYWORDS_GAS`, buffer `BUFFER_GAS_M=3.0`) no pipeline, adicionando o operador binário $C_{\text{gas}}$.
- [ ] Plotar simultaneamente todas as feições físicas de infraestrutura (linhas e pontos) e seus respectivos buffers de exclusão rígida translúcidos no mapa da Etapa 4.
- [ ] Definir e padronizar paleta de cores fixas e determinísticas para todas as camadas de infraestrutura cinza.
- [ ] Configurar legenda cartográfica agrupada em blocos temáticos (*Rede Aérea*, *Rede Subterrânea*, *Aptidão de Covas*), omitindo camadas ausentes na localidade.
- [ ] Persistir no arquivo `matriz_decisao_<local>.gpkg` as camadas físicas unificadas (`infraestrutura_linhas`, `infraestrutura_pontos`) e as camadas poligonais de buffers (`buffer_poste`, `buffer_fiacao`, `buffer_tubulacao`, `buffer_gas`, `buffer_bueiro`).
- [ ] Garantir resiliência completa para camadas ausentes (gás, bueiro, água ou esgoto) com logs informativos e sem interrupção do pipeline.

---

## 3. Out of Scope

| Item | Motivo |
|---|---|
| Modelagem tridimensional BIM/3D dos dutos subterrâneos | A base de dados disponível é vetorial 2D (plano cartesiano); buffers euclidianos 2D representam a projeção em planta. |
| Alteração na fórmula da Métrica Espacial (ME_p) da Etapa 3 | A Etapa 3 calcula distâncias euclidianas e pesos; os buffers de colisão binária $C_i$ pertencem estritamente à Etapa 4. |

---

## 4. Assumptions & Open Questions

| Decisão / Premissa | Padrão Adotado | Racional | Confirmado? |
|---|---|---|---|
| Raio do buffer de Gás Subterrâneo | $3,0\text{ m}$ (`ARBO_BUFFER_GAS=3.0`) | Gás é infraestrutura de alta sensibilidade e risco de explosão/rompimento mecânico por raízes. | Sim (definido pelo usuário) |
| Estilo visual das feições físicas vs. buffers | Linhas/pontos finos ($lw=0.8$) + Buffers translúcidos ($\alpha=0.25$) na mesma cor | Garante distinção entre o elemento físico e sua zona de exclusão de segurança. | Sim (Opção A) |
| Paleta de cores da infraestrutura | Postes (`#333333`), BT (`#E65100`), MT (`#B71C1C`), Água (`#1976D2`), Esgoto (`#5D4037`), Gás (`#8E24AA`), Bueiro (`#0097A7`) | Cores canônicas da engenharia e SIG com alto contraste mútuo. | Sim (Opção A) |
| Cidades sem vetor de bueiros ou gás | Tratamento condicional com fallback gracioso | Insumos municipais são parciais; não deve quebrar a execução. | Sim (Opção A) |
| Centroides na prancha da Etapa 4 | Aptos (`#2E7D32`, verde) e Inaptos (`#D32F2F`, vermelho) | Exibe imediatamente os pontos aprovados e reprovados pela matriz. | Sim |

---

## 5. User Stories

### P1: Visualização Integrada de Restrições e Infraestrutura na Etapa 4 ⭐ MVP

**User Story**: Como planejador urbano ou pesquisador, quero visualizar no mapa da Etapa 4 a infraestrutura física (postes, fiação, água, esgoto, gás, bueiros) e seus respectivos raios de exclusão rígida para identificar visualmente onde e por que ocorrem os conflitos de plantio.

**Acceptance Criteria (EARS)**:
1. The system SHALL support the subterranean gas vector (`gas_gpkg`) with keywords `KEYWORDS_GAS` and exclusion radius `BUFFER_GAS_M=3.0`.
2. WHEN executing Step 4 (Decision Matrix), the system SHALL generate collision buffers for all available infrastructure layers (postes, fiacao, tubulacao, gas, bueiro).
3. The system SHALL render all available physical infrastructure layers (as thin lines/points) and their respective collision buffers (as translucent polygons with alpha 0.25) in the Step 4 map image.
4. The system SHALL render candidate centroids colored categorically by collision status (Apto/Verde vs. Inapto/Vermelho).
5. The system SHALL display a grouped, organized map legend showing only layers present in that municipality.
6. The system SHALL save layers `centroides_avaliados`, individual buffer polygons, and physical infrastructure features in `matriz_decisao_<local>.gpkg`.

---

## 6. Requirement Traceability

| Requirement ID | Story | Componente | Status |
|---|---|---|---|
| INFRA-01 | P1 | Suporte à camada de Gás (`src/config.py`, `.env.example`, `main.py`) | Completed |
| INFRA-02 | P1 | Geração e persistência de buffers no GPKG (`src/decision_matrix/buffers_exclusion.py`) | Completed |
| INFRA-03 | P1 | Paleta de cores e estilos cartográficos fixos (`src/visualization/map_styles.py`) | Completed |
| INFRA-04 | P1 | Renderização multicamada da infraestrutura e buffers (`src/visualization/map_exporter.py`) | Completed |
| INFRA-05 | P1 | Legenda cartográfica agrupada em blocos (`src/visualization/map_exporter.py`) | Completed |
| INFRA-06 | P1 | Fallback resiliente para camadas ausentes (`main.py`, `map_exporter.py`) | Completed |

---

## 7. Success Criteria

- [x] Prancha cartográfica da Etapa 4 gerada em PNG, PDF e SVG exibindo claramente linhas de rede, postes, buffers translúcidos e centroides aptos/inaptos.
- [x] Vetor de gás de Linhares incluído no processamento e plotado com buffer de 3,0 metros.
- [x] GeoPackage `matriz_decisao_<local>.gpkg` contém camadas de buffers e infraestrutura física além dos centroides.
- [x] 100% dos testes da suíte passam sem quebras de compatibilidade.
