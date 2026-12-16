const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const listeners = {};
const elements = Object.fromEntries(['vStart','vStop','vFile','vInput','vDrop','vHint','vStatus','cTxt','compS'].map(x => [x, {
  hidden: false, disabled: false, value: '', textContent: '', files: [],
  classList: {contains: () => true, toggle: () => {}, remove: () => {}, add: () => {}},
  addEventListener(event, fn) { listeners[x + ':' + event] = fn },
  focus() { this.focused = true }, click() { this.onclick?.() }
}]));
let permission, resolvePermission, resolveFetch, stopped = 0;
const context = {
  self: {origin: 'null'},
  document: {permissionsPolicy: {allowsFeature: () => permission}, addEventListener(event, fn) { listeners['document:' + event] = fn }},
  navigator: {mediaDevices: {getUserMedia: () => new Promise(r => {resolvePermission = r})}},
  window: {MediaRecorder: function() {}}, MediaRecorder: function() {},
  Blob, AbortController, API: '/api/', S: {transcricao_disponivel: true},
  $: s => elements[s.slice(1)], setTimeout, clearTimeout,
  fetch: () => new Promise(r => {resolveFetch = r})
};
vm.runInNewContext(fs.readFileSync('web/voz.js', 'utf8') + '\nglobalThis.result = {modoVoz, mimeAudio, voz};', context);
const {modoVoz, mimeAudio, voz} = context.result;
assert.equal(mimeAudio('video/webm;codecs=opus'), 'audio/webm');
assert.equal(mimeAudio('video/mp4', 'voz.m4a'), 'audio/mp4');
assert.equal(mimeAudio('application/ogg', 'voz.opus'), 'audio/ogg');
assert.equal(modoVoz('null', true, true), 'arquivo');
assert.equal(modoVoz('https://example.test', false, true), 'arquivo');
assert.equal(modoVoz('https://example.test', true, true), 'gravacao');
voz.refresh();
assert.equal(elements.vStart.hidden, true);
assert.match(elements.vHint.textContent, /Gravador/);
assert.match(elements.vHint.textContent, /Até 60 s e 4 MiB/);
assert.equal(elements.vFile.disabled, false);
context.self.origin = 'https://example.test'; permission = true;
voz.refresh();
assert.equal(elements.vStart.hidden, false);
(async () => {
  elements.vStart.click();
  voz.cancel();
  resolvePermission({getTracks: () => [{stop: () => stopped++}]});
  await new Promise(r => setTimeout(r, 0));
  assert.equal(stopped, 1);
  assert.equal(elements.cTxt.value, '');
  const chosen = new Blob(['audio'], {type: 'audio/wav'}); chosen.name = 'teste.wav';
  elements.cTxt.value = 'Texto anterior';
  elements.vInput.files = [chosen]; elements.vInput.onchange();
  voz.cancel();
  resolveFetch({ok: true, json: () => Promise.resolve({texto: 'atrasado'})});
  await new Promise(r => setTimeout(r, 0));
  assert.equal(elements.cTxt.value, 'Texto anterior');
  let prevented = false;
  const event = {dataTransfer: {types: ['Files'], files: [chosen]}, preventDefault() {prevented = true}};
  listeners['document:drop'](event);
  assert.equal(prevented, true);
  assert.equal(elements.cTxt.value, 'Texto anterior');
  const notFile = {dataTransfer: {types: ['text/plain']}, preventDefault() {throw Error('not a file')} };
  listeners['vDrop:dragover'](notFile);
  listeners['vDrop:drop'](notFile);
  listeners['vDrop:drop']({...event, dataTransfer: {...event.dataTransfer, files: [chosen, chosen]}});
  assert.match(elements.vStatus.textContent, /apenas um arquivo/);
  assert.equal(elements.cTxt.value, 'Texto anterior');
  listeners['vDrop:drop'](event);
  assert.equal(prevented, true);
  resolveFetch({ok: true, json: () => Promise.resolve({texto: 'Nova fala'})});
  await new Promise(r => setTimeout(r, 0));
  assert.equal(elements.cTxt.value, 'Texto anterior\nNova fala');
  console.log('voice UI mode and cancel: ok');
})().catch(e => {console.error(e); process.exitCode = 1});
