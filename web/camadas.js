/* Editor raster reutilizável: usa apenas o manifesto JSON validado pelo servidor.
   Cada camada guarda `de`, o índice da camada original que lhe dá a imagem; repetir `de` é uma cópia. A ordem da lista é a de desenho. */
const LE = {data: null, original: null, nomes: [], imagens: {}, blur: new Map(), q: 0, l: 0, undo: [], drag: null, openId: 0, guias: [], g: -1, verGuias: true};
const lc = $('#layerCanvas'), lx = lc.getContext('2d');
const CAMPOS_L = ['de', 'name', 'x', 'y', 'rotation', 'scale', 'blur', 'o', 'troca']; // o: a camada original de uma troca
const lstatus = s => { $('#layerStatus').textContent = s };
const llayers = () => LE.data[LE.nomes[LE.q]].layers;
const lpos = () => llayers()[LE.l];
const lsnap = () => LE.nomes.map(n => LE.data[n].layers.map(l => Object.fromEntries(CAMPOS_L.map(k => [k, l[k]]))));
const ldirty = () => LE.original && JSON.stringify(lsnap()) !== LE.original;
const limg = (n, l) => LE.imagens[n].layers[l.de];
const lpx = () => lc.width / Math.max(1, lc.getBoundingClientRect().width || lc.width); // px da arte por px de tela
/* Guias: reta que passa por (x, y) com inclinação a (0 = horizontal, 90 = vertical). Ficam na revisão, por imagem, fora do desfazer. */
const lguias = () => LE.guias[LE.q];
const lguia = () => lguias()[LE.g];
const ldir = g => [Math.cos(g.a * Math.PI / 180), Math.sin(g.a * Math.PI / 180)];
const lgiroG = g => { const [dx, dy] = ldir(g), k = 48 * lpx(); return [g.x + dx * k, g.y + dy * k] };
function lhitGuia(x, y, toque) {
  if (!LE.verGuias) return null;
  const t = (toque ? 16 : 7) * lpx(), g = lguia();
  if (g) { const [kx, ky] = lgiroG(g); if (Math.hypot(x - kx, y - ky) <= t + 4 * lpx()) return {tipo: 'gGiro', i: LE.g} }
  for (let i = lguias().length - 1; i >= 0; i--) {
    const h = lguias()[i], [dx, dy] = ldir(h);
    if (Math.abs((x - h.x) * dy - (y - h.y) * dx) <= t) return {tipo: 'gMover', i};
  }
  return null;
}
function lguiasSalvar() { api('guias', {q: LE.q + 1, guias: lguias()}).catch(falhou) }
/* Ímã: as bordas e o centro da camada (caixa já girada) grudam nas guias retas próximas. */
function limantar(l) {
  if (!LE.verGuias) return;
  const im = limg(LE.nomes[LE.q], l), a = l.rotation * Math.PI / 180, hw = im.naturalWidth * l.scale / 2, hh = im.naturalHeight * l.scale / 2;
  const ex = Math.abs(hw * Math.cos(a)) + Math.abs(hh * Math.sin(a)), ey = Math.abs(hw * Math.sin(a)) + Math.abs(hh * Math.cos(a));
  const cx = l.x + im.naturalWidth / 2, cy = l.y + im.naturalHeight / 2, tol = 8 * lpx();
  let bx = null, by = null;
  const perto = (alvo, cs, b) => cs.reduce((m, c) => { const d = alvo - c; return Math.abs(d) <= tol && (m === null || Math.abs(d) < Math.abs(m)) ? d : m }, b);
  for (const g of lguias()) {
    if (Math.abs(Math.abs(g.a) - 90) < .01) bx = perto(g.x, [cx - ex, cx, cx + ex], bx);
    else if (Math.abs(g.a) < .01) by = perto(g.y, [cy - ey, cy, cy + ey], by);
  }
  if (bx !== null) l.x = Math.round(l.x + bx);
  if (by !== null) l.y = Math.round(l.y + by);
}
function lrecord() { LE.undo.push({s: lsnap(), q: LE.q, l: LE.l}); if (LE.undo.length > 80) LE.undo.shift() }
function lrestore(u) { LE.nomes.forEach((n, q) => { LE.data[n].layers = u.s[q].map(l => ({...l})) }); LE.q = u.q; LE.l = Math.min(u.l, llayers().length - 1); ldraw(); lcontrols() }
async function ldecode(src) { const im = new Image(); im.src = src; await im.decode(); return im }

/* Desfoque próprio (três caixas ≈ gaussiano): igual em qualquer navegador e no PNG salvo. */
function lblurred(n, l) {
  const r = Math.round(l.blur), k = `${n}:${l.de}:${r}`;
  if (LE.blur.has(k)) return LE.blur.get(k);
  const im = limg(n, l), pad = 3 * r, w = im.naturalWidth + 2 * pad, h = im.naturalHeight + 2 * pad;
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const cx = c.getContext('2d'); cx.drawImage(im, pad, pad);
  const id = cx.getImageData(0, 0, w, h), d = id.data, a = new Float32Array(d.length), t = new Float32Array(d.length);
  for (let i = 0; i < d.length; i += 4) { const al = d[i + 3] / 255; a[i] = d[i] * al; a[i + 1] = d[i + 1] * al; a[i + 2] = d[i + 2] * al; a[i + 3] = d[i + 3] }
  const caixa = (src, dst, len, n2, passo, linha) => {
    for (let j = 0; j < n2; j++) for (let ch = 0; ch < 4; ch++) {
      const o = j * linha + ch; let s = 0;
      for (let i = -r; i <= r; i++) s += src[o + Math.min(len - 1, Math.max(0, i)) * passo];
      for (let i = 0; i < len; i++) {
        dst[o + i * passo] = s / (2 * r + 1);
        s += src[o + Math.min(len - 1, i + r + 1) * passo] - src[o + Math.max(0, i - r) * passo];
      }
    }
  };
  for (let p = 0; p < 3; p++) { caixa(a, t, w, h, 4, w * 4); caixa(t, a, h, w, w * 4, 4) }
  for (let i = 0; i < d.length; i += 4) { const al = a[i + 3]; d[i + 3] = al; for (let ch = 0; ch < 3; ch++) d[i + ch] = al ? a[i + ch] * 255 / al : 0 }
  cx.putImageData(id, 0, 0);
  const out = {c, pad}; LE.blur.set(k, out); return out;
}
function lpaint(ctx, nome) {
  const f = LE.data[nome];
  ctx.clearRect(0, 0, f.size[0], f.size[1]);
  ctx.drawImage(LE.imagens[nome].base, 0, 0);
  f.layers.forEach(l => {
    const im = limg(nome, l), w = im.naturalWidth, h = im.naturalHeight;
    ctx.save(); ctx.translate(l.x + w / 2, l.y + h / 2); ctx.rotate(l.rotation * Math.PI / 180); ctx.scale(l.scale, l.scale);
    if (l.blur >= .5) { const b = lblurred(nome, l); ctx.drawImage(b.c, -w / 2 - b.pad, -h / 2 - b.pad) }
    else ctx.drawImage(im, -w / 2, -h / 2);
    ctx.restore();
  });
}
function ldraw() {
  if (!LE.data) return;
  const nome = LE.nomes[LE.q], f = LE.data[nome];
  lc.width = f.size[0]; lc.height = f.size[1];
  lpaint(lx, nome);
  if (LE.verGuias) lguias().forEach((g, i) => {
    const [dx, dy] = ldir(g), D = lc.width + lc.height, px = lpx(), on = i === LE.g;
    lx.save(); lx.lineWidth = (on ? 2 : 1) * px; lx.strokeStyle = on ? '#ff3df2' : '#00e5ff';
    lx.beginPath(); lx.moveTo(g.x - dx * D, g.y - dy * D); lx.lineTo(g.x + dx * D, g.y + dy * D); lx.stroke();
    if (on) { const k = lgiroG(g); lx.fillStyle = '#fff'; for (const [cx, cy, r] of [[g.x, g.y, 4], [...k, 7]]) { lx.beginPath(); lx.arc(cx, cy, r * px, 0, 7); lx.fill(); lx.stroke() } }
    lx.restore();
  });
  if (!lpos()) return;
  const l = lpos(), im = limg(nome, l), px = lc.width / Math.max(1, lc.getBoundingClientRect().width || lc.width);
  lx.save(); lx.translate(l.x + im.naturalWidth / 2, l.y + im.naturalHeight / 2);
  lx.rotate(l.rotation * Math.PI / 180); lx.scale(l.scale, l.scale);
  const k = px / l.scale; lx.lineWidth = 2 * k; lx.setLineDash([8 * k, 6 * k]);
  for (const [cor, off] of [['#000', 0], ['#7484ff', 7 * k]]) { lx.strokeStyle = cor; lx.lineDashOffset = off; lx.strokeRect(-im.naturalWidth / 2, -im.naturalHeight / 2, im.naturalWidth, im.naturalHeight) }
  lx.restore();
  const g = lgeo(), m = 5 * g.px;
  lx.lineWidth = 1.5 * g.px; lx.strokeStyle = '#7484ff'; lx.fillStyle = '#fff';
  lx.beginPath(); lx.moveTo(...g.topo); lx.lineTo(...g.giro); lx.stroke();
  for (const [a, b] of g.cantos) { lx.fillRect(a - m, b - m, 2 * m, 2 * m); lx.strokeRect(a - m, b - m, 2 * m, 2 * m) }
  lx.beginPath(); lx.arc(...g.giro, 6 * g.px, 0, 7); lx.fill(); lx.stroke();
}
/* Alças da camada selecionada, como no Photoshop: os cantos mudam a escala a partir do centro; a bolinha de cima gira. */
function lgeo() {
  const l = lpos(), im = limg(LE.nomes[LE.q], l), px = lc.width / Math.max(1, lc.getBoundingClientRect().width || lc.width);
  const a = l.rotation * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a), hw = im.naturalWidth * l.scale / 2, hh = im.naturalHeight * l.scale / 2;
  const cx = l.x + im.naturalWidth / 2, cy = l.y + im.naturalHeight / 2, P = (u, v) => [cx + u * cos - v * sin, cy + u * sin + v * cos];
  return {px, cx, cy, cantos: [P(-hw, -hh), P(hw, -hh), P(hw, hh), P(-hw, hh)], topo: P(0, -hh), giro: P(0, -hh - 30 * px)};
}
function lalca(x, y, toque) {
  if (!lpos()) return null;
  const g = lgeo(), t = (toque ? 22 : 12) * g.px;
  if (Math.hypot(x - g.giro[0], y - g.giro[1]) <= t) return 'giro';
  return g.cantos.some(([a, b]) => Math.hypot(x - a, y - b) <= t) ? 'canto' : null;
}
function lcampos() {
  const l = lpos();
  for (const id of ['layerX', 'layerY', 'layerRotation', 'layerScale', 'layerBlur']) $('#' + id).disabled = !l;
  $('#layerRotation').value = l ? l.rotation : ''; $('#layerScale').value = l ? Math.round(l.scale * 100) : '';
  $('#layerX').value = l ? l.x : ''; $('#layerY').value = l ? l.y : ''; $('#layerBlur').value = l ? l.blur : '';
}
function lcontrols() {
  $('#layerTabs').innerHTML = LE.nomes.map((n, i) => `<button class="btn ${i === LE.q ? 'on' : ''}" data-lq="${i}">${esc(n)}</button>`).join('');
  const L = llayers(), l = lpos();
  const n = LE.nomes[LE.q];
  $('#layerList').innerHTML = L.map((c, i) => `<button class="lt ${i === LE.l ? 'on' : ''}" data-ll="${i}" title="${esc(c.name)}" aria-label="${esc(c.name)}"><img alt="" src="${limg(n, c).src}"${c.blur >= .5 ? ' style="filter:blur(1.5px)"' : ''}><span>${esc(c.name)}</span></button>`).reverse().join('');
  lcampos();
  $('#layerUp').disabled = !l || LE.l === L.length - 1;
  $('#layerDown').disabled = !l || LE.l === 0;
  $('#layerDup').disabled = !l || L.length >= 32;
  $('#layerDel').disabled = !l || L.length < 2;
  $('#layerUndo').disabled = !LE.undo.length;
  $('#lTroca').hidden = !l;
  const g = lguia(); $('#gSel').hidden = !g; if (g && document.activeElement !== $('#gAng')) $('#gAng').value = g.a;
  $('#gVer').textContent = LE.verGuias ? 'Ocultar' : 'Mostrar'; $('#gVer').setAttribute('aria-pressed', LE.verGuias);
}
async function abrirCamadas() {
  if (!S.camadas.includes(last()) || fechada()) return;
  if (S.view !== last()) mostrar(last()); // as camadas são sempre da versão atual
  const openId = ++LE.openId, proposta = S.edicao === 'proposta';
  $('#layerTitle').textContent = proposta ? 'Propor edição' : 'Editar camadas';
  $('#layerSave').textContent = proposta ? 'Enviar proposta' : 'Salvar nova versão';
  // No cartão, o editor ocupa a altura que a revisão já tem na conversa (até caber na tela), sem vh: vh no cartão faz o quadro crescer sem parar.
  if (!PAGINA && innerWidth > 650) $('#layerS .layer-shell').style.height = Math.max(720, Math.min(document.documentElement.scrollHeight - 24, screen.availHeight - 160)) + 'px';
  lx.clearRect(0, 0, lc.width, lc.height); $('#layerS').classList.add('carregando'); // sem a arte da vez anterior: até carregar, nada é clicável
  lstatus('Carregando camadas…'); $('#layerS').classList.add('open'); document.body.classList.add('editando'); document.body.scrollIntoView({block: 'start'});
  try {
    const r = await fetch(`${API}camadas/v${last()}`, {cache: 'no-store'});
    const m = await r.json(); if (!r.ok) throw new Error(m.erro || 'Camadas indisponíveis.');
    if (openId !== LE.openId) return;
    LE.nomes = Object.keys(m.quadros); LE.imagens = {}; LE.blur.clear();
    LE.data = Object.fromEntries(LE.nomes.map(n => [n, {size: m.quadros[n].size,
      layers: m.quadros[n].layers.map((l, de) => ({de, name: l.name, x: l.x, y: l.y, rotation: l.rotation || 0, scale: l.scale || 1, blur: l.blur || 0}))}]));
    for (const n of LE.nomes) {
      const f = m.quadros[n];
      LE.imagens[n] = {base: await ldecode(f.base), layers: await Promise.all(f.layers.map(l => ldecode(l.src)))};
      if (openId !== LE.openId) return;
    }
    LE.original = JSON.stringify(lsnap()); LE.q = 0; LE.l = -1; LE.g = -1; LE.undo = [];
    const aplicadas = [];
    for (const t of m.trocas || []) { // a camada nova entra no lugar da antiga, com o mesmo centro, giro e escala
      const f = LE.data[t.quadro]; if (!f) continue;
      const img = await ldecode(t.src), i = LE.imagens[t.quadro].layers.push(img) - 1;
      if (openId !== LE.openId) return;
      for (const l of f.layers.filter(l => l.name === t.camada)) {
        const old = limg(t.quadro, l);
        l.x = Math.round(l.x + (old.naturalWidth - img.naturalWidth) / 2); l.y = Math.round(l.y + (old.naturalHeight - img.naturalHeight) / 2);
        if (l.o === undefined) l.o = l.de;
        l.de = i; l.troca = t.id; aplicadas.push(`“${t.camada}” (${t.quadro})`);
      }
    }
    if (aplicadas.length) LE.q = Math.max(0, LE.nomes.indexOf((m.trocas.find(t => LE.data[t.quadro]) || {}).quadro));
    LE.guias = LE.nomes.map((_, i) => ((S.guias || {})[i + 1] || []).map(g => ({...g})));
    LE.versao = m.versao; $('#layerS').classList.remove('carregando'); lcontrols(); ldraw();
    lstatus(aplicadas.length ? `Troca do agente aplicada em ${[...new Set(aplicadas)].join(', ')}. Confira, ajuste e salve a nova versão; Restaurar (⟲) volta ao conteúdo anterior.`
      : proposta ? 'Suas alterações vão como proposta; a versão oficial não muda.' : 'Clique numa camada para editar. Clique fora para ver sem seleção.');
  } catch (e) { if (openId === LE.openId) { lstatus(e.message); LE.data = null } }
}
function fecharCamadas() { LE.openId++; $('#layerS').classList.remove('carregando'); lcancelar.sure = 0; clearTimeout(lcancelar.t); $('#layerCancel').textContent = 'Cancelar'; $('#layerS .layer-shell').style.height = ''; $('#layerS').classList.remove('open'); document.body.classList.remove('editando'); LE.data = LE.original = null; LE.imagens = {}; LE.blur.clear(); LE.drag = null }
function lmudar(fn, msg) { if (!LE.data) return; lrecord(); fn(); ldraw(); lcontrols(); if (msg) lstatus(msg) }
/* Cancelar com alterações pede um segundo toque: sair sem querer não pode jogar o trabalho fora. */
function lcancelar() {
  if (!ldirty() || lcancelar.sure) return fecharCamadas();
  lcancelar.sure = 1; $('#layerCancel').textContent = 'Descartar alterações?';
  lstatus('Há alterações não salvas. Toque de novo para sair sem salvar, ou use Salvar nova versão.');
  clearTimeout(lcancelar.t); lcancelar.t = setTimeout(() => { lcancelar.sure = 0; $('#layerCancel').textContent = 'Cancelar' }, 5000);
}
$('#layerCancel').onclick = lcancelar;
$('#layerTabs').onclick = e => { const b = e.target.closest('[data-lq]'); if (b && LE.data) { LE.q = +b.dataset.lq; LE.l = LE.g = -1; lcontrols(); ldraw() } };
$('#layerList').onclick = e => { const b = e.target.closest('[data-ll]'); if (b && LE.data) { LE.l = +b.dataset.ll; LE.g = -1; lcontrols(); ldraw() } };
$('#layerUndo').onclick = () => { if (LE.undo.length) { lrestore(LE.undo.pop()); lstatus('Última alteração desfeita.') } };
$('#layerReset').onclick = () => { if (LE.data && ldirty()) lmudar(() => { const o = JSON.parse(LE.original); LE.nomes.forEach((n, q) => { LE.data[n].layers = o[q] }); LE.l = Math.min(LE.l, llayers().length - 1) }, 'Camadas originais restauradas.') };
const ltroca = d => lmudar(() => { const L = llayers(), j = LE.l + d; [L[LE.l], L[j]] = [L[j], L[LE.l]]; LE.l = j });
$('#layerUp').onclick = () => { if (LE.data && LE.l >= 0 && LE.l < llayers().length - 1) ltroca(1) };
$('#layerDown').onclick = () => { if (LE.data && LE.l > 0) ltroca(-1) };
$('#layerDup').onclick = () => { if (LE.data && lpos() && llayers().length < 32) lmudar(() => {
  const l = lpos(); llayers().splice(LE.l + 1, 0, {...l, name: (l.name.replace(/ \(cópia\)$/, '') + ' (cópia)').slice(0, 80), x: l.x + 24, y: l.y + 24}); LE.l++ }, 'Cópia criada acima da original.') };
/* Excluir tira a camada só da versão nova; Desfazer ou Restaurar traz de volta, e a versão anterior continua com ela. */
function lexcluir() { const L = LE.data && llayers();
  if (L && lpos() && L.length > 1) { const n = lpos().name; lmudar(() => { L.splice(LE.l, 1); LE.l = -1 }, `“${n}” excluída. Desfazer (↶) traz de volta.`) } }
$('#layerDel').onclick = lexcluir;
/* campo: [propriedade, fator de exibição, mínimo, máximo, unidades por px arrastado na régua] */
const LCAMPOS = {layerX: ['x', 1, -100000, 100000, 1], layerY: ['y', 1, -100000, 100000, 1], layerRotation: ['rotation', 1, -36000, 36000, .5],
  layerScale: ['scale', 100, 5, 2000, .5], layerBlur: ['blur', 1, 0, 100, .1]};
for (const [id, [prop, f, min, max, k]] of Object.entries(LCAMPOS)) {
  const inp = $('#' + id), regua = inp.closest('label').nextElementSibling, ler = d => prop === 'blur' ? Math.round(d) : d / f;
  inp.addEventListener('change', e => {
    if (!LE.data || !lpos()) return;
    const d = Number(e.target.value);
    if (!Number.isFinite(d) || d < min || d > max) { lcontrols(); return lstatus('Valor fora do limite.') }
    const v = ler(d); if (v !== lpos()[prop]) lmudar(() => { lpos()[prop] = v });
  });
  let g = null;
  regua.onpointerdown = e => { if (!LE.data || !lpos()) return; try { regua.setPointerCapture(e.pointerId) } catch {} lrecord(); g = {x: e.clientX, d: Math.round(lpos()[prop] * f), mudou: false}; regua.classList.add('on') };
  regua.onpointermove = e => {
    if (!g) return;
    const dx = e.clientX - g.x, d = Math.min(max, Math.max(min, Math.round(g.d + dx * k))), v = ler(d);
    regua.style.backgroundPositionX = dx + 'px';
    if (v !== lpos()[prop]) { lpos()[prop] = v; inp.value = d; g.mudou = true; ldraw() }
  };
  regua.onpointerup = regua.onpointercancel = () => { if (!g) return; if (!g.mudou) LE.undo.pop(); g = null; regua.classList.remove('on'); lcontrols() };
}
function lpoint(e) { const r = lc.getBoundingClientRect(); return [(e.clientX - r.left) * lc.width / r.width, (e.clientY - r.top) * lc.height / r.height] }
/* A camada de cima sob o ponto; se nenhuma cobre o ponto, a mais próxima dentro de uma folga de dedo (22 px de tela),
   para que textos pequenos sejam fáceis de pegar. */
function lhit(x, y) {
  const n = LE.nomes[LE.q], L = llayers(), folga = 22 * lc.width / Math.max(1, lc.getBoundingClientRect().width);
  let perto = -1, melhor = Infinity;
  for (let i = L.length - 1; i >= 0; i--) {
    const l = L[i], im = limg(n, l), cx = l.x + im.naturalWidth / 2, cy = l.y + im.naturalHeight / 2;
    const a = -l.rotation * Math.PI / 180, dx = x - cx, dy = y - cy;
    const u = Math.abs(dx * Math.cos(a) - dy * Math.sin(a)) - im.naturalWidth * l.scale / 2;
    const v = Math.abs(dx * Math.sin(a) + dy * Math.cos(a)) - im.naturalHeight * l.scale / 2;
    if (u <= 0 && v <= 0) return i;
    const dist = Math.hypot(Math.max(0, u), Math.max(0, v));
    if (dist <= folga && dist < melhor) { melhor = dist; perto = i }
  }
  return perto;
}
lc.addEventListener('pointerdown', e => {
  if (!LE.data) return;
  const [x, y] = lpoint(e); let alca = lalca(x, y, e.pointerType !== 'mouse');
  if (alca) {
    const g = lgeo(), l = lpos();
    LE.drag = {tipo: alca, x, y, cx: g.cx, cy: g.cy, s0: l.scale, r0: l.rotation, d0: Math.hypot(x - g.cx, y - g.cy) || 1, a0: Math.atan2(y - g.cy, x - g.cx), moved: false};
  } else if ((alca = lhitGuia(x, y, e.pointerType !== 'mouse'))) {
    LE.g = alca.i; LE.l = -1; const g = lguia(); LE.drag = {tipo: alca.tipo, x, y, gx: g.x, gy: g.y, moved: false}; alca = alca.tipo === 'gGiro' ? 'giro' : null;
  } else {
    const i = lhit(x, y);
    if (i < 0) return ldesmarcar(); // clicar no fundo solta a seleção, para ver o resultado
    LE.l = i; LE.g = -1; const l = lpos(); LE.drag = {tipo: 'mover', x, y, ox: l.x, oy: l.y, moved: false};
  }
  if (alca === 'giro') lc.style.cursor = 'grabbing';
  try { lc.setPointerCapture(e.pointerId) } catch {} lcontrols(); ldraw();
});
lc.addEventListener('pointermove', e => {
  if (!LE.data) return;
  if (LE.drag && !e.buttons) { LE.drag = null; lcontrols() }
  const [x, y] = lpoint(e), d = LE.drag;
  if (!d) { const a = lalca(x, y), h = !a && lhitGuia(x, y); lc.style.cursor = a === 'giro' || (h && h.tipo === 'gGiro') ? 'grab' : a === 'canto' ? 'nwse-resize' : h || lhit(x, y) >= 0 ? 'move' : 'default'; return }
  if (!d.moved && Math.hypot(x - d.x, y - d.y) >= 2) { if (d.tipo[0] !== 'g') lrecord(); d.moved = true }
  if (!d.moved) return;
  if (d.tipo === 'gMover') { const g = lguia(); g.x = Math.round(d.gx + x - d.x); g.y = Math.round(d.gy + y - d.y); return ldraw() }
  if (d.tipo === 'gGiro') { const g = lguia(); let a = Math.atan2(y - g.y, x - g.x) * 180 / Math.PI; a = e.shiftKey ? Math.round(a / 15) * 15 : Math.round(a * 2) / 2; while (a > 90) a -= 180; while (a < -90) a += 180; g.a = a; lcontrols(); return ldraw() }
  const l = lpos();
  if (d.tipo === 'mover') { l.x = Math.round(d.ox + x - d.x); l.y = Math.round(d.oy + y - d.y); limantar(l) }
  else if (d.tipo === 'canto') l.scale = Math.min(20, Math.max(.05, Math.round(d.s0 * Math.hypot(x - d.cx, y - d.cy) / d.d0 * 100) / 100));
  else { const r = d.r0 + (Math.atan2(y - d.cy, x - d.cx) - d.a0) * 180 / Math.PI; l.rotation = e.shiftKey ? Math.round(r / 15) * 15 : Math.round(r) }
  ldraw(); lcampos();
});
lc.addEventListener('pointerup', () => { const d = LE.drag; LE.drag = null; lc.style.cursor = ''; lcontrols(); if (d && d.moved && d.tipo[0] === 'g') lguiasSalvar() });
lc.addEventListener('pointercancel', () => { LE.drag = null; lcontrols() });
lc.addEventListener('lostpointercapture', () => { LE.drag = null });
function ldesmarcar() { if (!LE.data || (LE.l < 0 && LE.g < 0)) return; LE.drag = null; LE.l = LE.g = -1; lcontrols(); ldraw(); lstatus('Nada selecionado. Clique numa camada para editar.') }
lc.parentElement.addEventListener('pointerdown', e => { if (e.target === e.currentTarget) ldesmarcar() });
$('#layerSave').onclick = async () => {
  if (!LE.data || !ldirty()) return lstatus('Faça uma alteração antes de salvar.');
  const b = $('#layerSave'), proposta = S.edicao === 'proposta', q = LE.q + 1, rotulo = b.textContent;
  b.disabled = $('#layerCancel').disabled = true; b.textContent = proposta ? 'Enviando…' : 'Salvando…'; $('#layerS').classList.add('salvando');
  lstatus('Salvando: gerando as imagens na resolução original…');
  try {
    const quadros = LE.nomes.map(n => {
      const f = LE.data[n], c = document.createElement('canvas'); c.width = f.size[0]; c.height = f.size[1];
      lpaint(c.getContext('2d'), n);
      return {png: c.toDataURL('image/png'), layers: f.layers.map(l => ({de: l.o ?? l.de, name: l.name, x: l.x, y: l.y, rotation: l.rotation, scale: l.scale, blur: l.blur, ...(l.troca ? {troca: l.troca} : {})}))};
    });
    const r = await fetch(API + 'salvar_camadas', {method: 'POST', headers: {'Content-Type': 'text/plain;charset=UTF-8'}, body: JSON.stringify({versao_base: LE.versao, quadros})});
    const j = await r.json(); if (!r.ok) throw new Error(j.erro || 'Não foi possível salvar.');
    fecharCamadas(); aplicar(j);
    if (!proposta) mostrar(last(), q); // volta para a revisão já na versão nova, no formato que estava sendo editado
    toast(proposta ? 'Proposta enviada. A versão oficial não mudou.' : `✓ v${last()} salva. A v${last() - 1} e os apontamentos continuam guardados.`);
  } catch (e) { lstatus(e.message) }
  finally { b.disabled = $('#layerCancel').disabled = false; b.textContent = rotulo; $('#layerS').classList.remove('salvando') }
};

/* ---------- propostas de edição: o revisor principal adota ou descarta; quem propôs acompanha ---------- */
const ST_PROP = {pendente: 'aguardando decisão', adotada: 'adotada', descartada: 'descartada'};
function propostas(L) {
  $('#props').hidden = !L || !L.length;
  if (!L || !L.length) return;
  const decide = S.edicao === 'versao';
  $('#propsD').textContent = decide ? 'Edições enviadas por outros revisores. A versão oficial só muda se você adotar.' : 'Suas propostas. A versão oficial só muda se a proposta for adotada.';
  const k = JSON.stringify([L, last(), decide]); if ($('#propsL').dataset.k === k) return; $('#propsL').dataset.k = k;
  $('#propsL').innerHTML = L.slice().reverse().map(p => `<div class="cv"><b>${esc(p.autor)}</b> <span class="mut">sobre a v${p.base} · ${esc(p.em.slice(8, 10) + '/' + p.em.slice(5, 7) + ' ' + p.em.slice(11, 16))}</span>
    <div class="mut">${p.status === 'adotada' ? 'adotada como v' + p.v : ST_PROP[p.status]}</div>
    ${p.status === 'pendente' ? `<div class="prop-mini">${p.meta.quadros.map((_, i) => `<img alt="" src="${BASE}p/${p.id}/${i + 1}-mini.jpg">`).join('')}</div>
    <div class="acts"><button class="btn" data-pver="${p.id}">Ver</button>${decide ? (p.base === last() ? `<button class="btn grn" data-padot="${p.id}">Adotar como nova versão</button>` : '<span class="mut">feita sobre versão anterior</span>') + `<button class="btn red" data-pdesc="${p.id}">Descartar</button>` : ''}</div>` : ''}</div>`).join('');
}
function verProposta(id) {
  const p = (S.propostas || []).find(x => x.id === id); if (!p) return;
  $('#propT').textContent = `Proposta de ${p.autor} · sobre a v${p.base}`;
  $('#propImgs').innerHTML = p.meta.quadros.map((_, i) => `<img alt="Quadro ${i + 1}" src="${BASE}p/${p.id}/${i + 1}.jpg">`).join('');
  $('#propS').classList.add('open');
}
$('#propClose').onclick = () => $('#propS').classList.remove('open');
$('#propsL').onclick = e => {
  const t = e.target, ver = t.closest('[data-pver]'), ad = t.closest('[data-padot]'), ds = t.closest('[data-pdesc]');
  if (ver) return verProposta(ver.dataset.pver);
  const b = ad || ds; if (!b) return;
  if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = ad ? 'Confirmar adoção' : 'Descartar? Toque de novo'; return }
  b.disabled = true;
  api(ad ? 'adotar_proposta' : 'descartar_proposta', {id: ad ? ad.dataset.padot : ds.dataset.pdesc})
    .then(() => toast(ad ? `Proposta adotada como v${last()}.` : 'Proposta descartada.'), falhou);
};

/* ---------- guias: criar, inclinar pelo número, ocultar e apagar ---------- */
function lnovaGuia(a) {
  if (!LE.data) return;
  const f = LE.data[LE.nomes[LE.q]];
  lguias().push({x: Math.round(f.size[0] / 2), y: Math.round(f.size[1] / 2), a});
  LE.verGuias = true; LE.g = lguias().length - 1; LE.l = -1; lcontrols(); ldraw(); lguiasSalvar();
}
function lapagarGuia() { if (!LE.data || !lguia()) return; lguias().splice(LE.g, 1); LE.g = -1; lcontrols(); ldraw(); lguiasSalvar() }
$('#gH').onclick = () => lnovaGuia(0);
$('#gV').onclick = () => lnovaGuia(90);
$('#gDel').onclick = lapagarGuia;
$('#gVer').onclick = () => { if (!LE.data) return; LE.verGuias = !LE.verGuias; if (!LE.verGuias) LE.g = -1; lcontrols(); ldraw() };
$('#gAng').addEventListener('change', e => {
  const g = LE.data && lguia(), a = Number(e.target.value);
  if (!g) return;
  if (!Number.isFinite(a) || a < -90 || a > 90) { lcontrols(); return lstatus('A inclinação vai de -90° a 90°.') }
  g.a = a; ldraw(); lguiasSalvar();
});
document.addEventListener('keydown', e => {
  if (!$('#layerS').classList.contains('open') || (e.target.matches && e.target.matches('input,textarea')) || (e.key !== 'Delete' && e.key !== 'Backspace')) return;
  if (LE.g >= 0) { e.preventDefault(); lapagarGuia() } else if (LE.l >= 0) { e.preventDefault(); lexcluir() }
});

/* ---------- trocas de camada: pedir no editor; acompanhar e cancelar na revisão ---------- */
$('#tPedir').onclick = async () => {
  const l = LE.data && lpos(), texto = $('#tTxt').value.trim(), b = $('#tPedir');
  if (!l) return;
  if (!texto) return lstatus('Escreva o que deve entrar no lugar da camada.');
  b.disabled = true;
  try { await api('pedir_troca', {quadro: LE.nomes[LE.q], camada: l.name, texto}); $('#tTxt').value = ''; lstatus(`Pedido enviado: o agente vai trocar “${l.name}”. Quando ficar pronto, a troca entra sozinha ao abrir o editor.`) }
  catch (e) { lstatus(e.message) }
  finally { b.disabled = false }
};
const ST_TROCA = {pedida: 'aguardando o agente', pronta: 'pronta: abra Editar camadas para conferir e salvar', aplicada: 'aplicada', cancelada: 'cancelada'};
function trocas(L) {
  const k = JSON.stringify(L); if ($('#trocasL').dataset.k === k) return; $('#trocasL').dataset.k = k;
  $('#trocas').hidden = !L.length;
  $('#trocasL').innerHTML = L.slice().reverse().map(t => `<div class="cv"><b>${esc(t.camada)}</b> <span class="mut">${esc(t.quadro)} · ${esc(t.quem)} · ${esc(t.em.slice(8, 10) + '/' + t.em.slice(5, 7) + ' ' + t.em.slice(11, 16))}</span>
    <div>${esc(t.texto)}</div><div class="mut">${t.status === 'aplicada' ? 'aplicada na v' + t.aplicada_v : ST_TROCA[t.status]}</div>
    ${['pedida', 'pronta'].includes(t.status) ? `<div class="acts">${t.status === 'pronta' && S.camadas.includes(last()) ? '<button class="btn grn" data-tabrir="1">Conferir no editor</button>' : ''}<button class="btn red" data-tcanc="${t.id}">Cancelar</button></div>` : ''}</div>`).join('');
}
$('#trocasL').onclick = e => {
  if (e.target.closest('[data-tabrir]')) return abrirCamadas();
  const b = e.target.closest('[data-tcanc]'); if (!b) return;
  if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = 'Cancelar? Toque de novo'; return }
  b.disabled = true; api('cancelar_troca', {id: b.dataset.tcanc}).catch(falhou);
};
