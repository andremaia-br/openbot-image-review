#!/usr/bin/env python3
"""Revisão de imagem no OpenBot: o servidor do cartão e o comando `revisao-imagem` dos agentes que fazem imagens.

Uma revisão é uma peça de 1 ou mais quadros (imagem única, carrossel, série). Cada versão traz o conjunto inteiro:
v<n>/<q>.<ext> (original), v<n>/<q>.jpg (tela, até 2560 px), v<n>/<q>-mini.jpg e v<n>/capa.jpg.
Cada apontamento é de um quadro e tem ponto (x, y), desenho e texto; ap/<id>.jpg é o quadro com o desenho e
ap/<id>-recorte.jpg é a área marcada.
"""
import argparse, base64, contextlib, json, os, re, select, shutil, subprocess, sys, tempfile, time, urllib.parse, uuid

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import nucleo as N  # noqa: E402
import camadas  # noqa: E402
from nucleo import Erro  # noqa: E402

N.configurar(tipo='imagem', dados=os.environ.get('REVISAO_DADOS', 'dados'), url=os.environ.get('REVISAO_URL', ''),
             web=os.path.join(os.path.dirname(os.path.realpath(__file__)), 'web'),
             rotulo='Revisão de imagem', cmd='revisao-imagem', obra='a peça',
             rodape='Depois de corrigir: {cmd} versao {id} IMAGENS... (o conjunto inteiro, na ordem), depois {cmd} corrigido {id} AP '
                    '"o que mudou" para cada apontamento, e poste o cartão ({cmd} cartao {id}) com o openbot.html_render.')
EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff')
TELA, MINI, CAPA = 2560, 480, 960
FFMPEG = ['ffmpeg', '-nostdin', '-v', 'error', '-y']


def ffmpeg(*args, saida=False):
    out = subprocess.run([*FFMPEG, *args], capture_output=True, timeout=300)
    if out.returncode:
        raise Erro(f"ffmpeg falhou: {out.stderr.decode(errors='replace').strip()[:400]}")
    return out.stdout if saida else None


def medir(arq):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'json', arq],
                         capture_output=True, text=True, timeout=60)
    s = (json.loads(out.stdout or '{}').get('streams') or [{}])[0] if not out.returncode else {}
    if not s.get('width'):
        raise Erro(f'Não consegui ler a imagem {arq}.')
    return s['width'], s['height']


def jpg(src, dst, lado, q=3):
    """Cópia em JPG com o lado maior até `lado`; transparência vira cinza neutro."""
    ffmpeg('-i', src, '-filter_complex',
           f"[0:v]scale='min({lado},iw)':'min({lado},ih)':force_original_aspect_ratio=decrease,format=rgba,split[a][b];"
           "[b]drawbox=c=0x808080@1:t=fill:replace=1[c];[c][a]overlay,format=yuvj444p[v]",
           '-map', '[v]', '-frames:v', '1', '-q:v', str(q), dst)
    os.chmod(dst, 0o644)


# ---------- documentos: PDF vira páginas; página web (endereço, .html, .svg) vira captura no computador e no celular ----------

DOC_MAX = 100  # páginas de um PDF
CHROME = os.environ.get('REVISAO_CHROME') or next((p for p in ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                                                               shutil.which('google-chrome'), shutil.which('chromium'), shutil.which('chromium-browser'))
                                                   if p and os.path.exists(p)), None)
WEB = ('.html', '.htm', '.svg')


def pdf(src, pasta):
    """Uma PNG por página (150 dpi), com o Ghostscript em modo seguro."""
    gs = shutil.which('gs')
    if not gs:
        raise Erro('Para revisar PDF, instale o Ghostscript (gs).')
    out = subprocess.run([gs, '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=png16m', '-r150', '-dTextAlphaBits=4', '-dGraphicsAlphaBits=4',
                          f'-dLastPage={DOC_MAX}', f"-sOutputFile={os.path.join(pasta, 'p-%03d.png')}", src], capture_output=True, timeout=600)
    paginas = sorted(f for f in os.listdir(pasta) if f.startswith('p-'))
    if out.returncode or not paginas:
        raise Erro(f"Não consegui abrir o PDF {src}: {out.stderr.decode(errors='replace').strip()[:300]}")
    return [os.path.join(pasta, f) for f in paginas]


class Chrome:
    """O Chrome sem janela, falando pelo protocolo de depuração num par de pipes (fd 3 entra, fd 4 sai)."""

    def __init__(self, perfil):
        if not CHROME:
            raise Erro('Para revisar página web, instale o Google Chrome (ou indique em REVISAO_CHROME).')
        (a, self.w), (self.r, b) = os.pipe(), os.pipe()
        self.p = subprocess.Popen([CHROME, '--headless=new', '--remote-debugging-pipe', f'--user-data-dir={perfil}', '--no-first-run',
                                   '--no-default-browser-check', '--hide-scrollbars', '--mute-audio', 'about:blank'],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(3, 4),
                                  preexec_fn=lambda: (lambda x, y: (os.dup2(x, 3), os.dup2(y, 4)))(os.dup(a), os.dup(b)))  # cópias antes: a ou b podem já ser o 3 ou o 4
        os.close(a), os.close(b)
        self.n, self.buf, self.eventos = 0, b'', []

    def ler(self, prazo):
        while b'\0' not in self.buf:
            if not select.select([self.r], [], [], max(0, prazo - time.monotonic()))[0]:
                raise Erro('O Chrome demorou demais para responder.')
            pedaco = os.read(self.r, 1 << 20)
            if not pedaco:
                raise Erro('O Chrome fechou no meio da captura.')
            self.buf += pedaco
        m, self.buf = self.buf.split(b'\0', 1)
        return json.loads(m)

    def __call__(self, metodo, sessao=None, espera=60, **params):
        self.n += 1
        os.write(self.w, json.dumps({'id': self.n, 'method': metodo, 'params': params, **({'sessionId': sessao} if sessao else {})}).encode() + b'\0')
        prazo = time.monotonic() + espera
        while True:
            m = self.ler(prazo)
            if m.get('id') == self.n:
                if 'error' in m:
                    raise Erro(f"Chrome: {m['error'].get('message')}")
                return m.get('result', {})
            self.eventos.append(m.get('method'))

    def esperar(self, evento, espera):
        prazo = time.monotonic() + espera
        while evento not in self.eventos:
            self.eventos.append(self.ler(prazo).get('method'))

    def fechar(self):
        with contextlib.suppress(Exception):
            self('Browser.close', espera=5)
        with contextlib.suppress(Exception):
            self.p.wait(timeout=5)
        if self.p.poll() is None:
            self.p.kill()
        os.close(self.r), os.close(self.w)


ROLAR = '''(async () => { for (let y = 0; y < document.documentElement.scrollHeight && y < 40000; y += innerHeight) { scrollTo(0, y); await new Promise(r => setTimeout(r, 120)) }
  scrollTo(0, 0); await new Promise(r => setTimeout(r, 400)) })()'''


def capturar(url, largura, pasta, nome):
    """A página inteira na largura pedida (até 600 px, emula um celular, em 2x), cortada em partes de altura legível."""
    celular = largura <= 600
    k, alto = (2, 900) if celular else (1, 1200)
    with tempfile.TemporaryDirectory() as perfil:
        c = Chrome(perfil)
        try:
            sid = c('Target.attachToTarget', targetId=c('Target.createTarget', url='about:blank')['targetId'], flatten=True)['sessionId']
            c('Emulation.setDeviceMetricsOverride', sid, width=largura, height=alto, deviceScaleFactor=k, mobile=celular)
            if celular:
                c('Emulation.setUserAgentOverride', sid, userAgent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
                                                                   '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
            c('Page.enable', sid)
            c.eventos.clear()
            nav = c('Page.navigate', sid, url=url)
            if nav.get('errorText'):
                raise Erro(f"Não consegui abrir {url}: {nav['errorText']}")
            c.esperar('Page.loadEventFired', 60)
            c('Runtime.evaluate', sid, espera=60, expression=ROLAR, awaitPromise=True)  # imagens que só carregam ao rolar
            m = c('Page.getLayoutMetrics', sid)['cssContentSize']
            h = min(int(m['height']), 16000 // k)
            png = base64.b64decode(c('Page.captureScreenshot', sid, espera=120, format='png', captureBeyondViewport=True,
                                     clip={'x': 0, 'y': 0, 'width': largura, 'height': h, 'scale': 1})['data'])
        finally:
            c.fechar()
    inteira = os.path.join(pasta, f'{nome}.png')
    with open(inteira, 'wb') as f:
        f.write(png)
    W, H = medir(inteira)
    parte = W * 2 if celular else round(W * 16 / 9)  # cada parte cabe na tela de revisão sem virar uma tira fina
    if H <= parte * 1.25:
        return [inteira]
    saidas = []
    for i, y in enumerate(range(0, H, parte), 1):
        dst = os.path.join(pasta, f'{nome}-{i:02d}.png')
        ffmpeg('-i', inteira, '-vf', f'crop={W}:{min(parte, H - y)}:0:{y}', '-frames:v', '1', dst)
        saidas.append(dst)
    return saidas


def entradas(lista, pasta, larguras=(1440, 390)):
    """Transforma documentos em imagens: devolve (arquivos de imagem, nomes que o revisor vê)."""
    arqs, nomes = [], []
    for k, e in enumerate(lista):
        ext = os.path.splitext(urllib.parse.urlsplit(e).path if re.match(r'https?://', e) else e)[1].lower()
        if re.match(r'https?://', e) or ext in WEB:
            if not re.match(r'https?://', e) and not os.path.isfile(e):
                raise Erro(f'Arquivo não encontrado: {e}')
            url = e if re.match(r'https?://', e) else 'file://' + urllib.parse.quote(os.path.abspath(e))
            base = urllib.parse.urlsplit(e).netloc if re.match(r'https?://', e) else os.path.basename(e)
            for w in larguras:
                partes = capturar(url, w, pasta, f'{k}-{w}')
                tela = 'celular' if w <= 600 else 'computador'
                arqs += partes
                nomes += [f'{base} · {tela}' + (f' {i}/{len(partes)}' if len(partes) > 1 else '') for i in range(1, len(partes) + 1)]
        elif ext == '.pdf':
            if not os.path.isfile(e):
                raise Erro(f'Arquivo não encontrado: {e}')
            sub = os.path.join(pasta, f'{k}-pdf')
            os.makedirs(sub)
            pags = pdf(e, sub)
            arqs += pags
            nomes += [f'{os.path.basename(e)} · p. {i}' for i in range(1, len(pags) + 1)]
        else:
            arqs.append(e)
            nomes.append(os.path.basename(e))
    return arqs, nomes


def larguras(x):
    try:
        L = tuple(int(v) for v in x.split(','))
        assert L and all(200 <= v <= 3840 for v in L)
        return L
    except (ValueError, AssertionError):
        raise argparse.ArgumentTypeError('use larguras em px separadas por vírgula, entre 200 e 3840 (ex.: 1440,390)')


def preparar_entradas(lista, vdir, a):
    with tempfile.TemporaryDirectory() as tmp:
        arqs, nomes = entradas(lista, tmp, a.larguras)
        v = preparar(arqs, vdir, nomes)
    v['origem'] = [e if re.match(r'https?://', e) else os.path.abspath(e) for e in lista]
    return v


def preparar(imagens, vdir, nomes=None):
    if not imagens:
        raise Erro('Mande pelo menos uma imagem.')
    for i in imagens:
        if not os.path.isfile(i):
            raise Erro(f'Arquivo não encontrado: {i}')
        if os.path.splitext(i)[1].lower() not in EXT:
            raise Erro(f"{i}: formato não aceito ({', '.join(EXT + ('.pdf',) + WEB)} ou endereço http/https).")
    os.makedirs(vdir)
    try:
        quadros = []
        for q, src in enumerate(imagens, 1):
            w, h = medir(src)
            ext = os.path.splitext(src)[1].lower()
            shutil.copyfile(src, os.path.join(vdir, f'{q}{ext}'))
            jpg(src, os.path.join(vdir, f'{q}.jpg'), TELA)
            jpg(src, os.path.join(vdir, f'{q}-mini.jpg'), MINI, 5)
            if q == 1:
                jpg(src, os.path.join(vdir, 'capa.jpg'), CAPA, 4)
            tw, th = medir(os.path.join(vdir, f'{q}.jpg'))
            quadros.append({'w': w, 'h': h, 'tw': tw, 'th': th, 'ext': ext, 'nome': nomes[q - 1] if nomes else os.path.basename(src)})
        return {'meta': {'quadros': quadros}, 'origem': [os.path.abspath(i) for i in imagens]}
    except BaseException:
        shutil.rmtree(vdir, ignore_errors=True)
        raise


def quadros(r, v):
    return N.versao(r, v)['meta']['quadros']


def qd(r, v, q):
    Q = quadros(r, v)
    if not 1 <= q <= len(Q):
        raise Erro(f'A v{v} não tem o quadro {q}.')
    return Q[q - 1]


# ---------- apontamento ----------

def posicao(r, d, v):
    q = int(d.get('q') or 1)
    qd(r, v, q)
    x, y = d.get('x'), d.get('y')
    if x is None or y is None:
        return {'q': q, 'x': None, 'y': None}
    x, y = float(x), float(y)
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise Erro('Ponto fora da imagem.')
    return {'q': q, 'x': round(x, 4), 'y': round(y, 4), 'marca': True}


def area(c, m):
    """Caixa (0..1) do que foi marcado, com folga, para o recorte; None se só há texto."""
    pts = [p for s in c['strokes'] for p in s['p']] + ([[c['x'], c['y']]] if c.get('x') is not None else [])
    if not pts:
        return None
    W, H = m['tw'], m['th']
    xs, ys = [p[0] * W for p in pts], [p[1] * H for p in pts]
    x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
    folga = max(.05 * max(W, H), .15 * max(x2 - x1, y2 - y1))
    x1, x2, y1, y2 = x1 - folga, x2 + folga, y1 - folga, y2 + folga
    menor = .25 * min(W, H)
    if x2 - x1 < menor:
        x1, x2 = (x1 + x2 - menor) / 2, (x1 + x2 + menor) / 2
    if y2 - y1 < menor:
        y1, y2 = (y1 + y2 - menor) / 2, (y1 + y2 + menor) / 2
    x1, x2 = (max(0, x1 - max(0, x2 - W)), min(W, x2 - min(0, x1)))
    y1, y2 = (max(0, y1 - max(0, y2 - H)), min(H, y2 - min(0, y1)))
    return [round(x1 / W, 4), round(y1 / H, 4), round(x2 / W, 4), round(y2 / H, 4)]


def cor(r, c):
    """Cor do original no ponto marcado, em hex."""
    m = qd(r, c['v'], c['q'])
    px = min(m['w'] - 1, int(c['x'] * m['w'])), min(m['h'] - 1, int(c['y'] * m['h']))
    b = ffmpeg('-i', N.pasta(r['id'], f"v{c['v']}", f"{c['q']}{m['ext']}"), '-vf', f'crop=1:1:{px[0]}:{px[1]},format=rgb24',
               '-frames:v', '1', '-f', 'rawvideo', '-', saida=True)
    return '#' + b[:3].hex() if len(b) >= 3 else None


def imagens(r, c, dado):
    """ap/<id>.jpg: o quadro com o desenho (feito pelo cartão) ou, sem desenho, o quadro limpo. ap/<id>-recorte.jpg: a área marcada."""
    rid, m = r['id'], qd(r, c['v'], c['q'])
    inteira, recorte = N.pasta(rid, 'ap', f"{c['id']}.jpg"), N.pasta(rid, 'ap', f"{c['id']}-recorte.jpg")
    b = N.jpeg(dado)
    c['img_desenho'] = bool(b)
    if b:
        N.escrever(inteira, b)
    else:
        os.makedirs(os.path.dirname(inteira), exist_ok=True)
        shutil.copyfile(N.pasta(rid, f"v{c['v']}", f"{c['q']}.jpg"), inteira)
        os.chmod(inteira, 0o644)
    c['area'] = area(c, m)
    if c['area']:
        x1, y1, x2, y2 = c['area']
        ffmpeg('-i', inteira, '-vf', f'crop=iw*{x2 - x1:.4f}:ih*{y2 - y1:.4f}:iw*{x1:.4f}:ih*{y1:.4f}', '-q:v', '3', recorte + '.tmp.jpg')
        os.chmod(recorte + '.tmp.jpg', 0o644)
        os.replace(recorte + '.tmp.jpg', recorte)
    elif os.path.exists(recorte):
        os.remove(recorte)
    c['cor'] = cor(r, c) if c.get('x') is not None else None


def a_salvar(r, d, quem):
    c = N.salvar(r, d, quem, posicao)
    imagens(r, c, d.get('img'))


ACOES = {'salvar': a_salvar, 'apagar': N.apagar, 'enviar': N.enviar, 'aprovar': N.aprovar, 'aprovar_tudo': N.aprovar_tudo,
         'convidar': N.convidar, 'revogar': N.revogar}
CAMPOS = ('q', 'x', 'y', 'area', 'cor')


def rotas(r, p):
    if p == 'capa.jpg':
        return N.pasta(r['id'], f'v{N.ultima(r)}', 'capa.jpg'), 'no-cache'
    m = re.fullmatch(r'v(\d+)/((\d+)(-mini)?|capa)\.jpg', p)
    if m and any(v['n'] == int(m.group(1)) for v in r['versoes']):
        return N.pasta(r['id'], f'v{m.group(1)}', f'{m.group(2)}.jpg'), 'max-age=31536000, immutable'
    m = re.fullmatch(r'v(\d+)/(\d+)/baixar', p)  # o arquivo original da imagem, para baixar
    if m:
        v, q = next((v for v in r['versoes'] if v['n'] == int(m.group(1))), None), int(m.group(2))
        if v and 1 <= q <= len(v['meta']['quadros']):
            ext = v['meta']['quadros'][q - 1]['ext']
            return N.pasta(r['id'], f'v{v["n"]}', f'{q}{ext}'), 'no-cache', f"{r['id']}-v{v['n']}-{q}{ext}"
    m = re.fullmatch(r'p/(p[0-9a-f]{12})/(\d+(?:-mini)?)\.jpg', p)
    if m and any(x['id'] == m.group(1) and x['status'] == 'pendente' for x in r.get('propostas', [])):
        return N.pasta(r['id'], 'propostas', m.group(1), f'{m.group(2)}.jpg'), 'no-cache'
    return None


def manifesto_path(rid, n):
    return N.pasta(rid, f'v{n}', 'camadas.json')


def revisor_de(r, quem):
    if quem not in r['revisores'].values() or r['status'] != 'aberta':
        raise Erro('Editor indisponível.')


def camadas_privadas(r, quem, p):
    revisor_de(r, quem)
    m = re.fullmatch(r'api/camadas/v(\d+)', p)
    if not m or int(m.group(1)) != N.ultima(r):
        raise Erro('Abra a versão vigente para editar.')
    path = manifesto_path(r['id'], N.ultima(r))
    if not os.path.isfile(path):
        raise Erro('Esta versão não tem camadas.')
    prontas = [{'id': t['id'], 'quadro': t['quadro'], 'camada': t['camada'], 'src': troca_png(r['id'], t['id'])}
               for t in r.get('trocas', []) if t['status'] == 'pronta']
    return {'versao': N.ultima(r), 'quadros': camadas.ler(path), 'trocas': prontas}


def compor(original, enviados, tamanhos, troca_src=None):
    """Monta o manifesto editado: cada camada enviada aponta (`de`) para uma camada original, na ordem de desenho.
    Repetir um `de` duplica a camada; a ordem da lista é a ordem das camadas."""
    if not isinstance(enviados, list) or len(enviados) != len(original):
        raise Erro('Envie todos os quadros na ordem.')
    atual, pngs = {}, []
    for (nome, quadro), enviado in zip(original.items(), enviados):
        if not isinstance(enviado, dict) or set(enviado) != {'png', 'layers'} or not isinstance(enviado['layers'], list) \
                or not 1 <= len(enviado['layers']) <= camadas.MAX_CAMADAS:
            raise Erro('Transformações de camadas inválidas.')
        b, dims = camadas.png(enviado['png'])
        if dims != tuple(quadro['size']):
            raise Erro('PNG renderizado com dimensões diferentes da base.')
        pngs.append(b)
        layers = []
        for pos in enviado['layers']:
            base = {'de', 'name', 'x', 'y', 'rotation', 'scale', 'blur'}
            if not isinstance(pos, dict) or set(pos) not in (base, base | {'troca'}) \
                    or type(pos['de']) is not int or not 0 <= pos['de'] < len(quadro['layers']):
                raise Erro('Transformação inválida.')
            src = troca_src(pos['troca'], nome) if 'troca' in pos else quadro['layers'][pos['de']]['src']
            layers.append({**{k: v for k, v in pos.items() if k not in ('de', 'troca')}, 'src': src})
        atual[nome] = {**quadro, 'layers': layers}
    return camadas.validar(atual, tamanhos), pngs


def salvar_camadas(rid, quem, d, chave):
    """Qualquer revisor, inclusive pelo link público, salva uma nova versão."""
    r = N.revisao(rid)
    revisor_de(r, quem)
    if N.por_chave(chave) != (rid, quem):
        raise Erro('Editor indisponível.')
    base = d.get('versao_base') if isinstance(d, dict) else None
    if type(base) is not int or base != N.ultima(r):
        raise Erro('A versão mudou. Reabra o editor na versão vigente.')
    original = camadas.validar(camadas.ler(manifesto_path(rid, base)))
    usadas = set()

    def troca_src(tid, quadro):
        t = troca(r, tid)
        if t['status'] != 'pronta' or t['quadro'] != quadro:
            raise Erro(f'A troca {tid} não está pronta para esta imagem.')
        usadas.add(tid)
        return troca_png(rid, tid)
    atual, pngs = compor(original, d.get('quadros'), [(m['w'], m['h']) for m in quadros(r, base)], troca_src)
    up = N.pasta(rid, f'.upload-{uuid.uuid4().hex}')
    tmp = N.pasta(rid, f'.nova-{uuid.uuid4().hex}')
    os.makedirs(up)
    try:
        paths = []
        for i, b in enumerate(pngs, 1):
            paths.append(os.path.join(up, f'{i}.png'))
            with open(paths[-1], 'wb') as f:
                f.write(b)
        v = preparar(paths, tmp)
        camadas.gravar(os.path.join(tmp, 'camadas.json'), atual)
        destino = N.pasta(rid, f'v{base + 1}')
        v['origem'] = [os.path.join(destino, f'{i}.png') for i in range(1, len(paths) + 1)]
        with N.trava(rid):
            current = N.ler_rev(rid)
            N.aberta(current)
            if quem not in current['revisores'].values() or N.por_chave(chave) != (rid, quem) or N.ultima(current) != base:
                raise Erro('A versão mudou. Reabra o editor na versão vigente.')
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            os.rename(tmp, destino)
            try:
                current['versoes'].append({'n': base + 1, 'em': N.agora(), 'nota': f'Nova versão salva por {quem} no editor de camadas', **v})
                for t in current.get('trocas', []):
                    if t['id'] in usadas:
                        t.update(status='aplicada', aplicada_v=base + 1, aplicada_em=N.agora())
                N.gravar(rid, current)
            except BaseException:
                shutil.rmtree(destino, ignore_errors=True)
                raise
        if quem != current['revisor']:
            with contextlib.suppress(Erro, OSError):  # o aviso ajuda, mas a versão já está salva
                N.acordar(current, f"{N.C['rotulo']} \"{current['titulo']}\" (id {rid}): {quem}, pelo link público, salvou a v{base + 1} "
                                   f"no editor de camadas. Não corrija nada: só avise {current['revisor']} que há versão nova no cartão." + N.onde(current))
        return current
    finally:
        shutil.rmtree(up, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)


def proposta(r, d, quem):
    N.aberta(r)
    p = next((p for p in r.get('propostas', []) if p['id'] == d.get('id')), None)
    if not p or p['status'] != 'pendente':
        raise Erro('Proposta inexistente ou já decidida.')
    return p


def adotar(r, d, quem):
    p = proposta(r, d, quem)
    n = N.ultima(r)
    if p['base'] != n:
        raise Erro(f"A proposta foi feita sobre a v{p['base']}, e a versão atual é a v{n}. Ela não pode mais ser adotada.")
    destino = N.pasta(r['id'], f'v{n + 1}')
    os.rename(N.pasta(r['id'], 'propostas', p['id']), destino)
    origem = [os.path.join(destino, os.path.basename(o)) for o in p['origem']]
    r['versoes'].append({'n': n + 1, 'em': N.agora(), 'nota': f"Proposta de {p['autor']} adotada por {quem}", 'meta': p['meta'], 'origem': origem})
    p.update(status='adotada', v=n + 1, decidida_em=N.agora())


def descartar(r, d, quem):
    p = proposta(r, d, quem)
    shutil.rmtree(N.pasta(r['id'], 'propostas', p['id']), ignore_errors=True)
    p.update(status='descartada', decidida_em=N.agora())


ACOES.update(adotar_proposta=adotar, descartar_proposta=descartar)


def guias(r, d, quem):
    """Guias do editor de camadas, por imagem (1, 2…), guardadas na revisão e não na versão: mexer nelas não cria versão."""
    q, gs = d.get('q'), d.get('guias')
    if type(q) is not int or not 1 <= q <= len(quadros(r, N.ultima(r))) or not isinstance(gs, list) or len(gs) > 40:
        raise Erro('Guias inválidas.')
    ok = []
    for g in gs:
        if not isinstance(g, dict) or set(g) != {'x', 'y', 'a'}:
            raise Erro('Guia inválida.')
        x, y, a = (camadas.numero(g[k]) for k in ('x', 'y', 'a'))
        if not -90 <= a <= 90:
            raise Erro('Inclinação da guia fora do limite.')
        ok.append({'x': x, 'y': y, 'a': a})
    r.setdefault('guias', {})[str(q)] = ok


ACOES.update(guias=guias)


# ---------- troca do conteúdo de uma camada: o revisor pede, o agente entrega um PNG, o revisor confere no editor e salva ----------

def troca(r, tid):
    t = next((t for t in r.get('trocas', []) if t['id'] == tid), None)
    if not t:
        raise Erro(f'A troca {tid} não existe.')
    return t


def troca_png(rid, tid):
    with open(N.pasta(rid, 'trocas', f'{tid}.png'), 'rb') as f:
        return 'data:image/png;base64,' + base64.b64encode(f.read()).decode()


def camada_atual(r, t):
    """O PNG da camada pedida, na versão mais nova que ainda a tem."""
    for n in sorted({N.ultima(r), t['v']}, reverse=True):
        path = manifesto_path(r['id'], n)
        if os.path.isfile(path):
            q = camadas.ler(path).get(t['quadro'])
            src = next((l['src'] for l in (q or {}).get('layers', []) if l['name'] == t['camada']), None)
            if src:
                return camadas.png(src)[0]
    raise Erro('A camada não existe mais nas versões com camadas.')


def pedir_troca(r, d, quem):
    N.aberta(r)
    quadro, nome = d.get('quadro'), d.get('camada')
    texto = ' '.join(str(d.get('texto') or '').split())[:2000]
    if not texto:
        raise Erro('Diga o que deve entrar no lugar da camada.')
    path = manifesto_path(r['id'], N.ultima(r))
    q = camadas.ler(path).get(quadro) if isinstance(quadro, str) and os.path.isfile(path) else None
    if not q or not any(l['name'] == nome for l in q['layers']):
        raise Erro('Camada não encontrada na versão atual.')
    r['seq_troca'] = n = r.get('seq_troca', 0) + 1
    t = {'id': f't{n}', 'quadro': quadro, 'camada': nome, 'texto': texto, 'quem': quem, 'em': N.agora(), 'v': N.ultima(r), 'status': 'pedida'}
    N.acordar(r, f"{N.C['rotulo']} \"{r['titulo']}\" (id {r['id']}): {quem} pediu para trocar só o conteúdo da camada \"{nome}\" "
                 f"({quadro}) da v{t['v']}: \"{texto}\".\nTire o PNG atual: revisao-imagem camada {r['id']} {t['id']} atual.png "
                 f"(use o tamanho e a transparência dele como referência). Faça o novo PNG transparente só dessa camada e entregue: "
                 f"revisao-imagem trocar {r['id']} {t['id']} nova.png. Não crie versão nem mexa no resto: {quem} confere no editor de "
                 f"camadas e salva. Depois poste o cartão (revisao-imagem cartao {r['id']}) com o openbot.html_render." + N.onde(r))
    r.setdefault('trocas', []).append(t)


def cancelar_troca(r, d, quem):
    t = troca(r, d.get('id'))
    if t['status'] not in ('pedida', 'pronta'):
        raise Erro('Essa troca já foi aplicada ou cancelada.')
    t.update(status='cancelada', cancelada_por=quem, cancelada_em=N.agora())


ACOES.update(pedir_troca=pedir_troca, cancelar_troca=cancelar_troca)

CENTRAL = os.path.expanduser('~/.local/bin/centraldemidia')


def descartar_versao(r, d, quem):
    """Tira a vN da revisão e renumera as seguintes. Nada se apaga: a pasta vai para descartadas/ com os dados da versão.
    Se a vN era a última, as correções feitas nela voltam a "enviado" (precisam ser refeitas)."""
    N.aberta(r)
    n, rid = d.get('v'), r['id']
    v = next((v for v in r['versoes'] if v['n'] == n), None) if isinstance(n, int) else None
    if not v:
        raise Erro('Essa versão não existe.')
    if len(r['versoes']) < 2:
        raise Erro('A única versão não pode ser descartada.')
    ult = N.ultima(r)
    era_ultima = n == ult
    novo = lambda x: x if not isinstance(x, int) or x < n else (n - 1 if era_ultima else n) if x == n else x - 1
    if os.path.isfile(CENTRAL):  # o acervo da Central de Mídia acompanha; uma falha lá não impede o descarte
        originais = [N.pasta(rid, f'v{n}', f"{i}{q['ext']}") for i, q in enumerate(v['meta']['quadros'], 1)]
        subprocess.run([CENTRAL, 'versao-descartada', f'imagem:{rid}', str(n), *originais], capture_output=True, timeout=120)
    lixo = N.pasta(rid, 'descartadas', f"v{n}-{N.agora()[:19].replace(':', '')}")
    os.makedirs(os.path.dirname(lixo), exist_ok=True)
    os.rename(N.pasta(rid, f'v{n}'), lixo)
    with open(os.path.join(lixo, 'versao.json'), 'w') as f:
        json.dump({**v, 'descartada_em': N.agora(), 'por': quem}, f, ensure_ascii=False, indent=2)
    r['versoes'].remove(v)
    for k in range(n + 1, ult + 1):
        os.rename(N.pasta(rid, f'v{k}'), N.pasta(rid, f'v{k - 1}'))
    for x in r['versoes']:
        if x['n'] > n:
            antes, x['n'] = N.pasta(rid, f"v{x['n']}") + '/', x['n'] - 1
            if isinstance(x.get('origem'), list):
                x['origem'] = [N.pasta(rid, f"v{x['n']}") + '/' + o[len(antes):] if o.startswith(antes) else o for o in x['origem']]
    for c in r['apontamentos']:
        fix = era_ultima and c['status'] in ('corrigido', 'aprovado') and \
            next((h['v'] for h in reversed(c['historico']) if h['acao'] == 'corrigiu'), None) == n
        c['v'] = novo(c['v'])
        for h in c['historico']:
            h['v'] = novo(h.get('v'))
        if fix:
            c.update(status='enviado', nota=None, atualizado=N.ms())
            c['historico'].append({'em': N.agora(), 'quem': quem, 'acao': 'reabriu', 'v': c['v'],
                                   'texto': f'A v{n}, com a correção, foi descartada; refazer.'})
    for e in r['envios']:
        e['v'] = novo(e.get('v'))
    for p in r.get('propostas', []):
        if p['status'] == 'pendente' and p['base'] == n:
            p.update(status='descartada', decidida_em=N.agora())
        p['base'], p['v'] = novo(p['base']), novo(p.get('v'))


ACOES.update(descartar_versao=descartar_versao)


def cmd_editavel(a):
    r = N.revisao(a.id)
    N.aberta(r)
    n = a.versao
    N.versao(r, n)
    tamanhos = [(m['w'], m['h']) for m in quadros(r, n)]
    obj = camadas.validar(camadas.ler(a.manifesto), tamanhos)
    if len(obj) != len(tamanhos):
        raise Erro('O manifesto precisa conter todos os quadros na ordem.')
    path = manifesto_path(a.id, n)
    with N.trava(a.id):
        r = N.ler_rev(a.id)
        N.aberta(r)
        if not any(v['n'] == n for v in r['versoes']) or os.path.exists(path):
            raise Erro('Versão inexistente ou já tem camadas registradas.')
        camadas.gravar(path, obj)
    print(f'Camadas registradas na v{n} da revisão {a.id}.')


# ---------- comandos ----------

def cmd_camada(a):
    r = N.revisao(a.id)
    b = camada_atual(r, troca(r, a.troca))
    with open(a.saida, 'wb') as f:
        f.write(b)
    print(f'PNG atual da camada salvo em {a.saida}.')


def cmd_trocar(a):
    with open(a.png, 'rb') as f:
        b, (w, h) = camadas.png('data:image/png;base64,' + base64.b64encode(f.read(camadas.MAX_PNG + 1)).decode())
    destino = N.pasta(a.id, 'trocas', f'{a.troca}.png')
    os.makedirs(os.path.dirname(destino), exist_ok=True)

    def fn(r):
        N.aberta(r)
        t = troca(r, a.troca)
        if t['status'] not in ('pedida', 'pronta'):
            raise Erro(f"A troca {a.troca} já foi {t['status']}.")
        tmp = destino + f'.{os.getpid()}.tmp'
        with open(tmp, 'wb') as f:
            f.write(b)
        os.replace(tmp, destino)
        t.update(status='pronta', pronta_em=N.agora(), tamanho=[w, h])
    r = N.mudar(a.id, fn)
    print(f"Troca {a.troca} pronta ({w}×{h}). Quem pediu confere no editor de camadas e salva a versão nova. "
          f"Poste este HTML com o openbot.html_render:\n", file=sys.stderr)
    print(N.cartao(r))


def px(a, b, t):
    return f'{round(a * t)}–{round(b * t)} px'


def cmd_ler(a):
    r = N.revisao(a.id)
    L = sorted((c for c in r['apontamentos'] if c['status'] != 'rascunho'), key=lambda c: (c['q'], int(c['id'][1:])))
    n = N.ultima(r)
    if a.json:
        out = {k: r[k] for k in ('id', 'titulo', 'status', 'revisor', 'onde')}
        out['versao_atual'] = n
        out['quadros'] = [{'quadro': i, 'largura': m['w'], 'altura': m['h'], 'original': N.pasta(r['id'], f'v{n}', f"{i}{m['ext']}")}
                          for i, m in enumerate(quadros(r, n), 1)]
        out['apontamentos'] = []
        for c in L:
            m = qd(r, c['v'], c['q'])
            out['apontamentos'].append({
                **{k: c.get(k) for k in ('id', 'v', 'q', 'texto', 'autor', 'status', 'nota', 'reaberto', 'strokes', 'historico', 'area', 'cor')},
                'ponto_px': [round(c['x'] * m['w']), round(c['y'] * m['h'])] if c.get('x') is not None else None,
                'imagem': N.pasta(r['id'], 'ap', f"{c['id']}.jpg"),
                'recorte': N.pasta(r['id'], 'ap', f"{c['id']}-recorte.jpg") if c.get('area') else None})
        return print(json.dumps(out, ensure_ascii=False, indent=1))
    Q = quadros(r, n)
    print(f"Revisão {r['id']}: \"{r['titulo']}\". Revisor: {r['revisor']}. Versão atual: v{n}, "
          f"{len(Q)} quadro{'s' if len(Q) > 1 else ''}. Situação: {'APROVADA' if r['status'] == 'aprovada' else 'aberta'}.")
    for i, m in enumerate(Q, 1):
        print(f"  Quadro {i}: {m['nome']} ({m['w']}×{m['h']} px) · {N.pasta(r['id'], f'v{n}', f'{i}' + m['ext'])}")
    print('Posições: % e px da largura (x) e da altura (y) do original da versão indicada, a partir do canto de cima à esquerda.')
    if not L:
        return print('\nNenhum apontamento enviado ainda.')
    print(f"\nA corrigir: {sum(c['status'] == 'enviado' for c in L)}  ·  corrigidos esperando o revisor: "
          f"{sum(c['status'] == 'corrigido' for c in L)}  ·  aprovados: {sum(c['status'] == 'aprovado' for c in L)}")
    for c in L:
        m = qd(r, c['v'], c['q'])
        print(f"\n[{c['id']}] {c['status'].upper()} · quadro {c['q']} da v{c['v']}")
        if c.get('x') is not None:
            print(f"  Ponto: ({round(c['x'] * 100)}%, {round(c['y'] * 100)}%) = ({round(c['x'] * m['w'])}, {round(c['y'] * m['h'])}) px"
                  + (f" · cor ali: {c['cor']}" if c.get('cor') else ''))
        print('\n'.join(N.historico(c)))
        for s in c['strokes']:
            print(f"  Desenho: {N.desenho(s, m['w'], m['h'])}")
        if c.get('area'):
            x1, y1, x2, y2 = c['area']
            print(f"  Área marcada: x {px(x1, x2, m['w'])}, y {px(y1, y2, m['h'])}")
            print(f"  Recorte da área: {N.pasta(r['id'], 'ap', c['id'] + '-recorte.jpg')}")
        print(f"  Quadro inteiro{' com o desenho' if c.get('img_desenho') else ''}: {N.pasta(r['id'], 'ap', c['id'] + '.jpg')}")
    print(N.rodape(r))


def cmd_nova(a):
    N.validar_nova(a)
    rid = N.nova_pasta(a.titulo)
    try:
        v1 = preparar_entradas(a.imagens, N.pasta(rid, 'v1'), a)
        r = N.nova(rid, a, v1)
    except BaseException:
        shutil.rmtree(N.pasta(rid), ignore_errors=True)
        raise
    print(f'Revisão criada: {rid}. Poste este HTML com o openbot.html_render:\n', file=sys.stderr)
    print(N.cartao(r))


def cmd_versao(a):
    r = N.revisao(a.id)
    N.aberta(r)
    tmp = N.pasta(a.id, f'.nova-{os.getpid()}')
    v = preparar_entradas(a.imagens, tmp, a)  # fora da trava: o revisor continua usando o cartão enquanto prepara

    def fn(r):
        n = N.ultima(r) + 1
        os.rename(tmp, N.pasta(a.id, f'v{n}'))
        r['versoes'].append({'n': n, 'em': N.agora(), 'nota': a.nota, **v})
    try:
        r = N.mudar(a.id, fn)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    falta = [c['id'] for c in r['apontamentos'] if c['status'] == 'enviado']
    print(f"v{N.ultima(r)} pronta na revisão {a.id}." + (f" Marque o que corrigiu: revisao-imagem corrigido {a.id} AP \"o que mudou\" "
          f"(abertos: {', '.join(falta)})." if falta else '') + ' Depois poste este HTML com o openbot.html_render:\n', file=sys.stderr)
    print(N.cartao(r))


def cmd_corrigido(a):
    def pos(r, c, n):
        q = a.quadro or c['q']
        qd(r, n, q)
        return {'q': q}
    N.corrigido(a.id, a.ap, a.nota, pos)
    print(f'{a.ap} marcado como corrigido.')


def main():
    p = argparse.ArgumentParser(prog='revisao-imagem', description='Revisão de imagem no OpenBot (cartão no chat).')
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('nova', help='cria a revisão de uma peça (imagens, PDF ou página web, na ordem) e imprime o cartão (HTML)')
    x.add_argument('imagens', nargs='+', help='imagens, PDF (cada página vira um quadro), página web (endereço http/https, .html ou .svg)')
    x.add_argument('--larguras', type=larguras, default=(1440, 390), help='larguras da captura de página web; até 600 px é celular (padrão 1440,390)')
    N.args_nova(x)
    x.set_defaults(f=cmd_nova)
    x = s.add_parser('versao', help='manda a nova versão (o conjunto inteiro, na ordem) e imprime o cartão')
    x.add_argument('id')
    x.add_argument('imagens', nargs='+')
    x.add_argument('--larguras', type=larguras, default=(1440, 390), help='larguras da captura de página web (padrão 1440,390)')
    x.add_argument('--nota')
    x.set_defaults(f=cmd_versao)
    x = s.add_parser('ler', help='lista os apontamentos enviados: quadro, ponto, cor, desenho, texto, recorte e imagem')
    x.add_argument('id')
    x.add_argument('--json', action='store_true')
    x.set_defaults(f=cmd_ler)
    x = s.add_parser('corrigido', help='marca um apontamento como corrigido na versão atual')
    x.add_argument('id')
    x.add_argument('ap')
    x.add_argument('nota')
    x.add_argument('--quadro', type=int, help='número do quadro na versão atual, se a ordem mudou')
    x.set_defaults(f=cmd_corrigido)
    x = s.add_parser('editavel', help='registra manifesto JSON de camadas em uma versão exata')
    x.add_argument('id')
    x.add_argument('manifesto')
    x.add_argument('--versao', type=int, required=True)
    x.set_defaults(f=cmd_editavel)
    N.comandos_comuns(s)
    x = s.add_parser('camada', help='salva o PNG atual da camada de um pedido de troca')
    x.add_argument('id')
    x.add_argument('troca')
    x.add_argument('saida')
    x.set_defaults(f=cmd_camada)
    x = s.add_parser('trocar', help='entrega o PNG novo de um pedido de troca de camada (não cria versão)')
    x.add_argument('id')
    x.add_argument('troca')
    x.add_argument('png')
    x.set_defaults(f=cmd_trocar)
    x = s.add_parser('servir', help='roda o servidor do cartão')
    x.add_argument('host')
    x.add_argument('porta', type=int)
    x.set_defaults(f=lambda a: N.servidor(a.host, a.porta, rotas, ACOES, CAMPOS, privado=camadas_privadas, especial=salvar_camadas))
    N.rodar(p)


if __name__ == '__main__':
    main()
