#!/usr/bin/env python3
# Gera as telas que o cartão do chat carrega: web/app.js (imagem) e web/video.js (vídeo), cada uma com web/comum.js e web/voz.js.
import hashlib, json, os, re
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
ler = lambda n: open(os.path.join(d, n)).read()


def tela(html, extras, saida):
    s = ler(html)
    css = re.search(r'<style>(.*?)</style>', s, re.S).group(1)
    body = re.search(r'<body>(.*?)<script>', s, re.S).group(1)
    js = re.search(r'<script>(.*?)</script>\s*</body>', s, re.S).group(1)
    out = (f"(() => {{ const st = document.createElement('style'); st.textContent = {json.dumps(css)}; document.head.appendChild(st);\n"
           f"document.body.innerHTML = {json.dumps(body)}; }})();\n" + '\n'.join(ler(n) for n in ('comum.js', 'voz.js', *extras)) + f"\n{js}")
    out = f"window.REVISAO_APP = '{hashlib.sha1(out.encode()).hexdigest()[:12]}';\n" + out  # o servidor informa esta versão no estado
    open(os.path.join(d, saida), 'w').write(out)
    os.chmod(os.path.join(d, saida), 0o644)


tela('imagem.html', ['camadas.js'], 'app.js')
tela('video.html', [], 'video.js')
