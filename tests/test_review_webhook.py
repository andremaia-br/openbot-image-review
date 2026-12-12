import json
import os
import tempfile
import threading
import unittest
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ['REVIEW_WEBHOOK_URL'] = ''
import imagem as image_review
import nucleo as N


class Receiver(BaseHTTPRequestHandler):
    received = []
    status = 204
    redirect = None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        type(self).received.append((body, self.headers.get('Idempotency-Key'), self.headers.get('Authorization')))
        self.send_response(type(self).status)
        if type(self).redirect:
            self.send_header('Location', type(self).redirect)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def log_message(self, *_):
        pass


class ReviewWebhookTest(unittest.TestCase):
    def setUp(self):
        Receiver.received = []
        Receiver.status = 204
        Receiver.redirect = None
        self.receiver = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
        self.receiver.daemon_threads = True
        self.receiver.block_on_close = False
        threading.Thread(target=self.receiver.serve_forever, daemon=True).start()
        class SecondaryReceiver(Receiver):
            received = []
        SecondaryReceiver.received = []
        self.secondary = ThreadingHTTPServer(('127.0.0.1', 0), SecondaryReceiver)
        self.secondary.daemon_threads = True
        self.secondary.block_on_close = False
        threading.Thread(target=self.secondary.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()
        N.configurar(tipo='imagem', dados=self.tmp.name, url='', web=self.tmp.name,
                     rotulo='Revisão de imagem', cmd='revisao-imagem', obra='a peça', rodape='')
        N.C['review_webhook'] = {'url': f'http://127.0.0.1:{self.receiver.server_port}/hook', 'token': 'synthetic-token'}
        self.rid = 'synthetic-review'
        self.key = 'synthetic-reviewer-key-00000000'
        os.makedirs(N.pasta(self.rid), exist_ok=True)
        with open(N.pasta(self.rid, 'revisao.json'), 'w') as f:
            json.dump({'id': self.rid, 'tipo': 'imagem', 'titulo': 'Fixture', 'agente': 'agent-example',
                       'agente_nome': 'Agente', 'rotina': 'routine-example', 'onde': '', 'canal': '',
                       'revisor': 'Reviewer', 'revisores': {self.key: 'Reviewer'}, 'status': 'aberta',
                       'criada': '2026-01-01T00:00:00Z', 'seq': 0,
                       'versoes': [{'n': 1, 'em': '2026-01-01T00:00:00Z'}], 'apontamentos': [], 'envios': []}, f)
        self.http = N.servidor('127.0.0.1', 0, image_review.rotas, image_review.ACOES,
                               image_review.CAMPOS, servir=False)
        self.http.daemon_threads = True
        self.http.block_on_close = False
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        N.AUTOMACAO = os.path.join(self.tmp.name, 'absent-openbot-automation')

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.receiver.shutdown()
        self.receiver.server_close()
        self.secondary.shutdown()
        self.secondary.server_close()
        self.tmp.cleanup()

    def post(self, action):
        req = urllib.request.Request(f'http://127.0.0.1:{self.http.server_port}/{self.key}/api/{action}',
                                     data=b'{}', headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(req) as response:
            return json.load(response)

    def test_approval_sends_minimal_event_and_stable_retry(self):
        first = self.post('aprovar_tudo')
        second = self.post('aprovar_tudo')
        self.assertEqual(first['status'], 'aprovada')
        self.assertEqual(first['webhook_entrega'], {'delivered': True})
        self.assertEqual(len(Receiver.received), 2)
        body, idem, auth = Receiver.received[0]
        self.assertEqual(set(body), {'version', 'id', 'type', 'occurred_at', 'outcome', 'source'})
        self.assertEqual(body['outcome'], 'approved')
        self.assertEqual(body['source'], 'image-review')
        self.assertEqual(str(uuid.UUID(body['id'])), body['id'])
        self.assertRegex(body['occurred_at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertEqual(idem, body['id'])
        self.assertEqual(auth, 'Bearer synthetic-token')
        self.assertEqual(Receiver.received[1], Receiver.received[0])
        self.assertEqual(second['webhook_entrega'], {'delivered': True})

    def test_http_failure_keeps_local_result_and_token_is_optional(self):
        Receiver.status = 503
        N.C['review_webhook']['token'] = ''
        result = self.post('aprovar_tudo')
        self.assertEqual(result['status'], 'aprovada')
        self.assertEqual(result['webhook_entrega'], {'delivered': False, 'error': 'HTTP 503'})
        self.assertEqual(Receiver.received[0][0]['outcome'], 'approved')
        self.assertIsNone(Receiver.received[0][2])

    def test_default_approval_keeps_openbot_notice(self):
        automation = os.path.join(self.tmp.name, 'automation')
        os.makedirs(automation)
        with open(os.path.join(automation, 'url'), 'w') as f:
            f.write(f'http://127.0.0.1:{self.receiver.server_port}')
        with open(os.path.join(automation, 'headers'), 'w') as f:
            f.write('X-Synthetic: fixture')
        N.AUTOMACAO = automation
        N.C['review_webhook'] = None
        result = self.post('aprovar_tudo')
        self.assertEqual(result['status'], 'aprovada')
        self.assertIsNone(result['webhook_entrega'])
        self.assertTrue(Receiver.received[0][0]['payload'].startswith('Revisão de imagem "Fixture" (id synthetic-review):'))

    def test_redirect_is_not_followed_or_forwarded(self):
        Receiver.status = 302
        Receiver.redirect = f'http://127.0.0.1:{self.secondary.server_port}/elsewhere'
        result = self.post('aprovar_tudo')
        self.assertEqual(result['status'], 'aprovada')
        self.assertEqual(result['webhook_entrega'], {'delivered': False, 'error': 'HTTP 302'})
        self.assertEqual(len(Receiver.received), 1)
        self.assertEqual(Receiver.received[0][2], 'Bearer synthetic-token')
        self.assertEqual(self.secondary.RequestHandlerClass.received, [])


if __name__ == '__main__':
    unittest.main()
