"""Núcleo das revisões no OpenBot: estado, apontamentos, envio, aviso ao agente, servidor do cartão e comandos comuns.

Cada revisão é uma pasta DADOS/<id>/ com revisao.json (estado), v<n>/ (versões) e ap/ (imagens de cada apontamento).
O cartão só abre com uma chave no caminho (https://.../<chave>/...); cada chave é de um revisor, que assina o que faz.
Um tipo de revisão (imagem, vídeo) chama `configurar` e monta as próprias ações e comandos com estas peças.
"""
import base64, contextlib, fcntl, html, json, os, re, secrets, sys, threading, time, unicodedata, urllib.error, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone
from urllib.parse import urlsplit

AUTOMACAO = os.environ.get('REVISAO_AUTOMACAO', os.path.expanduser('~/.config/OpenBot/automation'))
ABERTOS = ('rascunho', 'reaberto')  # o que o "Enviar" leva
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,60}')
CHAVE = re.compile(r'[A-Za-z0-9_-]{20,64}')
COR = re.compile(r'#[0-9a-fA-F]{6}')
MIME = {'.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.jpg': 'image/jpeg', '.m4a': 'audio/mp4'}
C = {}  # configuração do tipo: dados, url, web, rotulo ("Revisão de imagem"), cmd ("revisao-imagem"), obra ("a peça")


class Erro(Exception):
    pass


def configurar(**k):
    C.update(k)
    C['dados'] = os.path.abspath(C['dados'])


def agora():
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def ms():
    return int(time.time() * 1000)


# ---------- dados ----------

def pasta(rid, *p):
    return os.path.join(C['dados'], rid, *p)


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
    if not ID.fullmatch(rid or '') or not os.path.isfile(pasta(rid, 'revisao.json')):
        raise Erro(f"Revisão {rid!r} não existe (veja: {C['cmd']} lista).")
    return ler_rev(rid)


def ids():
    return sorted(os.listdir(C['dados'])) if os.path.isdir(C['dados']) else []


_chaves = {}  # chave -> id da revisão


def revisores(rid):
    with contextlib.suppress(OSError, ValueError, KeyError):
        return ler_rev(rid)['revisores']
    return {}


def por_chave(chave):
    """(id da revisão, nome do revisor) de uma chave, ou (None, None). Uma chave revogada deixa de valer na hora."""
    if not CHAVE.fullmatch(chave):
        return None, None
    rid = _chaves.get(chave)
    if not rid or chave not in revisores(rid):
        _chaves.clear()
        for d in ids():
            for k in revisores(d):
                _chaves[k] = d
        rid = _chaves.get(chave)
    nome = revisores(rid).get(chave) if rid else None
    return (rid, nome) if nome else (None, None)


def nova_pasta(titulo):
    os.makedirs(C['dados'], exist_ok=True)
    s = unicodedata.normalize('NFKD', titulo).encode('ascii', 'ignore').decode().lower()
    base = rid = re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:40] or 'revisao'
    k = 1
    while True:
        try:
            os.makedirs(pasta(rid))
            return rid
        except FileExistsError:
            k += 1
            rid = f'{base}-{k}'


def nova(rid, a, versao1, **extra):
    """Grava a revisão nova com a v1 já preparada e devolve o estado."""
    os.makedirs(pasta(rid, 'ap'), exist_ok=True)
    r = {'id': rid, 'tipo': C['tipo'], 'titulo': a.titulo, 'agente': a.agente, 'agente_nome': a.nome, 'rotina': a.rotina,
         'onde': a.onde, 'canal': a.canal, 'revisor': a.revisor, 'revisores': {secrets.token_urlsafe(24): a.revisor}, 'status': 'aberta',
         'criada': agora(), 'seq': 0, 'versoes': [{'n': 1, 'em': agora(), 'nota': a.nota, **versao1}], 'apontamentos': [], 'envios': [], **extra}
    gravar(rid, r)
    return r


def ultima(r):
    return r['versoes'][-1]['n']


def versao(r, n):
    v = next((v for v in r['versoes'] if v['n'] == n), None)
    if not v:
        raise Erro(f'A versão v{n} não existe.')
    return v


def achar(r, aid):
    c = next((c for c in r['apontamentos'] if c['id'] == aid), None)
    if not c:
        raise Erro(f'Apontamento {aid!r} não existe nesta revisão.')
    return c


def aberta(r):
    if r['status'] != 'aberta':
        raise Erro(f"{C['obra'].capitalize()} já foi aprovad{C['obra'][0]}.")


def tracos(x):
    if not isinstance(x, list) or len(x) > 300:
        raise Erro('Desenho inválido.')
    out = []
    for s in x:
        k = s.get('k', 'livre') if isinstance(s, dict) else None
        c = s.get('c') if isinstance(s, dict) else None
        p = s.get('p') if isinstance(s, dict) else None
        if k not in ('livre', 'seta', 'ret', 'elipse') or not isinstance(c, str) or not COR.fullmatch(c) \
                or not isinstance(p, list) or not 1 <= len(p) <= 3000:
            raise Erro('Desenho inválido.')
        out.append({'k': k, 'c': c, 'p': [[round(float(a), 4), round(float(b), 4)] for a, b in p]})
    return out


def jpeg(dado):
    """Bytes de um JPEG mandado pelo cartão como data URL, ou None."""
    if not isinstance(dado, str) or not dado.startswith('data:image/jpeg;base64,'):
        return None
    b = base64.b64decode(dado.split(',', 1)[1], validate=True)
    if not b.startswith(b'\xff\xd8') or len(b) > 8 << 20:
        raise Erro('Imagem inválida.')
    return b


def escrever(dst, dados):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = f'{dst}.{os.getpid()}.tmp'
    with open(tmp, 'wb') as f:
        f.write(dados)
    os.chmod(tmp, 0o644)
    os.replace(tmp, dst)


# ---------- aviso ao agente ----------

def acordar(r, texto):
    if not r.get('rotina'):
        raise Erro(f"O {r['agente_nome']} ainda não ligou esta revisão a uma rotina dele ({C['cmd']} ajustar {r['id']} --rotina ID).")
    with open(os.path.join(AUTOMACAO, 'url')) as f:
        base = f.read().strip()
    with open(os.path.join(AUTOMACAO, 'headers')) as f:
        nome, valor = f.read().strip().split(':', 1)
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


def onde(r):
    return (f"\nResponda em: {r['onde']}" if r.get('onde') else '') + no_canal(r)


def no_canal(r):
    """Leva o aviso ao canal da revisão: a rotina roda fora dele e não tem como postar lá."""
    if not r.get('canal'):
        return ''
    return (f"\nEsta revisão é do canal {r['canal']}. Se este aviso chegou fora do canal (numa rotina), não faça o trabalho aqui: "
            f"chame openbot.send_to_channel com channelId \"{r['canal']}\", recipientAgentIds [\"{r['agente']}\"] e este aviso inteiro como "
            f"texto, e termine o turno. Dentro do canal, faça o trabalho e poste o cartão ali.")


# ---------- ciclo de um apontamento ----------
# rascunho → (Enviar) enviado → (agente) corrigido → aprovado; corrigido ou aprovado → reaberto → (Enviar) enviado…
# `de` é quem tem o item pendente: o autor no rascunho, quem reabriu no reaberto. Cada revisor envia só os seus.

def salvar(r, d, quem, posicao):
    """Cria, edita ou reabre um apontamento. `posicao(r, d, v)` valida e devolve onde ele fica (tempo, quadro, ponto…)."""
    aberta(r)
    texto, strokes = str(d.get('texto') or '').strip()[:4000], tracos(d.get('strokes', []))
    v = int(d.get('v') or ultima(r))
    versao(r, v)
    pos = posicao(r, d, v)
    if not texto and not strokes and not pos.get('marca'):
        raise Erro('Escreva, marque ou desenhe algo.')
    pos.pop('marca', None)
    if d.get('id'):
        c = achar(r, d['id'])
        if d.get('reabrir') or c['status'] == 'reaberto':
            if c['status'] not in ('corrigido', 'aprovado', 'reaberto'):
                raise Erro('Só dá para reabrir o que foi corrigido ou aprovado.')
            if c['status'] == 'reaberto' and c['de'] != quem:
                raise Erro(f"Quem reabriu foi {c['de']}.")
            c.update(status='reaberto', reaberto=texto, strokes=strokes, v=v, de=quem, **pos)
        elif c['status'] == 'rascunho':
            if c['autor'] != quem:
                raise Erro(f"Este rascunho é de {c['autor']}.")
            c.update(texto=texto, strokes=strokes, v=v, **pos)
        else:
            raise Erro('Este apontamento já foi enviado.')
    else:
        r['seq'] += 1
        c = {'id': f"a{r['seq']}", 'v': v, **pos, 'texto': texto, 'autor': quem, 'de': quem, 'strokes': strokes, 'status': 'rascunho',
             'nota': None, 'reaberto': None, 'criado': agora(), 'historico': []}
        r['apontamentos'].append(c)
    c['atualizado'] = ms()
    return c


def apagar(r, d, quem):
    aberta(r)
    c = achar(r, d.get('id'))
    if c['status'] != 'rascunho' or c['autor'] != quem:
        raise Erro('Só dá para apagar um rascunho seu.')
    r['apontamentos'].remove(c)
    for f in os.listdir(pasta(r['id'], 'ap')):
        if f.split('.')[0].split('-')[0] == c['id']:
            os.remove(pasta(r['id'], 'ap', f))


def pendentes(r, quem):
    return [c for c in r['apontamentos'] if c['status'] in ABERTOS and c['de'] == quem]


def rodape(r):
    return (f"\nLeia com: {C['cmd']} ler {r['id']}\n{C['rodape'].format(id=r['id'], cmd=C['cmd'])}" + onde(r))


def enviar(r, d, quem):
    aberta(r)
    L = pendentes(r, quem)
    if not L:
        raise Erro('Não há apontamentos seus para enviar.')
    re_ = sum(c['status'] == 'reaberto' for c in L)
    fora = (f"\n{quem} revisa pelo link público, fora do OpenBot: não há conversa com essa pessoa; "
            f"a nova versão aparece no mesmo link quando você mandar.") if quem in r.get('links', []) else ''
    if not C.get('review_webhook'):
        acordar(r, f"{C['rotulo']} \"{r['titulo']}\" (id {r['id']}): {quem} enviou {len(L)} apontamento(s) sobre a v{ultima(r)}"
                   + (f", {re_} reaberto(s)" if re_ else '') + '.' + fora + rodape(r))
    for c in L:
        re1 = c['status'] == 'reaberto'
        c['historico'].append({'em': agora(), 'quem': quem, 'acao': 'reabriu' if re1 else 'enviou', 'v': c['v'],
                               'texto': c['reaberto'] if re1 else c['texto']})
        c['status'], c['atualizado'] = 'enviado', ms()
    envio = {'em': agora(), 'quem': quem, 'v': ultima(r), 'ids': [c['id'] for c in L]}
    if C.get('review_webhook'):
        envio['webhook_evento'] = novo_webhook_evento('rejected')
    r['envios'].append(envio)


def aprovar(r, d, quem):
    aberta(r)
    c = achar(r, d.get('id'))
    if c['status'] != 'corrigido':
        raise Erro(f"Só dá para aprovar o que o {r['agente_nome']} marcou como corrigido.")
    c['status'], c['atualizado'] = 'aprovado', ms()
    c['historico'].append({'em': agora(), 'quem': quem, 'acao': 'aprovou'})


def aprovar_tudo(r, d, quem):
    aberta(r)
    if any(c['status'] != 'aprovado' for c in r['apontamentos']):
        raise Erro('Ainda há apontamentos em aberto.')
    if not C.get('review_webhook'):
        acordar(r, f"{C['rotulo']} \"{r['titulo']}\" (id {r['id']}): {quem} aprovou a v{ultima(r)}. {C['obra'].capitalize()} está pront{C['obra'][0]}; "
                   f"a revisão está encerrada." + onde(r))
    concluir(r, quem)


def concluir(r, quem):
    """Registra uma conclusão sem depender da disponibilidade do destino opcional."""
    evento = novo_webhook_evento('approved')
    r.update(status='aprovada', concluida_em=evento['occurred_at'], conclusao_evento=evento,
             aprovada_em=evento['occurred_at'], aprovada_por=quem)


def novo_webhook_evento(outcome):
    ocorrido = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    return {'id': str(uuid.uuid4()), 'outcome': outcome, 'occurred_at': ocorrido}


def webhook_evento(evento):
    """Envia o evento salvo; falha externa não reverte a operação local."""
    cfg = C.get('review_webhook')
    if not cfg or not evento:
        return None
    payload = {'version': 1, 'id': evento['id'], 'type': 'review.completed',
               'occurred_at': evento['occurred_at'], 'outcome': evento['outcome'], 'source': 'image-review'}
    headers = {'Content-Type': 'application/json', 'Idempotency-Key': evento['id']}
    if cfg['token']:
        headers['Authorization'] = f"Bearer {cfg['token']}"
    req = urllib.request.Request(cfg['url'], data=json.dumps(payload, separators=(',', ':')).encode(),
                                 headers=headers, method='POST')
    try:
        opener = urllib.request.build_opener(_SemRedirecionamento)
        with opener.open(req, timeout=5):
            return {'delivered': True}
    except urllib.error.HTTPError as e:
        e.close()
        return {'delivered': False, 'error': f'HTTP {e.code}'}
    except (OSError, ValueError):
        return {'delivered': False, 'error': 'falha de conexão ou configuração'}


def webhook_conclusao(r):
    return webhook_evento(r.get('conclusao_evento'))


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configurar_webhook():
    url, token = os.environ.get('REVIEW_WEBHOOK_URL', '').strip(), os.environ.get('REVIEW_WEBHOOK_TOKEN', '')
    if not url:
        return None
    try:
        u = urlsplit(url)
        local = u.hostname in ('localhost', '127.0.0.1', '::1')
        _ = u.port  # valida porta fora do intervalo e formatos inválidos
        if (any(ord(c) < 32 or c.isspace() for c in url) or
                u.scheme not in (('http', 'https') if local else ('https',)) or not u.hostname or
                u.username or u.password or u.fragment):
            raise ValueError
        if token and ('\r' in token or '\n' in token):
            raise ValueError
    except ValueError:
        raise Erro('REVIEW_WEBHOOK_URL ou REVIEW_WEBHOOK_TOKEN inválido.')
    return {'url': url, 'token': token}


def corrigido(rid, aid, nota, pos=None):
    """O agente marca um apontamento enviado como corrigido na versão atual; `pos(r, c, n)` devolve a posição nova."""
    def fn(r):
        aberta(r)
        c = achar(r, aid)
        if c['status'] != 'enviado':
            raise Erro(f"{aid} está {c['status']}; só dá para marcar como corrigido o que foi enviado.")
        n = ultima(r)
        c.update(status='corrigido', nota=nota, v=n, atualizado=ms(), **(pos(r, c, n) if pos else {}))
        c['historico'].append({'em': agora(), 'quem': r['agente_nome'], 'acao': 'corrigiu', 'v': n, 'nota': nota})
    mudar(revisao(rid)['id'], fn)


# ---------- links públicos (revisores de fora do OpenBot) ----------
# Só o revisor principal convida e revoga, pelo cartão ou pelo agente (`link`). A chave nasce só nesse pedido.

def convidar(r, d, quem):
    aberta(r)
    if quem != r['revisor']:
        raise Erro('Só o revisor principal convida.')
    nome = ' '.join(str(d.get('nome') or '').split())[:60]
    if not nome:
        raise Erro('Escreva o nome de quem vai revisar.')
    links = r.setdefault('links', [])
    if nome in links:
        return
    if nome in r['revisores'].values():
        raise Erro(f'{nome} já revisa por dentro do OpenBot; use outro nome.')
    r['revisores'][secrets.token_urlsafe(24)] = nome
    links.append(nome)


def revogar(r, d, quem):
    if quem != r['revisor']:
        raise Erro('Só o revisor principal revoga.')
    nome = d.get('nome')
    if nome not in r.get('links', []):
        raise Erro(f'{nome} não tem link público nesta revisão.')
    for k in [k for k, n in r['revisores'].items() if n == nome]:
        del r['revisores'][k]
    r['links'].remove(nome)


def link(r, nome):
    return f"{C['url']}{chave_de(r, nome)}/"


def estado(r, quem, campos=()):
    base = ('id', 'v', 'texto', 'autor', 'de', 'strokes', 'status', 'nota', 'reaberto', 'atualizado')
    e = {'titulo': r['titulo'], 'agente': r['agente_nome'], 'eu': quem, 'status': r['status'], 'aprovada_em': r.get('aprovada_em'),
         'versoes': [{k: v.get(k) for k in ('n', 'meta', 'nota')} for v in r['versoes']],
         'apontamentos': [{k: c.get(k) for k in base + tuple(campos)} for c in r['apontamentos']]}
    if quem == r['revisor'] and C.get('url'):  # os links só aparecem para o revisor principal
        e['convites'] = [{'nome': n, 'url': link(r, n)} for n in r.get('links', [])]
    return e


# ---------- texto para o agente ----------

DESENHO = {'livre': 'traço', 'seta': 'seta', 'ret': 'retângulo', 'elipse': 'círculo'}
NOME_COR = {'#ff4d5e': 'vermelho', '#ffd21f': 'amarelo', '#ffffff': 'branco', '#2f7bff': 'azul'}


def desenho(s, w=None, h=None):
    """Descreve um traço em % (e em px, se o tamanho vier) a partir do canto de cima à esquerda."""
    def q(a, b, t):
        txt = f'{max(0, round(min(a, b) * 100))}–{min(100, round(max(a, b) * 100))}%'
        return txt + (f' ({round(max(0, min(a, b)) * t)}–{round(min(1, max(a, b)) * t)} px)' if t else '')
    xs, ys = [p[0] for p in s['p']], [p[1] for p in s['p']]
    lugar = f'x {q(min(xs), max(xs), w)}, y {q(min(ys), max(ys), h)}'
    if s['k'] == 'seta':
        (x1, y1), (x2, y2) = s['p'][:2]
        lugar = f'de ({round(x1 * 100)}%, {round(y1 * 100)}%) apontando para ({round(x2 * 100)}%, {round(y2 * 100)}%)'
    return f"{DESENHO[s['k']]} {NOME_COR.get(s['c'].lower(), s['c'])} {lugar}"


def historico(c):
    for h in c['historico']:
        if h['acao'] in ('enviou', 'reabriu'):
            yield f"  {h['quem']} ({h['acao']} na v{h['v']}): {h['texto'] or '(sem texto)'}"
        elif h['acao'] == 'corrigiu':
            yield f"  {h['quem']} (corrigiu na v{h['v']}): {h['nota']}"
        elif h['acao'] == 'aprovou':
            yield f"  {h['quem']} aprovou."


# ---------- servidor ----------

def servidor(host, porta, rotas, acoes, campos=(), servir=True):
    """`rotas(r, caminho)` devolve (arquivo, cache) para os arquivos do tipo; `acoes` são as ações POST do cartão."""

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

        def arquivo(self, path, cache):
            if not path or not os.path.isfile(path):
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
                self.send_header('Content-Type', MIME.get(os.path.splitext(path)[1], 'application/octet-stream'))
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
            _, chave, resto = (self.path.split('?', 1)[0].split('/', 2) + ['', ''])[:3]
            rid, quem = por_chave(chave)
            if not rid:
                self.corpo(404, b'')
            self.chave = chave
            return rid, quem, resto

        def do_GET(self):
            rid, quem, p = self.rota()
            if not rid:
                return
            if p == '':  # o link público: a tela inteira, fora do chat
                return self.corpo(200, tela(f"{C['url']}{self.chave}/", ler_rev(rid)['titulo']).encode(), 'text/html; charset=utf-8')
            if p == 'app.js':
                return self.arquivo(os.path.join(C['web'], 'app.js'), 'no-cache')
            r = ler_rev(rid)
            if p == 'api/estado':
                return self.json(200, estado(r, quem, campos))
            m = re.fullmatch(r'ap/(a\d+(?:-recorte)?)\.jpg', p)
            if m:  # o cartão muda a URL a cada edição
                return self.arquivo(pasta(rid, 'ap', m.group(1) + '.jpg'), 'max-age=31536000, immutable')
            self.arquivo(*(rotas(r, p) or (None, None)))

        do_HEAD = do_GET

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_POST(self):
            rid, quem, p = self.rota()
            if not rid:
                return
            acao = acoes.get(p[4:]) if p.startswith('api/') else None
            n = int(self.headers.get('Content-Length') or 0)
            if not acao or n > 12 << 20:
                self.close_connection = True
                return self.json(404 if not acao else 413, {'erro': 'pedido inválido'})
            try:
                d = json.loads(self.rfile.read(n) or b'{}')
                if not isinstance(d, dict):
                    raise ValueError
                r = ler_rev(rid)
                evento = r.get('conclusao_evento')
                repeticao = bool(C.get('review_webhook') and p == 'api/aprovar_tudo' and
                                 evento and evento['outcome'] == 'approved')
                envio_evento = None
                if p == 'api/enviar' and C.get('review_webhook') and not pendentes(r, quem) and r.get('envios'):
                    ultimo = next((envio for envio in reversed(r['envios']) if envio.get('quem') == quem), {})
                    if (ultimo.get('webhook_evento') or {}).get('outcome') == 'rejected':
                        repeticao, envio_evento = True, ultimo['webhook_evento']
                if not repeticao:
                    r = mudar(rid, lambda r: acao(r, d, quem))
                resposta = estado(r, quem, campos)
                if p == 'api/aprovar_tudo' and r.get('conclusao_evento'):
                    resposta['webhook_entrega'] = webhook_conclusao(r)
                elif p == 'api/enviar' and C.get('review_webhook'):
                    if not envio_evento and r.get('envios'):
                        envio_evento = r['envios'][-1].get('webhook_evento')
                    if envio_evento:
                        resposta['webhook_entrega'] = webhook_evento(envio_evento)
                self.json(200, resposta)
            except Erro as e:
                self.json(409, {'erro': str(e)})
            except (ValueError, TypeError, KeyError, StopIteration):
                self.json(400, {'erro': 'Pedido inválido.'})

        def log_message(self, fmt, *args):
            if getattr(self, 'command', None) != 'GET' or not getattr(self, 'path', '').endswith(('.jpg', '.m4a', '.json')):
                sys.stderr.write(re.sub(r'/[A-Za-z0-9_-]{20,64}/', '/<chave>/', fmt % args) + '\n')

    os.makedirs(C['dados'], exist_ok=True)
    httpd = ThreadingHTTPServer((host, porta), H)
    if servir:
        httpd.serve_forever()
    return httpd


# ---------- cartão e comandos comuns ----------

def tela(base, titulo=None):
    """HTML que carrega a tela do servidor: o cartão do chat (sem título) ou a página do link público (com título)."""
    pagina = titulo is not None
    extra = (f'<title>{html.escape(titulo)} · Revisão</title><meta name="robots" content="noindex,nofollow">'
             '<meta name="referrer" content="no-referrer"><style>html,body{background:#0f1115;color:#e8eaf0}</style>') if pagina else ''
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,'
            f'maximum-scale=1,user-scalable=no">{extra}</head><body><p style="opacity:.6">Carregando a revisão…</p>'
            f"<script>window.REVISAO={{base:'{base}',pagina:{'true' if pagina else 'false'}}}</script><script src=\"{base}app.js\"></script></body></html>")


def chave_de(r, quem):
    if not C.get('url'):
        raise Erro('Falta REVISAO_URL (endereço público do servidor, terminado em /).')
    chave = next((k for k, n in r['revisores'].items() if n == (quem or r['revisor'])), None)
    if not chave:
        raise Erro(f"{quem} não é revisor desta revisão (use: {C['cmd']} cartao {r['id']} --para \"{quem}\").")
    return chave


def cartao(r, quem=None):
    """HTML pequeno para o openbot.html_render: carrega a tela do servidor com a chave do revisor."""
    return tela(f"{C['url']}{chave_de(r, quem)}/")


def cmd_cartao(a):
    """Imprime o cartão de um revisor; com --para NOME, cria a chave dessa pessoa se ela ainda não tiver."""
    if a.para:
        def fn(r):
            if a.para not in r['revisores'].values():
                r['revisores'][secrets.token_urlsafe(24)] = a.para
        r = mudar(revisao(a.id)['id'], fn)
    else:
        r = revisao(a.id)
    print(cartao(r, a.para))


def cmd_link(a):
    """Link público de um revisor de fora do OpenBot, a pedido do revisor principal; --revogar corta o acesso na hora."""
    acao = revogar if a.revogar else convidar
    r = mudar(revisao(a.id)['id'], lambda r: acao(r, {'nome': a.para}, r['revisor']))
    if a.revogar:
        return print(f'Link de {a.para} revogado. Os comentários que essa pessoa já enviou continuam na revisão.')
    print(link(r, ' '.join(a.para.split())[:60]))


def cmd_ajustar(a):
    if any(v and not re.fullmatch(r'[\w-]+', v) for v in (a.rotina, a.canal)):
        raise Erro('--rotina e --canal são IDs do OpenBot.')

    def fn(r):
        for k in ('titulo', 'rotina', 'onde', 'canal', 'nome'):
            if getattr(a, k) is not None:
                r['agente_nome' if k == 'nome' else k] = getattr(a, k)
    r = mudar(revisao(a.id)['id'], fn)
    print(json.dumps({k: r.get(k) for k in ('id', 'titulo', 'agente_nome', 'rotina', 'onde', 'canal')}, ensure_ascii=False))


def cmd_lista(a):
    for rid in ids():
        with contextlib.suppress(OSError, ValueError, KeyError):
            r = ler_rev(rid)
            if a.agente and r['agente'] != a.agente:
                continue
            n = {}
            for c in r['apontamentos']:
                n[c['status']] = n.get(c['status'], 0) + 1
            print(f"{rid}\t{r['status']}\tv{ultima(r)}\t{r['agente_nome']}\t{r['titulo']}\t" + ', '.join(f'{v} {k}' for k, v in n.items()))


def args_nova(x):
    x.add_argument('--titulo', required=True)
    x.add_argument('--agente', required=True, help='seu ID de agente no OpenBot')
    x.add_argument('--nome', required=True, help='seu nome como aparece para o revisor')
    x.add_argument('--rotina', help='ID da sua rotina pausada que o "Enviar" dispara')
    x.add_argument('--onde', help='onde a revisão acontece (ex.: canal #campanha), para você responder lá')
    x.add_argument('--canal', help='ID do canal (openbot.list_channels) quando a revisão é de um canal: o aviso volta para lá')
    x.add_argument('--revisor', required=True, help='nome de quem revisa')
    x.add_argument('--nota', help='o que há nesta versão')


def validar_nova(a):
    if a.rotina and not re.fullmatch(r'[\w-]+', a.rotina) or a.canal and not re.fullmatch(r'[\w-]+', a.canal) or not re.fullmatch(r'[\w-]+', a.agente):
        raise Erro('--agente, --rotina e --canal são IDs do OpenBot.')


def comandos_comuns(s):
    x = s.add_parser('cartao', help='imprime o cartão (HTML) da revisão')
    x.add_argument('id')
    x.add_argument('--para', help='nome de outro revisor: cria a chave dele e imprime o cartão dele')
    x.set_defaults(f=cmd_cartao)
    x = s.add_parser('link', help='link público para alguém de fora do OpenBot revisar; o Enviar dessa pessoa avisa você')
    x.add_argument('id')
    x.add_argument('--para', required=True, help='nome de quem vai revisar; cada comentário sai com esse nome')
    x.add_argument('--revogar', action='store_true', help='corta o acesso desse link na hora')
    x.set_defaults(f=cmd_link)
    x = s.add_parser('ajustar', help='muda título, rotina, onde, canal ou o seu nome')
    x.add_argument('id')
    for k in ('titulo', 'rotina', 'onde', 'canal', 'nome'):
        x.add_argument('--' + k)
    x.set_defaults(f=cmd_ajustar)
    x = s.add_parser('lista', help='lista as revisões')
    x.add_argument('--agente')
    x.set_defaults(f=cmd_lista)


def rodar(p):
    a = p.parse_args()
    try:
        a.f(a)
    except Erro as e:
        sys.exit(f"{C['cmd']}: {e}")
