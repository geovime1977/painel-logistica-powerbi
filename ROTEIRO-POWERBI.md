# Roteiro de montagem no Power BI

Power BI Desktop só roda no Windows. Por isso o modelo é gerado no Mac e o Windows é ligado uma vez só.

## Caminho rápido (PBIP gerado no Mac)

1. No Mac: `.venv/bin/python gerar_pbip.py` (ou `offline receita painel_logistica_pbip`). Cria `powerbi/painel-logistica.pbip` com tabelas, relações, calendário e as 9 medidas.
2. Leve a pasta inteira do projeto para o Windows (GitHub ou OneDrive) em `C:\painel-logistica-powerbi`. Se ficar em outro lugar, rode no Mac `gerar_pbip.py --pasta-windows "D:\outra\pasta\dados\tratados"` antes de levar, ou troque no Windows em Transformar dados → Editar parâmetros → PastaDados.
3. No Windows: Arquivo → Opções → Recursos de visualização → marque "Salvar arquivos de projeto do Power BI (.pbip)" (só na primeira vez). Abra `painel-logistica.pbip` e clique em **Atualizar**.
4. Monte os gráficos das 4 páginas (seção 4 abaixo), confira (seção 5), salve, exporte os prints e **Publicar** no seu workspace do powerbi.com. Desligue o Windows.
5. Ajustes depois: pelo navegador em app.powerbi.com, no relatório publicado → Editar.

Se o Power BI recusar abrir o projeto, copie a mensagem de erro e mande para o Claude: o gerador é corrigido no Mac.
As seções 1 a 3 abaixo são o caminho manual, caso prefira montar o modelo do zero (ou pelo navegador, subindo o `painel_logistica.xlsx`).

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
CALCULATE (
    [Toneladas],
    SAMEPERIODLASTYEAR (
        FILTER ( VALUES ( dCalendario[Date] ),
            dCalendario[Date] <= EOMONTH ( CALCULATE ( MAX ( fato_producao[data] ), ALL ( fato_producao ) ), 0 ) )
    )
)

Variacao % AA = DIVIDE ( [Toneladas] - [Toneladas Ano Anterior], [Toneladas Ano Anterior] )

Participacao % =
DIVIDE ( [Toneladas], CALCULATE ( [Toneladas], ALLSELECTED ( fato_producao ) ) )

Toneladas Acum Ano = TOTALYTD ( [Toneladas], dCalendario[Date] )

Toneladas por UF Destino =
CALCULATE ( [Toneladas], USERELATIONSHIP ( fato_producao[uf_destino], dim_uf[uf] ) )
```

`Variacao % AA` em 2026 compara jan–out/2026 com jan–out/2025: o filtro corta o ano anterior no último mês com dado (sem ele, 2026 aparecia com -19%).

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
