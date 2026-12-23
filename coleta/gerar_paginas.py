"""Gera páginas estáticas da Lupa Maricá a partir de site/dados.js.

- site/vereadores/index.html ........ lista com link para cada vereador
- site/vereador/<slug>/index.html ... uma página por vereador (link próprio, prévia para WhatsApp, Google)
- site/sitemap.xml .................. home, 3D, lista e cada vereador

HTML puro, sem JavaScript: abre rápido no celular e o Google lê tudo.
Chamado no fim de build_dados.py; pode rodar sozinho: python coleta/gerar_paginas.py
"""
import html
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / 'site'
URL = 'https://lupamarica.com'
GN = {'bairro': 'Indicações', 'cobranca': 'Requerimentos', 'lei': 'Leis e emendas', 'homenagem': 'Homenagens', 'outros': 'Outros'}
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
PEQ = {'da', 'de', 'do', 'das', 'dos', 'e'}

e = lambda s: html.escape(str(s if s is not None else ''), quote=True)


def slug(nome: str) -> str:
    s = unicodedata.normalize('NFKD', nome).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def nome_bonito(n: str) -> str:
    """Nomes que vêm em CAIXA ALTA do portal viram 'Luciano Rangel Junior'."""
    if n != n.upper():
        return n
    return ' '.join(p.lower() if p.lower() in PEQ and i else p.capitalize() for i, p in enumerate(n.split()))


def num(x, casas=0):
    s = f'{x:,.{casas}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


def brl(x):
    return 'R$ ' + num(x, 2)


def data(d):
    return '/'.join(reversed(d.split('-'))) if d else '—'


def faltas_txt(n):
    return 'nenhuma falta sem justificativa' if not n else ('1 falta sem justificativa' if n == 1 else f'{n} faltas sem justificativa')


def carregar():
    txt = (SITE / 'dados.js').read_text(encoding='utf-8')
    return json.loads(txt[txt.index('=') + 1:].rstrip().rstrip(';'))


CSS = """
@font-face{font-family:"Anton";src:url(/fonts/anton-latin-400-normal.woff2) format("woff2");font-display:swap}
@font-face{font-family:"Atkinson Hyperlegible";src:url(/fonts/atkinson-hyperlegible-latin-400-normal.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:"Atkinson Hyperlegible";src:url(/fonts/atkinson-hyperlegible-latin-700-normal.woff2) format("woff2");font-weight:700;font-display:swap}
:root{--ink:#111;--paper:#F1E8D6;--card:#FBF6EA;--muted-fg:#4A4338;--hot:#D93A1E;--hot-text:#B72E14;--line:#C9BDA6;--good:#1F7A4D;
--c-pres:#111;--c-just:#8A7F6A;--c-lic:#6B6558;--c-falta:#D93A1E;--disp:"Anton","Impact","Arial Narrow",sans-serif;--body:"Atkinson Hyperlegible",system-ui,sans-serif}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 var(--body);overflow-x:clip}
a{color:var(--hot-text)}a:focus-visible,button:focus-visible{outline:3px solid var(--hot);outline-offset:2px}
.top{background:var(--ink);border-bottom:5px solid var(--hot)}
.top .w{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:62px}
.brand{display:flex;align-items:center;gap:10px;color:var(--paper);text-decoration:none;font:400 24px var(--disp);text-transform:uppercase;letter-spacing:.02em}
.top nav a{color:var(--paper);font-weight:700;font-size:13.5px;text-decoration:none;text-transform:uppercase;margin-left:18px}
.w{max-width:1100px;margin:0 auto;padding:0 max(4vw,16px)}
.crumb{font-size:13.5px;margin:22px 0 0;color:var(--muted-fg)}.crumb a{color:var(--muted-fg)}
h1{font:400 clamp(40px,7vw,72px)/1 var(--disp);text-transform:uppercase;margin:6px 0 4px}
h2{font:400 26px/1.1 var(--disp);text-transform:uppercase;margin:0 0 12px}
.hero{display:grid;grid-template-columns:220px minmax(0,1fr);gap:28px;align-items:end;margin:18px 0 26px}
.hero img,.hero .ph{width:220px;height:260px;object-fit:cover;object-position:top;border:2px solid var(--ink);box-shadow:8px 8px 0 var(--hot);background:#ddd;display:block}
.sub{font-size:20px;color:var(--muted-fg);margin:0}
.pill{display:inline-block;font-size:13.5px;font-weight:700;padding:2px 8px;border:1.5px solid var(--ink);background:var(--card);margin-right:6px}
.pill.warn{border-color:#B45309;color:#8A3F05}
.big{font:400 clamp(56px,9vw,96px)/1 var(--disp);margin:14px 0 0}.big small{font:700 17px var(--body);display:block;color:var(--muted-fg)}
.acts{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:0 18px;font:400 20px var(--disp);text-transform:uppercase;text-decoration:none;border:2px solid var(--ink);box-shadow:4px 4px 0 var(--hot);background:var(--ink);color:var(--paper)}
.btn.alt{background:var(--card);color:var(--ink)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-bottom:18px}
.card{background:var(--card);border:2px solid var(--ink);padding:18px 20px}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}
.kv div{border-left:4px solid var(--ink);padding:2px 0 2px 10px}.kv b{display:block;font:400 32px/1.1 var(--disp)}.kv span{font-size:13.5px;color:var(--muted-fg)}
.track{display:flex;height:16px;border:1.5px solid var(--ink);margin-top:14px}.track i{display:block;height:100%}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13.5px;margin-top:8px}.legend span::before{content:"";display:inline-block;width:12px;height:12px;margin-right:5px;vertical-align:-1px;background:var(--c)}
.note{font-size:15px;color:var(--muted-fg)}
ul.rec{list-style:none;margin:0;padding:0}ul.rec li{border-top:1px solid var(--line);padding:10px 0}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.scroll{overflow-x:auto}
.outros{display:flex;flex-wrap:wrap;gap:8px}.outros a{font-size:13.5px;color:var(--ink);background:var(--card);border:1.5px solid var(--ink);padding:5px 10px;text-decoration:none}
.lista{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px;margin:10px 0 30px}
.lista a{display:block;background:var(--card);border:2px solid var(--ink);color:var(--ink);text-decoration:none;transition:transform .15s,box-shadow .15s}
.lista a:hover{transform:translate(-2px,-2px);box-shadow:5px 5px 0 var(--hot)}
.lista img,.lista .ph{width:100%;aspect-ratio:1/1;object-fit:cover;object-position:top;display:block;background:#ddd;border-bottom:2px solid var(--ink)}
.lista .in{padding:10px 12px 12px}.lista b{display:block;font-size:17px;line-height:1.2}.lista span{font-size:13.5px;color:var(--muted-fg)}.lista strong{display:block;font:400 32px/1.1 var(--disp);margin-top:6px}
footer{background:var(--ink);color:var(--paper);margin-top:40px;padding:26px 0;font-size:13.5px}footer a{color:var(--paper)}
@media(max-width:700px){.lista{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.lista strong{font-size:24px}.lista b{font-size:15px}.hero{grid-template-columns:1fr}.hero img,.hero .ph{width:160px;height:190px}.grid{grid-template-columns:1fr}.top nav a.x{display:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
"""

LOGO = ('<svg width="30" height="30" viewBox="0 0 34 34" aria-hidden="true"><circle cx="17" cy="17" r="15" fill="#111" stroke="#F1E8D6" stroke-width="1.5" stroke-opacity=".28"/>'
        '<circle cx="14.5" cy="14.5" r="7" fill="none" stroke="#F1E8D6" stroke-width="2.5"/><line x1="19.8" y1="19.8" x2="25.5" y2="25.5" stroke="#D93A1E" stroke-width="3.5" stroke-linecap="round"/></svg>')


def pagina(titulo, desc, canon, og_img, corpo, ld=None, extra_head=''):
    ld_tag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(canon)}"><meta name="theme-color" content="#111111">
<meta property="og:type" content="profile"><meta property="og:site_name" content="Lupa Maricá"><meta property="og:locale" content="pt_BR">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(canon)}">
<meta property="og:image" content="{e(og_img)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 34 34'%3E%3Ccircle cx='17' cy='17' r='16' fill='%23111111'/%3E%3Ccircle cx='14.5' cy='14.5' r='7.2' fill='none' stroke='%23F1E8D6' stroke-width='2.6'/%3E%3Cpath d='M12 11.5a4 4 0 0 1 4.5-.8' fill='none' stroke='%23D93A1E' stroke-width='2' stroke-linecap='round'/%3E%3Cline x1='20' y1='20' x2='26' y2='26' stroke='%23D93A1E' stroke-width='3.6' stroke-linecap='round'/%3E%3C/svg%3E">
<style>{CSS}</style>{ld_tag}{extra_head}</head><body>
<header class="top"><div class="w"><a class="brand" href="/">{LOGO}Lupa Maricá</a>
<nav aria-label="Principal"><a href="/vereadores/">Vereadores</a><a class="x" href="/#prefeitura">Prefeitura</a><a class="x" href="/#obras">Obras</a></nav></div></header>
<main class="w">{corpo}</main>
<footer><div class="w">Lupa Maricá · dados públicos oficiais de Maricá (RJ), com fonte em cada número. Publicado pela Vollare Intelligence. <a href="/#metodo">Como lemos os dados</a>.</div></footer>
</body></html>
"""


FONTES = Path(__file__).resolve().parent / 'fonts'


def og_imagem(v, M):
    """Imagem de prévia 1200x630 (WhatsApp, Facebook, X). Só gera se o Pillow estiver instalado:
    no GitHub Pages ele está, então a imagem sai a cada publicação; sem ele, a página continua igual."""
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps
    except ImportError:
        return False
    W, H = 1200, 630
    paper, ink, hot = (241, 232, 214), (17, 17, 17), (217, 58, 30)
    im = Image.new('RGB', (W, H), paper)
    d = ImageDraw.Draw(im)
    F = lambda n, s: ImageFont.truetype(str(FONTES / n), s)
    foto = SITE / (v.get('foto') or '')
    x0 = 60
    if v.get('foto') and foto.is_file():
        ft = ImageOps.fit(Image.open(foto).convert('RGB'), (380, 470), centering=(0.5, 0.15))
        d.rectangle((60 + 14, 60 + 14, 60 + 380 + 14, 60 + 470 + 14), fill=hot)
        im.paste(ft, (60, 60))
        d.rectangle((60, 60, 60 + 380, 60 + 470), outline=ink, width=4)
        x0 = 490
    nome = nome_bonito(v['nome']).upper()
    d.text((x0, 66), 'CÂMARA MUNICIPAL DE MARICÁ' if v['emExercicio'] else 'CÂMARA DE MARICÁ · FORA DE EXERCÍCIO', font=F('AtkinsonHyperlegible-Bold.ttf', 26), fill=hot)
    tam = 84
    while tam > 40 and d.textlength(nome, font=F('Anton-Regular.ttf', tam)) > W - x0 - 50:
        tam -= 4
    d.text((x0, 100), nome, font=F('Anton-Regular.ttf', tam), fill=ink)
    y = 100 + int(tam * 1.25)
    d.text((x0, y), v['partido'], font=F('AtkinsonHyperlegible-Bold.ttf', 30), fill=(74, 67, 56))
    d.text((x0, y + 52), f"{num(v['pct'], 1)}%", font=F('Anton-Regular.ttf', 150), fill=ink)
    d.text((x0, y + 250), f"de presença em {v['sessoes']} sessões", font=F('AtkinsonHyperlegible-Bold.ttf', 30), fill=ink)
    d.text((x0, y + 290), f"{faltas_txt(v['faltas'])} · {num(v['propsTotal'])} documentos",
           font=F('AtkinsonHyperlegible-Regular.ttf', 26), fill=(74, 67, 56))
    d.rectangle((0, H - 58, W, H), fill=ink)
    d.rectangle((0, H - 64, W, H - 58), fill=hot)
    d.text((60, H - 46), 'LUPA MARICÁ', font=F('Anton-Regular.ttf', 32), fill=paper)
    d.text((270, H - 41), f"lupamarica.com · dados oficiais da Câmara até {data(M['coletaAte'])}",
           font=F('AtkinsonHyperlegible-Regular.ttf', 24), fill=paper)
    (SITE / 'og').mkdir(exist_ok=True)
    im.save(SITE / 'og' / f"{v['slug']}.jpg", 'JPEG', quality=84)
    return True


def placar_do(v, P):
    linhas = []
    for m in P.get('meses', []):
        ordem = sorted(m['linhas'], key=lambda r: (not r.get('avaliado'), -(r.get('nota') or 0)))
        aval = [r for r in ordem if r.get('avaliado')]
        for r in ordem:
            if r['id'] == v['id']:
                pos = aval.index(r) + 1 if r.get('avaliado') else None
                linhas.append((m, r, pos, len(aval)))
    return linhas


def pagina_vereador(v, D, todos):
    M, P = D['meta'], D.get('placar') or {}
    nome = nome_bonito(v['nome'])
    url = f"{URL}/vereador/{v['slug']}/"
    s = v['sessoes'] or 1
    p, j, l = v['presencas'] / s * 100, v['justificadas'] / s * 100, (v.get('licenca') or 0) / s * 100
    f = max(0.0, 100 - p - j - l)
    foto = f'<img src="/{e(v["foto"])}" alt="Foto de {e(nome)}" width="220" height="260">' if v.get('foto') else '<span class="ph" aria-hidden="true"></span>'
    estado = '' if v['emExercicio'] else ' <span class="pill warn">fora de exercício</span>'
    texto_zap = f'{nome} ({v["partido"]}) teve {num(v["pct"], 1)}% de presença na Câmara de Maricá. Veja os dados oficiais: {url}'
    mot = ''.join(f'<li>{e(k)}: <b>{n}</b></li>' for k, n in (v.get('motivos') or {}).items()) or '<li>Nenhuma ausência justificada.</li>'
    fd = ', '.join(data(d) for d in v.get('faltasDatas') or [])
    exec_pct = f"{num(v['simExec'] / v['votosExec'] * 100)}%" if v.get('votosExec') else '—'
    rec = ''.join(
        f'<li><b>{e(r["t"])}</b> · {e(r["d"])}<br>{e(r["e"])}{"…" if len(r["e"]) >= 160 else ""}<br>'
        f'<a href="{e(r["u"])}" target="_blank" rel="noopener">Ver documento oficial</a></li>' for r in v.get('recentes') or [])
    pl = placar_do(v, P)
    pl_rows = ''.join(
        f'<tr><td>{e(m["rotulo"])}</td><td class="n">{num(r["nota"], 1) + " pts" if r.get("avaliado") else "não avaliado"}</td>'
        f'<td class="n">{f"{pos}º de {n}" if pos else "—"}</td><td class="n">{r["presencas"]} de {r["avaliaveis"]}</td>'
        f'<td class="n">{r["leis"] + r["cobrancas"]}</td><td class="n">{r["indicacoes"]}</td></tr>' for m, r, pos, n in pl)
    pl_html = (f'<section class="card" style="margin-bottom:18px"><h2>Placar do mês</h2><div class="scroll"><table><thead><tr><th>Mês</th><th class="n">Nota</th>'
               f'<th class="n">Posição</th><th class="n">Presenças</th><th class="n">Leis e cobranças</th><th class="n">Indicações</th></tr></thead><tbody>{pl_rows}</tbody></table></div>'
               f'<p class="note">Posição: 1º é a maior nota do mês entre os avaliados. A fórmula é a mesma para todos e está na <a href="/#placar">página inicial</a>. '
               f'O placar mede só o que fica registrado no portal da Câmara.</p></section>') if pl_rows else ''
    outros = ''.join(f'<a href="/vereador/{x["slug"]}/">{e(nome_bonito(x["nome"]))}</a>' for x in todos if x['id'] != v['id'])
    resposta = f'<a href="{e(M["contatoErros"])}">canal de correção</a>' if M.get('contatoErros') else 'o canal de correção da página inicial'

    corpo = f"""
<p class="crumb"><a href="/">Início</a> › <a href="/vereadores/">Vereadores</a> › {e(nome)}</p>
<section class="hero">{foto}<div>
<h1>{e(nome)}</h1><p class="sub">{e(v.get('civil') or '')} · {e(v['partido'])}{estado}</p>
<p class="big">{num(v['pct'], 1)}%<small>de presença efetiva em {v['sessoes']} sessões ({data(v['inicio'])} a {data(v['fim'])})</small></p>
<div class="acts"><a class="btn" href="https://wa.me/?text={quote(texto_zap)}" target="_blank" rel="noopener">Compartilhar no WhatsApp</a>
{f'<a class="btn alt" href="{e(v["ficha"])}" target="_blank" rel="noopener">Ficha na Câmara</a>' if v.get('ficha') else ''}</div></div></section>

<div class="grid">
<section class="card"><h2>Presença</h2>
<div class="kv"><div><b>{v['presencas']}</b><span>presenças</span></div><div><b>{v['justificadas']}</b><span>ausências justificadas</span></div>
<div><b>{v['faltas']}</b><span>sem justificativa</span></div>{f'<div><b>{v["licenca"]}</b><span>provável licença (a confirmar)</span></div>' if v.get('licenca') else ''}</div>
<div class="track" role="img" aria-label="{v['presencas']} presenças, {v['justificadas']} justificadas, {v['faltas']} sem justificativa">
<i style="width:{p:.2f}%;background:var(--c-pres)"></i><i style="width:{j:.2f}%;background:var(--c-just)"></i><i style="width:{l:.2f}%;background:var(--c-lic)"></i><i style="width:{f:.2f}%;background:var(--c-falta)"></i></div>
<div class="legend"><span style="--c:var(--c-pres)">Presente</span><span style="--c:var(--c-just)">Justificada</span><span style="--c:var(--c-lic)">Provável licença</span><span style="--c:var(--c-falta)">Sem justificativa</span></div>
{f'<p class="note"><b>Datas sem justificativa:</b> {fd}</p>' if fd else ''}</section>

<section class="card"><h2>Motivos declarados</h2><ul style="margin:0;padding-left:20px">{mot}</ul>
<p class="note">São declarações do próprio gabinete. A Lupa Maricá não verifica se são verdadeiras.</p></section>

<section class="card"><h2>Documentos protocolados</h2><div class="kv">{''.join(f'<div><b>{num(v["props"].get(k, 0))}</b><span>{GN[k]}</span></div>' for k in GN)}</div>
<p class="note">Total: {num(v['propsTotal'])} documentos no período.</p></section>

<section class="card"><h2>Votos nominais</h2><div class="kv"><div><b>{num(v['votos'])}</b><span>votos registrados</span></div><div><b>{v['nao']}</b><span>votos "não"</span></div>
<div><b>{v['abst']}</b><span>abstenções</span></div><div><b>{exec_pct}</b><span>"sim" em matérias do Executivo ({v['votosExec']})</span></div></div>
<p class="note">Votar contra ou a favor do Executivo não é bom nem ruim por si só.</p></section>
</div>

{pl_html}
{f'<section class="card" style="margin-bottom:18px"><h2>Documentos recentes</h2><ul class="rec">{rec}</ul></section>' if rec else ''}

<p class="note">Fontes: <a href="{e(M['fonte'])}" target="_blank" rel="noopener">Área Pública do SICAM (Câmara de Maricá)</a>. Dados coletados até {data(M['coletaAte'])}; página atualizada em {data(M['atualizado'])}.
<b>Direito de resposta:</b> se algum número estiver errado, use o {resposta} e corrigimos com a fonte.</p>

<section style="margin:26px 0"><h2>Outros vereadores</h2><div class="outros">{outros}</div></section>
"""
    desc = (f'{nome} ({v["partido"]}), na Câmara Municipal de Maricá: {num(v["pct"], 1)}% de presença em {v["sessoes"]} sessões, '
            f'{faltas_txt(v["faltas"])}, {num(v["propsTotal"])} documentos e {num(v["votos"])} votos. Dados oficiais da Câmara.')
    ld = {'@context': 'https://schema.org', '@type': 'Person', 'name': nome, 'url': url,
          'affiliation': {'@type': 'GovernmentOrganization', 'name': 'Câmara Municipal de Maricá'},
          'memberOf': {'@type': 'Organization', 'name': v['partido']}}
    if v.get('foto'):
        ld['image'] = f'{URL}/{v["foto"]}'
    og = f'{URL}/og/{v["slug"]}.jpg'
    return pagina(f'{nome} ({v["partido"]}): presença, votos e documentos | Lupa Maricá', desc, url, og, corpo, ld)


def pagina_lista(D, vs):
    M = D['meta']
    cards = ''.join(
        f'<a href="/vereador/{v["slug"]}/">'
        + (f'<img src="/{e(v["foto"])}" alt="" loading="lazy" width="180" height="180">' if v.get('foto') else '<span class="ph"></span>')
        + f'<div class="in"><b>{e(nome_bonito(v["nome"]))}</b><span>{e(v["partido"])}{"" if v["emExercicio"] else " · fora de exercício"}</span>'
        f'<strong>{num(v["pct"], 1)}%</strong><span>presença em {v["sessoes"]} sessões</span></div></a>' for v in vs)
    ativos = sum(v['emExercicio'] for v in vs)
    corpo = f"""<p class="crumb"><a href="/">Início</a> › Vereadores</p>
<h1>Os vereadores de Maricá</h1>
<p class="sub">{ativos} em exercício e {len(vs) - ativos} que passaram pela Câmara no período. Toque num nome para ver presença, votos e documentos, com link para compartilhar.</p>
<div class="lista">{cards}</div>
<p class="note">Fonte: <a href="{e(M['fonte'])}" target="_blank" rel="noopener">Área Pública do SICAM</a>. Dados até {data(M['coletaAte'])}.</p>"""
    return pagina('Vereadores de Maricá: presença, votos e documentos | Lupa Maricá',
                  f'Os {ativos} vereadores em exercício na Câmara Municipal de Maricá (RJ): presença, faltas, votos e documentos de cada um, com fonte oficial.',
                  f'{URL}/vereadores/', f'{URL}/img/og-lupa-marica.png', corpo)


def sitemap(D, vs):
    dia = D['meta']['atualizado']
    urls = [('/', '1.0', 'daily'), ('/vereadores/', '0.9', 'daily')] + [(f'/{p}/', '0.9', 'daily') for p in SECOES] + [(f'/vereador/{v["slug"]}/', '0.8', 'daily') for v in vs] + [('/terreno/', '0.6', 'weekly')] + ([('/indicios/', '0.8', 'daily')] if INDICIOS_PUBLICADO else [])
    corpo = ''.join(f'  <url>\n    <loc>{URL}{u}</loc>\n    <lastmod>{dia}</lastmod>\n    <changefreq>{c}</changefreq>\n    <priority>{p}</priority>\n  </url>\n' for u, p, c in urls)
    (SITE / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{corpo}</urlset>\n', encoding='utf-8')


def main():
    D = carregar()
    vs = sorted(D['vereadores'], key=lambda v: (not v['emExercicio'], slug(v['nome'])))
    for v in vs:
        v['slug'] = v.get('slug') or slug(v['nome'])
    assert len({v['slug'] for v in vs}) == len(vs), 'slugs repetidos'
    base = SITE / 'vereador'
    vivos = set()
    imgs = 0
    for v in vs:
        d = base / v['slug']
        d.mkdir(parents=True, exist_ok=True)
        (d / 'index.html').write_text(pagina_vereador(v, D, vs), encoding='utf-8')
        vivos.add(v['slug'])
        imgs += og_imagem(v, D['meta'])
    for d in base.iterdir():                      # vereador que saiu da base: remove a página antiga
        if d.is_dir() and d.name not in vivos:
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
    (SITE / 'vereadores').mkdir(exist_ok=True)
    (SITE / 'vereadores' / 'index.html').write_text(pagina_lista(D, vs), encoding='utf-8')
    gerar_secoes()
    h = pagina_indicios(D)
    if h:
        (SITE / 'indicios').mkdir(exist_ok=True)
        (SITE / 'indicios' / 'index.html').write_text(h, encoding='utf-8')
    sitemap(D, vs)
    print(f'PAGINAS: {len(vs)} vereadores + lista + sitemap ({len(vs) + 3 + len(SECOES)} URLs); imagens de prévia: {imgs or "puladas (sem Pillow)"}')



# ---------------------------------------------------------------------------
# Páginas de seção: cópias da home que mostram só as próprias seções.
# A home (site/index.html) continua sendo a fonte única; aqui só se esconde o resto,
# então o JavaScript da home roda igual em todas (nenhum elemento é removido).
# ---------------------------------------------------------------------------
SECOES = {
    'prefeitura': dict(ids=['prefeitura', 'empresas', 'natal'], nome='Prefeitura',
                       titulo='Prefeitura de Maricá: para onde vai o dinheiro e quem mais recebe | Lupa Maricá',
                       desc='Orçamento inicial de 2027, pagamentos da Prefeitura de Maricá, empresas que mais recebem e quanto custou o Natal Brasilidade. Dados oficiais com fonte em cada número.'),
    'obras': dict(ids=['obras'], nome='Obras',
                  titulo='Obras de Maricá: mapa das obras e obras paralisadas | Lupa Maricá',
                  desc='Mapa das obras públicas de Maricá, com as obras paralisadas, o motivo informado e a fonte oficial da Prefeitura. Veja também Maricá em 3D.'),
    'promessas': dict(ids=['promessas'], nome='Promessas',
                      titulo='Promessas do prefeito de Maricá: o que saiu do papel | Lupa Maricá',
                      desc='As promessas do prefeito de Maricá, uma a uma, com a situação de cada uma e a fonte oficial.'),
    'camara': dict(ids=['rankings', 'meu-ranking', 'tempo', 'problemas'], nome='Câmara',
                   titulo='Câmara de Maricá: rankings dos vereadores e problemas nos bairros | Lupa Maricá',
                   desc='Rankings dos vereadores de Maricá por presença, indicações, leis e requerimentos, o seu próprio ranking, os pedidos ao longo do tempo e os problemas que não somem nos bairros.'),
}
SEMPRE = ['explore', 'metodo']   # aparecem também nas páginas de seção


def dono(sec_id):
    for p, c in SECOES.items():
        if sec_id in c['ids']:
            return f'/{p}/'
    return '/'


def gerar_secoes():
    src = (SITE / 'index.html').read_text(encoding='utf-8')
    src = re.sub(r'<style id="so-home">.*?</style>', '', src, flags=re.S)
    src = re.sub(r'<script type="application/ld\+json">.*?</script>', '', src, flags=re.S)
    todos_ids = re.findall(r'<section id="([^"]+)"', src)
    for p, c in SECOES.items():
        h = src
        visiveis = set(c['ids']) | set(SEMPRE)
        url = f'{URL}/{p}/'

        def ancora(m):
            alvo = m.group(1)
            if alvo == 'principal':
                return f'href="/{p}/#principal"'
            return f'href="{f"/{p}/" if alvo in visiveis else dono(alvo)}#{alvo}"'
        h = re.sub(r'href="#([\w-]+)"', ancora, h)
        h = h.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<base href="/">', 1)
        h = re.sub(r'<title>.*?</title>', f'<title>{e(c["titulo"])}</title>', h, count=1, flags=re.S)
        h = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + e(c['desc']), h, count=1)
        h = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, h, count=1)
        h = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + url, h, count=1)
        h = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + e(c['titulo']), h, count=1)
        h = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + e(c['desc']), h, count=1)
        esconder = ','.join(f'#{i}' for i in todos_ids if i not in visiveis)
        estilo = (f'<style id="so-secao">main>.hero,#stats{{display:none}}{esconder}{{display:none}}'
                  '.crumb-sec{padding:18px 0 0;font-size:13.5px}.crumb-sec a{color:inherit}</style>')
        h = h.replace('</head>', estilo + '</head>', 1)
        h = h.replace('<main id="principal">', f'<main id="principal"><div class="wrap crumb-sec"><a href="/">Início</a> › {e(c["nome"])}</div>', 1)
        h = h.replace('<body', f'<body data-pagina="{p}"', 1)
        (SITE / p).mkdir(exist_ok=True)
        (SITE / p / 'index.html').write_text(h, encoding='utf-8')
    print(f'SECOES: {", ".join("/" + p + "/" for p in SECOES)}')


# ---------------------------------------------------------------------------
# Página "Indícios" (/indicios/) — RASCUNHO: noindex e fora do sitemap até aprovação.
# Linguagem: só números, regra e fonte. Indício não é acusação.
# ---------------------------------------------------------------------------
INDICIOS_PUBLICADO = False


def mi(x):
    return f'R$ {num(x / 1e6, 1)} mi' if x < 1e9 else f'R$ {num(x / 1e9, 2)} bi'


def cnpj_fmt(c):
    c = re.sub(r'\D', '', c)
    return f'{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}' if len(c) == 14 else c


def humano(t):
    """Tira nomes internos de arquivo/campo dos textos de regra."""
    return (t.replace('vão para "valores_atipicos"', 'ficam à parte').replace('em contratos.csv', 'na base de contratos da Prefeitura')
             .replace('CONTRATADO', 'contratado'))


def periodo(sx):
    return f'{sx["inicio"]} a {sx["fim"]}' if sx.get('fim') else f'desde {sx["inicio"]}, sem prazo'


def pagina_indicios(D):
    base = RAIZ / 'dados' / 'consolidado'
    try:
        I = json.loads((base / 'indicios.json').read_text(encoding='utf-8'))
        S = json.loads((base / 'sancoes_cruzamento.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    M = D['meta']
    d, fr, co, ve = I['dispensas'], I['fracionamento'], I['concentracao'], I['vereadores']
    anos = ''.join(f'<tr><td>{a}</td><td class="n">{num(x["atos"])}</td><td class="n">{mi(x["valor"])}</td>'
                   f'<td class="n">{num(x["emergenciais_atos"])}</td><td class="n">{mi(x["emergenciais_valor"])}</td>'
                   f'<td class="n">{num(x["inexigibilidade_atos"])}</td><td class="n">{mi(x["inexigibilidade_valor"])}</td></tr>'
                   for a, x in sorted(d['por_ano'].items()))
    emerg = ''.join(f'<li><b>{mi(x["valor"])}</b> · {x["ano"]} · {e(x["orgao"].split("-", 1)[-1].title())}<br>{e(x["objeto"][:180])}{"…" if len(x["objeto"]) > 180 else ""}<br>'
                    f'<a href="{e(x["fonte"])}" target="_blank" rel="noopener">Ver no PNCP</a></li>' for x in d.get('emergenciais_maiores', [])[:5])
    top = ''.join(f'<tr><td>{i}</td><td>{e(x["contratado"])}</td><td class="n">{x["contratos"]}</td><td class="n">{mi(x["valor"])}</td><td class="n">{num(x["participacao"] * 100, 1)}%</td></tr>'
                  for i, x in enumerate(co['top10'], 1))
    fortes = [a for a in S['achados'] if any(sx.get('vincula_marica') == 'sim' and sx.get('contratos_assinados_durante_a_sancao') for sx in a['sancoes'])]
    linhas_s = ''
    for a in sorted(fortes, key=lambda a: -a['valor_contratado']):
        for sx in a['sancoes']:
            if sx.get('vincula_marica') != 'sim' or not sx.get('contratos_assinados_durante_a_sancao'):
                continue
            cs = sx['contratos_assinados_durante_a_sancao']
            nums = ', '.join(f'{c["numero"]}/{c["ano"]}' for c in cs)
            linhas_s += (f'<tr><td><b>{e(a["contratado"])}</b><br><span class="note">CNPJ {cnpj_fmt(a["cnpj"])}</span></td>'
                         f'<td>{e(sx["categoria"])}<br><span class="note">{e(sx["orgao_sancionador"])} ({e(sx.get("uf") or "")}) · {e(periodo(sx))} · {e(sx["cadastro"])}</span></td>'
                         f'<td>{nums}</td><td class="n">{brl(sum(c["valor"] for c in cs))}</td></tr>')
    soma_fortes = sum(c['valor'] for a in fortes for sx in a['sancoes'] if sx.get('vincula_marica') == 'sim' for c in sx.get('contratos_assinados_durante_a_sancao') or [])
    autores = ''.join(f'<li>{e(n)}: <b>{q}</b></li>' for n, q in sorted(ve['fiscalizacao_por_autor'].items(), key=lambda t: -t[1]))
    pc = ve['por_classe']
    verif = ''.join(f'<li>{e(x["item"])}: <b>{brl(x["valor_na_fonte"])}</b>, {"confere com a fonte" if x["confere"] else "NÃO confere com a fonte"} '
                    f'(<a href="{e(x["fonte"])}" target="_blank" rel="noopener">PNCP</a>, {data(x["verificado_em"])}). {e(x["leitura"])}</li>' for x in I.get('verificacoes', []))
    ceis = S['listas_federais_em']['ceis']
    corpo = f"""<p class="crumb"><a href="/">Início</a> › Indícios</p>
<h1>Indícios a verificar</h1>
<p class="sub">Cruzamentos de dados públicos que pedem explicação. <b>Indício não é acusação</b>: cada número tem a regra usada e a fonte oficial, e quem é citado tem direito de resposta.</p>
<div class="card" style="margin:18px 0;border-color:var(--hot)"><b>Como ler esta página.</b> Um indício mostra que um dado foge do esperado pela regra descrita. Ele pode ter explicação legítima, e a Lupa Maricá não conclui que houve irregularidade. Quem decide são os órgãos de controle: Câmara, Tribunal de Contas e Ministério Público.</div>

<section class="card" style="margin-bottom:18px"><h2>1. Contratações sem licitação</h2>
<p class="note">{e(humano(d['regra']))}</p>
<div class="scroll"><table><thead><tr><th>Ano</th><th class="n">Atos</th><th class="n">Valor</th><th class="n">Emergenciais</th><th class="n">Valor emerg.</th><th class="n">Inexigibilidades</th><th class="n">Valor inexig.</th></tr></thead><tbody>{anos}</tbody></table></div>
<p><b>O que falta:</b> {num(d['sem_contratado']['atos'])} de {num(d['sem_contratado']['total'])} atos publicados não informam quem foi contratado. {e(d['sem_contratado']['nota'])} Outros {d['valores_zerados']} atos aparecem com valor zero.</p>
<h3 style="margin:16px 0 6px">Maiores contratações emergenciais</h3><ul class="rec">{emerg}</ul></section>

<section class="card" style="margin-bottom:18px"><h2>2. Possível fracionamento</h2>
<p class="note">{e(humano(fr['regra']))} Limites de dispensa por valor: {brl(fr['limites']['2025'])} (2025) e {brl(fr['limites']['2026'])} (2026).</p>
<p><b>Resultado: {fr['total_grupos']} grupo(s) encontrado(s)</b> com essa regra. Sem o nome do contratado (item 1), o teste ainda é incompleto.</p></section>

<section class="card" style="margin-bottom:18px"><h2>3. Concentração de fornecedores</h2>
<p class="note">{e(humano(co['regra']))}</p>
<div class="kv"><div><b>{num(co['contratos'])}</b><span>contratos</span></div><div><b>{mi(co['valor_total'])}</b><span>valor contratado</span></div>
<div><b>{num(co['participacao_top5'] * 100, 1)}%</b><span>com os 5 maiores</span></div><div><b>{num(co['hhi'])}</b><span>índice HHI (abaixo de 1.500 = baixa concentração)</span></div></div>
<div class="scroll" style="margin-top:12px"><table><thead><tr><th>#</th><th>Contratado</th><th class="n">Contratos</th><th class="n">Valor</th><th class="n">Participação</th></tr></thead><tbody>{top}</tbody></table></div></section>

<section class="card" style="margin-bottom:18px"><h2>4. Empresas com sanção vigente</h2>
<p class="note">{e(humano(S['regra']))} Listas federais CEIS e CNEP (Portal da Transparência) de {ceis[6:]}/{ceis[4:6]}/{ceis[:4]}. Só CNPJ: pessoas físicas ficam de fora (LGPD).</p>
<div class="kv"><div><b>{num(S['cnpjs_contratados'])}</b><span>CNPJs contratados</span></div><div><b>{S['cnpjs_em_alguma_lista']}</b><span>aparecem em alguma lista</span></div>
<div><b>{S['indicios_fortes']}</b><span>contrato iniciado durante sanção que vale para Maricá</span></div><div><b>{S['alertas_outros_entes']}</b><span>sanções de outros entes (em regra não valem aqui)</span></div></div>
<div class="scroll" style="margin-top:12px"><table><thead><tr><th>Empresa</th><th>Sanção</th><th>Contratos durante a sanção</th><th class="n">Valor</th></tr></thead><tbody>{linhas_s}</tbody></table></div>
<p class="note">Soma dos contratos assinados durante a sanção: {brl(soma_fortes)}. Confira cada sanção no <a href="https://portaldatransparencia.gov.br/sancoes/consulta" target="_blank" rel="noopener">Portal da Transparência</a> pelo CNPJ. A sanção pode ter sido suspensa na Justiça depois da data da lista.</p></section>

<section class="card" style="margin-bottom:18px"><h2>5. A Câmara fiscaliza?</h2>
<p class="note">{e(humano(ve['regra']))}</p>
<div class="kv"><div><b>{num(ve['total_proposicoes'])}</b><span>proposições em 2025 e 2026</span></div><div><b>{pc['fiscalizacao']}</b><span>de fiscalização ({num(pc['fiscalizacao'] / ve['total_proposicoes'] * 100, 1)}%)</span></div>
<div><b>{num(pc['indicacao'])}</b><span>indicações</span></div><div><b>{num(pc['honraria'])}</b><span>honrarias</span></div></div>
<p>Só <b>{ve['vereadores_com_fiscalizacao']} de {ve['vereadores_total']}</b> vereadores apresentaram algum pedido de fiscalização (o total inclui suplentes e quem passou pela Câmara no período):</p><ul>{autores}</ul></section>

<section class="card" style="margin-bottom:18px"><h2>Verificações na fonte</h2><ul>{verif}</ul></section>

<p class="note"><b>Direito de resposta:</b> empresa, órgão ou vereador citado pode pedir correção ou publicar sua explicação pelo <a href="{e(M.get('contatoErros') or '/')}">canal de correção</a>. Dados de {data(I['geradoEm'])} (contratações e Câmara) e {data(S['geradoEm'])} (sanções).</p>"""
    head = '' if INDICIOS_PUBLICADO else '<meta name="robots" content="noindex,nofollow">'
    return pagina('Indícios a verificar: contratações, sanções e fiscalização em Maricá | Lupa Maricá',
                  'Cruzamentos de dados públicos de Maricá que pedem explicação: contratações sem licitação, concentração de fornecedores, empresas com sanção vigente e quanto a Câmara fiscaliza. Regra e fonte em cada número.',
                  f'{URL}/indicios/', f'{URL}/img/og-lupa-marica.png', corpo, extra_head=head)


if __name__ == '__main__':
    main()
