"""Gera site/dados.js a partir de dados/consolidado + brutos.
Regras: só dados públicos já coletados; mesma régua para todos; nada estimado sem rótulo.
Uso: python3 -I coleta/build_dados.py
"""
import json, re, unicodedata
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
B, C, S = ROOT / 'dados' / 'brutos', ROOT / 'dados' / 'consolidado', ROOT / 'site'


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', s).strip()


vv = pd.read_csv(B / 'vereadores.csv')
site = pd.read_csv(B / 'vereadores_site_camara.csv')
pres = {r['id']: r for r in json.load(open(C / 'presenca.json', encoding='utf-8'))}
votos = {r['id']: r for r in json.load(open(C / 'votos.json', encoding='utf-8'))}
pc = pd.read_csv(C / 'proposicoes_classificadas.csv')
pc['d'] = pd.to_datetime(pc.data, dayfirst=True)
prob = json.load(open(C / 'problemas_que_nao_somem.json', encoding='utf-8'))
jsem = json.load(open(C / 'justificativas_sem_sessao.json', encoding='utf-8'))
PREF = json.load(open(C / 'prefeitura.json', encoding='utf-8')) if (C / 'prefeitura.json').exists() else None
if PREF and (C / 'empresas.json').exists():
    PREF['empresas'] = json.load(open(C / 'empresas.json', encoding='utf-8'))
SECR = json.load(open(C / 'secretarias.json', encoding='utf-8')) if (C / 'secretarias.json').exists() else None
NATAL = json.load(open(C / 'natal.json', encoding='utf-8')) if (C / 'natal.json').exists() else None
PROM = json.load(open(C / 'promessas.json', encoding='utf-8')) if (C / 'promessas.json').exists() else None
IMP = json.load(open(C / 'imprensa.json', encoding='utf-8')) if (C / 'imprensa.json').exists() else {'itens': []}
if PROM:  # só entra no card o que o Mestre Theo aprovou
    for _i in PROM['itens']:
        _i['imprensa'] = sorted([{**{k: n[k] for k in ('titulo', 'veiculo', 'data', 'link', 'linkOriginal')}, 'auto': bool(n.get('auto'))} for n in IMP['itens'] if _i['id'] in n['temas']], key=lambda n: n['data'], reverse=True)
PLACAR = json.load(open(C / 'placar.json', encoding='utf-8')) if (C / 'placar.json').exists() else None
PMAPA = json.load(open(C / 'problemas_mapa.json', encoding='utf-8')) if (C / 'problemas_mapa.json').exists() else []
if PREF and (C / 'obras_mapa.json').exists():
    PREF['obrasMapa'] = json.load(open(C / 'obras_mapa.json', encoding='utf-8'))

# junta pelo nome civil (o id do roster do site estava incompleto)
site['k'] = site.nome_civil.map(norm)
site_by_k = {r.k: r for r in site.itertuples()}


def match_site(civil):
    k = norm(civil).replace(' junior', ' jr')
    if k in site_by_k:
        return site_by_k[k]
    for kk, r in site_by_k.items():  # tolerância: um nome contém o outro
        if kk in k or k in kk:
            return r
    return None


GR = ['bairro', 'cobranca', 'lei', 'homenagem', 'outros']
out = []
for v in vv.itertuples():
    pid = int(v.id_sicam)
    p = pres.get(pid)
    if not p:
        continue
    s = match_site(v.nome_civil)
    sub = pc[pc.autor_filtrado_id == pid]
    cont = {g: int((sub.grupo == g).sum()) for g in GR}
    vt = votos.get(pid, {})
    ve, se = vt.get('votos_executivo', 0), vt.get('sim_executivo', 0)
    rec = sub[sub.grupo.isin(['bairro', 'cobranca', 'lei'])].sort_values('d', ascending=False).head(6)
    out.append(dict(
        id=pid, nome=v.nome_parlamentar, civil=str(v.nome_civil).title(),
        partido=(s.partido if s is not None else v.partido),
        emExercicio=(v.em_exercicio == 'sim'),
        foto=(s.foto if s is not None else None),
        ficha=(s.url_ficha if s is not None else None),
        sessoes=p['sessoes'], presencas=p['presencas'], justificadas=p['justificadas'],
        faltas=p['faltas'], licenca=p['licenca_provavel'], pct=p['pct_presenca'],
        motivos=p['motivos'], faltasDatas=p['faltas_datas'],
        inicio=p['inicio'], fim=p['fim'],
        props=cont, propsTotal=int(len(sub)),
        votos=vt.get('votos', 0), nao=vt.get('nao', 0), abst=vt.get('abstencao', 0),
        votosExec=ve, simExec=se,
        recentes=[dict(t=r.tipo, d=r.data, e=str(r.ementa)[:160], g=r.grupo, u=r.url_detalhes) for r in rec.itertuples()],
    ))

# série mensal de proposições por grupo
pc['m'] = pc.d.dt.to_period('M').astype(str)
mensal = pc.groupby(['m', 'grupo']).size().unstack(fill_value=0).reindex(columns=GR, fill_value=0)
mensal = [dict(m=i, **{g: int(r[g]) for g in GR}) for i, r in mensal.iterrows()]

problemas = sorted(prob, key=lambda x: -x['n'])[:40]
for x in problemas:
    x.pop('ids', None)

STATUS_AUTO = json.load(open(C / 'status_automacao.json', encoding='utf-8')) if (C / 'status_automacao.json').exists() else None
meta = dict(
    atualizado=__import__('datetime').date.today().isoformat(), coletaAte=str(pc.d.max().date()),
    verificadoEm=(STATUS_AUTO.get('verificadoEm') if STATUS_AUTO else None),
    sessoes=int(max(p['sessoes'] for p in pres.values())),
    proposicoes=int(len(pc)), votosNominais=int(sum(v['votos'] for v in votos.values())),
    justSemSessao=sum(len(v) if hasattr(v, '__len__') else 1 for v in jsem.values()) if isinstance(jsem, dict) else len(jsem),
    fonte='https://marica.sicam.app/areapublica', fonteCamara='https://marica.rj.leg.br',
    contatoErros='https://github.com/vollareintelligence/radar-maricuba/issues/new',  # canal provisório (Issues do GitHub); trocar por e-mail/WhatsApp quando definido
)
out.sort(key=lambda r: r['nome'])
(S).mkdir(exist_ok=True)
# data da última consulta das despesas (a coleta automática atualiza todo dia; antes era fixo em 14/11)
try:
    _dc = pd.read_csv(ROOT / 'dados' / 'brutos' / 'prefeitura' / 'despesas_por_orgao.csv', usecols=['data_consulta'])['data_consulta']
    CONSULTA_DESP = pd.to_datetime(_dc).max().date()
except Exception:
    CONSULTA_DESP = __import__('datetime').date(2026, 11, 14)
# os dados são do exercício de 2026: consulta feita em 2027 vale até 31/12 (sem isto o ritmo diário seria dividido por poucos dias)
DESP_ATE = min(CONSULTA_DESP, __import__('datetime').date(2026, 12, 31))
meta['despesasAte'] = DESP_ATE.strftime('%d/%m/%Y')
gastometro = dict(
    subsidio=16503.19, cadeiras=21, inicio='2025-01-01',
    fonteSubsidio='https://cmmarica.eloweb.net/portaltransparencia/1/servidores',
    populacao=197277, fontePopulacao='https://www.ibge.gov.br/cidades-e-estados/rj/marica.html',
    dataBase=DESP_ATE.isoformat(), consultaEm=CONSULTA_DESP.isoformat(), diasAno2026=DESP_ATE.timetuple().tm_yday,
)
js = 'window.DADOS=' + json.dumps(dict(meta=meta, vereadores=out, mensal=mensal, problemas=problemas, prefeitura=PREF, gastometro=gastometro, problemasMapa=PMAPA, secretarias=SECR, natal=NATAL, promessas=PROM, placar=PLACAR), ensure_ascii=False, separators=(',', ':')) + ';'
(S / 'dados.js').write_text(js, encoding='utf-8')
if STATUS_AUTO and STATUS_AUTO.get('verificadoData') and (S / 'sitemap.xml').exists():
    sm_path = S / 'sitemap.xml'
    sm_txt = sm_path.read_text(encoding='utf-8')
    sm_new = re.sub(r'<lastmod>\d{4}-\d{2}-\d{2}</lastmod>', f"<lastmod>{STATUS_AUTO['verificadoData']}</lastmod>", sm_txt)
    if sm_new != sm_txt:
        sm_path.write_text(sm_new, encoding='utf-8')
print('vereadores', len(out), 'com foto', sum(1 for r in out if r['foto']), '| dados.js', len(js) // 1024, 'KB')
print('sem foto:', [r['nome'] for r in out if not r['foto']])
print('em exercício:', sum(r['emExercicio'] for r in out), '| meta', meta)

# páginas estáticas (uma por vereador) e sitemap completo
import importlib.util as _iu  # noqa: E402  (roda com python -I: carrega pelo caminho do arquivo)
_spec = _iu.spec_from_file_location('gerar_paginas', Path(__file__).resolve().parent / 'gerar_paginas.py')
_gp = _iu.module_from_spec(_spec); _spec.loader.exec_module(_gp); _gp.main()
