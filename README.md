# OpenBot Video Review

**Frame-accurate video review inside an [OpenBot](https://github.com/nightly-labs/openbot) chat.** Pause on a frame, draw on it, write what to change and tap **Send**. Your video agent wakes up, reads every note with an image of the exact frame and your drawing on it, uploads v2, and you approve or reopen each item. Nothing leaves the chat.

[Leia em português](README.pt-BR.md)

For images, see the sibling project [OpenBot Image Review](https://github.com/andremaia-br/openbot-image-review).

<p align="center"><img src="docs/img/00-capa-no-chat.png" width="620" alt="A review card in the chat: a cover frame of the video with a Fazer revisão button"></p>

![The review screen: video with a drawn arrow and circle, timeline markers, and the list of notes](docs/img/01-revisao.png)

> The interface is in Brazilian Portuguese. The screenshots use a 1-minute excerpt of *Big Buck Bunny* (see [Credits](#credits)).

## Why

We make videos with AI agents in OpenBot. Reviewing them in the chat was the slowest part of the job:

- **Text feedback is vague.** "Around 0:23 the sky looks too bright" leaves the agent to guess the frame and the area.
- **Video attachments are heavy.** A 2-minute export is 50 MB or more, and it is slow to open on a phone.
- **The iPhone app plays every `<video>` in fullscreen.** A page cannot keep a video inline, so you cannot draw on it.

This tool fixes all three. The agent posts one small card. A tap opens a review screen that works the same on the iPhone app, the desktop app and the web.

## What you can do

| | |
|---|---|
| **Watch or review** | The card's cover has two buttons. **Assistir vídeo** plays the whole file right on the cover, with the device's own controls, streaming as it downloads. **Revisar vídeo** opens the review player. |
| **Review frame by frame** | Play, pause, step one frame (`‹ 1q`, `1q ›`), jump 2 s, change speed. The timecode is `minutes:seconds:frame`. |
| **Draw on the frame** | Freehand, arrow, rectangle and circle, in red, yellow or white, with undo. You draw right on the video. |
| **Comment** | Each note keeps the exact frame, your text and your drawing. Markers on the timeline take you back to it. |
| **Tag and mark a stretch** | Tag a note (Cut/pacing, Text, Motion, Sound, Color, B-roll, Other) and, when it is about a stretch, tap **Mark the end**, play or scrub to where it ends and tap **End here**. The stretch shows as a band on the timeline, and **▶ ver trecho** plays just that stretch and stops at its end. |
| **Note on the whole video** | **＋ Nota geral**, next to the list, adds a note with no point in time: the music, the pace or the color of the whole video. It shows first in the list, as **Vídeo inteiro**. |
| **Attach files** | **📎 Anexar arquivo** in the note box attaches what the agent should use: a logo, a photo, a song, a clip. Up to 20 files of 1 GB each per note, with upload progress. Before sending you can remove a file; after sending it stays. |
| **Keyboard on desktop** | Space or K plays, J/L jump 2 s, ←/→ step one frame (Shift: 2 s), Home/End, N or Enter adds a note, M mutes, F toggles fullscreen, Ctrl/⌘+Enter saves it. |
| **Fullscreen** | The button next to the speed hides the header and the list: only the video, the timeline and **Comment** stay. You can draw and comment in it. Esc, F or the same button leaves. |
| **Jump anywhere fast** | Scrubbing downloads nothing until your finger stops; then only that point loads. A **Carregando…** sign shows in the middle of the video if a jump or a play takes more than a moment. |
| **Send in one tap** | **Send** shows a summary and sends by itself after 10 s. **Review** cancels, **Send now** skips the wait, and tapping a line opens that note to edit. Only new and reopened notes are sent, never the same note twice. |
| **Follow the versions** | When the agent uploads v2, the card shows it by itself. Each fixed note comes with the agent's answer, and you **Approve** or **Reopen** it with a reason. |
| **Link for outsiders** | **Link externo**, next to the list, creates a public link for someone without OpenBot: a client, a teacher, a colleague. They type their name and use the same player to comment, draw, attach files and send. **Send** wakes the same agent routine, and the notice says the notes came from outside. They see only their own notes and the agent's answers to them, never yours, and cannot approve the whole video. The link exists only after you tap the button; **Desligar o link** cuts access. |
| **Approve the video** | When nothing is open, **Approve the video** tells the agent and clears the cache. |
| **Learn from each review** | Each notice asks the agent to save, in its skill or memory, what from the notes applies to its next videos, and what worked when the video is approved. |

<table><tr>
<td width="62%"><img src="docs/img/02-desenhar.png" alt="Drawing an arrow and a circle on the paused frame, with the comment box below"><br><sub>Draw and comment on the paused frame.</sub></td>
<td><img src="docs/img/06-celular.png" alt="The review screen on a phone"><br><sub>The same screen on a phone.</sub></td>
</tr></table>

![The send summary with a 10-second countdown](docs/img/03-enviar.png)

![Version 2 with the agent's answers and Approve / Reopen buttons](docs/img/04-v2.png)

![Fullscreen: only the video, the timeline with the notes and the controls](docs/img/07-tela-cheia.png)

![A note on the whole video with a song attached, and a timed note with a logo attached](docs/img/08-nota-geral-e-anexos.png)

### What the agent receives

The agent runs `revisao ler <id>` and gets every note with its time, frame number, text, drawing coordinates and an image of the exact frame with your drawing on it. This is a note after v2, with the agent's answer:

```text
A corrigir: 0  ·  corrigidos esperando o revisor: 3  ·  aprovados: 1

[a1] CORRIGIDO · Corte/ritmo · 00:18:12 (18.50 s, quadro 444 da v2)
  Ana (enviou na v1): A borboleta entra rápido demais. Segure este plano 12 quadros a mais antes do corte.
  Videomaker (corrigiu na v2): Segurei o plano 12 quadros a mais; o corte agora cai depois que a borboleta pousa.
  Desenho: seta vermelho de (80%, 14%) apontando para (59%, 33%)
  Desenho: círculo vermelho x 25–61%, y 3–72%
  Imagem do quadro com o desenho: /…/big-buck-bunny-trailer/ap/a1.jpg
```

A tagged note about a stretch reads like `[a3] CORRIGIDO · Som/música · trecho 00:39:12 → 00:44:12 (39.50–44.50 s, quadros 948–1068 da v2)`. With `--json`, each note also has `tipo`, `fim_segundos`, `fim_tempo` and `fim_quadro`.

A note on the whole video and an attached file read like this:

```text
[a2] ENVIADO · Som/música · VÍDEO INTEIRO (nota geral, sem ponto no tempo; feita na v1)
  Ana (enviou na v1): A música está alta no vídeo todo e briga com os diálogos. Trocar pela trilha anexa e baixar uns 4 dB.
  Arquivo anexado para usar (1.0 MB): /…/big-buck-bunny-trailer/anexos/a2/trilha-calma.mp3
```

With `--json`: `video_inteiro`, `anexos` (the file paths) and `link_publico` (the note came from the public link; `ler` also says so in plain text).

<p align="center"><img src="docs/img/05-imagem-do-agente.jpg" width="560" alt="The full-resolution frame with the red arrow and circle, as the agent sees it"><br><sub>The image the agent opens: the full-resolution frame with your drawing.</sub></p>

## How it works

```mermaid
sequenceDiagram
    participant A as Video agent
    participant S as revisao server
    participant C as Card in the chat
    participant R as Reviewer
    A->>S: revisao nova video.mp4 --rotina ID
    S-->>A: small HTML card
    A->>C: openbot.html_render(card)
    R->>C: tap the cover
    C->>S: frames, audio, state
    R->>C: pause, draw, comment, Send
    C->>S: POST enviar
    S->>A: run the agent's OpenBot routine (Local scripts)
    A->>S: revisao ler, then revisao versao v2.mp4, revisao corrigido
    C->>S: polls every 30 s and shows v2
    R->>C: Approve or Reopen each note, then Approve the video
```

**No `<video>` element.** The card plays the video as images on a `<canvas>`, so the iPhone app cannot force it into fullscreen:

- **Frames:** when a version arrives, the server cuts the whole video into JPEG contact sheets in one `ffmpeg` pass, one sheet per second (25 frames of 400 px each). That takes about 10 s for a 3-minute video, so a jump never waits for `ffmpeg`.
- **Downloads:** the card fetches only the sheet where you are and, while playing, up to 2 sheets ahead, nearest first. Scrubbing fetches nothing until you stop, and the sheets you passed are cancelled.
- **Sound:** the audio is a separate AAC file. The picture waits for the sound to start and then follows its clock, so they stay in sync.
- **Pause:** a paused frame is replaced by the exact frame in full resolution (1280×720).

**Assistir vídeo** is a plain `<video>` with `playsinline`, on purpose: it plays right on the card cover, with the device's own controls (full screen is their button), and ✕ goes back to the cover.

- **Original:** `nova` and `versao` keep the agent's file as it is, only remuxed with the index at the start (1-2 s), so it plays while it downloads. A format the iPhone cannot play (ProRes, 10-bit H.264) becomes H.264.
- **Light version:** above 3.5 Mbps, a background job makes an HEVC copy (up to 1080p, about 2-3 Mbps, a third of a typical file), one at a time and at low priority. The cover shows **Otimizando para celular · %**. A 90 s 1080p video took about 2 minutes on a 4-core server.
- **Choice:** the card asks the browser whether it plays HEVC. If it does and the light version is ready, it plays that; otherwise, the original. Deliver H.264 + AAC so the original plays everywhere.
- **Why not WebM:** the H.264 original already plays on every device, and the iPhone's native player does not open WebM. On the same 4-core server, a 20 s 1080p clip took 42 s in VP9 and 30 s in AV1 (SVT-AV1), against 22 s in HEVC, for about the same size as HEVC (AV1 32%, VP9 43%, HEVC 33% of the original). If your viewers are mostly on Android or desktop browsers, you can swap the light version for AV1 or VP9: change the encoder in `leve()` in `revisao.py` (`libsvtav1` or `libvpx-vp9`, `.webm`, Opus audio) and the type that the card checks with `canPlayType` in `web/cartao.html` (for example `video/webm; codecs="av01.0.08M.08"`). The fallback to the original stays the same.
- **Size:** playing a 1-minute 720p video downloads about 12 MB of sheets and 1 MB of audio. Only what you watch is downloaded.
- **The card in the chat is 400 bytes.** It loads the screen from the server. Before you tap it, it downloads only the cover image.
- **Phone app:** the OpenBot phone app shows the card in the chat as a picture and opens a separate screen on tap ([nightly-labs/openbot#13782](https://github.com/nightly-labs/openbot/issues/13782)), so **Assistir vídeo** cannot play in the chat there. The card shows it only where `window.openbotPage` exists (the desktop app) or on the public link page; on the phone app the cover has only **Revisar vídeo**. Once the phone app runs cards in the chat, remove the `podeAssistir` check in `web/cartao.html`.
- **Card size:** the card always starts on the cover, at any size; only **Revisar vídeo** opens the review. (The OpenBot app can open the card already tall, so height is not a good signal.)

**Waking the agent.** **Send** calls OpenBot's local automation API (`/v1/agents/<agent>/routines/<routine>/run`) with a short message. The agent's paused routine runs, reads the notes and does the work.

## Requirements

- OpenBot with **Local scripts** automation turned on for the video agent. The server reads the automation URL and header from `~/.config/OpenBot/automation/` of the OpenBot user.
- Python 3 (standard library only; tested on 3.12).
- `ffmpeg` and `ffprobe`, with `libx264` and `libx265`.
- An HTTPS address that reaches the server, for example a Caddy reverse proxy. The card runs in the chat and loads the screen from there.

## Install

Run these steps as the user that runs OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-video-review.git
cd openbot-video-review
python3 build.py                        # builds web/app.js from web/cartao.html
sudo ln -s "$PWD/revisao.py" /usr/local/bin/revisao
```

Settings come from environment variables:

| Variable | Default | What it is |
|---|---|---|
| `REVISAO_URL` | `http://127.0.0.1:8095/` | The public HTTPS address of the server, with a trailing `/`, as the card will load it |
| `REVISAO_DADOS` | `~/revisao-dados` | Where reviews are stored |
| `REVISAO_AUTOMACAO` | `~/.config/OpenBot/automation` | OpenBot's automation folder (`url` and `headers`) |
| `REVISAO_REVISOR` | `Revisor` | The reviewer's name shown on notes |
| `REVIEW_WEBHOOK_URL` | (disabled) | Optional decision destination: HTTPS or HTTP on `localhost`/loopback |
| `REVIEW_WEBHOOK_TOKEN` | (empty) | Optional token sent as `Authorization: Bearer`; never logged |

When configured, **Approve the video** sends `outcome: "approved"`. The terminal **Send** action sends `outcome: "rejected"`, meaning the reviewer sent feedback and requested another version. Editing or reopening a note alone emits no event. Webhook mode does not need an OpenBot routine, credentials, or files for these actions; without `REVIEW_WEBHOOK_URL`, the existing OpenBot notice remains in use. The POST JSON contains only `version`, a stable operation UUID `id`, `type`, UTC `occurred_at`, `outcome`, and `source`; `Idempotency-Key` uses the same UUID. Pending events remain in the review for retry on a later action. Redirects are rejected. On delivery failure, the local decision stays saved and the response includes a warning.

Set the same values for the server and for the agents that run the `revisao` command.

**Server:** [`deploy/revisao-video.service`](deploy/revisao-video.service) is a systemd unit that runs it on `127.0.0.1:8095`, restarts it if it stops and lets it write only to the data folder. [`deploy/Caddyfile`](deploy/Caddyfile) publishes it under `/revisao/`.

## Set up a video agent

1. In the agent's chat, create a **paused** OpenBot routine (`active: false`) with an instruction such as:

   > A video review notice arrived (the text is in the payload). Run `revisao ler <id>` and open the images it lists. Fix the video. Then run `revisao versao <id> NEW.mp4`, run `revisao corrigido <id> <note> "what changed"` for each note, and post the card (`revisao cartao <id>`) with `openbot.html_render` where the notice says.

2. Copy [`docs/GUIA-DO-AGENTE.md`](docs/GUIA-DO-AGENTE.md) to a folder the agent reads, and add to its instructions: *"A video for review always goes as a review card (`revisao nova`), never as an attachment."*
3. For each video:

   ```bash
   revisao nova video.mp4 --titulo "Trailer" --agente AGENT_ID --nome "Videomaker" \
     --rotina ROUTINE_ID --onde "channel #trailer"
   ```

   The command prints the card's HTML. The agent posts it with `openbot.html_render` in the chat or channel named in `--onde`.

## Commands

| Command | What it does |
|---|---|
| `revisao nova VIDEO --titulo T --agente ID --nome N --rotina ID --onde WHERE` | Creates a review and prints the card |
| `revisao cartao ID` | Prints the card again |
| `revisao link ID [--novo] [--desligar]` | Prints the public link for outsiders (creates it if needed). `--novo` replaces it; `--desligar` turns it off |
| `revisao leve ID N --de VIDEO` | Prepares the **Assistir** video for a version made before this feature (`nova` and `versao` do it by themselves) |
| `revisao ler ID [--json]` | Lists the notes sent: time, text, drawing, image and attached files |
| `revisao versao ID VIDEO [--nota TEXT]` | Uploads the next version (v2, v3…) |
| `revisao corrigido ID NOTE "what changed" [--tempo SEC]` | Marks a note as fixed |
| `revisao ajustar ID [--rotina] [--onde] [--titulo] [--nome] [--revisor]` | Changes a review's details |
| `revisao lista [--agente ID]` | Lists reviews |
| `revisao servir HOST PORT` | Runs the server |

Each review is a folder, `REVISAO_DADOS/<id>/`, with `revisao.json` (state), `v<n>/` (light copy of each version, audio, cover and cached frames) `ap/` (the image of each note) and `anexos/<note>/` (the files attached to it).

## Security

- Each review has a random key (24 bytes) in its address. Anyone with the link can open and annotate that review, so keep the link inside OpenBot.
- The public link has its own random key. Each browser that opens it gets an `HttpOnly` cookie scoped to that link; the server uses it to show and change only that person's notes and files. Without the cookie nothing can be changed. The page is marked `noindex`. Turning the link off or replacing it locks out everyone who had it, and the public link accepts at most 5 GB of attachments per review.
- The server listens only on `127.0.0.1`. The reverse proxy publishes it.
- The server never logs the key, and the systemd unit lets it write only to the data folder.
- Attached files are served with `Content-Security-Policy: sandbox` and `nosniff`; anything that is not an image, audio, video or PDF downloads instead of opening. File names are cleaned, so a name cannot leave the note's folder.

## Limits

- The interface and the command output are in Brazilian Portuguese.
- A card cannot close OpenBot's fullscreen or side panel. After **Send**, the card goes back to its cover.
- On desktop, OpenBot draws its own buttons over the card's top-right corner. The card leaves that corner empty.
- When OpenBot does not let the card use the browser's fullscreen, the fullscreen button fills the card instead.
- After a jump, playing takes about 1 s to start, because the picture waits for the sound.
- One reviewer inside OpenBot per review; any number of outsiders through the public link, each identified only by the name they type.
- Attached files are not shrunk or converted: the agent gets them as you sent them.

## Credits

The tags, stretches, keyboard keys and the learning line were inspired by the video review in [DougBot](https://github.com/DougBotAPP/DougBot) (AGPL-3.0). No code was copied; this project was written separately.


The screenshots use an excerpt of *Big Buck Bunny*, © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The color of the v2 shown in the screenshots was changed for the demo.

## License

[MIT](LICENSE)
