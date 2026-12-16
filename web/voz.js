/* Voz somente no editor: a resposta preenche o textarea e ainda precisa ser salva. */
function modoVoz(origem, politica, temCaptura) {
  return origem === 'null' || politica === false || !temCaptura ? 'arquivo' : 'gravacao';
}
function mimeAudio(tipo, nome = '') {
  const ext = nome.split('.').pop().toLowerCase();
  const porExt = {m4a: 'audio/mp4', mp4: 'audio/mp4', mp3: 'audio/mpeg', wav: 'audio/wav', ogg: 'audio/ogg', opus: 'audio/ogg', webm: 'audio/webm'};
  if (porExt[ext]) return porExt[ext];
  const mime = (tipo || '').split(';', 1)[0].toLowerCase();
  return ({'video/webm': 'audio/webm', 'video/mp4': 'audio/mp4', 'application/ogg': 'audio/ogg'})[mime] || mime;
}
const voz = (() => {
  const start = $('#vStart'), stop = $('#vStop'), drop = $('#vDrop');
  const file = $('#vFile'), input = $('#vInput'), hint = $('#vHint'), status = $('#vStatus'), campo = $('#cTxt');
  let generation = 0, stream = null, recorder = null, timer = null, request = null;
  const say = (message, error = false) => { status.textContent = message; status.classList.toggle('erro', error) };
  function endTracks() { if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null } }
  function cancel() {
    generation++;
    clearTimeout(timer); timer = null;
    if (request) request.abort(); request = null;
    if (recorder && recorder.state !== 'inactive') recorder.stop(); recorder = null;
    endTracks(); input.value = ''; drop.classList.remove('dragging');
    stop.hidden = true; start.hidden = modoVoz(self.origin, policy(), !!navigator.mediaDevices?.getUserMedia) !== 'gravacao';
    say('');
  }
  function policy() {
    const p = document.permissionsPolicy || document.featurePolicy;
    try { return p ? p.allowsFeature('microphone') : true } catch { return false }
  }
  function refresh() {
    const mode = modoVoz(self.origin, policy(), !!(navigator.mediaDevices?.getUserMedia && window.MediaRecorder));
    start.hidden = mode !== 'gravacao'; stop.hidden = true;
    const available = !!S.transcricao_disponivel;
    file.disabled = !available; start.disabled = !available;
    hint.textContent = mode === 'arquivo'
      ? 'No Mac, grave no Gravador, arraste o áudio para o Finder e solte aqui. Até 60 s e 4 MiB.'
      : 'Grave até 60 segundos ou escolha um arquivo de áudio. Revise o texto antes de Salvar.';
    if (!available) say('Transcrição de áudio indisponível neste servidor. Escreva o comentário no campo.', true);
    else say('O áudio não é salvo; só o texto revisado entra no comentário.');
  }
  async function upload(blob, mime, token) {
    if (token !== generation) return;
    if (!blob.size || blob.size > 4 * 1024 * 1024) return say('Áudio vazio ou maior que 4 MiB.', true);
    say('Transcrevendo áudio…');
    request = new AbortController();
    try {
      const response = await fetch(API + 'transcrever', {method: 'POST', headers: {'Content-Type': mime}, body: blob, signal: request.signal});
      const data = await response.json().catch(() => ({}));
      if (token !== generation) return;
      if (!response.ok) throw new Error(data.erro || 'Falha ao transcrever.');
      const text = String(data.texto || '').trim();
      if (!text) throw new Error('Nenhuma fala reconhecida.');
      campo.value += (campo.value.trim() ? '\n' : '') + text;
      campo.focus(); say('Texto inserido. Revise e edite antes de Salvar.');
    } catch (e) { if (token === generation) say(e.name === 'AbortError' ? 'Transcrição cancelada.' : e.message, true) }
    finally { if (token === generation) request = null }
  }
  start.onclick = async () => {
    if (modoVoz(self.origin, policy(), !!navigator.mediaDevices?.getUserMedia) !== 'gravacao') return refresh();
    const token = ++generation;
    say('Aguardando permissão para o microfone…');
    try {
      const granted = await navigator.mediaDevices.getUserMedia({audio: true});
      if (token !== generation || !$('#compS').classList.contains('open')) { granted.getTracks().forEach(t => t.stop()); return }
      stream = granted;
      const chunks = [];
      recorder = new MediaRecorder(stream);
      const local = recorder;
      local.ondataavailable = e => { if (e.data?.size) chunks.push(e.data) };
      local.onstop = () => {
        endTracks(); clearTimeout(timer); timer = null; stop.hidden = true; start.hidden = false;
        if (token === generation) {
          const mime = mimeAudio(local.mimeType || chunks[0]?.type || 'audio/webm');
          upload(new Blob(chunks, {type: mime}), mime, token);
        }
      };
      local.onerror = () => { if (token === generation) say('Falha na gravação. Use um arquivo de áudio ou escreva no campo.', true); endTracks() };
      local.start(); start.hidden = true; stop.hidden = false; say('Gravando… limite de 60 segundos.');
      timer = setTimeout(() => { if (token === generation) stop.click() }, 60000);
    } catch (e) {
      endTracks();
      if (token === generation) say('Microfone indisponível ou sem permissão. Use um arquivo de áudio ou escreva no campo.', true);
    }
  };
  stop.onclick = () => { if (recorder?.state === 'recording') { say('Preparando áudio…'); recorder.stop(); endTracks() } };
  file.onclick = () => input.click();
  function chosenFile(chosen, count = 1) {
    if (!chosen || !$('#compS').classList.contains('open') || file.disabled) return;
    if (count !== 1) return say('Escolha apenas um arquivo de áudio por vez.', true);
    const mime = mimeAudio(chosen.type, chosen.name);
    if (!['audio/webm', 'audio/mp4', 'audio/ogg', 'audio/wav', 'audio/mpeg'].includes(mime)) return say('Formato de áudio não aceito.', true);
    cancel();
    upload(chosen, mime, ++generation);
  }
  input.onchange = () => { const chosen = input.files?.[0], count = input.files?.length; input.value = ''; chosenFile(chosen, count) };
  drop.addEventListener('dragover', e => { if (!$('#compS').classList.contains('open') || file.disabled || !e.dataTransfer?.types?.includes('Files')) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; drop.classList.add('dragging') });
  drop.addEventListener('dragleave', () => drop.classList.remove('dragging'));
  drop.addEventListener('drop', e => { if (!e.dataTransfer?.types?.includes('Files')) return; e.preventDefault(); drop.classList.remove('dragging'); chosenFile(e.dataTransfer?.files?.[0], e.dataTransfer?.files?.length) });
  // Evita que um arquivo solto fora da área de voz navegue para fora da revisão.
  for (const event of ['dragover', 'drop']) document.addEventListener(event, e => {
    if (e.dataTransfer?.types?.includes('Files')) e.preventDefault();
  });
  return {cancel, refresh};
})();
