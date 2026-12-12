#!/usr/bin/env python3
"""Revisão de imagem no OpenBot: o servidor do cartão e o comando `revisao-imagem` dos agentes que fazem imagens.

Uma revisão é uma peça de 1 ou mais quadros (imagem única, carrossel, série). Cada versão traz o conjunto inteiro:
v<n>/<q>.<ext> (original), v<n>/<q>.jpg (tela, até 2560 px), v<n>/<q>-mini.jpg e v<n>/capa.jpg.
Cada apontamento é de um quadro e tem ponto (x, y), desenho e texto; ap/<id>.jpg é o quadro com o desenho e
ap/<id>-recorte.jpg é a área marcada.
"""
import argparse, json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import nucleo as N  # noqa: E402
from nucleo import Erro  # noqa: E402

N.configurar(tipo='imagem', dados=os.environ.get('REVISAO_DADOS', 'dados'), url=os.environ.get('REVISAO_URL', ''),
             web=os.path.join(os.path.dirname(os.path.realpath(__file__)), 'web'),
             rotulo='Revisão de imagem', cmd='revisao-imagem', obra='a peça',
             rodape='Depois de corrigir: {cmd} versao {id} IMAGENS... (o conjunto inteiro, na ordem), depois {cmd} corrigido {id} AP '
                    '"o que mudou" para cada apontamento, e poste o cartão ({cmd} cartao {id}) com o openbot.html_render.')
N.C['review_webhook'] = N.configurar_webhook()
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


def preparar(imagens, vdir):
    if not imagens:
        raise Erro('Mande pelo menos uma imagem.')
    for i in imagens:
        if not os.path.isfile(i):
            raise Erro(f'Arquivo não encontrado: {i}')
        if os.path.splitext(i)[1].lower() not in EXT:
            raise Erro(f"{i}: formato não aceito ({', '.join(EXT)}).")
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
            quadros.append({'w': w, 'h': h, 'tw': tw, 'th': th, 'ext': ext, 'nome': os.path.basename(src)})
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
    return None


# ---------- comandos ----------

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
        v1 = preparar(a.imagens, N.pasta(rid, 'v1'))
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
    v = preparar(a.imagens, tmp)  # fora da trava: o revisor continua usando o cartão enquanto prepara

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
    x = s.add_parser('nova', help='cria a revisão de uma peça (1 ou mais imagens, na ordem) e imprime o cartão (HTML)')
    x.add_argument('imagens', nargs='+')
    N.args_nova(x)
    x.set_defaults(f=cmd_nova)
    x = s.add_parser('versao', help='manda a nova versão (o conjunto inteiro, na ordem) e imprime o cartão')
    x.add_argument('id')
    x.add_argument('imagens', nargs='+')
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
    N.comandos_comuns(s)
    x = s.add_parser('servir', help='roda o servidor do cartão')
    x.add_argument('host')
    x.add_argument('porta', type=int)
    x.set_defaults(f=lambda a: N.servidor(a.host, a.porta, rotas, ACOES, CAMPOS))
    N.rodar(p)


if __name__ == '__main__':
    main()
