#!/usr/bin/env python3
"""Revisão de vídeo no OpenBot: o servidor do cartão e o comando `revisao` dos videomakers, sobre o núcleo comum (nucleo.py).

Cada revisão é uma pasta DADOS/<id>/ com revisao.json, v<n>/ (versões), ap/ (quadro de cada apontamento) e anexos/<apontamento>/
(arquivos que o revisor mandou para usar no vídeo). Em v<n>/: fonte.mp4 (cópia leve, quadro-chave a cada 1 s), audio.m4a, capa.jpg,
meta.json, q/ (folhas de 25 quadros para tocar), quadro/ (quadros em resolução cheia), original.mp4 (para assistir e baixar)
e leve.mp4 (HEVC para celular, feito em segundo plano).
"""
import argparse, contextlib, fcntl, json, mimetypes, os, re, secrets, shutil, subprocess, sys, tempfile, threading, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import nucleo as N  # noqa: E402
from nucleo import Erro  # noqa: E402

APRENDER = ('Antes da próxima versão, guarde na sua skill ou na sua memória o que destes apontamentos vale para os próximos vídeos '
            '(gosto do revisor, ritmo, texto, som), não só para este.')
CATEGORIAS = {'corte': 'Corte/ritmo', 'texto': 'Texto/legenda', 'motion': 'Motion/animação', 'som': 'Som/música',
              'cor': 'Cor/imagem', 'broll': 'B-roll/imagens de apoio', 'outro': 'Outro'}
ANEXO_MAX, ANEXOS_MAX, ANEXOS_TOTAL = 1 << 30, 20, 5 << 30  # por arquivo, por apontamento, por revisão
CONVERSA_MAX = 100 << 20  # acima disso, o vídeo da conversa é uma cópia H.264 menor
LEVE = bool(os.environ.get('REVISAO_LEVE'))  # numa VPS: o cartão abre na versão leve e ela é preparada já na entrada
ESCALA = "scale='min({0},iw)':'min({0},ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2"


def estado_extra(r, e):
    e['aprovacao'], e['leve_padrao'] = r.get('aprovacao'), LEVE
    for v in e['versoes']:
        v.update(assistir(r['id'], v['n']))


N.configurar(tipo='video', dados=os.environ.get('REVISAO_DADOS', 'dados'), url=os.environ.get('REVISAO_URL', ''),
             web=os.path.join(os.path.dirname(os.path.realpath(__file__)), 'web'), app='video.js',
             rotulo='Revisão de vídeo', cmd='revisao', obra='o vídeo', estado=estado_extra,
             rodape=APRENDER + '\nDepois de corrigir: {cmd} versao {id} VIDEO_NOVO.mp4, depois {cmd} corrigido {id} AP "o que mudou" '
                    'para cada apontamento, e entregue o vídeo anexado e o cartão juntos ({cmd} entregar {id} diz o arquivo e imprime o cartão).')


def meta(r, n):
    return N.versao(r, n)['meta']


def quadro_de(r, c, k='t'):
    m = meta(r, c['v'])
    return min(m['frames'] - 1, int(c[k] * m['fps'] + 1e-6))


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
        with open(os.path.join(N.C['dados'], '.leve.trava'), 'a') as t:
            fcntl.flock(t, fcntl.LOCK_EX)
            pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-progress', 'pipe:1', '-i', orig, '-map', '0:v:0', '-map', '0:a:0?',
                                   '-vf', ESCALA.format(1920), '-c:v', 'libx265', '-preset', 'fast', '-crf', '26', '-pix_fmt', 'yuv420p',
                                   '-tag:v', 'hvc1', '-x265-params', 'log-level=error', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', tmp],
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
    """Numa VPS (REVISAO_LEVE), dispara o vídeo leve para celular num processo à parte: o comando volta na hora."""
    if not LEVE:
        return
    subprocess.Popen([sys.executable, '-I', os.path.realpath(__file__), 'leve', rid, str(n)], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(N.pasta(rid, f'v{n}', 'leve.log'), 'w'))


def assistir(rid, n):
    """O que o "Assistir" tem desta versão: original (pronto na hora) e leve ('pronto', a porcentagem ou None)."""
    vdir = N.pasta(rid, f'v{n}')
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


def video_conversa(r, n):
    """O vídeo que vai anexado na conversa, ao lado do cartão: é o que o revisor toca para só assistir, no player do app
    (também no celular). É o original da versão com o nome do vídeo; se passar de CONVERSA_MAX, uma cópia H.264 que cabe."""
    vdir = N.pasta(r['id'], f'v{n}')
    dst = os.path.join(vdir, f"{r['id']}-v{n}.mp4")
    if os.path.isfile(dst):
        return dst
    orig = os.path.join(vdir, 'original.mp4')
    if not os.path.isfile(orig):
        raise Erro(f"A v{n} não tem o vídeo inteiro (original.mp4): rode revisao leve {r['id']} {n} --de VIDEO.")
    if os.path.getsize(orig) <= CONVERSA_MAX:
        os.link(orig, dst)
        return dst
    m = meta(r, n)
    kbps = max(800, min(8000, int(CONVERSA_MAX * 8 * 0.9 / (m['frames'] / m['fps']) / 1000) - 128))
    tmp = dst + '.tmp.mp4'
    try:
        ffmpeg('-i', orig, '-map', '0:v:0', '-map', '0:a:0?', '-vf', ESCALA.format(1920),
               '-c:v', 'libx264', '-preset', 'medium', '-crf', '23', '-maxrate', f'{kbps}k', '-bufsize', f'{2 * kbps}k',
               '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', tmp)
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(tmp)
    return dst


def entrega(r, n=None):
    """O texto que diz ao agente o que pôr na conversa: o vídeo anexado e o cartão."""
    n = n or N.ultima(r)
    N.versao(r, n)
    return (f"Entregue as duas coisas juntas, na conversa ou no canal da revisão:\n"
            f"1. O vídeo, para só assistir: anexe com openbot.attach_files_to_response o arquivo {video_conversa(r, n)}\n"
            f"2. O cartão, para revisar: poste o HTML abaixo com openbot.html_render.\n")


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
        ffmpeg('-i', video, '-map', '0:v:0', '-an', '-vf', ESCALA.format(1280) + f',fps={fps},format=yuv420p',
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
        if LEVE:  # sem isso, as folhas da versão leve nascem na hora em que alguém liga o botão Leve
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


# ---------- ações do cartão ----------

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


def posicao(r, d, v):
    """Onde fica o apontamento: tempo (t), fim do trecho (t2), tipo e se é sobre o vídeo inteiro (geral). Na edição o tempo fica."""
    c = N.achar(r, d['id']) if d.get('id') else None
    geral = c.get('geral', False) if c else bool(d.get('geral'))
    pos = {'cat': categoria(d.get('cat')), 'geral': geral, 'marca': bool(d.get('anexar') or c and c.get('anexos'))}
    if c:
        pos['t2'] = None if geral else fim(d.get('t2'), c['t'], meta(r, c['v']))
    else:
        m = meta(r, v)
        t = 0.0 if geral else float(d.get('t', 0))
        if not 0 <= t <= m['frames'] / m['fps']:
            raise Erro('Tempo fora do vídeo.')
        pos.update(t=round(t, 4), t2=None if geral else fim(d.get('t2'), t, m))
    return pos


def imagem(r, c, dado):
    """Guarda em ap/<id>.jpg o quadro com o desenho (feito pelo cartão) ou, sem desenho, o quadro puro."""
    jpg = N.jpeg(dado)
    c['img_desenho'] = bool(jpg)
    if not jpg:
        src = quadro(N.pasta(r['id'], f"v{c['v']}"), meta(r, c['v']), quadro_de(r, c))
        jpg = open(src, 'rb').read() if os.path.exists(src) else None
    if jpg:
        N.escrever(N.pasta(r['id'], 'ap', f"{c['id']}.jpg"), jpg)


def a_salvar(r, d, quem):
    c0 = N.achar(r, d['id']) if d.get('id') else None
    if c0.get('geral') if c0 else d.get('geral'):
        d['strokes'] = []  # a nota geral não tem quadro para desenhar
    c = N.salvar(r, d, quem, posicao)
    c.setdefault('anexos', [])
    if not c['geral']:
        imagem(r, c, d.get('img'))
    return c


def a_apagar(r, d, quem):
    N.apagar(r, d, quem)
    shutil.rmtree(N.pasta(r['id'], 'anexos', d['id']), ignore_errors=True)


def editavel(r, aid, quem):
    N.aberta(r)
    c = N.achar(r, aid)
    if c['status'] not in N.ABERTOS or c['de'] != quem:
        raise Erro('Só dá para mexer nos arquivos de um apontamento seu que ainda não foi enviado.')
    return c


def nome_anexo(nome):
    nome = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', '_', os.path.basename(str(nome or '').replace('\\', '/'))).strip(' .') or 'arquivo'
    base, ext = os.path.splitext(nome)
    return base[:100] + ext[:12]


def anexar(rid, aid, nome, corpo, n, quem):
    """Grava o corpo do pedido em anexos/<aid>/<nome> (fora da trava: um vídeo grande não segura o cartão)."""
    if not re.fullmatch(r'a\d+', aid) or not 0 < n <= ANEXO_MAX:
        raise Erro(f'O arquivo precisa ter até {ANEXO_MAX >> 20} MB.')
    with N.trava(rid):
        r = N.ler_rev(rid)
        if len(editavel(r, aid, quem).get('anexos', [])) >= ANEXOS_MAX:
            raise Erro(f'Até {ANEXOS_MAX} arquivos por apontamento.')
        if n + sum(a['tam'] for c in r['apontamentos'] for a in c.get('anexos', [])) > ANEXOS_TOTAL:
            raise Erro(f'Esta revisão já recebeu {ANEXOS_TOTAL >> 30} GB de arquivos. Fale com o {r["agente_nome"]}.')
    d = N.pasta(rid, 'anexos', aid)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f'.envio-{secrets.token_hex(6)}')
    try:
        with open(tmp, 'wb') as f:
            while n > 0:
                b = corpo.read(min(1 << 20, n))
                if not b:
                    raise Erro('O envio do arquivo foi interrompido.')
                f.write(b)
                n -= len(b)
        os.chmod(tmp, 0o644)

        def fn(r):
            c = editavel(r, aid, quem)
            L = c.setdefault('anexos', [])
            usados, nm = {a['nome'] for a in L}, nome_anexo(nome)
            base, ext, k = *os.path.splitext(nm), 1
            while nm in usados:
                k += 1
                nm = f'{base} ({k}){ext}'
            os.replace(tmp, os.path.join(d, nm))
            L.append({'nome': nm, 'tam': os.path.getsize(os.path.join(d, nm)), 'enviado': False})
            c['atualizado'] = N.ms()
        return N.mudar(rid, fn)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(tmp)


def envio(rid, quem, p, query, corpo, n):
    m = re.fullmatch(r'api/anexo/(a\d+)', p)
    if not m:
        return None
    return anexar(rid, m.group(1), urllib.parse.parse_qs(query).get('nome', [''])[0], corpo, n, quem)


def a_tirar_anexo(r, d, quem):
    c = editavel(r, d.get('id'), quem)
    a = next((a for a in c.get('anexos', []) if a['nome'] == d.get('nome')), None)
    if not a:
        raise Erro('Este arquivo não está no apontamento.')
    if a['enviado']:
        raise Erro('Este arquivo já foi enviado.')
    c['anexos'].remove(a)
    c['atualizado'] = N.ms()
    with contextlib.suppress(FileNotFoundError):
        os.remove(N.pasta(r['id'], 'anexos', c['id'], a['nome']))


def a_enviar(r, d, quem):
    N.aberta(r)
    L = N.pendentes(r, quem)
    if not L:
        raise Erro('Não há apontamentos seus para enviar.')
    re_ = sum(c['status'] == 'reaberto' for c in L)
    ger = sum(bool(c.get('geral')) for c in L)
    nax = sum(not a['enviado'] for c in L for a in c.get('anexos', []))
    cats = {}
    for c in L:
        if c.get('cat'):
            cats[CATEGORIAS[c['cat']]] = cats.get(CATEGORIAS[c['cat']], 0) + 1
    fora = quem in r.get('links', [])
    N.acordar(r, f"Revisão de vídeo \"{r['titulo']}\" (id {r['id']}): {quem}" + (' (de fora do OpenBot, pelo link público)' if fora else '')
              + f" enviou {len(L)} apontamento(s) sobre a v{N.ultima(r)}" + (f", {re_} reaberto(s)" if re_ else '')
              + (' (' + ', '.join(f'{n} {k}' for k, n in cats.items()) + ')' if cats else '')
              + (f", {ger} sobre o vídeo inteiro" if ger else '') + (f", com {nax} arquivo(s) anexado(s) para usar" if nax else '') + '.'
              + ('\nQuem mandou não está no OpenBot: a resposta para essa pessoa é a nova versão e o "corrigido" de cada apontamento, '
                 'que ela vê no mesmo link.' if fora else '') + N.rodape(r))
    for c in L:
        for a in c.get('anexos', []):
            a['enviado'] = True
        re1 = c['status'] == 'reaberto'
        c['historico'].append({'em': N.agora(), 'quem': quem, 'acao': 'reabriu' if re1 else 'enviou', 'v': c['v'],
                               'texto': c['reaberto'] if re1 else c['texto']})
        c['status'], c['atualizado'] = 'enviado', N.ms()
    r['envios'].append({'em': N.agora(), 'quem': quem, 'v': N.ultima(r), 'ids': [c['id'] for c in L]})


def aprovar_video(r, quem, como, palavras=None):
    """Aprova o vídeo e, junto, todo apontamento corrigido que ainda esperava o revisor (não pede um por um).
    Para se algo ainda está com o videomaker (enviado, reaberto) ou é rascunho que ninguém enviou."""
    N.aberta(r)
    falta = [c['id'] for c in r['apontamentos'] if c['status'] not in ('aprovado', 'corrigido')]
    if falta:
        raise Erro(f"Ainda há apontamentos em aberto ({', '.join(falta)}): corrija, ou envie ou apague os rascunhos, antes de aprovar o vídeo.")
    for c in r['apontamentos']:
        if c['status'] == 'corrigido':
            c['status'], c['atualizado'] = 'aprovado', N.ms()
            c['historico'].append({'em': N.agora(), 'quem': quem, 'acao': 'aprovou'})
    r.update(status='aprovada', aprovada_em=N.agora(), aprovada_por=quem,
             aprovacao={'como': como, 'quem': quem, 'palavras': palavras, 'v': N.ultima(r)})


def limpar_cache(r):
    for v in r['versoes']:
        for d in ('q', 'quadro'):
            p = N.pasta(r['id'], f"v{v['n']}", d)
            shutil.rmtree(p, ignore_errors=True)
            os.makedirs(p, exist_ok=True)


def a_aprovar_video(r, d, quem):
    aprovar_video(r, quem, 'cartao')
    N.acordar(r, f"Revisão de vídeo \"{r['titulo']}\" (id {r['id']}): {quem} aprovou a v{N.ultima(r)}. O vídeo está pronto; "
                 f"a revisão está encerrada. Antes de entregar, guarde na sua skill ou na sua memória o que funcionou neste vídeo. "
                 f"O arquivo aprovado é o que revisao final {r['id']} indica: entregue esse, não uma exportação nova." + N.onde(r))
    limpar_cache(r)


ACOES = {'salvar': a_salvar, 'apagar': a_apagar, 'enviar': a_enviar, 'aprovar': N.aprovar, 'aprovar_video': a_aprovar_video,
         'tirar_anexo': a_tirar_anexo, 'convidar': N.convidar, 'revogar': N.revogar}
CAMPOS = ('t', 't2', 'cat', 'geral', 'anexos')


def rotas(r, p):
    if p == 'capa.jpg':
        return N.pasta(r['id'], f'v{N.ultima(r)}', 'capa.jpg'), 'no-cache'
    m = re.fullmatch(r'v(\d+)/(meta\.json|audio\.m4a|original\.mp4|leve\.mp4|capa\.jpg|q/(\d{4})\.jpg|quadro/(\d+)\.jpg|baixar)', p)
    if m and any(v['n'] == int(m.group(1)) for v in r['versoes']):
        n = int(m.group(1))
        vdir, mt = N.pasta(r['id'], f'v{n}'), meta(r, n)
        if m.group(2) == 'baixar':  # o vídeo inteiro da versão, para baixar
            return os.path.join(vdir, 'original.mp4'), 'no-cache', f"{r['id']}-v{n}.mp4"
        if m.group(3):
            folha(vdir, mt, int(m.group(3)))
        elif m.group(4):
            quadro(vdir, mt, int(m.group(4)))
        return os.path.join(vdir, m.group(2)), 'max-age=31536000, immutable'
    m = re.fullmatch(r'anexos/(a\d+)/([^/]+)', p)
    if m:
        aid, nome = m.group(1), urllib.parse.unquote(m.group(2))
        c = next((c for c in r['apontamentos'] if c['id'] == aid), None)
        if c and any(a['nome'] == nome for a in c.get('anexos', [])):
            tipo = mimetypes.guess_type(nome)[0] or 'application/octet-stream'
            ver = tipo.startswith(('image/', 'video/', 'audio/')) and tipo != 'image/svg+xml' or tipo == 'application/pdf'
            disp = ('inline' if ver else 'attachment') + "; filename*=UTF-8''" + urllib.parse.quote(nome)
            return N.pasta(r['id'], 'anexos', aid, nome), 'no-cache', None, tipo, (
                ('Content-Disposition', disp), ('X-Content-Type-Options', 'nosniff'), ('Content-Security-Policy', 'sandbox'))
    return None


# ---------- comando ----------

def cmd_ler(a):
    r = N.revisao(a.id)
    L = sorted((c for c in r['apontamentos'] if c['status'] != 'rascunho'), key=lambda c: (not c.get('geral'), c['t']))
    if a.json:
        out = {k: r.get(k) for k in ('id', 'titulo', 'status', 'revisor', 'onde')}
        out['versao_atual'] = N.ultima(r)
        out['apontamentos'] = [{**{k: c.get(k) for k in ('id', 'v', 'texto', 'autor', 'status', 'nota', 'reaberto', 'strokes', 'historico')},
                                'video_inteiro': bool(c.get('geral')), 'link_publico': c['autor'] in r.get('links', []),
                                'anexos': [N.pasta(r['id'], 'anexos', c['id'], x['nome']) for x in c.get('anexos', [])],
                                'tipo': CATEGORIAS.get(c.get('cat')), 'segundos': c['t'], 'tempo': tc(c['t'], meta(r, c['v'])['fps']),
                                'quadro': quadro_de(r, c),
                                **({'fim_segundos': c['t2'], 'fim_tempo': tc(c['t2'], meta(r, c['v'])['fps']), 'fim_quadro': quadro_de(r, c, 't2')}
                                   if c.get('t2') is not None else {}),
                                **({} if c.get('geral') else {'imagem': N.pasta(r['id'], 'ap', f"{c['id']}.jpg")})} for c in L]
        return print(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Revisão {r['id']}: \"{r['titulo']}\". Revisor: {r['revisor']}. Versão atual: v{N.ultima(r)}. "
          f"Situação: {'APROVADA' if r['status'] == 'aprovada' else 'aberta'}.")
    print('Tempo = minutos:segundos:quadro, em segundos e no número do quadro da versão indicada; "A → B" é um trecho, do começo ao fim. '
          'Posições do desenho: % da largura (x) e da altura (y), a partir do canto de cima à esquerda.')
    if not L:
        return print('\nNenhum apontamento enviado ainda.')
    print(f"\nA corrigir: {sum(c['status'] == 'enviado' for c in L)}  ·  corrigidos esperando o revisor: {sum(c['status'] == 'corrigido' for c in L)}  ·  "
          f"aprovados: {sum(c['status'] == 'aprovado' for c in L)}")
    for c in L:
        m = meta(r, c['v'])
        tipo = f" · {CATEGORIAS[c['cat']]}" if c.get('cat') else ''
        if c.get('geral'):
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · VÍDEO INTEIRO (nota geral, sem ponto no tempo; feita na v{c['v']})")
        elif c.get('t2') is not None:
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · trecho {tc(c['t'], m['fps'])} → {tc(c['t2'], m['fps'])} "
                  f"({c['t']:.2f}–{c['t2']:.2f} s, quadros {quadro_de(r, c)}–{quadro_de(r, c, 't2')} da v{c['v']})")
        else:
            print(f"\n[{c['id']}] {c['status'].upper()}{tipo} · {tc(c['t'], m['fps'])} ({c['t']:.2f} s, quadro {quadro_de(r, c)} da v{c['v']})")
        if c['autor'] in r.get('links', []):
            print(f"  Veio do link público: {c['autor']} não está no OpenBot e vê a sua resposta no link (versão nova e \"corrigido\").")
        for h in N.historico(c):
            print(h)
        for s in c['strokes']:
            print(f'  Desenho: {N.desenho(s)}')
        for x in c.get('anexos', []):
            tam = f"{x['tam'] / 1e6:.1f} MB" if x['tam'] >= 1e5 else f"{max(1, round(x['tam'] / 1e3))} KB"
            print(f"  Arquivo anexado para usar ({tam}): {N.pasta(r['id'], 'anexos', c['id'], x['nome'])}")
        if not c.get('geral'):
            print(f"  Imagem do quadro{' inicial' if c.get('t2') is not None else ''}{' com o desenho' if c.get('img_desenho') else ''}: "
                  f"{N.pasta(r['id'], 'ap', c['id'] + '.jpg')}")
    print(N.rodape(r))


def cmd_nova(a):
    N.validar_nova(a)
    rid = N.nova_pasta(a.titulo)
    try:
        m = preparar(a.video, N.pasta(rid, 'v1'))
        r = N.nova(rid, a, {'origem': os.path.abspath(a.video), 'meta': m})
    except BaseException:
        shutil.rmtree(N.pasta(rid), ignore_errors=True)
        raise
    fazer_leve(rid, 1)
    print(f'Revisão criada: {rid}. ' + entrega(r), file=sys.stderr)
    print(N.cartao(r))


def cmd_versao(a):
    rid = N.revisao(a.id)['id']
    N.aberta(N.ler_rev(rid))
    tmp = N.pasta(rid, f'.nova-{os.getpid()}')
    m = preparar(a.video, tmp)  # fora da trava: o revisor continua usando o cartão enquanto converte
    with N.trava(rid):
        r = N.ler_rev(rid)
        n = N.ultima(r) + 1
        os.rename(tmp, N.pasta(rid, f'v{n}'))
        r['versoes'].append({'n': n, 'em': N.agora(), 'origem': os.path.abspath(a.video), 'nota': a.nota, 'meta': m})
        N.gravar(rid, r)
    fazer_leve(rid, n)
    falta = [c['id'] for c in r['apontamentos'] if c['status'] == 'enviado']
    print(f"v{n} pronta na revisão {rid}." + (f" Marque o que corrigiu: revisao corrigido {rid} AP \"o que mudou\" (abertos: {', '.join(falta)})." if falta else '')
          + ' ' + entrega(r, n), file=sys.stderr)
    print(N.cartao(r))


def cmd_corrigido(a):
    def pos(r, c, n):
        t = c['t'] if a.tempo is None or c.get('geral') else a.tempo
        m = meta(r, n)
        if not 0 <= t <= m['frames'] / m['fps']:
            raise Erro('--tempo fora da duração da versão atual.')
        t2 = None if c.get('t2') is None else round(min(m['frames'] / m['fps'], c['t2'] + t - c['t']), 4)
        return {'t': round(t, 4), 't2': t2 if t2 is not None and t2 > t else None}
    N.corrigido(a.id, a.ap, a.nota, pos)
    print(f'{a.ap} marcado como corrigido.')


def cmd_entregar(a):
    r = N.revisao(a.id)
    print(entrega(r, a.versao) + N.cartao(r))


def cmd_final(a):
    r = N.revisao(a.id)
    if r['status'] != 'aprovada':
        raise Erro(f"\"{r['titulo']}\" ainda não foi aprovado (v{N.ultima(r)} em revisão). Nada deste vídeo sai para cliente, redes sociais, "
                   f"Drive compartilhado ou gente de fora antes da aprovação: entregue o vídeo e o cartão (revisao entregar {r['id']}) e espere.")
    n = (r.get('aprovacao') or {}).get('v') or N.ultima(r)
    print(N.pasta(r['id'], f'v{n}', 'original.mp4'))


def cmd_aprovar(a):
    palavras = re.sub(r'\s+', ' ', a.palavras).strip()
    if len(palavras) < 2:
        raise Erro('--palavras: copie a frase em que o revisor aprovou, como ele escreveu.')
    r = N.mudar(N.revisao(a.id)['id'], lambda r: aprovar_video(r, f"{r['revisor']} (no chat)", 'palavras', palavras[:500]))
    limpar_cache(r)
    print(f"\"{r['titulo']}\" aprovado pelas palavras de {r['revisor']} (v{N.ultima(r)}). O cartão já mostra aprovado. Arquivo aprovado: revisao final {r['id']}")


def cmd_leve(a):
    r = N.revisao(a.id)
    vdir = N.pasta(a.id, f'v{a.n}')
    if not os.path.isfile(os.path.join(vdir, 'original.mp4')):
        if not a.de:
            raise Erro(f'v{a.n} não tem original.mp4: passe --de VIDEO (o mesmo arquivo da versão).')
        assistivel(a.de, os.path.join(vdir, 'original.mp4'))
    leve(vdir, meta(r, a.n))


def main():
    p = argparse.ArgumentParser(prog='revisao', description='Revisão de vídeo no OpenBot (cartão no chat).')
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('nova', help='cria a revisão de um vídeo e imprime o cartão (HTML)')
    x.add_argument('video')
    N.args_nova(x, nome='Videomaker', revisor=os.environ.get('REVISAO_REVISOR', 'Revisor'))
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
    x = s.add_parser('entregar', help='diz o vídeo para anexar na conversa e imprime o cartão: entregue os dois juntos')
    x.add_argument('id')
    x.add_argument('--versao', type=int, help='outra versão que não a atual')
    x.set_defaults(f=cmd_entregar)
    x = s.add_parser('final', help='imprime o arquivo aprovado; recusa se o vídeo ainda não foi aprovado')
    x.add_argument('id')
    x.set_defaults(f=cmd_final)
    x = s.add_parser('aprovar', help='registra a aprovação que o revisor escreveu no chat (aprova o vídeo e o que estava corrigido)')
    x.add_argument('id')
    x.add_argument('--palavras', required=True, help='a frase do revisor, como ele escreveu')
    x.set_defaults(f=cmd_aprovar)
    N.comandos_comuns(s)
    x = s.add_parser('leve', help='prepara o vídeo do "Assistir" (o nova e o versao já fazem isso sozinhos)')
    x.add_argument('id')
    x.add_argument('n', type=int)
    x.add_argument('--de', help='o arquivo da versão, se ela é anterior ao "Assistir"')
    x.set_defaults(f=cmd_leve)
    x = s.add_parser('servir', help='roda o servidor do cartão')
    x.add_argument('host')
    x.add_argument('porta', type=int)
    x.set_defaults(f=lambda a: N.servidor(a.host, a.porta, rotas, ACOES, CAMPOS, envio=envio))
    N.rodar(p)


if __name__ == '__main__':
    main()
