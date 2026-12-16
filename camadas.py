"""Manifestos raster editáveis. Nunca interpreta HTML ou scripts da peça."""
import base64
import json
import math
import os
import struct
import zlib

from nucleo import Erro

MAX_QUADROS = 8
MAX_CAMADAS = 32
MAX_PNG = 12 << 20
MAX_MANIFESTO = 24 << 20


def numero(x, limite=100000):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or abs(x) > limite:
        raise Erro('Número de camada inválido.')
    return x


def png(dado):
    if not isinstance(dado, str) or not dado.startswith('data:image/png;base64,'):
        raise Erro('Apenas PNG raster em data URL é aceito.')
    try:
        b = base64.b64decode(dado.split(',', 1)[1], validate=True)
    except (ValueError, base64.binascii.Error):
        raise Erro('PNG inválido.')
    if len(b) > MAX_PNG or len(b) < 33 or b[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR':
        raise Erro('PNG inválido ou grande demais.')
    w, h = struct.unpack('>II', b[16:24])
    if not 1 <= w <= 8192 or not 1 <= h <= 8192 or w * h > 16000000:
        raise Erro('Dimensões de PNG fora do limite.')
    pos, idat, fim = 8, False, False
    while pos < len(b):
        if pos + 12 > len(b):
            raise Erro('PNG truncado.')
        n = struct.unpack('>I', b[pos:pos + 4])[0]
        if n > MAX_PNG or pos + n + 12 > len(b):
            raise Erro('Bloco PNG inválido.')
        tipo = b[pos + 4:pos + 8]
        conteudo = b[pos + 8:pos + 8 + n]
        crc = struct.unpack('>I', b[pos + 8 + n:pos + 12 + n])[0]
        if zlib.crc32(tipo + conteudo) != crc:
            raise Erro('PNG com checksum inválido.')
        if pos == 8 and (tipo != b'IHDR' or n != 13):
            raise Erro('Cabeçalho PNG inválido.')
        idat |= tipo == b'IDAT'
        pos += n + 12
        if tipo == b'IEND':
            fim = True
            break
    if not idat or not fim or pos != len(b):
        raise Erro('PNG incompleto ou com dados adicionais.')
    return b, (w, h)


def validar(obj, tamanhos=None):
    if not isinstance(obj, dict) or not 1 <= len(obj) <= MAX_QUADROS:
        raise Erro('Manifesto: quadros inválidos.')
    if tamanhos is not None and len(obj) != len(tamanhos):
        raise Erro('O manifesto precisa conter todos os quadros na ordem.')
    out = {}
    for nome, quadro in obj.items():
        if not isinstance(nome, str) or not 1 <= len(nome) <= 60 or not isinstance(quadro, dict) or set(quadro) != {'size', 'base', 'layers'}:
            raise Erro('Manifesto: quadro inválido.')
        size, layers = quadro['size'], quadro['layers']
        if not isinstance(size, list) or len(size) != 2 or any(type(n) is not int for n in size) or not isinstance(layers, list) or not 1 <= len(layers) <= MAX_CAMADAS:
            raise Erro('Manifesto: tamanho ou camadas inválidos.')
        _, dims = png(quadro['base'])
        if tuple(size) != dims:
            raise Erro('Base PNG não corresponde ao tamanho declarado.')
        if tamanhos and dims != tuple(tamanhos[len(out)]):
            raise Erro('Tamanho do manifesto difere da versão.')
        ls = []
        for layer in layers:
            if not isinstance(layer, dict) or not {'name', 'src', 'x', 'y'} <= set(layer) or set(layer) - {'name', 'src', 'x', 'y', 'rotation', 'scale', 'blur'}:
                raise Erro('Camada inválida.')
            if not isinstance(layer['name'], str) or not 1 <= len(layer['name']) <= 80:
                raise Erro('Nome de camada inválido.')
            png(layer['src'])
            x, y = numero(layer['x']), numero(layer['y'])
            rotation, scale = numero(layer.get('rotation', 0), 36000), numero(layer.get('scale', 1), 100)
            blur = numero(layer.get('blur', 0), 100)
            if not .05 <= scale <= 20 or blur < 0:
                raise Erro('Escala ou desfoque de camada fora do limite.')
            ls.append({'name': layer['name'], 'src': layer['src'], 'x': x, 'y': y, 'rotation': rotation, 'scale': scale, 'blur': blur})
        out[nome] = {'size': size, 'base': quadro['base'], 'layers': ls}
    return out


def ler(path):
    with open(path, 'rb') as f:
        raw = f.read(MAX_MANIFESTO + 1)
    if len(raw) > MAX_MANIFESTO:
        raise Erro('Manifesto grande demais.')
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Erro('Manifesto JSON inválido.')


def gravar(path, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
    if len(raw) > MAX_MANIFESTO:
        raise Erro('Manifesto grande demais.')
    tmp = path + f'.{os.getpid()}.tmp'
    try:
        with open(tmp, 'wb') as f:
            f.write(raw)
        os.chmod(tmp, 0o640)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
