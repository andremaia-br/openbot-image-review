# OpenBot Image Review

**Review images that an agent made, right inside an [OpenBot](https://github.com/nightly-labs/openbot) chat.** Zoom in, drop a numbered point, draw on top and write what to change. Tap **Send**. The agent that made the image wakes up and reads every note with a crop of the marked area, the exact pixel position and the color at that spot. It uploads v2, you compare the versions with a curtain, and you approve or reopen each note.

The sibling of [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), built on the same idea.

[Leia em português](README.pt-BR.md)

<p align="center"><img src="docs/img/00-capa-no-chat.png" width="480" alt="A review card in the chat: the three images of a carousel with a Fazer revisão button"></p>

![The review screen: a carousel image with a numbered point, thumbnails, and the list of notes](docs/img/01-revisao.png)

> The interface is in Brazilian Portuguese. The screenshots use made-up ads for a made-up brand, "Café Aurora", drawn for this demo.

## Why

We make social media pieces with AI agents in OpenBot. Reviewing them in the chat was slow and vague:

- **Text feedback is vague.** "The button on the second image is hard to read" leaves the agent to guess which button, where, and how much.
- **Attachments are heavy and get lost.** A carousel arrives as a pile of files, versions mix up in the chat, and nobody knows which note was fixed.
- **Comparing versions by eye is error-prone.** You flip between two attachments and hope you spot what changed.

This tool fixes all three. The agent posts one small card. A tap opens a review screen that works the same on the iPhone app, the desktop app and the web.

## What you can do

| | |
|---|---|
| **Zoom in** | Pinch or scroll to zoom, drag to pan, double-tap to zoom in or reset. Large images are shown as a 2560 px copy; the original stays untouched. |
| **Mark and draw** | Drop a numbered point, then draw on top: freehand, arrow, rectangle or circle, in red, yellow, blue or white, with undo. One finger draws; two fingers zoom and pan. |
| **Comment** | Each note keeps its image, point, drawing and text. Numbered badges on the image and on the thumbnails take you back to it. |
| **Review a carousel** | A piece can have several images (carousel, series). Thumbnails switch between them, and each version brings the whole set. |
| **Send in one tap** | **Send** shows a summary and sends by itself after 10 s. **Review** cancels, **Send now** skips the wait. Only new and reopened notes are sent, never the same note twice. |
| **Compare versions** | When the agent uploads v2, the card shows it by itself. A draggable curtain shows v1 and v2 side by side; a tap switches between them. |
| **Approve or reopen** | Each fixed note comes with the agent's answer. **Approve** it, or **Reopen** it with a reason. When nothing is open, **Approve the piece** tells the agent. |
| **Guides** | Optional story safe area (250 px of 1920) and rule of thirds. |
| **Several reviewers** | Each reviewer gets their own card link, every note stores its author, and a reviewer sends only their own notes. |

<table><tr>
<td width="68%"><img src="docs/img/02-desenhar.png" alt="Drawing a circle around a box on the image, with the drawing tools below"><br><sub>Drop a point, draw, and write the note.</sub></td>
<td><img src="docs/img/06-celular.png" alt="The review screen on a phone, comparing v1 and v2 with a curtain"><br><sub>The same screen on a phone.</sub></td>
</tr></table>

![The send summary with a 10-second countdown](docs/img/03-enviar.png)

![Version 2 compared with v1 by a curtain, with one note reopened and two approved](docs/img/04-v2-cortina.png)

### What the agent receives

The agent runs `revisao-imagem ler <id>` and gets every note with its image, the point in % and in pixels of the original, the color there, the drawing, the text and two images:

```text
A corrigir: 3  ·  corrigidos esperando o revisor: 0  ·  aprovados: 0

[a3] ENVIADO · quadro 2 da v1
  Ponto: (50%, 81%) = (539, 1096) px · cor ali: #ffffff
  Ana (enviou na v1): O botão branco some no verde. Use o creme da marca, como nos outros.
  Desenho: retângulo vermelho x 30–70% (324–756 px), y 77–86% (1038–1157 px)
  Área marcada: x 257–823 px, y 963–1233 px
  Recorte da área: /…/carrossel-cafe-aurora/ap/a3-recorte.jpg
  Quadro inteiro com o desenho: /…/carrossel-cafe-aurora/ap/a3.jpg
```

<p align="center"><img src="docs/img/05-o-que-o-agente-ve.jpg" width="640" alt="Left: the crop of the marked area at full resolution. Right: the whole image with the drawing"><br><sub>What the agent opens: the crop of the marked area at full resolution, and the whole image with the drawing.</sub></p>

## How it works

```mermaid
sequenceDiagram
    participant A as Image agent
    participant S as revisao-imagem server
    participant C as Card in the chat
    participant R as Reviewer
    A->>S: revisao-imagem nova 1.png 2.png 3.png --rotina ID
    S-->>A: small HTML card
    A->>C: openbot.html_render(card)
    R->>C: tap the cover
    C->>S: images, state
    R->>C: zoom, point, draw, comment, Send
    C->>S: POST send (drawing as JPEG)
    S->>S: crop the area, read the color
    S->>A: run the agent's OpenBot routine (Local scripts)
    A->>S: revisao-imagem ler, then versao v2, corrigido
    C->>S: polls and shows v2
    R->>C: compare, Approve or Reopen each note, then Approve the piece
```

- **The card in the chat is about 400 bytes.** It loads the screen from the server. In the chat it shows the cover; when it opens at 600 px or taller (fullscreen on a phone, the side panel or fullscreen on desktop), it goes straight to the review.
- **Crops come from the original.** The reviewer draws on a light copy, but the server cuts each crop from the full-resolution original and reads the color there.
- **Waking the agent.** **Send** calls OpenBot's local automation API (`/v1/agents/<agent>/routines/<routine>/run`) with a short message. The agent's paused routine runs, reads the notes and does the work.

## How it is built

- `nucleo.py`: the part shared by review types: state, note lifecycle, send, agent wake-up, server, card and common commands.
- `imagem.py`: the image type: versions, points, crops, colors and its commands.
- `web/comum.js` + `web/imagem.html` → `web/app.js` (run `build.py`): the screen.

The plan is to move [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review) onto the same core later.

## Requirements

- OpenBot with **Local scripts** automation turned on for the image agents. The server reads the automation URL and header from `~/.config/OpenBot/automation/` of the OpenBot user.
- Python 3.10 or later (standard library only) and `ffmpeg`.
- An HTTPS address that reaches the server, for example a Caddy reverse proxy. The card runs in the chat and loads the screen from there.

## Install

Run these steps as the user that runs OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-image-review.git
cd openbot-image-review
python3 build.py                        # builds web/app.js
```

Settings come from environment variables:

| Variable | What it is |
|---|---|
| `REVISAO_URL` | The public HTTPS address of the server, with a trailing `/`, as the card will load it |
| `REVISAO_DADOS` | Where reviews are stored |
| `REVISAO_AUTOMACAO` | OpenBot's automation folder (`url` and `headers`); default `~/.config/OpenBot/automation` |
| `REVIEW_WEBHOOK_URL` | Optional HTTPS destination for image-review completion events |
| `REVIEW_WEBHOOK_TOKEN` | Optional bearer token sent with the webhook |

Without `REVIEW_WEBHOOK_URL`, behavior is unchanged: Send calls the OpenBot routine and final approval ends the review as before. With a webhook configured, Send does not depend on the routine or automation files: it saves feedback locally and emits `review.completed` with `outcome: rejected`, ending evaluation of the current version and requesting another version; the review project remains open. Final approval emits `outcome: approved`. Editing or reopening a draft emits no event. Each send stores its event and UUID in the existing send record, so a retry repeats the same ID without creating another round. POSTs contain only `version`, `id`, `type`, `occurred_at`, `outcome` and `source`; `Idempotency-Key` matches the UUID. A delivery failure or HTTP redirect does not undo the local save: the screen reports the failure and allows retry without exposing the URL or token. Plain HTTP is accepted only for `localhost`/loopback for development and tests.

Set the same values for the server and for the agents' command.

- **Server:** [`deploy/revisao-imagem.service`](deploy/revisao-imagem.service) is a systemd unit that runs it on `127.0.0.1:8096`. [`deploy/Caddyfile`](deploy/Caddyfile) publishes it under `/revisao-imagem/`.
- **Agents' command:** [`deploy/revisao-imagem`](deploy/revisao-imagem) is a small wrapper to install as `/usr/local/bin/revisao-imagem`.

## Set up an image agent

1. In the agent's chat, create a **paused** OpenBot routine (`active: false`) with an instruction such as:

   > An image review notice arrived (the text is in the payload). Run `revisao-imagem ler <id>` and open the crops and images it lists. Fix the piece. Then run `revisao-imagem versao <id> IMAGES...` (the whole set, in order), run `revisao-imagem corrigido <id> <note> "what changed"` for each note, and post the card (`revisao-imagem cartao <id>`) with `openbot.html_render` where the notice says. If it is the final approval, deliver the original.

2. Copy [`docs/GUIA-DO-AGENTE.md`](docs/GUIA-DO-AGENTE.md) to a folder the agent reads, and add to its instructions: *"An image for review always goes as a review card (`revisao-imagem nova`), never as an attachment."*
3. For each piece:

   ```bash
   revisao-imagem nova 1.png 2.png 3.png --titulo "Carousel" --agente AGENT_ID \
     --nome "Art director" --rotina ROUTINE_ID --onde "channel #social" --revisor "Ana"
   ```

   The command prints the card's HTML. The agent posts it with `openbot.html_render` in the chat or channel named in `--onde`.

## Commands

| Command | What it does |
|---|---|
| `nova IMG... --titulo T --agente ID --nome NAME --rotina ID --revisor NAME [--onde WHERE] [--canal CHANNEL_ID]` | Creates a review and prints the card. With `--canal`, the Send notice goes back to that channel |
| `cartao ID [--para NAME]` | Prints the card again; with `--para`, creates another reviewer's card |
| `link ID --para NAME [--revogar]` | Same as the "Revisores de fora" button on the main reviewer's card: public link for someone outside OpenBot to review in a browser; their Send wakes the agent. `--revogar` cuts access at once |
| `ler ID [--json]` | Lists the sent notes: image, point, color, drawing, text, crop and image paths |
| `versao ID IMG... [--nota TEXT]` | Uploads the next version (v2, v3…), always the whole set, in order |
| `corrigido ID NOTE "what changed" [--quadro N]` | Marks a note as fixed; `--quadro` if the image order changed |
| `ajustar ID [--titulo] [--rotina] [--onde] [--canal] [--nome]` | Changes a review's details |
| `lista [--agente ID]` | Lists reviews |
| `servir HOST PORT` | Runs the server |

Formats: PNG, JPG, WebP, GIF (first frame), BMP and TIFF. Transparency is shown over gray.

## Security

- Every address needs a reviewer's random key; without it the server answers 404. Anyone with the link can open and annotate that review, so keep card links inside OpenBot. For someone outside, make a link of their own with `link` and revoke it when the review ends; the public page asks search engines not to index it.
- The server listens only on `127.0.0.1`, behind the reverse proxy, and writes only to its data folder.
- Uploaded drawings are checked JPEGs up to 8 MB; each request is limited to 12 MB.

## Limits

- The interface and the command output are in Brazilian Portuguese.
- A card cannot close OpenBot's fullscreen or side panel. After **Send**, the card goes back to its cover.
- If v2 has a different size than v1, the curtain stretches v1 to the size of v2.

## Credits

The "Café Aurora" images in the screenshots are made up for this demo. The brand does not exist.

## License

[MIT](LICENSE)
