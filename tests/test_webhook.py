import http.server
import json
import os
import tempfile
import threading
import unittest
from unittest import mock

import revisao


class Receiver(http.server.BaseHTTPRequestHandler):
    requests = []
    status = 204
    redirect_to = None

    def do_POST(self):
        self.__class__.requests.append((dict(self.headers), json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
        self.send_response(self.__class__.status)
        if self.__class__.status in (301, 302, 303, 307, 308):
            self.send_header('Location', self.__class__.redirect_to)
        self.end_headers()

    def log_message(self, *_args):
        pass


class SecondaryReceiver(Receiver):
    requests = []
    status = 204


class WebhookFlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, 'reviews')
        os.mkdir(self.data)
        self.rid = 'synthetic-review'
        os.mkdir(os.path.join(self.data, self.rid))
        self.review_path = os.path.join(self.data, self.rid, 'revisao.json')
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        Receiver.requests = []
        Receiver.status = 204
        Receiver.redirect_to = None
        self.env = mock.patch.dict(os.environ, {
            'REVIEW_WEBHOOK_URL': f'http://127.0.0.1:{self.server.server_port}/hook',
            'REVIEW_WEBHOOK_TOKEN': 'synthetic-token',
        })
        self.env.start()
        self.data_patch = mock.patch.object(revisao, 'DADOS', self.data)
        self.data_patch.start()

    def tearDown(self):
        self.data_patch.stop()
        self.env.stop()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def write_review(self, review):
        with open(self.review_path, 'w') as f:
            json.dump(review, f)

    def test_approval_action_sends_only_safe_event_and_cleans_pending(self):
        os.mkdir(os.path.join(self.data, self.rid, 'v1'))
        review = {
            'id': self.rid, 'titulo': 'Synthetic review', 'status': 'aberta', 'revisor': 'Synthetic reviewer', 'agente_nome': 'Synthetic agent',
            'agente': 'synthetic-agent', 'versoes': [{'n': 1, 'meta': {}}],
            'apontamentos': [], 'envios': [],
        }
        self.write_review(review)
        openbot_config = os.path.join(self.tmp.name, 'no-openbot-config')
        with mock.patch.object(revisao, 'AUTOMACAO', openbot_config), mock.patch.object(revisao, 'limpar_cache'):
            revisao.mudar(self.rid, lambda r: revisao.a_aprovar_video(r, {}, None))
        self.assertFalse(os.path.exists(openbot_config))
        self.assertIsNone(revisao.entregar_pendentes(self.rid))
        headers, payload = Receiver.requests[0]
        self.assertEqual(set(payload), {'version', 'id', 'type', 'occurred_at', 'outcome', 'source'})
        self.assertEqual(payload['version'], 1)
        self.assertEqual(payload['type'], 'review.completed')
        self.assertEqual(payload['outcome'], 'approved')
        self.assertEqual(payload['source'], 'video-review')
        self.assertEqual(headers['Idempotency-Key'], payload['id'])
        self.assertEqual(headers['Authorization'], 'Bearer synthetic-token')
        self.assertTrue(payload['occurred_at'].endswith('Z'))
        self.assertEqual(revisao.ler_rev(self.rid)['status'], 'aprovada')
        self.assertEqual(revisao.ler_rev(self.rid)['_webhook_pending'], [])

    def test_reopening_is_not_terminal_but_sending_feedback_is_rejected(self):
        review = {
            'id': self.rid, 'status': 'aberta', 'revisor': 'Synthetic reviewer', 'versoes': [{'n': 1, 'meta': {}}],
            'envios': [], 'apontamentos': [{
                'id': 'a1', 'v': 1, 'status': 'corrigido', 'geral': True, 'historico': [], 'anexos': [], 'texto': 'Synthetic feedback',
            }],
        }
        self.write_review(review)
        revisao.mudar(self.rid, lambda r: revisao.a_salvar(r, {'id': 'a1', 'reabrir': True, 'texto': 'Synthetic change'}, None))
        saved = revisao.ler_rev(self.rid)
        self.assertEqual(saved['apontamentos'][0]['status'], 'reaberto')
        self.assertNotIn('_webhook_pending', saved)
        openbot_config = os.path.join(self.tmp.name, 'no-openbot-config')
        with mock.patch.object(revisao, 'AUTOMACAO', openbot_config):
            revisao.mudar(self.rid, lambda r: revisao.a_enviar(r, {}, None))
        self.assertFalse(os.path.exists(openbot_config))
        saved = revisao.ler_rev(self.rid)
        self.assertEqual(saved['apontamentos'][0]['status'], 'enviado')
        self.assertEqual(saved['_webhook_pending'][0]['outcome'], 'rejected')
        event_id = saved['_webhook_pending'][0]['id']
        self.assertIsNone(revisao.entregar_pendentes(self.rid))
        self.assertEqual(Receiver.requests[0][1]['id'], event_id)
        self.assertEqual(Receiver.requests[0][1]['outcome'], 'rejected')

    def test_failed_delivery_retries_identical_event_id_and_payload(self):
        self.write_review({'id': self.rid, '_webhook_pending': []})
        revisao.mudar(self.rid, lambda r: revisao.registrar_evento(r, 'approved'))
        Receiver.status = 503
        first_warning = revisao.entregar_pendentes(self.rid)
        self.assertIn('HTTP 503', first_warning)
        Receiver.status = 204
        self.assertIsNone(revisao.entregar_pendentes(self.rid))
        first_headers, first_payload = Receiver.requests[0]
        retry_headers, retry_payload = Receiver.requests[1]
        self.assertEqual(first_payload, retry_payload)
        self.assertEqual(first_headers['Idempotency-Key'], retry_headers['Idempotency-Key'])
        self.assertEqual(first_headers['Idempotency-Key'], first_payload['id'])

    def test_redirect_is_recoverable_and_never_forwards_bearer_to_secondary(self):
        secondary = http.server.ThreadingHTTPServer(('127.0.0.1', 0), SecondaryReceiver)
        secondary_receiver = secondary.RequestHandlerClass
        secondary_receiver.requests = []
        secondary_receiver.status = 204
        thread = threading.Thread(target=secondary.serve_forever, daemon=True)
        thread.start()
        try:
            self.write_review({'id': self.rid, '_webhook_pending': []})
            revisao.mudar(self.rid, lambda r: revisao.registrar_evento(r, 'approved'))
            Receiver.status = 302
            Receiver.redirect_to = f'http://127.0.0.1:{secondary.server_port}/secondary'
            warning = revisao.entregar_pendentes(self.rid)
            self.assertIn('HTTP 302', warning)
            self.assertTrue(Receiver.requests)
            self.assertIn('Bearer synthetic-token', Receiver.requests[0][0]['Authorization'])
            self.assertEqual(secondary_receiver.requests, [])
            self.assertEqual(len(revisao.ler_rev(self.rid)['_webhook_pending']), 1)
        finally:
            secondary.shutdown()
            secondary.server_close()


if __name__ == '__main__':
    unittest.main()
