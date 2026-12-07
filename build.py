#!/usr/bin/env python3
# Gera web/app.js (a tela que o cartão do chat carrega) a partir de web/comum.js e web/imagem.html.
import json, os, re
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
s = open(os.path.join(d, 'imagem.html')).read()
css = re.search(r'<style>(.*?)</style>', s, re.S).group(1)
body = re.search(r'<body>(.*?)<script>', s, re.S).group(1)
js = re.search(r'<script>(.*?)</script>\s*</body>', s, re.S).group(1)
comum = open(os.path.join(d, 'comum.js')).read()
out = (f"(() => {{ const st = document.createElement('style'); st.textContent = {json.dumps(css)}; document.head.appendChild(st);\n"
       f"document.body.innerHTML = {json.dumps(body)}; }})();\n{comum}\n{js}")
open(os.path.join(d, 'app.js'), 'w').write(out)
os.chmod(os.path.join(d, 'app.js'), 0o644)
