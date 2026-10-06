# Feature Design: Plotagem Completa de Restrições e Infraestrutura na Matriz de Decisão (Etapa 4)

**Feature:** `04-restricoes-infraestrutura-matriz-decisao`  
**Spec:** `spec.md`  

---

## 1. Visão Geral da Arquitetura

```mermaid
graph TD
    subgraph Insumos de Infraestrutura Cinza
        POSTES["Postes (postes_real.gpkg)"]
        FIACAO_BT["Fiação Baixa Tensão (baixa_tensao.gpkg)"]
        FIACAO_MT["Fiação Média Tensão (media_tensao.gpkg)"]
        AGUA["Rede de Água (agua_real.gpkg)"]
        ESGOTO["Rede de Esgoto (esgoto_real.gpkg)"]
        GAS["Rede de Gás (Subterraneo Gas.gpkg)"]
        BUEIRO["Bueiros (bueiro_real.gpkg / None)"]
    end

    subgraph Matriz de Decisão Espacial (src/decision_matrix/)
        BUF_POSTE["Buffer Poste (1.5m)"]
        BUF_FIACAO["Buffer Fiação (1.5m)"]
        BUF_TUBO["Buffer Tubulação Água/Esgoto (1.0m)"]
        BUF_GAS["Buffer Gás (3.0m)"]
        BUF_BUEIRO["Buffer Bueiro (5.0m)"]

        POSTES --> BUF_POSTE
        FIACAO_BT & FIACAO_MT --> BUF_FIACAO
        AGUA & ESGOTO --> BUF_TUBO
        GAS --> BUF_GAS
        BUEIRO --> BUF_BUEIRO

        EVAL["apply_decision_matrix_exclusions()<br/>Operadores C_i: poste, fiacao, tubo, gas, bueiro"]
        BUF_POSTE & BUF_FIACAO & BUF_TUBO & BUF_GAS & BUF_BUEIRO --> EVAL
    end

    subgraph Persistência e Artefatos (GPKG)
        GPKG["matriz_decisao_<local>.gpkg<br/>- centroides_avaliados<br/>- buffer_poste, buffer_fiacao, etc.<br/>- infraestrutura_linhas<br/>- infraestrutura_pontos"]
        EVAL --> GPKG
    end

    subgraph Renderizador Cartográfico da Etapa 4 (src/visualization/)
        RENDER["plotar_matriz_decisao_com_restricoes()<br/>Orquestração de Z-Order e Alpha"]
        LEGENDA["Legenda Temática Agrupada<br/>(Rede Aérea, Rede Subterrânea, Covas)"]
        A4_MAP["Prancha A4 (PNG / PDF / SVG)<br/>Etapa 4: Matriz de Decisão e Restrições"]
        
        GPKG --> RENDER
        RENDER --> LEGENDA --> A4_MAP
    end
```

---

## 2. Paleta de Cores e Estilos Cartográficos Fixos

Para garantir total reproducibilidade e ausência de variação estética entre execuções, as cores e estilos de cada camada serão fixados em `src/visualization/map_styles.py`:

| Camada | Tipo Geométrico | Cor Fixa (Hex) | Linewidth / Marker | Alpha Buffer | Z-Order |
|---|---|---|---|---|---|
| **Limite do Bairro** | Polígono | `#444444` | `lw=1.2` (tracejado) | — | 2 |
| **Calçadas** | Polígono | `#E0E0E0` (cinza) | `lw=0.5`, borda cinza | — | 3 |
| **Buffer Gás** | Polígono | `#8E24AA` (magenta) | borda `lw=0.6` | 0.25 | 4 |
| **Buffer Água / Esgoto** | Polígono | `#1976D2` / `#5D4037` | borda `lw=0.6` | 0.25 | 4 |
| **Buffer Fiação BT / MT** | Polígono | `#E65100` / `#B71C1C` | borda `lw=0.6` | 0.25 | 4 |
| **Buffer Poste** | Polígono | `#333333` | borda `lw=0.6` | 0.25 | 4 |
| **Rede de Gás (Físico)** | Linha | `#8E24AA` | `lw=0.9`, contínuo | 1.0 | 5 |
| **Rede de Esgoto (Físico)** | Linha | `#5D4037` | `lw=0.8`, contínuo | 1.0 | 5 |
| **Rede de Água (Físico)** | Linha | `#1976D2` | `lw=0.8`, contínuo | 1.0 | 5 |
| **Fiação Baixa Tensão (BT)** | Linha | `#E65100` | `lw=0.8`, contínuo | 1.0 | 6 |
| **Fiação Média Tensão (MT)** | Linha | `#B71C1C` | `lw=1.0`, contínuo | 1.0 | 6 |
| **Bueiros (Físico)** | Ponto | `#0097A7` | `size=15`, quadrado | 1.0 | 7 |
| **Postes (Físico)** | Ponto | `#212121` | `size=12`, círculo preto | 1.0 | 7 |
| **Centroides Inaptos (ME_p=0)** | Ponto | `#D32F2F` (vermelho) | `size=16`, `x` ou círculo | 0.9 | 8 |
| **Centroides Aptos (ME_p>0)** | Ponto | `#2E7D32` (verde) | `size=18`, círculo | 0.95 | 9 |

---

## 3. Estrutura do GeoPackage `matriz_decisao_<local>.gpkg`

O arquivo GeoPackage gerado na pasta `03_Matriz_Decisao` conterá as seguintes camadas para permitir abertura e auditoria completa no QGIS:

1. `centroides_avaliados`: Pontos dos centroides com atributos:
   - `id`, `largura_calcada_m`, `d_p`, `d_re`, `me_p_bruto`, `colisao_poste`, `colisao_fiacao`, `colisao_tubulacao`, `colisao_gas`, `colisao_bueiro`, `me_p` (nota final, 0 se qualquer colisão ocorrer).
2. `buffer_poste`: Polígonos de exclusão de postes ($r = 1.5\text{m}$).
3. `buffer_fiacao`: Polígonos de exclusão de fiação aérea ($r = 1.5\text{m}$).
4. `buffer_tubulacao`: Polígonos de exclusão de água e esgoto ($r = 1.0\text{m}$).
5. `buffer_gas`: Polígonos de exclusão de gás subterrâneo ($r = 3.0\text{m}$, quando presente).
6. `buffer_bueiro`: Polígonos de exclusão de bueiros ($r = 5.0\text{m}$, quando presente).
7. `infraestrutura_linhas`: Feições lineares físicas unificadas com atributo `tipo_rede` (BT, MT, Água, Esgoto, Gás).
8. `infraestrutura_pontos`: Feições pontuais físicas unificadas com atributo `tipo_elemento` (Poste, Bueiro).

---

## 4. Legenda Cartográfica da Etapa 4

A legenda será montada em blocos temáticos:
* **Rede Aérea:**
  - `Postes de Energia (Ponto)`
  - `Buffer de Postes (1.5m)`
  - `Fiação Baixa Tensão (BT)`
  - `Fiação Média Tensão (MT)`
  - `Buffer de Fiação Aérea (1.5m)`
* **Rede Subterrânea e Drenagem:**
  - `Rede de Água (Linha)`
  - `Rede de Esgoto (Linha)`
  - `Buffer de Água/Esgoto (1.0m)`
  - `Rede de Gás Subterrâneo (Linha)` *(se presente)*
  - `Buffer de Gás Subterrâneo (3.0m)` *(se presente)*
  - `Bueiros / Drenagem` *(se presente)*
* **Aptidão para Plantio:**
  - `Centroides Aptos (ME_p > 0)` (Verde)
  - `Centroides Inaptos / Restritos (ME_p = 0)` (Vermelho)
* **Contexto Territorial:**
  - `Calçadas Urbanas`
  - `Limite do Bairro`

---

## 5. Resiliência e Fallbacks
- Se qualquer camada de infraestrutura for `None` ou vazia (ex: gás em São Mateus, bueiro em Linhares):
  - A camada física e seu buffer são ignorados no loop sem disparar erro.
  - A coluna de colisão correspondente no centroide recebe valor 1 (sem colisão).
  - A legenda omite automaticamente a linha daquele elemento.
