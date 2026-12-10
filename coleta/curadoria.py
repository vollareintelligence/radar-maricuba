"""Curadoria das notícias: o robô só PROPÕE (noticias.json); o site só mostra o que foi APROVADO.

Uso:
  python3 coleta/curadoria.py pendentes            lista candidatas ainda não decididas, por promessa
  python3 coleta/curadoria.py aprovar ID [ID ...]  grava na imprensa.json (vira "Na imprensa" no card)
  python3 coleta/curadoria.py descartar ID [ID ...] não mostra e não volta a propor
  python3 coleta/curadoria.py auto                 aprova sozinho só o que vem de fonte oficial (ver CONFIAVEIS)
  python3 coleta/curadoria.py remover ID [ID ...]  tira da imprensa.json (inclusive as automáticas) e não volta a propor

Arquivos: dados/consolidado/imprensa.json (aprovadas, com cópia dos dados da notícia)
          dados/consolidado/curadoria.json (ids descartados)
"""
import json
import re
import sys
from pathlib import Path

C = Path(__file__).resolve().parent.parent / 'dados' / 'consolidado'

# Publicação automática: SÓ o que o próprio órgão publicou. Imprensa privada continua dependendo de aprovação manual.
# Texto de órgão sobre si mesmo é a versão oficial dos fatos, não prova de que a promessa foi cumprida:
# por isso o site marca esses itens como "fonte oficial, publicação automática".
CONFIAVEIS = {
    'marica.rj.gov.br': 'Prefeitura de Maricá',
    'cmmarica.eloweb.net': 'Câmara Municipal de Maricá',
    'marica.rj.leg.br': 'Câmara Municipal de Maricá',
}
MAX_AUTO_POR_RODADA = 5  # trava: mais que isso numa rodada é anomalia (mudança de feed?) e fica para revisão


def ler(nome, padrao):
    p = C / nome
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else padrao


def gravar(nome, obj):
    (C / nome).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8')


def host(url):
    return re.sub(r'^https?://(www\.)?', '', url or '').split('/')[0].lower()


def main():
    cmd, ids = (sys.argv[1] if len(sys.argv) > 1 else 'pendentes'), sys.argv[2:]
    # candidatas = Google News + site oficial da Câmara (coletado no PC por buscar_camara_noticias.py)
    cand = {i['id']: i for nome in ('noticias.json', 'noticias_camara.json') for i in ler(nome, {'itens': []})['itens']}
    imp = ler('imprensa.json', {'itens': []})
    cur = ler('curadoria.json', {'descartadas': []})
    aprov = {i['id'] for i in imp['itens']}
    if cmd == 'pendentes':
        prom = {i['id']: i for i in ler('promessas.json', {'itens': []})['itens']}
        grupos = {}
        for i in cand.values():
            if i['id'] in aprov or i['id'] in cur['descartadas']:
                continue
            for t in i['temas']:
                grupos.setdefault(t, []).append(i)
        for t, lst in grupos.items():
            print(f"\n## {t} | card: {prom.get(t, {}).get('curto', '?')} [{prom.get(t, {}).get('status', '?')}]")
            for i in sorted(lst, key=lambda x: x['data'], reverse=True):
                print(f"  {i['id']} | {i['data']} | {i['titulo'][:95]} | link original: {'sim' if i.get('linkOriginal') else 'NAO'}")
        print(f"\n{sum(len(v) for v in grupos.values())} pendentes")
    elif cmd == 'aprovar':
        for k in ids:
            i = cand.get(k)
            if not i:
                print('id nao encontrado em noticias.json:', k); continue
            if k in aprov:
                continue
            imp['itens'].append({kk: i[kk] for kk in ('id', 'titulo', 'veiculo', 'data', 'temas')} | {'link': i.get('linkOriginal') or i['link'], 'linkOriginal': bool(i.get('linkOriginal'))})
        gravar('imprensa.json', imp); print('aprovadas:', len(imp['itens']))
    elif cmd == 'auto':
        novos = []
        for i in sorted(cand.values(), key=lambda x: x['data']):
            if i['id'] in aprov or i['id'] in cur['descartadas']:
                continue
            orgao = CONFIAVEIS.get(host(i.get('dominioVeiculo')))
            # exige o endereço da matéria no site do órgão: link de redirecionamento não prova a origem
            if orgao and i.get('linkOriginal') and host(i['linkOriginal']) in CONFIAVEIS:
                novos.append((i, orgao))
        if len(novos) > MAX_AUTO_POR_RODADA:
            print(f'AUTO: {len(novos)} candidatas (> {MAX_AUTO_POR_RODADA}). Nada publicado; revisar com "pendentes".')
            return
        for i, orgao in novos:
            imp['itens'].append({kk: i[kk] for kk in ('id', 'titulo', 'veiculo', 'data', 'temas')} | {'link': i['linkOriginal'], 'linkOriginal': True, 'auto': True})
            print(f"AUTO: {i['id']} | {orgao} | {i['data']} | {i['titulo'][:80]}")
        if novos:
            gravar('imprensa.json', imp)
        print(f'AUTO: {len(novos)} publicadas; total aprovadas: {len(imp["itens"])}')
    elif cmd == 'remover':
        imp['itens'] = [x for x in imp['itens'] if x['id'] not in ids]
        cur['descartadas'] = sorted(set(cur['descartadas']) | set(ids))
        gravar('imprensa.json', imp); gravar('curadoria.json', cur); print('removidas:', len(ids))
    elif cmd == 'descartar':
        cur['descartadas'] = sorted(set(cur['descartadas']) | set(ids))
        gravar('curadoria.json', cur); print('descartadas:', len(cur['descartadas']))


if __name__ == '__main__':
    main()
