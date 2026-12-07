# OpenBot Image Review

*Português: [README.pt-BR.md](README.pt-BR.md)*

**Work in progress.** Review images that an agent made, right in an OpenBot chat. The sibling of [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), built on the same idea.

## What it will do

- A review card opens in the chat or channel where the review was asked for. It works in the iPhone app, the desktop app and the web.
- Pinch to zoom and drag the image. Mark a numbered point or an area, draw on top (stroke, arrow, rectangle, ellipse) and write a comment. Send sends everything at once.
- Send wakes the agent that made the image through a paused routine. For each note, the agent gets a full-resolution crop of the marked area, the whole image with the drawing, the position in pixels and in %, and the color of the marked point.
- The agent uploads v2 to the same card. Compare v1 and v2 with a draggable curtain, or tap to switch between them. Approve or reopen each note, then approve the piece.
- Pieces with several images (carousels, series) are one review, with thumbnails to switch.
- Optional guides: story safe area and rule of thirds.
- Every note stores its author, so the review can become collaborative.

## Plan

- Python standard library and ffmpeg; no other dependencies.
- A common core (state, notes, send, agent wake-up, server, card) shared with video review, so that each fix is made once.

## License

[MIT](LICENSE)
