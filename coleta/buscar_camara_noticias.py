"""Coleta as notícias do site oficial da Câmara Municipal de Maricá (marica.rj.leg.br).

Roda NO PC (o site da Câmara não é alcançável do sandbox). O site não tem RSS nem
sitemap: a página inicial mostra só as ~16 notícias mais recentes. Por isso o
script ACUMULA: cada rodada soma o que é novo ao arquivo, e nada some depois.

Saída: dados/consolidado/noticias_camara.json (mesmo formato de noticias.json)
Regras iguais às da busca no Google News: só entra notícia com data e com tema
(palavra de uma promessa no título). Quem publica é a curadoria (curadoria.py auto).
Se a página mudar de formato (nenhuma notícia lida), falha sem gravar.
"""
import hashlib
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buscar_noticias import CONSULTAS, normalizar  # mesmas promessas e palavras-chave

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / 'dados' / 'consolidado' / 'noticias_camara.json'
HOME = 'https://marica.rj.leg.br/'
DOMINIO = 'https://marica.rj.leg.br'
VEICULO = 'Câmara Municipal de Maricá'
USER_AGENT = 'Mozilla/5.0 (compatible; LupaMarica/1.0; +https://lupamarica.com/)'
TIMEOUT = 30


def baixar(url):
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode('utf-8', 'ignore')


def limpar(txt):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', txt))).strip()


def ler_home(pagina):
    """Cada cartão: <h5>título</h5> <small>dd/mm/aaaa</small> ... <a href=".../noticia/slug">."""
    itens, vistos = [], set()
    for m in re.finditer(r'href="(https://marica\.rj\.leg\.br/noticia/[^"#?]+)"', pagina):
        link = m.group(1)
        if link in vistos:
            continue
        vistos.add(link)
        antes = pagina[max(0, m.start() - 2500):m.start()]  # o cartão vem antes do link "LEIA MAIS"
        h5 = re.findall(r'<h5[^>]*>(.*?)</h5>', antes, re.S)
        dt = re.findall(r'<small>\s*(\d{2}/\d{2}/\d{4})\s*</small>', antes)
        if not (h5 and dt):
            continue  # sem título ou sem data, não entra
        try:
            data = datetime.strptime(dt[-1], '%d/%m/%Y').strftime('%Y-%m-%d')
        except ValueError:
            continue
        itens.append({'titulo': limpar(h5[-1]), 'link': link, 'data': data})
    return itens


def temas_do_titulo(titulo):
    t = normalizar(titulo)
    return [tema for tema, _q, palavras in CONSULTAS if any(re.search(p, t) for p in palavras)]


def id_noticia(titulo):
    return hashlib.sha1(normalizar(titulo).encode('utf-8')).hexdigest()[:10]


def main():
    lidos = ler_home(baixar(HOME))
    if not lidos:
        print('ERRO: nenhuma notícia lida na página inicial da Câmara (formato mudou?). Nada foi gravado.', file=sys.stderr)
        sys.exit(1)
    atual = {i['id']: i for i in json.loads(SAIDA.read_text(encoding='utf-8'))['itens']} if SAIDA.exists() else {}
    novos = 0
    for it in lidos:
        temas = temas_do_titulo(it['titulo'])
        if not temas:
            continue
        i = id_noticia(it['titulo'])
        if i in atual:
            continue
        atual[i] = {'id': i, 'titulo': it['titulo'], 'link': it['link'], 'linkOriginal': it['link'], 'data': it['data'],
                    'veiculo': VEICULO, 'dominioVeiculo': DOMINIO, 'temas': temas}
        novos += 1
    itens = sorted(atual.values(), key=lambda x: x['data'], reverse=True)
    if novos or not SAIDA.exists():  # sem novidade, não mexe no arquivo (evita commit à toa)
        SAIDA.write_text(json.dumps({
            'coletadoEm': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'fonte': 'marica.rj.leg.br (site oficial da Câmara)',
            'total': len(itens), 'itens': itens}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'CAMARA-NOTICIAS: {len(lidos)} lidas na home; {novos} novas com tema; {len(itens)} no arquivo')


if __name__ == '__main__':
    main()
