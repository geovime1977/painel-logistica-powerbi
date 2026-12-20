# painel-logistica-powerbi

- Stack: Python (pandas, openpyxl) para preparar dados; Power BI Desktop (Windows) para o painel.
- Rodar: `.venv/bin/python preparar_dados.py [--baixar]`
- Sem app em localhost, sem .env.
- Objetivo: portfólio de Power BI para estágio em dados e base para o mestrado em transportes (PET/COPPE).
- Agrupamento de mercadorias em `GRUPOS` (regex) dentro de `preparar_dados.py`.
- PBIP: `.venv/bin/python gerar_pbip.py [--pasta-windows ...]` gera `powerbi/` (TMDL + report.json com 4 páginas vazias). Ainda não aberto num Power BI real: o primeiro teste é no Windows do usuário.
- Offline: `.venv/bin/python powerbi_offline.py [tudo|dados|confere|pbip|web|painel|consulta|pergunta]` — `web` gera os scripts M/TMDL/DAX para refazer o modelo no app.powerbi.com; `painel` gera HTML offline; `consulta` responde números sem IA; `pergunta` usa Ollama (pode errar número).
- No powerbi.com (conta UNESA, Meu workspace): modelo "Carga Ferroviaria ANTT" + relatório "Painel Logistica Ferroviaria" com 4 páginas (20/12/2026).
