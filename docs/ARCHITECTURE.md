# 📐 Arquitetura do Sistema e Fundamentação Matemática (`ARCHITECTURE.md`)

Este documento apresenta a especificação técnica formal, as equações matematicamente rigorosas e os algoritmos espaciais que compõem o **arbo-process**.

---

## 🏗️ 1. Visão Geral da Arquitetura do Pipeline

```text
[Imagens CBERS-4A / NDVI] ────────┐
                                  ├──► [Etapa 2: candidate_mask.py] ──► [DBSCAN 20m] ──► [Covas Vagas]
[Vetores de Calçada / GPKG] ──────┤                                                         │
                                  └─► [width_analysis] (Largura L_c)                        │
                                                                                            ▼
[Vetores de Infraestrutura Cinza] ───────────────────────────────────────────────────► [Etapa 3: ME_p]
(Postes, Fiação, Tubulações)                                                                │
                                                                                            ▼
[Matriz de Decisão & Buffers 2D/3D] ─────────────────────────────────────────────────► [Etapa 4: Exclusion]
                                                                                            │
                                                                                            ▼
[Base de Silvicultura 89 Espécies Nativas ES] ────────────────────────────────────────► [Etapa 5: Botanical Engine]
                                                                                            │
                                                                                            ▼
                                                                                   [Espécie Ideal & Artefatos]
```

---

## 🔬 2. Equações e Algoritmos Espaciais por Etapa

### 🔹 Etapa 1: Ingestão Cartográfica e Projeção
- **Referencial Geodésico:** SIRGAS 2000 / UTM Zone 24S (**EPSG:31984**).
- **Sanitização Topológica:** Aplicação de `shapely.validation.make_valid()` para corrigir auto-interseções e polígonos inválidos.

---

### 🔹 Etapa 2.1: Análise Automatizada da Largura Local de Calçadas (`width_analysis`)
A largura da calçada ($L_c$) é medida continuamente ao longo de toda a extensão vetorial do bairro através de 4 subetapas:
1. **Leitura Completa (`geometry.py`)**: Ingestão de todas as 17+ feições individuais de calçada sem truncamento de bordas.
2. **Voronoi Medial Axis Skeleton (`skeleton.py`)**: Extração do eixo central da calçada e simplificação topológica para remoção de espículas secundárias (`EXTRA_SIMPLIFY_TOLERANCE = 0.05`).
3. **Amostragem Transversal (`sampling.py`)**: Definição de pontos ao longo do eixo central a cada $2{,}0$ metros (`SAMPLE_DISTANCE`) e projeção de seções normais perpendiculares à tangente local.
4. **Interseção Transversal (`measurement.py`)**: Cálculo da distância euclidiana exata entre as bordas internas e externas da calçada intersectadas pela seção transversal ($L_c$).

---

### 🔹 Etapa 2.2: Processamento de NDVI e Centroides Candidatos (`candidate_mask.py`)
- **Sensoriamento Remoto:** Utilização das imagens fundidas do satélite CBERS-4A (resolução espacial de $2.0$m).
- **Corte de Vegetação Existente:**
  $$ \text{Pixel Vago} \iff NDVI < 0{,}3 \quad \land \quad \text{Localizado sobre Polígono de Calçada} $$
- **Associação de Atributos:** Cada centroide candidato recebe a largura local exata da calçada $L_c$ via busca espacial de vizinho mais próximo (`cKDTree`).

---

### 🔹 Etapa 2.3: Agrupamento DBSCAN e Supressão de Vizinhança (`spatial_clustering.py`)
Para evitar a superpopulação e manter o espaçamento mínimo estrito entre covas ao longo do alinhamento continuo da calçada:
1. **DBSCAN (`sklearn.cluster.DBSCAN`)**: Agrupa os pixels vagos candidatos com distância espacial $\epsilon = 20.0$m (`DBSCAN_RADIUS_M`) e `min_samples = 1`.
2. **Consolidação de Representante Único**: Para cada cluster espacial identificado, seleciona o centroide geometricamente mais representativo (mais próximo do centro geométrico do grupo ou com maior $L_c$), descartando os pontos candidatos redundantes.

---

### 🔹 Etapa 2.4 Extra: Mapa Diagnóstico de Prioridade Arbórea (`priority_heatmap.py`)
Módulo complementar (não-bloqueante) para identificação de áreas urbanas com déficit vegetal severo ( proxy de ilha de calor):
1. **Índice de Exposição Urbana ($EI$)**:
   $$ EI = 1.0 - NDVI $$
2. **Estatística Focal de Vizinhança (`scipy.ndimage.uniform_filter`)**:
   $$ EI_{mean} = \text{FocalMean}(EI, \text{janela}=15 \times 15) $$
   $$ EI_{std} = \text{FocalStd}(EI, \text{janela}=15 \times 15) $$
3. **Índice de Prioridade ($PI$) e Normalização Estrita**:
   $$ PI_{raw} = EI_{mean} + EI_{std} $$
   $$ PI = \frac{PI_{raw} - \min(PI_{raw})}{\max(PI_{raw}) - \min(PI_{raw})} \in [0.0, 1.0] $$

---

### 🔹 Etapa 3: Cálculo da Métrica Espacial ($ME_p$)
A Métrica Espacial ($ME_p \in [0, 100]$) quantifica a aptidão física de cada cova candidata com base em 3 variáveis contínuas e nos operadores de colisão rígida:

$$ ME_p = \left( w_1 \cdot Norm(L_c) + w_2 \cdot Norm(D_p) + w_3 \cdot Norm(D_{re}) \right) \times \prod_{i=1}^{n} C_i \times 100 $$

Onde:
- $Norm(X)$: Normalização linear no intervalo $[0.0, 1.0]$:
  $$ Norm(X) = \begin{cases} 0.0, & \text{se } X \le X_{min} \\ \frac{X - X_{min}}{X_{ideal} - X_{min}}, & \text{se } X_{min} < X < X_{ideal} \\ 1.0, & \text{se } X \ge X_{ideal} \end{cases} $$
- **Pesos Globais Padrão:** $w_1 = 0{,}40$ (Largura $L_c$), $w_2 = 0{,}30$ (Poste $D_p$), $w_3 = 0{,}30$ (Fiação $D_{re}$), satisfazendo $w_1 + w_2 + w_3 = 1{,}0$.
- **Limiares de Normalização:**
  - Largura da Calçada ($L_c$): $L_{min} = 1.5$m, $L_{ideal} = 2.5$m.
  - Distância ao Poste ($D_p$): $D_{p,min} = 1.5$m, $D_{p,ideal} = 5.0$m.
  - Distância à Fiação ($D_{re}$): $D_{re,min} = 1.5$m, $D_{re,ideal} = 3.0$m.
- $C_i$: Variável binária de colisão. Se qualquer colisão física ocorrer com o raio de exclusão, $C_i = 0$ e $ME_p = 0$.

---

### 🔹 Etapa 4: Matriz de Decisão e Buffers de Exclusão Rígida (`buffers_exclusion.py`)
Gera polígonos de amortecimento (buffers) em torno da infraestrutura cinza utilizando `gpd.sjoin()` de alta velocidade:
- **Buffer de Postes:** Raio rígido de $1.5$m (`BUFFER_POSTE_M`).
- **Buffer de Fiação Aérea:** Faixa de exclusão de $1.5$m (`BUFFER_FIACAO_M`).
- **Buffer de Tubulações Subterrâneas:** Faixa de exclusão de $1.0$m (`BUFFER_TUBULACAO_M`).
- **Buffer de Bueiros / Drenagem:** Raio de exclusão de $5.0$m (`BUFFER_BUEIRO_M`) para espécies caducifólias.

Se o centroide da cova intersectar qualquer buffer rígido, ele é classificado como **Inapto ($ME_p = 0$)**.

---

### 🔹 Etapa 5: Motor de Regras Botânicas (`botanical_engine.py`)
Para cada cova viável ($ME_p > 0$), o motor cruza os atributos físicos da calçada com o banco de 89 espécies nativas do ES (*Espécies Arbóreas Brasileiras*), aplicando as 5 Regras Botânicas:

1. **Regra de Acessibilidade:** $L_c < 1.5\text{m} \implies \text{Inapto}$ (Garantia do fluxo de pedestres).
2. **Regra de Porte vs. Fiação Aérea:** Presença de fiação ativa $\implies$ Porte máximo da espécie $\le 5.0$ metros.
3. **Regra do Sistema Radicular vs. Tubulações Subterrâneas:** Distância de tubulações $< 2.0\text{m} \implies$ Exige raiz pivotante/profunda e exclui espécies com raízes superficiais agressivas.
4. **Regra de Conforto e Segurança Urbana:** Exclui espécies com toxicidade registrada ou frutos pesados em zonas urbanas de alto fluxo.
5. **Regra de Drenagem Pluvial:** Distância de bueiros $< 5.0\text{m} \implies$ Evita espécies caducifólias de grande descarte foliar sazonal.

A espécie elegível com maior índice de adequação ecológico-silvicultural é selecionada e atribuída à cova.

---

## 🧪 3. Suíte de Testes Automatizados
O projeto conta com suíte de testes unitários e de integração contínua cobrindo todas as etapas do pipeline (137 testes aprovados).
