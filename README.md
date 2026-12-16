# OpenBot Review

**Review what an agent made, right inside an [OpenBot](https://github.com/nightly-labs/openbot) chat: images, documents (PDF and web pages) and videos.** Zoom in or pause on a frame, drop a point, draw on top and write what to change. Tap **Send**. The agent that made it wakes up and reads every note with an image of the exact spot and your drawing. It uploads v2, and you approve or reopen each note.

One server core, one review type per kind of asset. The goal is a single review system for every asset an agent produces.

[Leia em português](README.pt-BR.md)

| Type | Command | What it reviews |
|---|---|---|
| **Image** | `revisao-imagem` | One image or a set (carousel, series). Optional layer editor |
| **Document** | `revisao-imagem` | PDF pages, and web pages captured on desktop and phone widths |
| **Video** | `revisao` | A video, frame by frame, with stretches, tags and attachments |

<p align="center"><img src="docs/imagem/img/00-capa-no-chat.png" width="420" alt="An image review card in the chat"> <img src="docs/video/img/00-capa-no-chat.png" width="420" alt="A video review card in the chat"></p>

> The interface is in Brazilian Portuguese. The screenshots use made-up ads for a made-up brand, "Café Aurora", and an excerpt of *Big Buck Bunny* (see [Credits](#credits)).

## Why

We make social media pieces, documents and videos with AI agents in OpenBot. Reviewing them in the chat was slow and vague:

- **Text feedback is vague.** "The button on the second image is hard to read" or "around 0:23 the sky is too bright" leaves the agent to guess where.
- **Attachments are heavy and get lost.** Versions mix up in the chat, and nobody knows which note was fixed.
- **Comparing versions by eye is error-prone.**

The agent posts one small card (about 400 bytes). A tap opens a review screen that works the same on the iPhone app, the desktop app and the web.

## Images

![The image review screen: a carousel image with a numbered point, thumbnails, and the list of notes](docs/imagem/img/01-revisao.png)

| | |
|---|---|
| **Zoom in** | Pinch or scroll to zoom, drag to pan, double-tap to zoom in or reset. Large images are shown as a 2560 px copy; the original stays untouched. A magnifier (**Lupa**) and a rule of thirds help with details. |
| **Mark and draw** | Drop a numbered point, then draw on top: freehand, arrow, rectangle or circle, in four colors, with undo. One finger draws; two fingers zoom and pan. Notes can be dictated: the voice is transcribed and you edit the text before saving. |
| **Review a set** | A piece can have several images. Thumbnails switch between them, and each version brings the whole set. |
| **Compare versions** | A draggable curtain shows v1 and v2 side by side. |
| **Edit layers** | When the agent sends a layered version, **Editar camadas** lets the reviewer move, rotate, scale, reorder, duplicate, delete and blur layers, use guides, and save a new version directly. The reviewer can also ask the agent to redo the content of one layer only. |
| **Download** | **⬇ PNG** downloads the original of the image in view. |

<table><tr>
<td width="68%"><img src="docs/imagem/img/02-desenhar.png" alt="Drawing a circle around a box on the image, with the drawing tools below"><br><sub>Drop a point, draw, and write the note.</sub></td>
<td><img src="docs/imagem/img/06-celular.png" alt="The review screen on a phone, comparing v1 and v2 with a curtain"><br><sub>The same screen on a phone.</sub></td>
</tr></table>

The agent runs `revisao-imagem ler <id>` and gets every note with the point in % and in pixels of the original, the color there, the drawing, the text, a crop of the marked area at full resolution and the whole image with the drawing:

```text
[a3] ENVIADO · quadro 2 da v1
  Ponto: (50%, 81%) = (539, 1096) px · cor ali: #ffffff
  Ana (enviou na v1): O botão branco some no verde. Use o creme da marca, como nos outros.
  Desenho: retângulo vermelho x 30–70% (324–756 px), y 77–86% (1038–1157 px)
  Recorte da área: /…/carrossel-cafe-aurora/ap/a3-recorte.jpg
  Quadro inteiro com o desenho: /…/carrossel-cafe-aurora/ap/a3.jpg
```

![The layer editor: the selected badge with handles, the layer list, position, rotation, scale and blur, the request to redo one layer, and guides](docs/imagem/img/07-editor-camadas.png)

![Writing a note on a web page capture, with the drawing tools and the voice buttons](docs/imagem/img/08-comentario-voz.png)

## Documents

A document review is an image review whose frames come from a file or a page. Pass them to the same command, mixed with images if you like:

```bash
revisao-imagem nova relatorio.pdf https://example.com/landing --titulo "Launch" --agente AGENT_ID \
  --nome "Designer" --rotina ROUTINE_ID --revisor "Ana" --larguras 1440,390
```

- **PDF:** each page becomes a frame at 150 dpi (up to 100 pages), with Ghostscript.
- **Web page:** an `https://` address or a local `.html`, `.htm` or `.svg` file. Headless Chrome scrolls the page so lazy images load, then captures it whole at each width in `--larguras` (default 1440 and 390). Widths up to 600 px use phone emulation (touch, device scale 2, phone user agent), so mobile CSS applies. Long pages are split into parts.
- Each frame keeps its origin as its name (`relatorio.pdf · p. 3`, `landing · celular 2/4`), and the card shows it next to the frame number.
- For v2, send the whole set again in the same order. Notes, crops and colors work as for images.

<table><tr>
<td width="50%"><img src="docs/imagem/img/09-documento-pdf.png" alt="Page 1 of a PDF proposal under review, with a numbered note"><br><sub>A PDF page, named <code>proposta.pdf · p. 1</code>.</sub></td>
<td><img src="docs/imagem/img/10-documento-celular.png" alt="The phone capture of a web page under review, with a note about the button"><br><sub>The same web page captured at phone width.</sub></td>
</tr></table>

## Video

![The video review screen: the player, the timeline with a note and a stretch, the Leve button, and the list of notes](docs/video/img/09-player.jpg)

| | |
|---|---|
| **Review frame by frame** | Play, pause, step one frame, jump 2 s, change speed. The timecode is `minutes:seconds:frame`. Keyboard shortcuts on desktop. |
| **Original or light** | The player plays the agent's original file. The **Leve** button switches to a light version (small frames drawn on a canvas) and back, keeping the time. On a VPS, set `REVISAO_LEVE=1` and the card opens in the light version. |
| **Draw on the frame** | Freehand, arrow, rectangle and circle, right on the video. |
| **Tag and mark a stretch** | Tag a note (Cut/pacing, Text, Motion, Sound, Color, B-roll, Other) and mark where a stretch ends. **▶ ver trecho** plays just that stretch. |
| **Note on the whole video** | **＋ Nota geral** adds a note with no point in time. |
| **Attach files** | A logo, a photo, a song or a clip for the agent to use. Up to 20 files of 1 GB each per note. |
| **Approve in the chat** | The agent can record an approval the reviewer wrote in the chat (`revisao aprovar`), and `revisao final` refuses to hand out a file before approval. |

<table><tr>
<td width="62%"><img src="docs/video/img/02-desenhar.png" alt="Drawing an arrow and a circle on the paused frame, with the comment box below"><br><sub>Draw and comment on the paused frame.</sub></td>
<td><img src="docs/video/img/06-celular.png" alt="The video review screen on a phone"><br><sub>The same screen on a phone.</sub></td>
</tr></table>

```text
[a1] CORRIGIDO · Corte/ritmo · 00:18:12 (18.50 s, quadro 444 da v2)
  Ana (enviou na v1): A borboleta entra rápido demais. Segure este plano 12 quadros a mais antes do corte.
  Videomaker (corrigiu na v2): Segurei o plano 12 quadros a mais; o corte agora cai depois que a borboleta pousa.
  Desenho: seta vermelho de (80%, 14%) apontando para (59%, 33%)
  Imagem do quadro com o desenho: /…/big-buck-bunny-trailer/ap/a1.jpg
```

How the light version works: when a version arrives, the server keeps a light copy (longest side up to 1280 px) and cuts it into JPEG contact sheets of 25 frames, one per second, on demand or all at once with `REVISAO_LEVE`. The card fetches only the sheet where you are and a couple ahead, and the picture follows the clock of a separate AAC audio file. Paused frames are replaced by the exact frame in full resolution. This keeps playback light on slow connections and inline in apps that force `<video>` into fullscreen.

## Shared by every type

| | |
|---|---|
| **Send in one tap** | **Send** shows a summary and sends by itself after 10 s. Only new and reopened notes are sent, never the same note twice. |
| **Follow the versions** | When the agent uploads v2, the card shows it by itself. Each fixed note comes with the agent's answer; **Approve** it or **Reopen** it with a reason. |
| **Several reviewers** | Each reviewer gets their own card link, and every note stores its author. |
| **Reviewers outside OpenBot** | **Revisores de fora** on the card makes a public link per person. They review in a browser with the same tools, and their **Send** wakes the same agent routine. Links can be revoked at any time. |
| **Window** | **⧉ Janela** opens the whole review in the browser. |

![The send summary with a 10-second countdown](docs/imagem/img/03-enviar.png)

## How it works

```mermaid
sequenceDiagram
    participant A as Agent
    participant S as Review server
    participant C as Card in the chat
    participant R as Reviewer
    A->>S: revisao-imagem nova 1.png doc.pdf https://… (or revisao nova video.mp4)
    S-->>A: small HTML card
    A->>C: openbot.html_render(card)
    R->>C: tap the cover
    C->>S: frames, state
    R->>C: mark, draw, comment, Send
    C->>S: POST send
    S->>A: run the agent's OpenBot routine (Local scripts)
    A->>S: ler, then versao v2, corrigido
    C->>S: polls and shows v2
    R->>C: Approve or Reopen each note, then approve the piece
```

**Waking the agent.** **Send** calls OpenBot's local automation API (`/v1/agents/<agent>/routines/<routine>/run`) with a short message. The agent's paused routine runs, reads the notes and does the work.

## How it is built

| File | What it is |
|---|---|
| `nucleo.py` | The core shared by every type: state, note lifecycle, reviewers and links, send, agent wake-up, the HTTP server, the card and the common commands |
| `imagem.py` | The image type, and documents: versions, crops, colors, PDF pages, web captures, layers |
| `video.py` | The video type: original and light versions, contact sheets, frames, stretches, attachments, approval |
| `camadas.py` | Validates layer manifests (raster PNG only; never runs HTML or scripts from a piece) |
| `transcricao.py` | Optional voice notes: sends the audio to a local transcriber and returns text; the audio is not stored |
| `web/comum.js`, `web/voz.js` | Screen code shared by every type |
| `web/imagem.html`, `web/camadas.js` → `web/app.js` | The image and document screen |
| `web/video.html` → `web/video.js` | The video screen |

`build.py` builds `web/app.js` and `web/video.js`. A new asset type is a new module on `nucleo.py` plus its screen.

## Requirements

- OpenBot with **Local scripts** automation turned on for the agents. The server reads the automation URL and header from `REVISAO_AUTOMACAO` (default `~/.config/OpenBot/automation`).
- Python 3.10 or later (standard library only) and `ffmpeg`/`ffprobe` (video needs `libx264`; `libx265` for the HEVC light file on a VPS).
- For documents: Ghostscript (`gs`) for PDFs, and Google Chrome or Chromium for web pages (or `REVISAO_CHROME` with its path).
- For voice notes (optional): a command that takes a WAV file and prints the text, set in `REVISAO_TRANSCRIBER`. On a Mac with the OpenBot desktop app, [`tools/transcrever-revisao`](tools/transcrever-revisao) uses the app's own local speech engine (Node.js required); install it as `~/.local/bin/transcrever-revisao`.
- An HTTPS address that reaches the server, for example a Caddy reverse proxy. The card runs in the chat and loads the screen from there.

## Install

Run these steps as the user that runs OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-review.git /opt/openbot-review
cd /opt/openbot-review
python3 build.py                        # builds web/app.js and web/video.js
```

Each type is its own server and command, with these environment variables:

| Variable | What it is |
|---|---|
| `REVISAO_URL` | The public HTTPS address of that type's server, with a trailing `/`, as the card will load it |
| `REVISAO_DADOS` | Where that type's reviews are stored |
| `REVISAO_AUTOMACAO` | OpenBot's automation folder (`url` and `headers`) |
| `REVISAO_REVISOR` | Video: default reviewer name when `nova` has no `--revisor` |
| `REVISAO_LEVE` | Video: set on a VPS to open cards in the light version and prepare it on upload |
| `REVISAO_CHROME` | Documents: path to Chrome or Chromium, if not found by itself |

Set the same values for the server and for the agents' command.

- **Servers:** [`deploy/revisao-imagem.service`](deploy/revisao-imagem.service) (images and documents, `127.0.0.1:8096`) and [`deploy/revisao-video.service`](deploy/revisao-video.service) (video, `127.0.0.1:8095`) are systemd units. [`deploy/Caddyfile`](deploy/Caddyfile) publishes them under `/revisao-imagem/` and `/revisao/`.
- **Agents' commands:** [`deploy/revisao-imagem`](deploy/revisao-imagem) and [`deploy/revisao`](deploy/revisao) are small wrappers to install in `/usr/local/bin/`.

## Tests

```bash
python3 build.py
python3 -m unittest discover -s tests -t .   # layers, documents and voice
node tests/test_voice_ui.cjs                  # the voice buttons on the screen
```

The document tests skip themselves when Ghostscript or Chrome are missing, and the local speech test skips without the OpenBot desktop app.

## Set up an agent

1. In the agent's chat, create a **paused** OpenBot routine (`active: false`) that runs `ler`, fixes the piece, uploads the next version, marks each note as fixed and posts the card where the notice says. The guides have a ready instruction.
2. Copy the guide for the agent's type to a folder the agent reads, and tell it to always send pieces for review as a card, never as an attachment:
   - images and documents: [`docs/imagem/GUIA-DO-AGENTE.md`](docs/imagem/GUIA-DO-AGENTE.md)
   - video: [`docs/video/GUIA-DO-AGENTE.md`](docs/video/GUIA-DO-AGENTE.md)
3. For each piece, the agent runs `nova` and posts the printed HTML with `openbot.html_render`.

The guides (in Portuguese) list every command.

## Security

- Every address needs a reviewer's random key; without it the server answers 404. Anyone with a card link can open and annotate that review, so keep card links inside OpenBot. For someone outside, make a link of their own and revoke it when the review ends; public pages ask search engines not to index them.
- The servers listen only on `127.0.0.1`, behind the reverse proxy, and write only to their data folders. They never log keys.
- Uploaded drawings are checked JPEGs; layer manifests accept only raster PNG data. Attached files are served with `Content-Security-Policy: sandbox` and `nosniff`.
- Web capture runs Chrome headless with a throwaway profile. Capture only pages you trust: the page runs as in a normal browser.

## Limits

- The interface and the command output are in Brazilian Portuguese.
- A card cannot close OpenBot's fullscreen or side panel.
- A web capture is a picture of the page: reviewers mark the picture, not the live page.
- If v2 has a different size than v1, the image curtain stretches v1 to the size of v2.

## History

This repository joins the former `openbot-image-review` and `openbot-video-review`, with the history of both. The optional review webhook from those repositories (`REVIEW_WEBHOOK_URL`) was not carried over; public links cover reviewers outside OpenBot.

## Credits

The "Café Aurora" images are made up for this demo; the brand does not exist. The video screenshots use an excerpt of *Big Buck Bunny*, © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The video tags, stretches, keyboard keys and the learning line were inspired by the video review in [DougBot](https://github.com/DougBotAPP/DougBot) (AGPL-3.0); no code was copied.

## License

[MIT](LICENSE)
