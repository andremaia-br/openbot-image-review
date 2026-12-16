import json
import http.client
import socket
import os
import subprocess
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import wave
from unittest.mock import patch

import imagem
import nucleo as N
import transcricao as T


class VoiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        N.configurar(tipo='imagem', dados=self.tmp.name, url='', web=os.path.join(os.path.dirname(__file__), '..', 'web'),
                     rotulo='Revisão de imagem', cmd='revisao-imagem', obra='a peça')
        self.key = 'fixture-reviewer-key-000000000'
        self.rid = 'voice-fixture'
        os.mkdir(N.pasta(self.rid))
        N.gravar(self.rid, {'id': self.rid, 'tipo': 'imagem', 'titulo': 'Fixture', 'agente': 'a', 'agente_nome': 'A',
                            'revisor': 'Pessoa', 'revisores': {self.key: 'Pessoa'}, 'status': 'aberta', 'seq': 0,
                            'versoes': [{'n': 1, 'meta': {'quadros': [{'tw': 1, 'th': 1, 'w': 1, 'h': 1}]}}],
                            'apontamentos': [], 'envios': []})
        os.mkdir(N.pasta(self.rid, 'v1'))
        with open(N.pasta(self.rid, 'v1', '1.jpg'), 'wb') as f: f.write(b'synthetic-frame')
        self.server = N.servidor('127.0.0.1', 0, imagem.rotas, imagem.ACOES, imagem.CAMPOS, servir=False)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.wav = os.path.join(self.tmp.name, 'fixture.wav')
        with wave.open(self.wav, 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b'\x01\x00' * 16000)
        with open(self.wav, 'rb') as f:
            self.audio = f.read()
        self.wrapper = os.path.join(self.tmp.name, 'transcrever')
        with open(self.wrapper, 'w') as f:
            f.write('#!/bin/sh\nprintf "Ajustar contraste\\n"\n')
        os.chmod(self.wrapper, 0o700)
        self.env = patch.dict(os.environ, {'REVISAO_TRANSCRIBER': self.wrapper})
        self.env.start(); self.addCleanup(self.env.stop)

    def post(self, action='transcrever', data=None, key=None, mime='audio/wav', headers=None):
        req = urllib.request.Request(f'http://127.0.0.1:{self.server.server_port}/{key or self.key}/api/{action}',
                                     data=self.audio if data is None else data,
                                     headers={'Content-Type': mime, **(headers or {})}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b'{}')

    def test_transcription_only_returns_text_then_normal_save(self):
        code, body = self.post()
        self.assertEqual((code, body), (200, {'texto': 'Ajustar contraste'}))
        ffmpeg = T.executaveis()[1]
        for formato, mime in [('webm', 'video/webm'), ('mp4', 'video/mp4'), ('ogg', 'application/ogg')]:
            converted = os.path.join(self.tmp.name, f'fixture.{formato}')
            codec = {'webm': 'libopus', 'mp4': 'aac', 'ogg': 'libopus'}[formato]
            subprocess.run([ffmpeg, '-nostdin', '-loglevel', 'error', '-i', self.wav, '-c:a', codec, '-y', converted], check=True)
            with open(converted, 'rb') as f:
                self.assertEqual(self.post(data=f.read(), mime=mime), (200, {'texto': 'Ajustar contraste'}))
        self.assertEqual(N.ler_rev(self.rid)['apontamentos'], [])
        sem_audio = os.path.join(self.tmp.name, 'sem-audio.webm')
        subprocess.run([ffmpeg, '-nostdin', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=16x16:r=1',
                        '-t', '1', '-an', '-c:v', 'libvpx', '-y', sem_audio], check=True)
        with open(sem_audio, 'rb') as f:
            self.assertEqual(self.post(data=f.read(), mime='video/webm')[0], 400)
        code, saved = self.post('salvar', json.dumps({'texto': body['texto'], 'q': 1}).encode(), mime='application/json')
        self.assertEqual(code, 200)
        self.assertEqual(saved['apontamentos'][0]['texto'], body['texto'])
        self.assertEqual(saved['apontamentos'][0]['status'], 'rascunho')
        self.assertFalse(any('audio' in name or 'entrada' in name for name in os.listdir(N.pasta(self.rid))))

    def test_limits_auth_closed_and_errors(self):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        conn.putrequest('POST', f'/{self.key}/api/transcrever')
        conn.putheader('Content-Type', 'audio/wav')
        conn.putheader('Content-Length', str(T.MAX_BYTES + 1))
        conn.endheaders()
        self.assertEqual(conn.getresponse().status, 413)
        conn.close()
        self.assertEqual(self.post(key='wrong-reviewer-key-00000000')[0], 404)
        conn = socket.create_connection(('127.0.0.1', self.server.server_port), timeout=5)
        conn.sendall(f'POST /{self.key}/api/transcrever HTTP/1.1\r\nHost: localhost\r\nContent-Type: audio/wav\r\nContent-Length: 100\r\n\r\n'.encode() + b'abc')
        conn.shutdown(socket.SHUT_WR)
        self.assertIn(b'400 Bad Request', conn.recv(1024))
        conn.close()
        self.assertEqual(self.post(mime='video/avi')[0], 415)
        self.assertEqual(self.post(data=b'invalid')[0], 400)
        with patch.object(T, 'executaveis', return_value=(None, None)):
            self.assertEqual(self.post()[0], 503)
        with patch.object(T, 'transcrever', side_effect=TimeoutError('A transcrição demorou demais.')):
            self.assertEqual(self.post()[0], 503)
        with patch.object(T, 'transcrever', side_effect=BlockingIOError('Ocupada')):
            self.assertEqual(self.post()[0], 429)
        def revoked(_data, _mime):
            N.mudar(self.rid, lambda r: r['revisores'].clear())
            return 'texto atrasado'
        with patch.object(T, 'transcrever', side_effect=revoked):
            self.assertEqual(self.post()[0], 403)
        N.mudar(self.rid, lambda r: r['revisores'].update({self.key: 'Pessoa'}))
        N.mudar(self.rid, lambda r: r.update(status='aprovada'))
        self.assertEqual(self.post()[0], 409)

    def test_silence_and_lock(self):
        with open(self.wrapper, 'w') as f:
            f.write('#!/bin/sh\nprintf "(sem fala detectada)\\n"\n')
        with self.assertRaisesRegex(ValueError, 'Nenhuma fala'):
            T.transcrever(self.audio, 'audio/wav')
        self.assertTrue(T._OCUPADO.acquire(False))
        try:
            with self.assertRaises(BlockingIOError): T.transcrever(self.audio, 'audio/wav')
        finally:
            T._OCUPADO.release()

    def test_transcriber_priority_and_explicit_override(self):
        adapter = os.path.join(self.tmp.name, 'transcrever-revisao')
        with open(adapter, 'w') as f: f.write('#!/bin/sh\nexit 0\n')
        os.chmod(adapter, 0o700)
        with patch.dict(os.environ, {'REVISAO_TRANSCRIBER': ''}), \
             patch.object(T.os.path, 'expanduser', side_effect=lambda p: adapter if p.endswith('/transcrever-revisao') else p):
            self.assertEqual(T.executaveis()[0], adapter)
        self.assertEqual(T.executaveis()[0], self.wrapper)

    def test_local_worker_synthetic_silence_when_installed(self):
        resources = '/Applications/OpenBot.app/Contents/Resources'
        host = os.path.join(resources, 'app.asar.unpacked/out/main/voice-transcription-host.js')
        addon = os.path.join(resources, 'voice/runtime/sherpa-onnx.node')
        vad = os.path.join(resources, 'voice/runtime/silero_vad_v5.onnx')
        adapter = os.path.join(os.path.dirname(__file__), '..', 'tools', 'transcrever-revisao')
        if not shutil.which('node') or not all(map(os.path.isfile, (host, addon, vad))):
            self.skipTest('worker local do OpenBot não instalado')
        env = {**os.environ, 'REVISAO_TRANSCRIBER_DIAG': '1'}
        result = subprocess.run([adapter, self.wav], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=20, env=env, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), '(sem fala detectada)')
        self.assertEqual(result.stderr, '')  # VAD vazio não deve acionar fallback.


if __name__ == '__main__':
    unittest.main()
