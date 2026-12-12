#!/usr/bin/env python3
"""Revisão de vídeo no OpenBot: o servidor do cartão do chat e o comando `revisao` dos videomakers.

Cada revisão é uma pasta em DADOS/<id>/ com revisao.json (estado), v<n>/ (versões do vídeo), ap/ (imagem de cada apontamento)
e anexos/<apontamento>/ (arquivos que o revisor mandou para usar no vídeo).
O cartão só funciona com a chave da revisão no caminho: https://.../revisao/<chave>/...
O link público (revisao link) tem outra chave: quem é de fora do OpenBot diz o nome, comenta e envia; só vê e mexe no que é seu.
"""
import argparse, base64, contextlib, fcntl, html, json, mimetypes, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time, unicodedata, uuid
from datetime import datetime, timezone
import urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DADOS = os.environ.get('REVISAO_DADOS', os.path.expanduser('~/revisao-dados'))
URL = os.environ.get('REVISAO_URL', 'http://127.0.0.1:8095/')
WEB = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'web')
AUTOMACAO = os.environ.get('REVISAO_AUTOMACAO', os.path.expanduser('~/.config/OpenBot/automation'))
ABERTOS = ('rascunho', 'reaberto')  # o que o "Enviar" leva
CATEGORIAS = {'corte': 'Corte/ritmo', 'texto': 'Texto/legenda', 'motion': 'Motion/animação', 'som': 'Som/música',
              'cor': 'Cor/imagem', 'broll': 'B-roll/imagens de apoio', 'outro': 'Outro'}
TIPOS = {'.js': 'text/javascript; charset=utf-8', '.mp4': 'video/mp4', '.json': 'application/json', '.jpg': 'image/jpeg', '.m4a': 'audio/mp4'}
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,60}')
CHAVE = re.compile(r'[A-Za-z0-9_-]{20,64}')
ANEXO_MAX, ANEXOS_MAX = 1 << 30, 20  # por arquivo, por apontamento
PUBLICO_MAX = 5 << 30  # soma dos anexos que o link público aceita por revisão


class Erro(Exception):
    pass


def agora():
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def registrar_evento(r, outcome):
    if not os.environ.get('REVIEW_WEBHOOK_URL', '').strip():
        return
    evento = {'version': 1, 'id': str(uuid.uuid4()), 'type': 'review.completed',
              'occurred_at': datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z'),
              'outcome': outcome, 'source': 'video-review'}
    r.setdefault('_webhook_pending', []).append(evento)


class SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_WEBHOOK_HTTP = urllib.request.build_opener(SemRedirecionamento)


def webhook_url():
    url = os.environ.get('REVIEW_WEBHOOK_URL', '').strip()
    if not url:
        return None
    u = urllib.parse.urlsplit(url)
    local = u.hostname in ('localhost', '127.0.0.1', '::1')
    if (u.scheme != 'https' and not (u.scheme == 'http' and local)) or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise Erro('REVIEW_WEBHOOK_URL inválida; use HTTPS ou HTTP em loopback, sem credenciais, query ou fragmento.')
    return url


def entregar_pendentes(rid):
    url = webhook_url()
    if not url:
        return None
    r = revisao(rid)
    for evento in r.get('_webhook_pending', []):
        body = json.dumps(evento, separators=(',', ':')).encode()
        headers = {'Content-Type': 'application/json', 'Idempotency-Key': evento['id']}
        token = os.environ.get('REVIEW_WEBHOOK_TOKEN')
        if token:
            headers['Authorization'] = f'Bearer {token}'
        req = urllib.request.Request(url, data=body, headers=headers, method='POST')
        try:
            with _WEBHOOK_HTTP.open(req, timeout=10):
                pass
        except urllib.error.HTTPError as e:
            code = e.code
            e.close()
            return f'A decisão foi salva localmente, mas o webhook não confirmou a entrega (HTTP {code}); ela será tentada novamente.'
        except (urllib.error.URLError, TimeoutError, OSError):
            return 'A decisão foi salva localmente, mas o webhook não confirmou a entrega; ela será tentada novamente.'
        def marcar_entregue(atual):
            atual['_webhook_pending'] = [x for x in atual.get('_webhook_pending', []) if x['id'] != evento['id']]
        mudar(rid, marcar_entregue)
        r = revisao(rid)
    return None


# ---------- dados ----------

def pasta(rid, *p):
    return os.path.join(DADOS, rid, *p)


def ler_rev(rid):
    with open(pasta(rid, 'revisao.json')) as f:
        return json.load(f)


def gravar(rid, r):
    tmp = pasta(rid, f'.revisao.{os.getpid()}.{threading.get_ident()}')
    with open(tmp, 'w') as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o640)
    os.replace(tmp, pasta(rid, 'revisao.json'))


@contextlib.contextmanager
def trava(rid):
    with open(pasta(rid, '.trava'), 'a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def mudar(rid, fn):
    with trava(rid):
        r = ler_rev(rid)
        fn(r)
        gravar(rid, r)
        return r


def revisao(rid):
    if not ID.fullmatch(rid) or not os.path.isfile(pasta(rid, 'revisao.json')):
        raise Erro(f'Revisão {rid!r} não existe (veja: revisao lista).')
    return ler_rev(rid)


_chaves = {}


def por_chave(chave):
    """(id da revisão, é o link público?) ou (None, False)."""
    if not CHAVE.fullmatch(chave):
        return None, False
    for de_novo in (False, True):
        if de_novo:
            _chaves.clear()
            for d in os.listdir(DADOS) if os.path.isdir(DADOS) else []:
                with contextlib.suppress(OSError, ValueError, KeyError):
                    r = ler_rev(d)
                    _chaves[r['chave']] = d
                    if r.get('publica'):
                        _chaves[r['publica']] = d
        rid = _chaves.get(chave)
        with contextlib.suppress(OSError, ValueError, KeyError):
            r = ler_rev(rid) if rid else {}
            if chave in (r.get('chave'), r.get('publica')):
                return rid, chave == r.get('publica')
    return None, False


def ultima(r):
    return r['versoes'][-1]['n']


def meta(r, n):
    return next(v['meta'] for v in r['versoes'] if v['n'] == n)


def achar(r, aid, eu=None, qualquer=False):
    c = next((c for c in r['apontamentos'] if c['id'] == aid), None)
    if not c or not (meu(c, eu) or qualquer and ve(c, eu)):
        raise Erro(f'Apontamento {aid!r} não existe nesta revisão.')
    return c


def quadro_de(r, c):
    m = meta(r, c['v'])
    return min(m['frames'] - 1, int(c['t'] * m['fps'] + 1e-6))


def quadro_fim(r, c):
    m = meta(r, c['v'])
    return min(m['frames'] - 1, int(c['t2'] * m['fps'] + 1e-6))


def tc(seg, fps):
    f = int(seg * fps + 1e-6)
    s = int(f // fps)
    return f'{s // 60:02d}:{s % 60:02d}:{int(f - s * fps):02d}'


# ---------- vídeo ----------

def sonda(arq, *args):
    out = subprocess.run(['ffprobe', '-v', 'error', *args, '-of', 'json', arq], capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise Erro(f'Não consegui ler o vídeo {arq}: {out.stderr.strip()[:300]}')
    return json.loads(out.stdout).get('streams', [])


def ffmpeg(*args, timeout=3600):
    out = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *args], capture_output=True, text=True, timeout=timeout)
    if out.returncode:
        raise Erro(f'ffmpeg falhou: {out.stderr.strip()[:500]}')


def assistivel(video, dst):
    """O vídeo inteiro para o "Assistir": o próprio arquivo, só reempacotado com o índice no começo (toca enquanto baixa).
    Se o iPhone não tocar o formato (ProRes, H.264 10 bits...), vira H.264 em qualidade alta."""
    ss = sonda(video, '-show_entries', 'stream=codec_type,codec_name,pix_fmt')
    vs = next(s for s in ss if s['codec_type'] == 'video')
    au = [s['codec_name'] for s in ss if s['codec_type'] == 'audio'][:1]
    copia = (vs['codec_name'] == 'hevc' or vs['codec_name'] == 'h264' and vs.get('pix_fmt') in ('yuv420p', 'yuvj420p')) and au in ([], ['aac'])
    cod = (['-c', 'copy'] + (['-tag:v', 'hvc1'] if vs['codec_name'] == 'hevc' else []) if copia else
           ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k'])
    ffmpeg('-i', video, '-map', '0:v:0', '-map', '0:a:0?', *cod, '-movflags', '+faststart', dst)


def leve(vdir, m):
    """Versão leve para celular (HEVC, até 1080p, ~2 Mbps), feita em segundo plano, uma por vez e com prioridade baixa.
    leve.pct guarda "porcentagem pid" enquanto converte; quando termina, vira leve.mp4."""
    orig, pct = os.path.join(vdir, 'original.mp4'), os.path.join(vdir, 'leve.pct')
    dur = m['frames'] / m['fps']
    if os.path.isfile(os.path.join(vdir, 'leve.mp4')) or os.path.getsize(orig) * 8 / dur < 3.5e6:
        return  # já é leve: o original toca liso
    def marca(n):
        with open(pct + '.tmp', 'w') as f:
            f.write(f'{n} {os.getpid()}')
        os.replace(pct + '.tmp', pct)
    marca(0)
    os.nice(15)
    tmp = os.path.join(vdir, 'leve.tmp.mp4')
    try:
        with open(os.path.join(DADOS, '.leve.trava'), 'a') as t:
            fcntl.flock(t, fcntl.LOCK_EX)
            pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-progress', 'pipe:1', '-i', orig, '-map', '0:v:0', '-map', '0:a:0?',
                                   '-vf', "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2",
                                   '-c:v', 'libx265', '-preset', 'fast', '-crf', '26', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1',
                                   '-x265-params', 'log-level=error', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', tmp],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            ult = 0
            for linha in pr.stdout:
                if linha.startswith('out_time_us=') and linha[12:].strip().isdigit():
                    n = min(99, int(int(linha[12:]) / 1e6 / dur * 100))
                    if n > ult:
                        ult = n
                        marca(n)
            if pr.wait():
                raise Erro(f'ffmpeg falhou: {pr.stderr.read().strip()[:500]}')
            os.replace(tmp, os.path.join(vdir, 'leve.mp4'))
    finally:
        for f in (tmp, pct):
            with contextlib.suppress(FileNotFoundError):
                os.remove(f)


def fazer_leve(rid, n):
    """Dispara a versão leve num processo à parte: o comando volta na hora e o cartão mostra o progresso."""
    subprocess.Popen([sys.executable, '-I', os.path.realpath(__file__), 'leve', rid, str(n)], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(pasta(rid, f'v{n}', 'leve.log'), 'w'))


def assistir(rid, n):
    """O que o "Assistir" tem desta versão: original (pronto na hora) e leve ('pronto', a porcentagem ou None)."""
    vdir = pasta(rid, f'v{n}')
    if os.path.isfile(os.path.join(vdir, 'leve.mp4')):
        lv = 'pronto'
    else:
        try:
            pct, pid = open(os.path.join(vdir, 'leve.pct')).read().split()
            os.kill(int(pid), 0)
            lv = int(pct)
        except (OSError, ValueError):
            lv = None
    return {'original': os.path.isfile(os.path.join(vdir, 'original.mp4')), 'leve': lv}


def preparar(video, vdir):
    """Cópia leve do vídeo (lado maior até 1280, quadro-chave a cada 1 s), áudio à parte, capa, meta.json e o original para assistir."""
    if not os.path.isfile(video):
        raise Erro(f'Arquivo não encontrado: {video}')
    ss = sonda(video, '-show_entries', 'stream=codec_type,avg_frame_rate,r_frame_rate')
    vs = next((s for s in ss if s['codec_type'] == 'video'), None)
    if not vs:
        raise Erro(f'{video} não tem imagem.')
    som = any(s['codec_type'] == 'audio' for s in ss)
    try:
        a, b = (vs.get('avg_frame_rate') or vs['r_frame_rate']).split('/')
        fps = min(30, max(1, round(int(a) / int(b))))
    except (ValueError, ZeroDivisionError, KeyError):
        fps = 25
    os.makedirs(vdir)
    try:
        fonte = os.path.join(vdir, 'fonte.mp4')
        ffmpeg('-i', video, '-map', '0:v:0', '-an', '-vf',
               f"scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,fps={fps},format=yuv420p",
               '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-g', str(fps), '-movflags', '+faststart', fonte)
        if som:
            ffmpeg('-i', video, '-map', '0:a:0', '-vn', '-c:a', 'aac', '-b:a', '128k', '-ac', '2', os.path.join(vdir, 'audio.m4a'))
        ffmpeg('-t', '12', '-i', fonte, '-vf', "thumbnail=n=300,scale='min(960,iw)':-2", '-frames:v', '1', '-q:v', '3',
               os.path.join(vdir, 'capa.jpg'))
        s = sonda(fonte, '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=width,height,nb_read_packets')[0]
        w, h, n = int(s['width']), int(s['height']), int(s['nb_read_packets'])
        fw, fh = (400, round(400 * h / w / 2) * 2) if w >= h else (round(400 * w / h / 2) * 2, 400)
        m = {'fps': fps, 'frames': n, 'w': w, 'h': h, 'fw': fw, 'fh': fh, 'cols': 5, 'per': 25, 'sheets': (n + 24) // 25, 'audio': som}
        with open(os.path.join(vdir, 'meta.json'), 'w') as f:
            json.dump(m, f)
        for d in ('q', 'quadro'):
            os.makedirs(os.path.join(vdir, d))
        folhas(vdir, m)
        assistivel(video, os.path.join(vdir, 'original.mp4'))
        return m
    except BaseException:
        shutil.rmtree(vdir, ignore_errors=True)
        raise


def folhas(vdir, m):
    """Todas as folhas de uma vez, numa passada só pelo vídeo: pular para qualquer ponto não espera o ffmpeg."""
    tmp = tempfile.mkdtemp(dir=vdir)
    try:
        ffmpeg('-i', os.path.join(vdir, 'fonte.mp4'), '-vf', f"scale={m['fw']}:{m['fh']},tile={m['cols']}x{m['per'] // m['cols']}",
               '-q:v', '8', '-start_number', '0', os.path.join(tmp, '%04d.jpg'))
        for f in os.listdir(tmp):
            os.chmod(os.path.join(tmp, f), 0o644)
            os.replace(os.path.join(tmp, f), os.path.join(vdir, 'q', f))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


_gerando = threading.BoundedSemaphore(3)  # quadros pedidos na hora: no máximo 3 ffmpeg ao mesmo tempo


def gerar(vdir, m, dst, primeiro, *args):
    """Gera um quadro ou uma folha de quadros na primeira vez que é pedido; depois fica no cache da versão."""
    if os.path.exists(dst):
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = f'{dst}.{os.getpid()}.{threading.get_ident()}.jpg'
    with _gerando:
        if os.path.exists(dst):
            return
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f"{primeiro / m['fps']:.6f}", '-i', os.path.join(vdir, 'fonte.mp4'),
                        *args, '-frames:v', '1', tmp], timeout=60, capture_output=True)
    if os.path.exists(tmp):
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)


def quadro(vdir, m, n):  # quadro exato em resolução cheia, para a pausa e para o apontamento
    if 0 <= n < m['frames']:
        gerar(vdir, m, os.path.join(vdir, 'quadro', f'{n}.jpg'), n, '-q:v', '3')
    return os.path.join(vdir, 'quadro', f'{n}.jpg')


def folha(vdir, m, i):  # 1 s de quadros pequenos (5x5) para tocar
    if 0 <= i < m['sheets']:
        gerar(vdir, m, os.path.join(vdir, 'q', f'{i:04d}.jpg'), i * m['per'],
              '-vf', f"scale={m['fw']}:{m['fh']},tile={m['cols']}x{m['per'] // m['cols']}", '-q:v', '8')


# ---------- aviso ao videomaker ----------

def acordar(r, texto):
    if not r.get('rotina'):
        raise Erro(f"O {r['agente_nome']} ainda não ligou esta revisão a uma rotina dele (revisao ajustar {r['id']} --rotina ID).")
    base = open(os.path.join(AUTOMACAO, 'url')).read().strip()
    nome, valor = open(os.path.join(AUTOMACAO, 'headers')).read().strip().split(':', 1)
    req = urllib.request.Request(f"{base}/v1/agents/{r['agente']}/routines/{r['rotina']}/run", method='POST',
                                 data=json.dumps({'payload': texto}).encode(),
                                 headers={nome.strip(): valor.strip(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
    except urllib.error.HTTPError as e:
        raise Erro(f"O OpenBot não aceitou o aviso ao {r['agente_nome']} ({e.code}: {e.read(300).decode(errors='replace')}).")
    except OSError as e:
        raise Erro(f"Não consegui avisar o {r['agente_nome']}: {e}.")


APRENDER = ('Antes da próxima versão, guarde na sua skill ou na sua memória o que destes apontamentos vale para os próximos vídeos '
            '(gosto do revisor, ritmo, texto, som), não só para este.')


def rodape(r):
    return (f"\n{APRENDER}\nLeia com: revisao ler {r['id']}\n"
            f"Depois de corrigir: revisao versao {r['id']} VIDEO_NOVO.mp4, depois revisao corrigido {r['id']} AP \"o que mudou\" para cada apontamento, "
            f"e poste o cartão (revisao cartao {r['id']}) com o openbot.html_render." +
            (f"\nResponda em: {r['onde']}" if r.get('onde') else ''))


# ---------- ações do cartão ----------
# eu = None é o revisor do OpenBot (cartão do chat); no link público, eu = o código do navegador da pessoa ('' sem cookie).

def meu(c, eu):
    return c.get('dono') == eu


def ve(c, eu):
    return meu(c, eu) if eu is not None else not c.get('dono') or c['status'] != 'rascunho'


def quem(r, eu):
    if eu is None:
        return r['revisor']
    nome = r.get('convidados', {}).get(eu, {}).get('nome') if eu else None
    if not nome:
        raise Erro('Escreva seu nome antes de comentar.')
    return nome


def a_nome(r, d, eu):
    nome = re.sub(r'\s+', ' ', str(d.get('nome') or '')).strip()[:60]
    if eu is None or not eu or not nome:
        raise Erro('Escreva seu nome.')
    r.setdefault('convidados', {})[eu] = {'nome': nome, 'em': agora()}
    for c in r['apontamentos']:
        if meu(c, eu):
            c['autor'] = nome


def a_link(r, d, eu):
    if eu is not None:
        raise Erro('Só o revisor do OpenBot mexe no link público.')
    if d.get('desligar'):
        r.pop('publica', None)
    elif not r.get('publica'):
        r['publica'] = secrets.token_urlsafe(24)


def aberta(r):
    if r['status'] != 'aberta':
        raise Erro('Este vídeo já foi aprovado.')


def tracos(x):
    if not isinstance(x, list) or len(x) > 300:
        raise Erro('Desenho inválido.')
    out = []
    for s in x:
        k = s.get('k', 'livre') if isinstance(s, dict) else None
        c = s.get('c') if isinstance(s, dict) else None
        p = s.get('p') if isinstance(s, dict) else None
        if k not in ('livre', 'seta', 'ret', 'elipse') or not isinstance(c, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', c) \
                or not isinstance(p, list) or not 1 <= len(p) <= 3000:
            raise Erro('Desenho inválido.')
        out.append({'k': k, 'c': c, 'p': [[round(float(a), 4), round(float(b), 4)] for a, b in p]})
    return out


def categoria(x):
    if x in (None, ''):
        return None
    if x not in CATEGORIAS:
        raise Erro('Tipo de apontamento inválido.')
    return x


def fim(x, t, m):
    """Fim do trecho (s) ou None para um ponto; precisa vir depois do começo e caber no vídeo."""
    if x in (None, ''):
        return None
    x = float(x)
    if not t < x <= m['frames'] / m['fps']:
        raise Erro('O fim do trecho precisa vir depois do começo e dentro do vídeo.')
    return round(x, 4)


def imagem(r, c, dado):
    """Guarda em ap/<id>.jpg o quadro com o desenho (feito pelo cartão) ou, sem desenho, o quadro puro."""
    dst = pasta(r['id'], 'ap', f"{c['id']}.jpg")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    jpg, c['img_desenho'] = None, False
    if isinstance(dado, str) and dado.startswith('data:image/jpeg;base64,'):
        jpg = base64.b64decode(dado.split(',', 1)[1], validate=True)
        if not jpg.startswith(b'\xff\xd8') or len(jpg) > 6 << 20:
            raise Erro('Imagem inválida.')
        c['img_desenho'] = True
    else:
        src = quadro(pasta(r['id'], f"v{c['v']}"), meta(r, c['v']), quadro_de(r, c))
        if os.path.exists(src):
            jpg = open(src, 'rb').read()
    if jpg:
        tmp = dst + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(jpg)
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)


def a_salvar(r, d, eu):
    aberta(r)
    autor = quem(r, eu)
    texto, strokes = str(d.get('texto') or '').strip()[:4000], tracos(d.get('strokes', []))
    c = achar(r, d['id'], eu) if d.get('id') else None
    geral = c.get('geral', False) if c else bool(d.get('geral'))
    if geral:
        strokes = []
    if not texto and not strokes and not d.get('anexar') and not (c and c.get('anexos')):
        raise Erro('Escreva, desenhe ou anexe algo.')
    v = int(d.get('v') or ultima(r))
    meta(r, v)
    if c:
        if d.get('reabrir') or c['status'] == 'reaberto':
            if c['status'] not in ('corrigido', 'aprovado', 'reaberto'):
                raise Erro('Só dá para reabrir o que foi corrigido ou aprovado.')
            c.update(status='reaberto', reaberto=texto, strokes=strokes, v=v)
        elif c['status'] == 'rascunho':
            c.update(texto=texto, strokes=strokes)
        else:
            raise Erro('Este apontamento já foi enviado.')
        c.update(cat=categoria(d.get('cat')), t2=None if geral else fim(d.get('t2'), c['t'], meta(r, c['v'])))
    else:
        m = meta(r, v)
        t = 0.0 if geral else float(d.get('t', 0))
        if not 0 <= t <= m['frames'] / m['fps']:
            raise Erro('Tempo fora do vídeo.')
        cat, t2 = categoria(d.get('cat')), None if geral else fim(d.get('t2'), t, m)
        r['seq'] += 1
        c = {'id': f"a{r['seq']}", 'v': v, 't': round(t, 4), 't2': t2, 'cat': cat, 'texto': texto, 'autor': autor, 'strokes': strokes,
             'status': 'rascunho', 'nota': None, 'reaberto': None, 'criado': agora(), 'historico': [], 'geral': geral, 'anexos': []}
        if eu is not None:
            c['dono'] = eu
        r['apontamentos'].append(c)
    c['atualizado'] = int(time.time() * 1000)
    if not geral:
        imagem(r, c, d.get('img'))
    return c['id']


def a_apagar(r, d, eu):
    aberta(r)
    c = achar(r, d.get('id'), eu)
    if c['status'] != 'rascunho':
        raise Erro('Só dá para apagar o que ainda não foi enviado.')
    r['apontamentos'].remove(c)
    with contextlib.suppress(FileNotFoundError):
        os.remove(pasta(r['id'], 'ap', f"{c['id']}.jpg"))
    shutil.rmtree(pasta(r['id'], 'anexos', c['id']), ignore_errors=True)


def editavel(r, aid, eu):
    aberta(r)
    c = achar(r, aid, eu)
    if c['status'] not in ABERTOS:
        raise Erro('Este apontamento já foi enviado.')
    return c


def nome_anexo(nome):
    nome = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', '_', os.path.basename(str(nome or '').replace('\\', '/'))).strip(' .') or 'arquivo'
    base, ext = os.path.splitext(nome)
    return base[:100] + ext[:12]


def anexar(rid, aid, nome, rfile, n, eu):
    """Grava o corpo do pedido em anexos/<aid>/<nome> (fora da trava: um vídeo grande não segura o cartão)."""
    if not re.fullmatch(r'a\d+', aid) or not 0 < n <= ANEXO_MAX:
        raise Erro(f'O arquivo precisa ter até {ANEXO_MAX >> 20} MB.')
    with trava(rid):
        r = ler_rev(rid)
        if len(editavel(r, aid, eu).get('anexos', [])) >= ANEXOS_MAX:
            raise Erro(f'Até {ANEXOS_MAX} arquivos por apontamento.')
        if eu is not None and n + sum(a['tam'] for c in r['apontamentos'] for a in c.get('anexos', []) if c.get('dono')) > PUBLICO_MAX:
            raise Erro('O link público já recebeu o máximo de arquivos desta revisão. Fale com quem mandou o link.')
    d = pasta(rid, 'anexos', aid)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f'.envio-{secrets.token_hex(6)}')
    try:
        with open(tmp, 'wb') as f:
            while n > 0:
                b = rfile.read(min(1 << 20, n))
                if not b:
                    raise Erro('O envio do arquivo foi interrompido.')
                f.write(b)
                n -= len(b)
        os.chmod(tmp, 0o644)

        def fn(r):
            c = editavel(r, aid, eu)
            L = c.setdefault('anexos', [])
            usados, nm = {a['nome'] for a in L}, nome_anexo(nome)
            base, ext, k = *os.path.splitext(nm), 1
            while nm in usados:
                k += 1
                nm = f'{base} ({k}){ext}'
            os.replace(tmp, os.path.join(d, nm))
            L.append({'nome': nm, 'tam': os.path.getsize(os.path.join(d, nm)), 'enviado': False})
            c['atualizado'] = int(time.time() * 1000)
        return mudar(rid, fn)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(tmp)


def a_tirar_anexo(r, d, eu):
    c = editavel(r, d.get('id'), eu)
    a = next((a for a in c.get('anexos', []) if a['nome'] == d.get('nome')), None)
    if not a:
        raise Erro('Este arquivo não está no apontamento.')
    if a['enviado']:
        raise Erro('Este arquivo já foi enviado.')
    c['anexos'].remove(a)
    c['atualizado'] = int(time.time() * 1000)
    with contextlib.suppress(FileNotFoundError):
        os.remove(pasta(r['id'], 'anexos', c['id'], a['nome']))


def a_enviar(r, d, eu):
    aberta(r)
    autor = quem(r, eu)
    L = [c for c in r['apontamentos'] if c['status'] in ABERTOS and meu(c, eu)]
    if not L:
        raise Erro('Não há apontamentos para enviar.')
    re_ = sum(c['status'] == 'reaberto' for c in L)
    ger = sum(bool(c.get('geral')) for c in L)
    nax = sum(not a['enviado'] for c in L for a in c.get('anexos', []))
    cats = {}
    for c in L:
        if c.get('cat'):
            cats[CATEGORIAS[c['cat']]] = cats.get(CATEGORIAS[c['cat']], 0) + 1
    if not os.environ.get('REVIEW_WEBHOOK_URL', '').strip():
        acordar(r, f"Revisão de vídeo \"{r['titulo']}\" (id {r['id']}): {autor}" + (' (de fora do OpenBot, pelo link público)' if eu is not None else '') + f" enviou {len(L)} apontamento(s) "
               f"sobre a v{ultima(r)}" + (f", {re_} reaberto(s)" if re_ else '') +
               (' (' + ', '.join(f'{n} {k}' for k, n in cats.items()) + ')' if cats else '') +
               (f", {ger} sobre o vídeo inteiro" if ger else '') + (f", com {nax} arquivo(s) anexado(s) para usar" if nax else '') + '.' +
               ('\nQuem mandou não está no OpenBot: a resposta para essa pessoa é a nova versão e o "corrigido" de cada apontamento, '
                'que ela vê no mesmo link.' if eu is not None else '') + rodape(r))
    for c in L:
        for a in c.get('anexos', []):
            a['enviado'] = True
        c['historico'].append({'em': agora(), 'quem': autor, 'acao': 'reabriu' if c['status'] == 'reaberto' else 'enviou', 'v': c['v'],
                               'texto': c['reaberto'] if c['status'] == 'reaberto' else c['texto']})
        c['status'] = 'enviado'
    r['envios'].append({'em': agora(), 'v': ultima(r), 'ids': [c['id'] for c in L]})
    registrar_evento(r, 'rejected')


def a_aprovar(r, d, eu):
    aberta(r)
    c = achar(r, d.get('id'), eu, qualquer=eu is None)  # o revisor do OpenBot também aprova o que veio do link público
    if c['status'] != 'corrigido':
        raise Erro('Só dá para aprovar o que o videomaker marcou como corrigido.')
    c['status'] = 'aprovado'
    c['historico'].append({'em': agora(), 'quem': quem(r, eu), 'acao': 'aprovou'})
    c['atualizado'] = int(time.time() * 1000)


def a_aprovar_video(r, d, eu):
    aberta(r)
    if eu is not None:
        raise Erro('Quem aprova o vídeo inteiro é quem pediu o vídeo.')
    if any(c['status'] != 'aprovado' for c in r['apontamentos']):
        raise Erro('Ainda há apontamentos em aberto.')
    if not os.environ.get('REVIEW_WEBHOOK_URL', '').strip():
        acordar(r, f"Revisão de vídeo \"{r['titulo']}\" (id {r['id']}): {r['revisor']} aprovou a v{ultima(r)}. O vídeo está pronto; "
               f"a revisão está encerrada. Antes de entregar, guarde na sua skill ou na sua memória o que funcionou neste vídeo." + (f"\nResponda em: {r['onde']}" if r.get('onde') else ''))
    r.update(status='aprovada', aprovada_em=agora())
    registrar_evento(r, 'approved')
    limpar_cache(r)


def limpar_cache(r):
    for v in r['versoes']:
        for d in ('q', 'quadro'):
            p = pasta(r['id'], f"v{v['n']}", d)
            shutil.rmtree(p, ignore_errors=True)
            os.makedirs(p, exist_ok=True)


ACOES = {'salvar': a_salvar, 'apagar': a_apagar, 'enviar': a_enviar, 'aprovar': a_aprovar, 'aprovar_video': a_aprovar_video,
         'tirar_anexo': a_tirar_anexo, 'nome': a_nome, 'link': a_link}


def estado(r, eu=None):
    campos = ('id', 'v', 't', 't2', 'cat', 'texto', 'autor', 'strokes', 'status', 'nota', 'reaberto', 'atualizado', 'geral', 'anexos')
    out = {'titulo': r['titulo'], 'agente': r['agente_nome'], 'status': r['status'], 'publico': eu is not None,
           'aprovada_em': r.get('aprovada_em'), 'versoes': [{'n': v['n'], 'meta': v['meta'], 'nota': v.get('nota'), **assistir(r['id'], v['n'])}
                                                      for v in r['versoes']],
           'apontamentos': [{**{k: c.get(k) for k in campos}, 'meu': meu(c, eu)} for c in r['apontamentos'] if ve(c, eu)]}
    if eu is None:
        out.update(revisor=r['revisor'], link=f"{URL}{r['publica']}/" if r.get('publica') else None)
    else:
        out['nome'] = r.get('convidados', {}).get(eu, {}).get('nome') if eu else None
    return out


# ---------- servidor ----------

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'revisao'
    sys_version = ''

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Content-Length')
        super().end_headers()

    def corpo(self, code, dados=b'', tipo='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(dados)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(dados)

    def json(self, code, obj):
        self.corpo(code, json.dumps(obj, ensure_ascii=False).encode())

    def arquivo(self, path, cache, tipo=None, extra=()):
        if not os.path.isfile(path):
            return self.corpo(404, b'')
        with open(path, 'rb') as f:
            size = os.fstat(f.fileno()).st_size
            start, end, code = 0, size - 1, 200
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', (self.headers.get('Range') or '').strip())
            if m and m.group(1) + m.group(2):
                s, e = m.groups()
                start, end = (size - int(e), size - 1) if s == '' else (int(s), min(int(e), size - 1) if e else size - 1)
                start = max(start, 0)
                if start > end:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{size}')
                    self.send_header('Content-Length', '0')
                    return self.end_headers()
                code = 206
            self.send_response(code)
            self.send_header('Content-Type', tipo or TIPOS.get(os.path.splitext(path)[1], 'application/octet-stream'))
            for k, val in extra:
                self.send_header(k, val)
            self.send_header('Content-Length', str(end - start + 1))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', cache)
            if code == 206:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.end_headers()
            if self.command == 'HEAD':
                return
            f.seek(start)
            n = end - start + 1
            while n > 0:
                b = f.read(min(1 << 16, n))
                if not b:
                    break
                self.wfile.write(b)
                n -= len(b)

    def rota(self):
        """(id da revisão, resto do caminho, eu): eu é None no cartão do chat e o cookie da pessoa no link público."""
        _, chave, resto = (self.path.split('?', 1)[0].split('/', 2) + ['', ''])[:3]
        rid, publico = por_chave(chave)
        if not rid:
            self.corpo(404, b'')
        self.chave = chave
        m = re.search(r'(?:^|;)\s*rq=([A-Za-z0-9_-]{20,64})', self.headers.get('Cookie') or '')
        return rid, resto, (m.group(1) if m else '') if publico else None

    def pagina(self, r, eu):
        base = f'{URL}{self.chave}/'
        h = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,'
             f'viewport-fit=cover"><meta name="robots" content="noindex"><title>Revisão · {html.escape(r["titulo"])}</title></head>'
             f"<body><script>window.REVISAO={{base:'{base}',pagina:true}}</script><script src=\"{base}app.js\"></script></body></html>").encode()
        self.send_response(200)
        if eu == '':  # o navegador de quem abre o link público ganha um código: é assim que o servidor sabe o que é dele
            u = urllib.parse.urlsplit(URL)
            self.send_header('Set-Cookie', f'rq={secrets.token_urlsafe(24)}; Path={u.path}{self.chave}/; Max-Age=31536000; HttpOnly; SameSite=Lax'
                             + ('; Secure' if u.scheme == 'https' else ''))
        for k, val in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(h))), ('Cache-Control', 'no-store'),
                       ('X-Robots-Tag', 'noindex'), ('Referrer-Policy', 'no-referrer'), ('X-Content-Type-Options', 'nosniff')):
            self.send_header(k, val)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(h)

    def do_GET(self):
        rid, p, eu = self.rota()
        if not rid:
            return
        if p == 'app.js':
            return self.arquivo(os.path.join(WEB, 'app.js'), 'no-cache')
        r = ler_rev(rid)
        if p == '':
            return self.pagina(r, eu)
        if p == 'api/estado':
            return self.json(200, estado(r, eu))
        if p == 'capa.jpg':
            return self.arquivo(pasta(rid, f'v{ultima(r)}', 'capa.jpg'), 'no-cache')
        m = re.fullmatch(r'v(\d+)/(meta\.json|audio\.m4a|original\.mp4|leve\.mp4|capa\.jpg|q/(\d{4})\.jpg|quadro/(\d+)\.jpg)', p)
        if m and any(v['n'] == int(m.group(1)) for v in r['versoes']):
            n = int(m.group(1))
            vdir, mt = pasta(rid, f'v{n}'), meta(r, n)
            if m.group(3):
                folha(vdir, mt, int(m.group(3)))
            elif m.group(4):
                quadro(vdir, mt, int(m.group(4)))
            return self.arquivo(os.path.join(vdir, m.group(2)), 'max-age=31536000, immutable')
        m = re.fullmatch(r'ap/(a\d+)\.jpg', p)
        if m and any(c['id'] == m.group(1) and ve(c, eu) for c in r['apontamentos']):
            return self.arquivo(pasta(rid, 'ap', p[3:]), 'max-age=31536000, immutable')  # o cartão muda a URL a cada edição
        m = re.fullmatch(r'anexos/(a\d+)/([^/]+)', p)
        if m:
            aid, nome = m.group(1), urllib.parse.unquote(m.group(2))
            c = next((c for c in r['apontamentos'] if c['id'] == aid), None)
            if c and ve(c, eu) and any(a['nome'] == nome for a in c.get('anexos', [])):
                tipo = mimetypes.guess_type(nome)[0] or 'application/octet-stream'
                ver = tipo.startswith(('image/', 'video/', 'audio/')) and tipo != 'image/svg+xml' or tipo == 'application/pdf'
                disp = ('inline' if ver else 'attachment') + "; filename*=UTF-8''" + urllib.parse.quote(nome)
                return self.arquivo(pasta(rid, 'anexos', aid, nome), 'no-cache', tipo, (
                    ('Content-Disposition', disp), ('X-Content-Type-Options', 'nosniff'), ('Content-Security-Policy', 'sandbox')))
        self.corpo(404, b'')

    do_HEAD = do_GET

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_POST(self):
        rid, p, eu = self.rota()
        if not rid:
            return
        n = int(self.headers.get('Content-Length') or 0)
        m = re.fullmatch(r'api/anexo/(a\d+)', p)
        if m:
            q = urllib.parse.parse_qs(self.path.partition('?')[2])
            try:
                return self.json(200, estado(anexar(rid, m.group(1), q.get('nome', [''])[0], self.rfile, n, eu), eu))
            except Erro as e:
                self.close_connection = True
                return self.json(409, {'erro': str(e)})
        acao = ACOES.get(p[4:]) if p.startswith('api/') else None
        if not acao or n > 10 << 20:
            self.close_connection = True
            return self.json(404 if not acao else 413, {'erro': 'pedido inválido'})
        try:
            d = json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(d, dict):
                raise ValueError
            res = {}
            if eu == '':
                raise Erro('Recarregue a página (o navegador não guardou o acesso; veja se ele aceita cookies).')
            out = estado(mudar(rid, lambda r: res.update(id=acao(r, d, eu))), eu)
            if isinstance(res.get('id'), str):
                out['id'] = res['id']
            try:
                falha_webhook = entregar_pendentes(rid)
            except Erro as e:
                falha_webhook = f'A decisão foi salva localmente, mas a configuração do webhook é inválida: {e}'
            if falha_webhook:
                out['aviso_webhook'] = falha_webhook
            self.json(200, out)
        except Erro as e:
            self.json(409, {'erro': str(e)})
        except (ValueError, TypeError, KeyError, StopIteration):
            self.json(400, {'erro': 'Pedido inválido.'})

    def log_message(self, fmt, *args):
        if getattr(self, 'command', None) != 'GET' or not getattr(self, 'path', '').endswith(('.jpg', '.m4a', '.json')):
            msg = re.sub(r'/[A-Za-z0-9_-]{20,64}/', '/<chave>/', fmt % args)
            sys.stderr.write(f'{msg}\n')


# ---------- comando ----------

def cartao(r):
    base = f"{URL}{r['chave']}/"
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,'
            'maximum-scale=1,user-scalable=no"></head><body><p style="opacity:.6">Carregando a revisão…</p>'
            f"<script>window.REVISAO={{base:'{base}'}}</script><script src=\"{base}app.js\"></script></body></html>")


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:40] or 'video'


DESENHO = {'livre': 'traço', 'seta': 'seta', 'ret': 'retângulo', 'elipse': 'círculo'}
COR = {'#ff4d5e': 'vermelho', '#ffd21f': 'amarelo', '#ffffff': 'branco'}


def desenho(s):
    xs, ys = [p[0] for p in s['p']], [p[1] for p in s['p']]
    pc = lambda a, b: f'{max(0, round(min(a, b) * 100))}–{min(100, round(max(a, b) * 100))}%'
    onde = f"x {pc(min(xs), max(xs))}, y {pc(min(ys), max(ys))}"
    if s['k'] == 'seta':
        (x1, y1), (x2, y2) = s['p'][:2]
        onde = f'de ({round(x1 * 100)}%, {round(y1 * 100)}%) apontando para ({round(x2 * 100)}%, {round(y2 * 100)}%)'
    return f"{DESENHO[s['k']]} {COR.get(s['c'].lower(), s['c'])} {onde}"


def cmd_ler(a):
    r = revisao(a.id)
    L = sorted((c for c in r['apontamentos'] if c['status'] != 'rascunho'), key=lambda c: (not c.get('geral'), c['t']))
    if a.json:
        out = {k: r[k] for k in ('id', 'titulo', 'status', 'revisor', 'onde')}
        out['versao_atual'] = ultima(r)
        out['apontamentos'] = [{**{k: c[k] for k in ('id', 'v', 'texto', 'autor', 'status', 'nota', 'reaberto', 'strokes', 'historico')},
                                'video_inteiro': bool(c.get('geral')), 'link_publico': bool(c.get('dono')),
                                'anexos': [pasta(r['id'], 'anexos', c['id'], a['nome']) for a in c.get('anexos', [])],
                                'tipo': CATEGORIAS.get(c.get('cat')), 'segundos': c['t'], 'tempo': tc(c['t'], meta(r, c['v'])['fps']),
                                'quadro': quadro_de(r, c),
                                **({'fim_segundos': c['t2'], 'fim_tempo': tc(c['t2'], meta(r, c['v'])['fps']), 'fim_quadro': quadro_fim(r, c)}
                                   if c.get('t2') is not None else {}),
                                **({} if c.get('geral') else {'imagem': pasta(r['id'], 'ap', f"{c['id']}.jpg")})} for c in L]
        return print(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Revisão {r['id']}: \"{r['titulo']}\". Revisor: {r['revisor']}. Versão atual: v{ultima(r)}. "
          f"Situação: {'APROVADA' if r['status'] == 'aprovada' else 'aberta'}.")
    print('Tempo = minutos:segundos:quadro, em segundos e no número do quadro da versão indicada; "A → B" é um trecho, do começo ao fim. Posições do desenho: % da largura (x) e da altura (y), a partir do canto de cima à esquerda.')
    if not L:
        return print('\nNenhum apontamento enviado ainda.')
    falta = [c for c in L if c['status'] == 'enviado']
    print(f"\nA corrigir: {len(falta)}  ·  corrigidos esperando o revisor: {sum(c['status'] == 'corrigido' for c in L)}  ·  "
          f"aprovados: {sum(c['status'] == 'aprovado' for c in L)}")
    for c in L:
        m = meta(r, c['v'])
        tipo = f" · {CATEGORIAS[c['cat']]}" if c.get('cat') else ''
        if c.get('geral'):
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · VÍDEO INTEIRO (nota geral, sem ponto no tempo; feita na v{c['v']})")
        elif c.get('t2') is not None:
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · trecho {tc(c['t'], m['fps'])} → {tc(c['t2'], m['fps'])} "
                  f"({c['t']:.2f}–{c['t2']:.2f} s, quadros {quadro_de(r, c)}–{quadro_fim(r, c)} da v{c['v']})")
        else:
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · {tc(c['t'], m['fps'])} ({c['t']:.2f} s, quadro {quadro_de(r, c)} da v{c['v']})")
        if c.get('dono'):
            print(f"  Veio do link público: {c['autor']} não está no OpenBot e vê a sua resposta no link (versão nova e \"corrigido\").")
        for h in c['historico']:
            if h['acao'] in ('enviou', 'reabriu'):
                print(f"  {h['quem']} ({h['acao']} na v{h['v']}): {h['texto'] or '(sem texto, só desenho)'}")
            elif h['acao'] == 'corrigiu':
                print(f"  {h['quem']} (corrigiu na v{h['v']}): {h['nota']}")
            elif h['acao'] == 'aprovou':
                print(f"  {h['quem']} aprovou.")
        for s in c['strokes']:
            print(f'  Desenho: {desenho(s)}')
        for a in c.get('anexos', []):
            tam = f"{a['tam'] / 1e6:.1f} MB" if a['tam'] >= 1e5 else f"{max(1, round(a['tam'] / 1e3))} KB"
            print(f"  Arquivo anexado para usar ({tam}): {pasta(r['id'], 'anexos', c['id'], a['nome'])}")
        if not c.get('geral'):
            print(f"  Imagem do quadro{' inicial' if c.get('t2') is not None else ''}{' com o desenho' if c.get('img_desenho') else ''}: {pasta(r['id'], 'ap', c['id'] + '.jpg')}")
    print(rodape(r))


def cmd_nova(a):
    if a.rotina and not re.fullmatch(r'[\w-]+', a.rotina) or not re.fullmatch(r'[\w-]+', a.agente):
        raise Erro('--agente e --rotina são IDs do OpenBot.')
    os.makedirs(DADOS, exist_ok=True)
    base = rid = slug(a.titulo)
    k = 1
    while os.path.exists(pasta(rid)):
        k += 1
        rid = f'{base}-{k}'
    os.makedirs(pasta(rid))
    try:
        m = preparar(a.video, pasta(rid, 'v1'))
    except BaseException:
        shutil.rmtree(pasta(rid), ignore_errors=True)
        raise
    os.makedirs(pasta(rid, 'ap'))
    r = {'id': rid, 'titulo': a.titulo, 'agente': a.agente, 'agente_nome': a.nome, 'rotina': a.rotina, 'onde': a.onde,
         'revisor': a.revisor, 'chave': a.chave or secrets.token_urlsafe(24), 'status': 'aberta', 'criada': agora(), 'seq': 0,
         'versoes': [{'n': 1, 'em': agora(), 'origem': os.path.abspath(a.video), 'nota': a.nota, 'meta': m}],
         'apontamentos': [], 'envios': []}
    gravar(rid, r)
    fazer_leve(rid, 1)
    print(f'Revisão criada: {rid}. Poste este HTML com o openbot.html_render:\n', file=sys.stderr)
    print(cartao(r))


def cmd_versao(a):
    r = revisao(a.id)
    aberta(r)
    tmp = pasta(a.id, f'.nova-{os.getpid()}')
    m = preparar(a.video, tmp)  # fora da trava: o revisor continua usando o cartão enquanto converte
    with trava(a.id):
        r = ler_rev(a.id)
        n = ultima(r) + 1
        os.rename(tmp, pasta(a.id, f'v{n}'))
        r['versoes'].append({'n': n, 'em': agora(), 'origem': os.path.abspath(a.video), 'nota': a.nota, 'meta': m})
        gravar(a.id, r)
    fazer_leve(a.id, n)
    falta = [c['id'] for c in r['apontamentos'] if c['status'] == 'enviado']
    print(f"v{n} pronta na revisão {a.id}." + (f" Marque o que corrigiu: revisao corrigido {a.id} AP \"o que mudou\" (abertos: {', '.join(falta)})." if falta else '') +
          ' Depois poste este HTML com o openbot.html_render:\n', file=sys.stderr)
    print(cartao(r))


def cmd_corrigido(a):
    def fn(r):
        aberta(r)
        c = achar(r, a.ap, qualquer=True)
        if c['status'] != 'enviado':
            raise Erro(f"{a.ap} está {c['status']}; só dá para marcar como corrigido o que foi enviado.")
        n = ultima(r)
        t = c['t'] if a.tempo is None or c.get('geral') else a.tempo
        m = meta(r, n)
        if not 0 <= t <= m['frames'] / m['fps']:
            raise Erro('--tempo fora da duração da versão atual.')
        if c.get('t2') is not None:
            c['t2'] = round(min(m['frames'] / m['fps'], c['t2'] + t - c['t']), 4)
            if c['t2'] <= t:
                c['t2'] = None
        c.update(status='corrigido', nota=a.nota, v=n, t=round(t, 4), atualizado=int(time.time() * 1000))
        c['historico'].append({'em': agora(), 'quem': r['agente_nome'], 'acao': 'corrigiu', 'v': n, 'nota': a.nota})
    mudar(revisao(a.id)['id'], fn)
    print(f'{a.ap} marcado como corrigido.')


def cmd_ajustar(a):
    if a.rotina and not re.fullmatch(r'[\w-]+', a.rotina):
        raise Erro('--rotina é um ID do OpenBot.')

    def fn(r):
        for k in ('titulo', 'rotina', 'onde', 'revisor', 'nome'):
            if getattr(a, k) is not None:
                r['agente_nome' if k == 'nome' else k] = getattr(a, k)
    r = mudar(revisao(a.id)['id'], fn)
    print(json.dumps({k: r.get(k) for k in ('id', 'titulo', 'agente_nome', 'rotina', 'onde', 'revisor')}, ensure_ascii=False))


def cmd_link(a):
    def fn(r):
        if a.desligar:
            r.pop('publica', None)
        elif a.novo or not r.get('publica'):
            r['publica'] = secrets.token_urlsafe(24)
    r = mudar(revisao(a.id)['id'], fn)
    print('Link público desligado: quem tinha o link não entra mais.' if a.desligar else f"{URL}{r['publica']}/")


def cmd_cartao(a):
    print(cartao(revisao(a.id)))


def cmd_lista(a):
    ids = sorted(os.listdir(DADOS)) if os.path.isdir(DADOS) else []
    for rid in ids:
        with contextlib.suppress(OSError, ValueError, KeyError):
            r = ler_rev(rid)
            if a.agente and r['agente'] != a.agente:
                continue
            n = {}
            for c in r['apontamentos']:
                n[c['status']] = n.get(c['status'], 0) + 1
            print(f"{rid}\t{r['status']}\tv{ultima(r)}\t{r['agente_nome']}\t{r['titulo']}\t" + ', '.join(f'{v} {k}' for k, v in n.items()))


def cmd_leve(a):
    r = revisao(a.id)
    vdir = pasta(a.id, f'v{a.n}')
    if not os.path.isfile(os.path.join(vdir, 'original.mp4')):
        if not a.de:
            raise Erro(f'v{a.n} não tem original.mp4: passe --de VIDEO (o mesmo arquivo da versão).')
        assistivel(a.de, os.path.join(vdir, 'original.mp4'))
    leve(vdir, meta(r, a.n))


def cmd_servir(a):
    os.makedirs(DADOS, exist_ok=True)
    ThreadingHTTPServer((a.host, a.porta), H).serve_forever()


def main():
    p = argparse.ArgumentParser(prog='revisao', description='Revisão de vídeo no OpenBot (cartão no chat).')
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('nova', help='cria a revisão de um vídeo e imprime o cartão (HTML)')
    x.add_argument('video')
    x.add_argument('--titulo', required=True)
    x.add_argument('--agente', required=True, help='seu ID de agente no OpenBot')
    x.add_argument('--nome', default='Videomaker', help='seu nome como aparece para o revisor')
    x.add_argument('--rotina', help='ID da sua rotina pausada que o "Enviar" dispara')
    x.add_argument('--onde', help='onde a revisão acontece (ex.: canal #video-institucional), para você responder lá')
    x.add_argument('--revisor', default=os.environ.get('REVISAO_REVISOR', 'Revisor'))
    x.add_argument('--nota', help='o que há nesta versão')
    x.add_argument('--chave', help=argparse.SUPPRESS)
    x.set_defaults(f=cmd_nova)
    x = s.add_parser('versao', help='envia uma nova versão do vídeo e imprime o cartão')
    x.add_argument('id')
    x.add_argument('video')
    x.add_argument('--nota')
    x.set_defaults(f=cmd_versao)
    x = s.add_parser('ler', help='lista os apontamentos enviados, com tempo, texto, desenho e imagem')
    x.add_argument('id')
    x.add_argument('--json', action='store_true')
    x.set_defaults(f=cmd_ler)
    x = s.add_parser('corrigido', help='marca um apontamento como corrigido na versão atual')
    x.add_argument('id')
    x.add_argument('ap')
    x.add_argument('nota')
    x.add_argument('--tempo', type=float, help='novo tempo (s) do ponto na versão atual, se mudou')
    x.set_defaults(f=cmd_corrigido)
    x = s.add_parser('ajustar', help='muda título, rotina, onde, revisor ou nome')
    x.add_argument('id')
    for k in ('titulo', 'rotina', 'onde', 'revisor', 'nome'):
        x.add_argument('--' + k)
    x.set_defaults(f=cmd_ajustar)
    x = s.add_parser('link', help='imprime o link público, para quem é de fora do OpenBot comentar e enviar')
    x.add_argument('id')
    g = x.add_mutually_exclusive_group()
    g.add_argument('--novo', action='store_true', help='troca o link (o antigo para de funcionar)')
    g.add_argument('--desligar', action='store_true', help='desliga o link público')
    x.set_defaults(f=cmd_link)
    x = s.add_parser('cartao', help='imprime o cartão (HTML) da revisão')
    x.add_argument('id')
    x.set_defaults(f=cmd_cartao)
    x = s.add_parser('lista', help='lista as revisões')
    x.add_argument('--agente')
    x.set_defaults(f=cmd_lista)
    x = s.add_parser('leve', help='prepara o vídeo do "Assistir" (o nova e o versao já fazem isso sozinhos)')
    x.add_argument('id')
    x.add_argument('n', type=int)
    x.add_argument('--de', help='o arquivo da versão, se ela é anterior ao "Assistir"')
    x.set_defaults(f=cmd_leve)
    x = s.add_parser('servir', help='roda o servidor do cartão')
    x.add_argument('host')
    x.add_argument('porta', type=int)
    x.set_defaults(f=cmd_servir)
    a = p.parse_args()
    try:
        a.f(a)
    except Erro as e:
        sys.exit(f'revisao: {e}')


if __name__ == '__main__':
    main()
