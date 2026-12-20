# painel-logistica-powerbi

- Stack: Python (pandas, openpyxl) para preparar dados; Power BI Desktop (Windows) para o painel.
- Rodar: `.venv/bin/python preparar_dados.py [--baixar]`
- Sem app em localhost, sem .env.
- Objetivo: portfólio de Power BI para estágio em dados e base para o mestrado em transportes (PET/COPPE).
- Agrupamento de mercadorias em `GRUPOS` (regex) dentro de `preparar_dados.py`.
- PBIP: `.venv/bin/python gerar_pbip.py [--pasta-windows ...]` gera `powerbi/` (TMDL + report.json com 4 páginas vazias). Ainda não aberto num Power BI real: o primeiro teste é no Windows do usuário.
