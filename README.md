# painel-logistica-powerbi

Painel em Power BI da movimentação de carga nas ferrovias federais concedidas (2019 a out/2026), com dados abertos da ANTT (SIADE, Produção Origem-Destino).


## Painel (Power BI Service)

Dados ANTT 2019–2026 (out). Modelo estrela com 9 medidas DAX; 2025 conferido contra os CSV: 555,1 Mt, 408,2 bi TKU, 735 km, +2,4% sobre 2024.

| Visão geral | Mercadorias |
|---|---|
| ![Visão geral](prints/1-visao-geral.png) | ![Mercadorias](prints/2-mercadorias.png) |
| **Corredores** | **Sazonalidade do agro** |
| ![Corredores](prints/3-corredores.png) | ![Sazonalidade do agro](prints/4-sazonalidade-agro.png) |

## O que tem aqui
- `preparar_dados.py` — baixa os CSV da ANTT e gera um modelo estrela em `dados/tratados/` (CSV UTF-8 e `painel_logistica.xlsx`).
- `gerar_pbip.py` — gera no Mac o projeto Power BI (`powerbi/painel-logistica.pbip`) com modelo e medidas DAX, para abrir no Windows.
- `ROTEIRO-POWERBI.md` — passo a passo do modelo, medidas DAX e páginas do painel.
- `dados/tratados/conferencia_anual.csv` — totais por ano para conferir o painel.

## Exemplos de Uso
```bash
uv venv && uv pip install -r requirements.txt
.venv/bin/python preparar_dados.py            # usa os brutos já baixados
.venv/bin/python preparar_dados.py --baixar   # baixa de novo da ANTT
.venv/bin/python gerar_pbip.py                # projeto Power BI em powerbi/
```

Saída real (Mt = milhões de toneladas úteis):

| Ano | Mt | TKU (bi) | Distância média (km) |
|---|---|---|---|
| 2019 | 494,9 | 366,7 | 741 |
| 2025 | 555,1 | 408,2 | 735 |
| 2026 (jan–out) | 447,5 | 333,7 | 746 |

Minério de ferro responde por cerca de 70% das toneladas; grãos e farelos vêm em segundo.

Fonte: ANTT — dados.antt.gov.br, conjunto "Sistema de Acompanhamento do Desempenho Operacional das Concessionárias (SIADE)".

## Sem internet

```bash
.venv/bin/python powerbi_offline.py tudo --abrir        # trata dados, confere, gera PBIP, scripts web e painel HTML
.venv/bin/python powerbi_offline.py consulta --por corredor --ano 2025
.venv/bin/python powerbi_offline.py pergunta "Por que o agro pesa no 2º semestre?"   # Ollama local
```
