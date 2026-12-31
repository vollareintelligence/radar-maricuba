# Lupa Maricá

Site de acompanhamento da Câmara e da Prefeitura de Maricá, feito só com dados públicos oficiais.
Mostra fatos com a fonte ao lado de cada número. Não faz acusação; a mesma régua vale para todos.

## Como funciona
- `dados/brutos/`: coletas das fontes oficiais (SICAM da Câmara e portal da Prefeitura).
- `coleta/consolidar*.py`: transformam os brutos em `dados/consolidado/`.
- `coleta/build_dados.py`: gera `site/dados.js`.
- `coleta/qualidade.py`: porta de qualidade; se falhar, o site não é publicado.
- `site/`: o site estático (publicado pelo GitHub Pages).
- `coleta/build_dist.py`: gera `dist/radar-maricuba.html`, arquivo único para compartilhar.

## Atualizar os dados

**Automático, no GitHub** (`.github/workflows/coleta-oficial.yml`, 05:17 e 14:17 de Brasília): coleta Câmara e Prefeitura,
recusa CSV que encolheu, consolida, passa pela porta de qualidade, grava e publica. Se algo falhar, mantém o dado anterior
e abre a Issue "Coleta oficial com falha". Para rodar na hora: Actions → Coleta oficial → Run workflow.

O robô de notícias (`atualizar-portal.yml`, 2x ao dia) atualiza notícias e checa as fontes.

**Reserva, no PC:** `coleta/rodar_agendado.ps1` faz a mesma coleta. Manual:
```
py -m venv .venv && .venv\Scripts\pip install pandas beautifulsoup4 requests openpyxl     # só na primeira vez
set PYTHONUTF8=1
.venv\Scripts\python coleta\atualizar_camara.py
.venv\Scripts\python coleta\atualizar_prefeitura.py
```

**Ano:** a Prefeitura está travada em 2025 e 2026 (`coleta/prefeitura/_anos.py`). Para incluir 2027, adaptar antes os
consolidadores e a página. A Câmara vira o ano sozinha.

## Antes de divulgar
- Preencher `contatoErros` em `coleta/build_dados.py` (canal para reportar erros).
- Conferir os termos de uso do SICAM e da Prefeitura para publicação.
- Mapa: fundo do OpenStreetMap exige o crédito que já aparece no canto do mapa.
