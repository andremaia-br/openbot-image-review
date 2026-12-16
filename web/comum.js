/* Comum às telas de revisão (imagem, vídeo): servidor, desenho, avisos e o Enviar. A tela define aplicar(estado) e fecharRevisao(). */
const BASE = window.REVISAO.base, API = BASE + 'api/';
const $ = s => document.querySelector(s);
const esc = s => String(s || '').replace(/[&<>"]/g, m => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[m]));
const ABERTOS = ['rascunho', 'reaberto'];
const COR_ST = {rascunho: '#ffb020', enviado: '#4f8cff', corrigido: '#b07cff', aprovado: '#2ecc71', reaberto: '#ff4d5e'};

function toast(m) { const t = $('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove('show'), 3500) }
const falhou = e => toast(e.message);

async function api(acao, dados) {
  const r = await fetch(API + acao, {method: 'POST', headers: {'Content-Type': 'text/plain;charset=UTF-8'}, body: JSON.stringify(dados || {})});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erro || `O servidor da revisão não respondeu (${r.status}).`);
  aplicar(j); return j;
}
const carregar = () => fetch(API + 'estado', {cache: 'no-store'}).then(r => r.json()).then(aplicar).catch(() => toast('Sem conexão com o servidor da revisão'));

/* Saiu versão nova da tela: recarrega. Se o cache ainda der a antiga, tenta de novo (até 3 vezes, espaçadas). Devolve true se vai recarregar já. */
function novaTela(e) {
  if (!e.app || !window.REVISAO_APP || e.app === window.REVISAO_APP || novaTela.feito) return false;
  const m = window.name.match(/^rev:(\w+):(\d)$/), n = m && m[1] === e.app ? +m[2] : 0;
  if (n >= 3) return false;
  novaTela.feito = 1; window.name = `rev:${e.app}:${n + 1}`; setTimeout(() => location.reload(), n ? 61000 : 0);
  return !n;
}

/* Links públicos: todo revisor vê, gera e revoga; quem recebe o link pode tudo. */
function convites(L) {
  $('#conv').hidden = !L;
  if (!L) return;
  const k = JSON.stringify(L); if ($('#convL').dataset.k === k) return; $('#convL').dataset.k = k;
  $('#convL').innerHTML = L.map((c, i) => `<div class="cv"><b>${esc(c.nome)}</b><input readonly value="${esc(c.url)}" id="cvU${i}">
    <div class="acts"><button class="btn" data-copiar="${i}">Copiar link</button><button class="btn red" data-revogar="${esc(c.nome)}">Revogar</button></div></div>`).join('');
}
/* No cartão do OpenBot a API de área de transferência é bloqueada; o copiar clássico, no mesmo clique, funciona. */
function copiar(inp) {
  inp.focus(); inp.select(); inp.setSelectionRange(0, inp.value.length);
  let ok = false; try { ok = document.execCommand('copy') } catch {}
  if (ok) return toast('Link copiado');
  (navigator.clipboard ? navigator.clipboard.writeText(inp.value) : Promise.reject())
    .then(() => toast('Link copiado'), () => toast('Link selecionado: copie com ⌘C ou Ctrl+C'));
}
function convidar() {
  const nome = $('#convN').value.trim(), b = $('#convB');
  if (!nome) return toast('Escreva o nome de quem vai revisar');
  b.disabled = true;
  api('convidar', {nome}).then(() => { $('#convN').value = ''; toast('Link criado. Copie e mande à pessoa.') }, falhou).finally(() => b.disabled = false);
}
$('#convB').onclick = convidar;
$('#convN').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); convidar() } };
document.addEventListener('click', e => {
  const cp = e.target.closest('[data-copiar]'); if (cp) return copiar($('#cvU' + cp.dataset.copiar));
  const rv = e.target.closest('[data-revogar]'); if (!rv) return;
  if (!rv.dataset.sure) { rv.dataset.sure = 1; rv.textContent = 'Revogar? Toque de novo'; return }
  rv.disabled = true; api('revogar', {nome: rv.dataset.revogar}).then(() => toast('Link revogado'), falhou);
});

/* desenho: traço livre, seta, retângulo ou elipse -> polilinhas em coordenadas 0..1; `ar` = largura/altura */
const ELLIPSE = (cx, cy, rx, ry) => Array.from({length: 41}, (_, i) => [cx + rx * Math.cos(i / 40 * 2 * Math.PI), cy + ry * Math.sin(i / 40 * 2 * Math.PI)]);
function lines(s, ar) {
  const p = s.p, k = s.k || 'livre';
  if (k === 'livre') return [p];
  const [[x1, y1], [x2, y2]] = p;
  if (k === 'ret') return [[[x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]]];
  if (k === 'elipse') return [ELLIPSE((x1 + x2) / 2, (y1 + y2) / 2, Math.abs(x2 - x1) / 2, Math.abs(y2 - y1) / 2)];
  const a = Math.atan2(y2 - y1, (x2 - x1) * ar), h = d => [x2 - .05 * Math.cos(a + d) / ar, y2 - .05 * Math.sin(a + d)];
  return [[[x1, y1], [x2, y2]], [h(.45), [x2, y2], h(-.45)]];
}
/* risca os traços num contexto 2d, numa caixa de w x h a partir de (ox, oy) */
function riscar(x, st, w, h, ox = 0, oy = 0) {
  x.save(); x.lineCap = x.lineJoin = 'round'; x.lineWidth = Math.max(2, Math.max(w, h) * .006);
  for (const s of st) { x.strokeStyle = s.c; for (const l of lines(s, w / h)) { x.beginPath(); l.forEach(([a, b], i) => x[i ? 'lineTo' : 'moveTo'](ox + a * w, oy + b * h)); x.stroke() } }
  x.restore();
}

/* Enviar: abre o resumo e envia sozinho em 10 s; "Enviar agora" não espera; "Revisar" cancela. Depois do envio, volta para a capa. */
let sendT = null;
const pararEnvio = () => { clearInterval(sendT); sendT = null };
function abrirEnvio(L, linha, agente) {
  $('#sendBox').innerHTML = `<div class="sbar"><button class="btn" id="sCancel">Revisar</button><b>Enviar ao ${esc(agente)}</b><button class="btn pri" id="go">Enviar agora</button></div>
    <p class="mut" id="sCont" style="text-align:center;margin:10px 0 0"></p>
    <div class="sec">${L.map(linha).join('')}</div>`;
  $('#sCancel').onclick = closeSheets;
  $('#sendS').classList.add('open'); $('#sendS').scrollIntoView({block: 'nearest', behavior: 'smooth'});
  const plural = `${L.length} apontamento${L.length > 1 ? 's' : ''}`;
  const enviar = async () => {
    pararEnvio();
    const go = $('#go'); go.disabled = true; go.textContent = 'Enviando…'; $('#sCont').textContent = '';
    try {
      await api('enviar');
      $('#sendBox').innerHTML = `<div class="ok"><div class="big">✓</div><h3>Enviado</h3><p class="mut">O ${esc(agente)} recebeu ${plural} e foi avisado.<br>A nova versão aparece aqui quando ele mandar.</p></div>`;
      setTimeout(() => { if ($('#sendS').classList.contains('open')) fecharRevisao() }, 2000);
    } catch (e) {
      $('#sendBox .sec').insertAdjacentHTML('beforeend', `<p class="erro">${esc(e.message)}</p>`);
      go.disabled = false; go.textContent = 'Tentar de novo';
    }
  };
  $('#go').onclick = enviar;
  let n = 10; const cont = () => { $('#sCont').textContent = `${plural} · envia sozinho em ${n} s`; if (n-- <= 0) enviar() };
  pararEnvio(); cont(); sendT = setInterval(cont, 1000);
}

/* o app do iPhone dá zoom na página inteira com pinça; a tela cuida do próprio zoom */
document.addEventListener('gesturestart', e => e.preventDefault());
(() => { let m = document.querySelector('meta[name=viewport]'); if (!m) { m = document.createElement('meta'); m.name = 'viewport'; document.head.appendChild(m) } m.content = 'width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no' })();
