"""Transcrição efêmera de áudio para o editor de revisão."""
import os
import shutil
import subprocess
import tempfile
import threading

MAX_BYTES = 4 << 20
FORMATOS = {'audio/webm': 'matroska', 'audio/mp4': 'mov', 'audio/x-m4a': 'mov', 'video/mp4': 'mov',
            'audio/m4a': 'mov', 'audio/ogg': 'ogg', 'application/ogg': 'ogg', 'audio/wav': 'wav',
            'audio/x-wav': 'wav', 'video/webm': 'matroska', 'audio/mpeg': 'mp3', 'audio/mp3': 'mp3'}
_OCUPADO = threading.Lock()


def executaveis():
    trans = os.environ.get('REVISAO_TRANSCRIBER')
    if not trans:
        trans = next((p for p in (os.path.expanduser('~/.local/bin/transcrever-revisao'),
                                  shutil.which('transcrever-revisao'), shutil.which('transcrever'),
                                  os.path.expanduser('~/.local/bin/transcrever'))
                      if p and os.path.isfile(p) and os.access(p, os.X_OK)), None)
    ffmpeg = os.environ.get('REVISAO_FFMPEG') or shutil.which('ffmpeg')
    return (trans if trans and os.path.isfile(trans) and os.access(trans, os.X_OK) else None,
            ffmpeg if ffmpeg and os.path.isfile(ffmpeg) and os.access(ffmpeg, os.X_OK) else None)


def disponivel():
    return all(executaveis())


def transcrever(dados, mime):
    formato = FORMATOS.get(mime.split(';', 1)[0].strip().lower())
    if not formato or not dados or len(dados) > MAX_BYTES:
        raise ValueError('Áudio inválido ou grande demais (limite de 4 MiB).')
    trans, ffmpeg = executaveis()
    if not trans or not ffmpeg:
        raise FileNotFoundError('Transcrição indisponível neste servidor. Escreva o comentário no campo.')
    if not _OCUPADO.acquire(blocking=False):
        raise BlockingIOError('Transcrição ocupada. Tente novamente em instantes.')
    try:
        with tempfile.TemporaryDirectory(prefix='revisao-audio-') as pasta:
            entrada, wav = os.path.join(pasta, 'entrada'), os.path.join(pasta, 'audio.wav')
            with open(entrada, 'wb') as f:
                f.write(dados)
            # Só arquivo local, demuxer conhecido e primeira trilha de áudio.
            cmd = [ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error', '-protocol_whitelist', 'file',
                   '-f', formato, '-i', entrada, '-map', '0:a:0', '-vn', '-sn', '-dn',
                   '-t', '60', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', '-f', 'wav', '-y', wav]
            try:
                feito = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25, check=False)
                if feito.returncode or not os.path.isfile(wav) or os.path.getsize(wav) <= 44:
                    raise ValueError('Áudio inválido ou sem trilha de voz.')
                resultado = subprocess.run([trans, wav], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                           text=True, timeout=120, check=False)
            except subprocess.TimeoutExpired:
                raise TimeoutError('A transcrição demorou demais. Tente um áudio menor.') from None
            if resultado.returncode:
                raise ValueError('Não foi possível transcrever este áudio.')
            texto = resultado.stdout.strip()
            if not texto or texto.lower() == '(sem fala detectada)':
                raise ValueError('Nenhuma fala foi reconhecida. Tente novamente ou escreva o comentário.')
            return texto[:4000]
    finally:
        _OCUPADO.release()
