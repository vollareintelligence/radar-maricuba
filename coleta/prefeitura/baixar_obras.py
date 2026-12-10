"""Baixa as planilhas de obras da Prefeitura, descobrindo os links nas páginas oficiais.

Os links têm hash e o nome do arquivo muda a cada publicação; o que se mantém é o texto do link.
Cada planilha vai para o cache com nome estável (obras_<tipo>.xlsx), que o processar_obras.py lê.
Se uma planilha falhar ou parecer errada, a anterior (em cache) continua valendo.
"""
import hashlib
import os
import re
import shutil
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = 'https://transparencia.marica.rj.gov.br/obras/'
UA = {'User-Agent': 'LupaMarica/1.0 (coleta publica; contato: https://lupamarica.com)'}
CACHE = 'dados/cache/prefeitura'

# (arquivo estável, página, termos que o texto do link precisa ter, nome antigo em cache)
ALVOS = [
    ('obras_paralisadas.xlsx', 'obras-paralisadas', ['paralisadas'], 'obras_paralisadas_10_10_2026.xlsx'),
    ('obras_diretas_andamento.xlsx', 'acompanhamento-de-obras-diretas', ['andamento'], 'obras_diretas_andamento_10_2026.xlsx'),
    ('obras_diretas_concluidas.xlsx', 'acompanhamento-de-obras-diretas', ['conclu'], 'obras_diretas_concluidas_10_2026.xlsx'),
    ('obras_indiretas_doib.xlsx', 'acompanhamento-de-obras-indiretas', [], 'obras_indiretas_doib_10_2026.xlsx'),
    ('obras_indiretas_dpj.xlsx', 'acompanhamento-de-obras-indiretas-parques-e-jardins', [], 'obras_indiretas_dpj_10_2026.xlsx'),
]


def achar_xls(slug, termos):
    url = f'{BASE}{slug}/links-e-arquivos'
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    for a in BeautifulSoup(r.text, 'html.parser').find_all('a', href=True):
        txt = a.get_text(' ', strip=True).lower()
        if re.search(r'\bxlsx?\b', txt) and all(t in txt for t in termos) and 'storage' in a['href']:
            return urljoin(url, a['href'])
    return None


def main() -> int:
    os.makedirs(CACHE, exist_ok=True)
    ok = 0
    vistos = {}
    for estavel, slug, termos, legado in ALVOS:
        destino = os.path.join(CACHE, estavel)
        if not os.path.exists(destino) and os.path.exists(os.path.join(CACHE, legado)):
            shutil.copy2(os.path.join(CACHE, legado), destino)   # primeira vez: aproveita o que já havia
        try:
            u = achar_xls(slug, termos)
            if not u:
                print(f'{estavel}: link não encontrado; mantendo o anterior.')
                continue
            if estavel == 'obras_indiretas_doib.xlsx' and 'dpj' in u.lower():
                print(f'{estavel}: ATENÇÃO, a página de obras indiretas aponta para um arquivo de DPJ ({u.rsplit("/", 1)[-1]}); '
                      'não vou usá-lo no lugar do DOIB. Mantendo o anterior.')
                continue
            r = requests.get(u, headers=UA, timeout=120)
            r.raise_for_status()
            if not r.content.startswith(b'PK') or len(r.content) < 20_000:
                print(f'{estavel}: arquivo inválido ({len(r.content)} bytes); mantendo o anterior.')
                continue
            h = hashlib.sha256(r.content).hexdigest()
            if h in vistos:
                print(f'{estavel}: idêntico a {vistos[h]}; descartado, mantendo o anterior.')
                continue
            vistos[h] = estavel
            with open(destino, 'wb') as f:
                f.write(r.content)
            print(f'{estavel}: baixado ({len(r.content)} bytes) de {u.rsplit("/", 1)[-1]}')
            ok += 1
        except Exception as e:
            print(f'{estavel}: falha ({e}); mantendo o anterior.')
    print(f'{ok}/{len(ALVOS)} planilhas atualizadas.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
