# Roteiro de montagem no Power BI

Power BI Desktop só roda no Windows. No Mac, use o computador Windows ou uma máquina virtual.

## 1. Importar

1. Página Inicial → Obter dados → Pasta de trabalho do Excel → `dados/tratados/painel_logistica.xlsx`.
2. Marque as quatro abas e clique em **Transformar dados**.
3. No Power Query, confira os tipos: `data` = Data, `tu` e `tku` = Número inteiro. Fechar e aplicar.

## 2. Modelo (estrela)

Em Exibição de modelo, crie as relações (todas muitos-para-um, filtro em direção única):

| De (fato_producao) | Para |
|---|---|
| `ferrovia` | `dim_ferrovia[ferrovia]` |
| `mercadoria_antt` | `dim_mercadoria[mercadoria_antt]` |
| `uf_origem` | `dim_uf[uf]` (ativa) |
| `uf_destino` | `dim_uf[uf]` (inativa, usada com USERELATIONSHIP) |

Crie a tabela de calendário (Modelagem → Nova tabela) e relacione `dCalendario[Data]` com `fato_producao[data]`. Marque como tabela de datas.

```DAX
dCalendario =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2019, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Ano", YEAR ( [Date] ),
    "Mes", MONTH ( [Date] ),
    "Mes Nome", FORMAT ( [Date], "mmm" ),
    "Ano-Mes", FORMAT ( [Date], "yyyy-mm" )
)
```

## 3. Medidas (crie numa tabela `_Medidas`)

```DAX
Toneladas = SUM ( fato_producao[tu] )
Toneladas (Mt) = [Toneladas] / 1e6
TKU (bi) = SUM ( fato_producao[tku] ) / 1e9
Distancia Media (km) = DIVIDE ( SUM ( fato_producao[tku] ), [Toneladas] )

Toneladas Ano Anterior =
CALCULATE ( [Toneladas], SAMEPERIODLASTYEAR ( dCalendario[Date] ) )

Variacao % AA = DIVIDE ( [Toneladas] - [Toneladas Ano Anterior], [Toneladas Ano Anterior] )

Participacao % =
DIVIDE ( [Toneladas], CALCULATE ( [Toneladas], ALLSELECTED ( fato_producao ) ) )

Toneladas Acum Ano = TOTALYTD ( [Toneladas], dCalendario[Date] )

Toneladas por UF Destino =
CALCULATE ( [Toneladas], USERELATIONSHIP ( fato_producao[uf_destino], dim_uf[uf] ) )
```

`Variacao % AA` em 2026 compara jan–out/2026 com jan–out/2025, porque o dado vai só até outubro.

## 4. Páginas

**Página 1 — Visão geral**
- Cartões: Toneladas (Mt), TKU (bi), Distância Média (km), Variação % AA.
- Gráfico de linhas: `Ano-Mes` × Toneladas (Mt).
- Barras empilhadas: `grupo_operador` → `nome_ferrovia` × Toneladas (Mt).
- Segmentações: Ano, grupo_mercadoria.

**Página 2 — Mercadorias**
- Mapa de árvore: `grupo_mercadoria` × Toneladas.
- Barras: top 10 `mercadoria_antt` (filtro Top N) × Toneladas.
- Matriz: `grupo_mercadoria` nas linhas, `Ano` nas colunas, Toneladas (Mt) com formatação condicional.

**Página 3 — Corredores**
- Mapa coroplético ou de bolhas: `dim_uf[uf_mapa]` × Toneladas (origem) e outro com Toneladas por UF Destino.
- Tabela: top 15 `corredor_uf` × Toneladas, Distância Média e Participação %.
- Gráfico de rosca: `fluxo_interestadual`.

**Página 4 — Sazonalidade do agro**
- Filtro de página: `grupo_mercadoria` = Grãos e farelos e Açúcar.
- Linhas: `Mes Nome` (ordenar por `Mes`) × Toneladas, legenda = Ano.
- Barras: `nome_ferrovia` × Toneladas.

## 5. Conferência

Antes de publicar, compare os cartões com `dados/tratados/conferencia_anual.csv`. Exemplo: 2025 = 555,1 Mt, 408,2 bi TKU, 735 km de distância média. Se der diferente, há relação errada ou filtro esquecido.

## 6. Publicar

1. Exporte cada página como imagem (Arquivo → Exportar → PDF, depois capture as páginas) e salve em `prints/`.
2. Salve o `.pbix` em `powerbi/painel-logistica.pbix`.
3. Coloque os prints no README e faça commit.
