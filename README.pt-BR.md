# OpenBot Image Review

*English: [README.md](README.md)*

**Em construção.** Revisão de imagens feitas por um agente, dentro de uma conversa do OpenBot. Irmão do [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), com a mesma ideia.

## O que vai fazer

- Um cartão de revisão abre na conversa ou no canal onde a revisão foi pedida. Funciona no app do iPhone, no app para computador e na web.
- Pinça para dar zoom e arrastar a imagem. Marque um ponto numerado ou uma área, desenhe por cima (traço, seta, retângulo, círculo) e escreva um comentário. O Enviar manda tudo de uma vez.
- O Enviar acorda o agente autor por uma rotina pausada. Para cada apontamento, ele recebe o recorte da área marcada em resolução cheia, a imagem inteira com o desenho, a posição em pixels e em % e a cor do ponto marcado.
- O agente manda a v2 no mesmo cartão. Compare a v1 e a v2 com uma cortina arrastável, ou toque para alternar. Aprove ou reabra cada apontamento e, no fim, aprove a peça.
- Peças com várias imagens (carrossel, série) são uma revisão só, com miniaturas para trocar.
- Guias opcionais: área segura do story e grade de terços.
- Cada apontamento guarda o autor, para a revisão poder ficar colaborativa.

## Plano

- Biblioteca padrão do Python e ffmpeg, sem outras dependências.
- Um núcleo comum (estado, apontamentos, envio, aviso ao agente, servidor, cartão) compartilhado com a revisão de vídeo, para cada correção ser feita uma vez só.

## Licença

[MIT](LICENSE)
