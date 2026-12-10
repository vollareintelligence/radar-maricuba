"""Atualiza os dados da Prefeitura (portal e-Cidade) com proteção contra coleta ruim.

Roda NO PC (o portal é acessado de lá; ver README). Passos:
  1. limpa o cache vencido (>20 h) do ano corrente, para não reaproveitar dado velho
  2. roda os coletores dinâmicos, um a um; se um falhar, restaura só os CSVs dele e segue
  3. recusa um CSV que encolheu mais de 5% (portal fora do ar / mudou de formato) e restaura o anterior
  4. consolida, gera site/dados.js e roda a porta de qualidade; se falhar, restaura tudo

Fora do escopo (ainda manual): tabela de diárias.
A folha descobre os links mensais no catálogo de dados abertos.
Uso:  py coleta/atualizar_prefeitura.py
Não faz commit nem push.
"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'prefeitura'))
from _anos import ANO_ATUAL  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BRUTOS = ROOT / 'dados' / 'brutos' / 'prefeitura'
CACHE = ROOT / 'dados' / 'cache' / 'prefeitura'
CONSOLIDADO = ROOT / 'dados' / 'consolidado'
# script -> CSVs que ele grava (ordem importa: licitacoes antes de resultados; secretarias antes de por_orgao)
COLETA = [
    ('prefeitura/coletar_secretarias.py', ['secretarias.csv']),
    ('prefeitura/coletar_despesas.py', ['despesas.csv', 'royalties.csv']),
    ('prefeitura/coletar_despesas_por_orgao.py', ['despesas_por_orgao.csv', 'orgaos_secretarias.csv']),
    ('prefeitura/coletar_empenhos_maiores_credores.py', ['empenhos_maiores_credores.csv']),
    ('prefeitura/coletar_diarias_completas.py', ['diarias.csv']),
    # sancoes.csv: a página oficial de sanções saiu do ar (404 em dez/2026); o script grava um arquivo vazio,
    # então ele é restaurado sempre. Reavaliar quando a Prefeitura voltar a publicar a lista.
    ('prefeitura/coletar_licitacoes_sancoes.py', ['licitacoes.csv'], ['sancoes.csv']),
    ('prefeitura/coletar_licitacoes_resultados.py', ['licitacoes_resultados.csv']),
    ('prefeitura/coletar_dispensas_inexigibilidades.py', ['dispensas_inexigibilidades.csv']),
    ('prefeitura/coletar_folha.py', ['folha.csv']),
    ('prefeitura/coletar_contratos_fiscais.py', ['fiscais_contratos.csv'], ['contratos.csv']),  # grava um contratos.csv provisório
    ('prefeitura/processar_contratos_completos.py', ['contratos.csv']),
    ('prefeitura/baixar_obras.py', []),
    ('prefeitura/processar_obras.py', ['obras_acompanhamento.csv', 'obras_localizacao.csv', 'obras_paralisadas.csv']),
]
POS = ['consolidar_prefeitura.py', 'consolidar_secretarias.py', 'consolidar_empresas.py',
       'consolidar_obras_mapa.py', 'build_dados.py', 'qualidade.py']
PREFIXOS_CACHE = ('contratos_', 'fiscais_', 'despesas_', 'empenhos_', 'diarias_pesquisa_', 'licitacoes_', 'marica_gov_',
                  'royalties_', 'sancoes_', 'pncp_')
ENCOLHE_MAX = 0.05


def linhas(p: Path) -> int:
    return sum(1 for _ in p.open(encoding='utf-8', errors='ignore')) - 1 if p.exists() else 0


def cache_invalido(f: Path) -> bool:
    """Cache de CSV que não vale reaproveitar: só cabeçalho (portal devolveu vazio) ou página HTML de erro.
    Sem isso, uma rodada ruim 'envenena' o cache e as seguintes repetem o vazio por até 20 h."""
    if f.suffix.lower() != '.csv' or not f.name.startswith(PREFIXOS_CACHE):
        return False
    try:
        with f.open('rb') as fp:
            ini = fp.read(2000).lstrip(b'\xef\xbb\xbf').lstrip().lower()
        return ini.startswith((b'<!doctype', b'<html')) or linhas(f) < 1
    except OSError:
        return False


def limpar_cache() -> None:
    if not CACHE.exists():
        return
    for f in list(CACHE.iterdir()):
        if f.is_file() and cache_invalido(f):
            f.unlink()
            print(f'Cache inválido removido (vazio ou HTML): {f.name}')
    agora, n = time.time(), 0
    for f in CACHE.iterdir():
        if not f.is_file() or not f.name.startswith(PREFIXOS_CACHE) or agora - f.stat().st_mtime < 20 * 3600:
            continue
        ano_no_nome = any(str(a) in f.name for a in range(2000, 2100))
        if str(ANO_ATUAL) in f.name or not ano_no_nome:   # ano fechado fica em cache
            f.unlink()
            n += 1
    print(f'Cache vencido removido: {n} arquivo(s).')


def rodar(script: str, isolado=False) -> int:
    cmd = [sys.executable] + (['-I'] if isolado else []) + [str(ROOT / 'coleta' / script)]
    print(f'\n>>> {script}', flush=True)
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def main() -> int:
    backup = Path(tempfile.mkdtemp(prefix='lupa_pref_bkp_'))
    todos = sorted({c for e in COLETA for c in e[1] + (e[2] if len(e) > 2 else [])})
    antes = {}
    for n in todos:
        if (BRUTOS / n).exists():
            shutil.copy2(BRUTOS / n, backup / n)
            antes[n] = linhas(BRUTOS / n)
    shutil.copytree(CONSOLIDADO, backup / 'consolidado')
    shutil.copy2(ROOT / 'site' / 'dados.js', backup / 'dados.js')

    def restaurar(csvs):
        for n in csvs:
            if n in antes:
                shutil.copy2(backup / n, BRUTOS / n)

    def restaurar_tudo():
        restaurar(antes)
        shutil.rmtree(CONSOLIDADO)
        shutil.copytree(backup / 'consolidado', CONSOLIDADO)
        shutil.copy2(backup / 'dados.js', ROOT / 'site' / 'dados.js')
        print('Dados anteriores restaurados.')

    limpar_cache()
    falhas = []
    for entrada in COLETA:
        script, csvs = entrada[0], entrada[1]
        provisorios = entrada[2] if len(entrada) > 2 else []
        for tentativa in (1, 2):
            codigo = rodar(script)
            restaurar(provisorios)   # arquivos que o script grava só provisoriamente
            motivo = None
            if codigo != 0:
                motivo = f'ERRO em {script}'
            else:
                for n in csvs:
                    a, d = antes.get(n, 0), linhas(BRUTOS / n)
                    print(f'{n}: {a} -> {d} linhas')
                    if a and d < a * (1 - ENCOLHE_MAX):
                        motivo = f'RECUSADO: {n} encolheu mais de {ENCOLHE_MAX:.0%} ({a} -> {d})'
                        break
            if motivo is None:
                break
            print(motivo)
            restaurar(csvs)
            if tentativa == 1:
                print('Nova tentativa em 90 s (queda de conexão costuma ser passageira)...', flush=True)
                time.sleep(90)
        else:
            print(f'Mantendo os dados anteriores de {", ".join(csvs)}.')
            falhas.append(script)

    if len(falhas) == len(COLETA):
        print('Nenhum coletor funcionou. Nada a publicar.'); restaurar_tudo(); return 1

    for s in POS:
        if rodar(s, isolado=s in ('build_dados.py', 'qualidade.py')) != 0:
            print(f'ERRO em {s}.'); restaurar_tudo(); return 1

    if falhas:
        print('\nATENÇÃO: concluído com falhas parciais (dados anteriores mantidos): ' + ', '.join(falhas))
    print('\nOK. Confira com `git diff --stat` e publique (commit + push).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
