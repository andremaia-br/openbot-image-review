"""Editor de camadas: qualquer revisor com link salva uma nova versão a partir da versão vigente."""
import base64
import json
import os
import struct
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from types import SimpleNamespace
from unittest.mock import patch

import camadas
import imagem
import nucleo as N

CONVIDADO = 'guest-key-abcdefghijklmnopqrstuvwxyz'


def png(w=16, h=16):
    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    data += chunk(b'IDAT', zlib.compress((b'\x00' + b'\xff\x00\x00\xff' * w) * h)) + chunk(b'IEND', b'')
    return data


def url(b):
    return 'data:image/png;base64,' + base64.b64encode(b).decode()


def mover(de, **k):
    return {'de': de, 'name': k.get('name', f'c{de}'), 'x': k.get('x', 1), 'y': k.get('y', 2),
            'rotation': k.get('rotation', 0), 'scale': k.get('scale', 1), 'blur': k.get('blur', 0)}


class CamadasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        N.configurar(tipo='imagem', dados=self.tmp.name, url='http://127.0.0.1/', web=os.path.join(os.path.dirname(imagem.__file__), 'web'),
                     rotulo='Revisão', cmd='revisao-imagem', obra='a peça', rodape='')
        self.rid = N.nova_pasta('Teste camadas')
        src = os.path.join(self.tmp.name, 'art.png')
        with open(src, 'wb') as f:
            f.write(png())
        v1 = imagem.preparar([src], N.pasta(self.rid, 'v1'))
        args = SimpleNamespace(titulo='Fixture', agente='ag', nome='Agente', rotina=None, onde=None, canal=None,
                               revisor='Ana', nota=None)
        self.principal = next(iter(N.nova(self.rid, args, v1)['revisores']))
        manifesto = {'feed': {'size': [16, 16], 'base': url(png()), 'layers': [
            {'name': 'Marca', 'src': url(png(4, 4)), 'x': -2, 'y': 3},
            {'name': 'Texto', 'src': url(png(2, 2)), 'x': 2, 'y': 2}]}}
        mf = os.path.join(self.tmp.name, 'manifesto.json')
        with open(mf, 'w') as f:
            json.dump(manifesto, f)
        imagem.cmd_editavel(SimpleNamespace(id=self.rid, versao=1, manifesto=mf))
        self.server = N.servidor('127.0.0.1', 0, imagem.rotas, imagem.ACOES, imagem.CAMPOS, servir=False,
                                 privado=imagem.camadas_privadas, especial=imagem.salvar_camadas)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        self.tmp.cleanup()

    def request(self, key, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(f'{self.base}/{key}/{path}', data=body,
                                     headers={'Content-Type': 'text/plain'} if body else {})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def salvar(self, key, versao, layers, tela=None):
        dados = {'versao_base': versao, 'quadros': [{'png': url(tela or png()), 'layers': layers}]}
        return self.request(key, 'api/salvar_camadas', dados)[0]

    def nomes(self, v):
        return [l['name'] for l in camadas.ler(imagem.manifesto_path(self.rid, v))['feed']['layers']]

    def ultima(self):
        return N.ultima(N.ler_rev(self.rid))

    def test_salvar_cria_versao_com_ordem_e_duplicacao(self):
        self.assertEqual(self.request(self.principal, 'api/camadas/v1')[0], 200)
        self.assertEqual(self.salvar(self.principal, 1, [mover(1, name='Texto'), mover(0, name='Marca'), mover(1, name='Texto 2')]), 200)
        self.assertEqual(self.nomes(2), ['Texto', 'Marca', 'Texto 2'])
        self.assertEqual(self.ultima(), 2)
        self.assertIn('editor de camadas', N.ler_rev(self.rid)['versoes'][-1]['nota'])
        # a segunda edição parte da v2
        self.assertEqual(self.salvar(self.principal, 2, [mover(1, name='Marca'), mover(0, name='Texto')]), 200)
        self.assertEqual(self.nomes(3), ['Marca', 'Texto'])

    def test_versao_antiga_e_recusada(self):
        self.assertEqual(self.salvar(self.principal, 1, [mover(0)]), 200)
        self.assertEqual(self.salvar(self.principal, 1, [mover(0)]), 409)
        self.assertEqual(self.request(self.principal, 'api/camadas/v1')[0], 403)
        self.assertEqual(self.ultima(), 2)

    def test_link_publico_tem_os_mesmos_poderes(self):
        N.mudar(self.rid, lambda r: r['revisores'].update({CONVIDADO: 'Convidado'}))
        self.assertEqual(self.request(CONVIDADO, 'api/camadas/v1')[0], 200)
        self.assertEqual(self.salvar(CONVIDADO, 1, [mover(0)]), 200)
        self.assertIn('Convidado', N.ler_rev(self.rid)['versoes'][-1]['nota'])

    def test_revisao_fechada_recusa(self):
        N.mudar(self.rid, lambda r: r.update(status='aprovada'))
        self.assertEqual(self.request(self.principal, 'api/camadas/v1')[0], 403)
        self.assertEqual(self.salvar(self.principal, 1, [mover(0)]), 409)

    def test_dados_invalidos_sao_recusados(self):
        for layers in ([], [mover(5)], [{**mover(0), 'scale': 0}], [{**mover(0), 'x': 'a'}], [{**mover(0), 'extra': 1}],
                       [mover(0)] * (camadas.MAX_CAMADAS + 1)):
            self.assertEqual(self.salvar(self.principal, 1, layers), 409, layers[:1])
        self.assertEqual(self.salvar(self.principal, 1, [mover(0)], tela=png(8, 8)), 409)  # tamanho diferente da base
        self.assertEqual(self.ultima(), 1)

    def test_falha_ao_gravar_nao_deixa_lixo(self):
        with patch.object(N, 'gravar', side_effect=OSError('disco cheio')):
            self.assertGreaterEqual(self.salvar(self.principal, 1, [mover(0)]), 400)
        sobras = [n for n in os.listdir(N.pasta(self.rid)) if n.startswith(('.upload-', '.nova-')) or n == 'v2']
        self.assertEqual(sobras, [])
        self.assertEqual(self.ultima(), 1)

    def test_manifesto_so_aceita_png(self):
        frame = {'size': [16, 16], 'base': url(png()), 'layers': [{'name': 'x', 'src': 'data:text/html;base64,PGI+', 'x': 0, 'y': 0}]}
        with self.assertRaises(N.Erro):
            camadas.validar({'feed': frame}, [(16, 16)])
        with self.assertRaises(N.Erro):
            camadas.validar({'feed': frame, 'stories': frame}, [(16, 16)])


if __name__ == '__main__':
    unittest.main()
