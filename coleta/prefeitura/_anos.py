"""Exercícios que os coletores da Prefeitura buscam.

O site compara 2025 e 2026 (consolidar_*.py, build_dados.py e site/index.html). Por isso o exercício NÃO vira
sozinho em 1º de janeiro: sem esta trava os coletores buscariam 2027 e 2026, e 2025 sumiria das somas.
Em janeiro/2027 a coleta segue atualizando o fechamento de 2026. Para incluir 2027, adaptar antes os
consolidadores e a página, e só então subir EXERCICIO.
"""
import datetime as _dt

EXERCICIO = 2026
_hoje = _dt.date.today()
ANO_ATUAL = min(_hoje.year, EXERCICIO)
MES_ATUAL = _hoje.month if _hoje.year == ANO_ATUAL else 12
ANOS = [str(ANO_ATUAL), str(ANO_ATUAL - 1)]
