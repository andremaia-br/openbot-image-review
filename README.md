# OpenBot Image Review

*Português: [README.pt-BR.md](README.pt-BR.md)*

Review images that an agent made, right in an OpenBot chat. The sibling of [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), built on the same idea.

## What it does

- A review card opens in the chat or channel where the review was asked for. It works in the iPhone app, the desktop app and the web.
- Pinch or scroll to zoom, drag to pan, double-tap to zoom in or reset. Mark a numbered point, draw on top (stroke, arrow, rectangle, ellipse) and write a comment. **Send** sends everything at once, after a 10-second countdown that you can skip or cancel.
- Send wakes the agent that made the image through a paused routine. For each note, the agent gets a crop of the marked area, the whole image with the drawing, the point in pixels and in %, and the color of the original at that point.
- The agent uploads v2 to the same card. Compare v1 and v2 with a draggable curtain, or tap to switch between them. Approve or reopen each note, then approve the piece.
- A piece can have several images (carousel, series), with thumbnails to switch.
- Optional guides: story safe area (250 px of 1920) and rule of thirds.
- Each reviewer has their own card link, and every note stores its author. A reviewer sends only their own notes.

## Requirements

- Python 3.10 or later (standard library only) and ffmpeg.
- An OpenBot server with the Local scripts automation API (the agent is woken through `POST /v1/agents/<agent>/routines/<routine>/run`).
- A reverse proxy with HTTPS in front of the server, so that the card can load from the chat.

## Install

1. Clone this repository and build the card: `python3 build.py`.
2. Run the server: `REVISAO_DADOS=/path/to/data REVISAO_URL=https://example.com/revisao-imagem/ python3 imagem.py servir 127.0.0.1 8096`. See `deploy/` for a systemd unit and a Caddy route.
3. Give the agents a command with the same two variables, for example a small `revisao-imagem` shell script in `/usr/local/bin` that runs `imagem.py`.
4. Each agent that makes images creates one paused routine whose instruction says what to do with the notice, and passes its ID with `--rotina`.

`REVISAO_AUTOMACAO` points to the folder with the automation `url` and `headers` files (default: the OpenBot one).

## Commands

| Command | What it does |
|---|---|
| `nova IMG... --titulo T --agente ID --nome NAME --rotina ID --revisor NAME [--onde WHERE]` | Creates a review and prints the card (HTML for `openbot.html_render`) |
| `ler ID [--json]` | Lists the sent notes: image, point, color, drawing, text, crop and image paths |
| `versao ID IMG... [--nota TEXT]` | Uploads a new version (the whole set, in order) |
| `corrigido ID NOTE "what changed" [--quadro N]` | Marks a note as fixed in the current version |
| `cartao ID [--para NAME]` | Prints the card; with `--para`, creates another reviewer's card |
| `ajustar ID [--titulo] [--rotina] [--onde] [--nome]` | Changes review data |
| `lista [--agente ID]` | Lists the reviews |
| `servir HOST PORT` | Runs the card server |

## How it is built

- `nucleo.py`: the part shared by review types: state, note lifecycle, send, agent wake-up, server, card and common commands.
- `imagem.py`: the image type: versions, points, crops, colors and its commands.
- `web/comum.js` + `web/imagem.html` → `web/app.js` (run `build.py`): the card. The chat card is a small HTML that loads `app.js` from the server with the reviewer's secret key in the path.

## Security

- Every URL needs a reviewer's random key; without it the server answers 404. Keep card links inside OpenBot.
- The server listens on localhost only, behind the proxy. It writes only to its data folder.
- Uploaded drawings are checked JPEGs up to 8 MB; requests are limited to 12 MB.

## License

[MIT](LICENSE)
