"""Testes offline do índice anual do SICAM: fixtures fictícias, sem HTTP real."""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from coleta.camara import coletar_sessoes as coleta

UTC = timezone.utc
ANTES = datetime(2027, 1, 1, 2, 59, 59, tzinfo=UTC)
VIRADA = datetime(2027, 1, 1, 3, 0, 0, tzinfo=UTC)


def sessao(ident, data, tipo='Ordinária'):
    return {
        'Id': ident, 'Data': data, 'Tipo': tipo, 'Numero': ident,
        'Presidente': 'Nome fictício', 'Arquivo': '/pauta.pdf', 'Ficha': '/presenca',
        'Votacao': '/resultado', 'CPF': 'campo fictício que não deve ser salvo',
    }


def feed(*sessoes):
    return {'Lista': list(sessoes), 'Total': len(sessoes)}


class ColetarSessoesTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.out = Path(tmp) / 'brutos'
        self.cache = Path(tmp) / 'cache'
        self.csv = self.out / 'sessoes.csv'
        self.enterContext(patch.multiple(coleta, OUTPUT_DIR=self.out, CACHE_DIR=self.cache))
        self.enterContext(patch.object(coleta.time, 'sleep'))
        self.fontes = {
            2025: feed(sessao(101, '10/12/2025 - 10:00:00')),
            2026: feed(sessao(201, '10/12/2026 - 10:00:00')),
            2027: feed(),
        }
        self.http = self.enterContext(patch.object(coleta.urllib.request, 'urlopen', side_effect=self.resposta))

    def resposta(self, pedido, timeout):
        self.assertEqual(timeout, 20)
        ano = int(pedido.full_url.split('/')[-2])
        data = self.fontes[ano]
        if isinstance(data, Exception):
            raise data
        return io.BytesIO(json.dumps(data).encode())

    def rodar(self, agora=VIRADA):
        saida, erro = io.StringIO(), io.StringIO()
        with redirect_stdout(saida), redirect_stderr(erro):
            codigo = coleta.main(agora)
        return codigo, saida.getvalue(), erro.getvalue()

    def linhas(self):
        with self.csv.open(encoding='utf-8', newline='') as arquivo:
            return list(csv.DictReader(arquivo))

    def popula(self):
        self.assertEqual(self.rodar()[0], 0)
        return self.csv.read_bytes()

    def gravar_cache(self, ano, conteudo):
        self.cache.mkdir(parents=True, exist_ok=True)
        (self.cache / f'pautas_{ano}.json').write_text(json.dumps(conteudo), encoding='utf-8')

    def test_virada_brasilia(self):
        self.assertEqual(list(coleta.anos_da_coleta(ANTES)), [2025, 2026])
        self.assertEqual(list(coleta.anos_da_coleta(VIRADA)), [2025, 2026, 2027])

    def test_ano_novo_vazio_valido_preserva_historico(self):
        self.assertEqual(self.rodar(ANTES)[0], 0)
        esperado = self.csv.read_bytes()
        codigo, saida, _ = self.rodar()
        self.assertEqual(codigo, 0)
        self.assertIn('Ano 2027: 0 sessões válidas.', saida)
        self.assertEqual(self.csv.read_bytes(), esperado)
        self.assertNotIn('CPF', (self.cache / 'pautas_2025.json').read_text())

    def test_duas_sessoes_mesmo_dia_hora_compacta_e_urls_de_voto(self):
        self.fontes[2027] = feed(
            sessao(303, '15/01/2027 - 1230', 'Extraordinária'),
            sessao(302, '15/01/2027 - 10:00', 'Ordinária'),
        )
        self.assertEqual(self.rodar()[0], 0)
        linhas = self.linhas()
        self.assertEqual([(x['id_sessao'], x['hora']) for x in linhas[-2:]],
                         [('302', '10:00:00'), ('303', '12:30:00')])
        self.assertEqual([x['tem_votacao'] for x in linhas[-2:]], ['sim', 'sim'])
        self.assertTrue(linhas[-1]['url_votacao'].endswith('?votacao/303'))

    def test_falha_http_preserva_csv_sem_cache_novo(self):
        self.assertEqual(self.rodar(ANTES)[0], 0)
        antes = self.csv.read_bytes()
        self.fontes[2027] = HTTPError('https://example.invalid/', 503, 'teste', None, None)
        codigo, _, erro = self.rodar()
        self.assertEqual(codigo, 1)
        self.assertIn('consulta de 2027', erro)
        self.assertEqual(self.csv.read_bytes(), antes)
        self.assertFalse((self.cache / 'pautas_2027.json').exists())

    def test_feed_sem_lista_nao_e_vazio_valido(self):
        self.assertEqual(self.rodar(ANTES)[0], 0)
        antes = self.csv.read_bytes()
        self.fontes[2027] = {'Total': 0}
        codigo, _, erro = self.rodar()
        self.assertEqual(codigo, 1)
        self.assertIn('sem uma lista', erro)
        self.assertEqual(self.csv.read_bytes(), antes)

    def test_feed_parcial_nao_exclui_id_previamente_publicado(self):
        antes = self.popula()
        self.gravar_cache(2026, feed(sessao(209, '10/12/2026 - 10:00:00')))
        self.fontes[2026] = feed(sessao(209, '10/12/2026 - 10:00:00'))
        codigo, saida, erro = self.rodar()
        self.assertEqual(codigo, 1)
        self.assertIn('cache recusado', saida)
        self.assertIn('IDs: 201', erro)
        self.assertEqual(self.csv.read_bytes(), antes)

    def test_recusa_total_inconsistente_e_horario_fora_da_faixa(self):
        self.assertEqual(self.rodar(ANTES)[0], 0)
        antes = self.csv.read_bytes()
        for fonte, esperado in [
            ({'Lista': [], 'Total': 1}, 'total do SICAM'),
            (feed(sessao(307, '15/01/2027 - 2460')), 'hour must be in'),
            (feed(sessao(307, '15/01/2027 - 12:6')), 'hora da sessão inválida'),
            (feed(sessao(307, '15/01/2026 - 10:00:00')), 'data de 2026'),
        ]:
            with self.subTest(esperado=esperado):
                self.fontes[2027] = fonte
                codigo, _, erro = self.rodar()
                self.assertEqual(codigo, 1)
                self.assertIn(esperado, erro)
                self.assertEqual(self.csv.read_bytes(), antes)

    def test_recusa_id_repetido_entre_anos(self):
        self.assertEqual(self.rodar(ANTES)[0], 0)
        antes = self.csv.read_bytes()
        self.fontes[2027] = feed(sessao(201, '15/01/2027 - 12:00:00'))
        codigo, _, erro = self.rodar()
        self.assertEqual(codigo, 1)
        self.assertIn('repetido em anos diferentes', erro)
        self.assertEqual(self.csv.read_bytes(), antes)

    def test_falha_de_substituicao_mantem_csv_e_limpa_temporario(self):
        antes = self.popula()
        self.gravar_cache(2027, feed(sessao(307, '15/01/2027 - 12:00:00')))
        with patch.object(coleta.os, 'replace', side_effect=PermissionError('arquivo em uso')):
            codigo, _, erro = self.rodar()
        self.assertEqual(codigo, 1)
        self.assertIn('salvamento do CSV', erro)
        self.assertEqual(self.csv.read_bytes(), antes)
        self.assertEqual(list(self.out.glob('*.tmp')), [])


if __name__ == '__main__':
    unittest.main()
