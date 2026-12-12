# OpenBot Image Review

**Revisão de imagens feitas por um agente, dentro de uma conversa do [OpenBot](https://github.com/nightly-labs/openbot).** Você dá zoom, marca um ponto numerado, desenha por cima e escreve o que mudar. Depois toca em **Enviar**. O agente que fez a imagem é acordado e lê cada apontamento com o recorte da área marcada, a posição exata em pixels e a cor naquele ponto. Ele manda a v2, você compara as versões com uma cortina e aprova ou reabre cada item.

Irmão do [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), com a mesma ideia.

[Read in English](README.md)

<p align="center"><img src="docs/img/00-capa-no-chat.png" width="480" alt="O cartão de revisão na conversa: as três imagens de um carrossel com o botão Fazer revisão"></p>

![A tela de revisão: uma imagem do carrossel com um ponto numerado, as miniaturas e a lista de apontamentos](docs/img/01-revisao.png)

> Os prints usam anúncios inventados de uma marca inventada, o "Café Aurora", feitos para esta demonstração.

## Por quê

Fazemos peças de redes sociais com agentes de IA no OpenBot. Revisar essas peças no chat era lento e vago:

- **Comentário em texto é vago.** "O botão da segunda imagem está difícil de ler" deixa o agente adivinhar qual botão, onde e quanto.
- **Anexos pesam e se perdem.** Um carrossel chega como um monte de arquivos, as versões se misturam no chat e ninguém sabe o que já foi corrigido.
- **Comparar versões a olho engana.** Você alterna entre dois anexos e torce para ver o que mudou.

Esta ferramenta resolve os três. O agente posta um cartão pequeno. Um toque abre a tela de revisão, que funciona igual no app do iPhone, no app para computador e na web.

## O que dá para fazer

| | |
|---|---|
| **Dar zoom** | Pinça ou roda do mouse para dar zoom, arrastar para mover, toque duplo para aproximar ou voltar. Imagens grandes aparecem numa cópia de 2560 px; o original fica intacto. |
| **Marcar e desenhar** | Marque um ponto numerado e desenhe por cima: traço livre, seta, retângulo ou círculo, em vermelho, amarelo, azul ou branco, com desfazer. Um dedo desenha; dois dedos dão zoom e arrastam. |
| **Comentar** | Cada apontamento guarda a imagem, o ponto, o desenho e o texto. Os números na imagem e nas miniaturas levam de volta a ele. |
| **Revisar um carrossel** | Uma peça pode ter várias imagens (carrossel, série). As miniaturas trocam de imagem, e cada versão traz o conjunto inteiro. |
| **Enviar com um toque** | O **Enviar** mostra um resumo e envia sozinho depois de 10 s. **Revisar** cancela, **Enviar agora** pula a espera. Só vão os apontamentos novos e os reabertos, nunca o mesmo duas vezes. |
| **Comparar versões** | Quando o agente manda a v2, o cartão mostra sozinho. Uma cortina arrastável mostra a v1 e a v2 lado a lado; um toque alterna entre elas. |
| **Aprovar ou reabrir** | Cada apontamento corrigido vem com a resposta do agente. **Aprove** ou **Reabra** com o motivo. Quando nada está aberto, **Aprovar a peça** avisa o agente. |
| **Guias** | Área segura do story (250 px de 1920) e grade de terços, opcionais. |
| **Vários revisores** | Cada revisor tem o próprio link do cartão, cada apontamento guarda o autor, e cada um envia só os próprios apontamentos. |

<table><tr>
<td width="68%"><img src="docs/img/02-desenhar.png" alt="Desenhando um círculo em volta de um quadro na imagem, com as ferramentas de desenho embaixo"><br><sub>Marque o ponto, desenhe e escreva o apontamento.</sub></td>
<td><img src="docs/img/06-celular.png" alt="A tela de revisão num celular, comparando a v1 e a v2 com a cortina"><br><sub>A mesma tela no celular.</sub></td>
</tr></table>

![O resumo do envio com a contagem de 10 segundos](docs/img/03-enviar.png)

![A v2 comparada com a v1 pela cortina, com um apontamento reaberto e dois aprovados](docs/img/04-v2-cortina.png)

### O que o agente recebe

O agente roda `revisao-imagem ler <id>` e recebe cada apontamento com a imagem, o ponto em % e em pixels do original, a cor ali, o desenho, o texto e duas imagens:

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

<p align="center"><img src="docs/img/05-o-que-o-agente-ve.jpg" width="640" alt="À esquerda, o recorte da área marcada em resolução cheia. À direita, a imagem inteira com o desenho"><br><sub>O que o agente abre: o recorte da área marcada em resolução cheia e a imagem inteira com o desenho.</sub></p>

## Como funciona

```mermaid
sequenceDiagram
    participant A as Agente de imagem
    participant S as Servidor revisao-imagem
    participant C as Cartão na conversa
    participant R as Revisor
    A->>S: revisao-imagem nova 1.png 2.png 3.png --rotina ID
    S-->>A: cartão HTML pequeno
    A->>C: openbot.html_render(cartão)
    R->>C: toca na capa
    C->>S: imagens, estado
    R->>C: zoom, ponto, desenho, comentário, Enviar
    C->>S: POST enviar (desenho em JPEG)
    S->>S: recorta a área, lê a cor
    S->>A: roda a rotina do agente no OpenBot (Local scripts)
    A->>S: revisao-imagem ler, depois versao v2, corrigido
    C->>S: consulta e mostra a v2
    R->>C: compara, aprova ou reabre cada item, depois aprova a peça
```

- **O cartão no chat tem uns 400 bytes.** Ele carrega a tela do servidor. Na conversa, mostra a capa; quando abre com 600 px de altura ou mais (tela cheia no celular, painel lateral ou tela cheia no computador), vai direto para a revisão.
- **Os recortes saem do original.** O revisor desenha sobre uma cópia leve, mas o servidor recorta cada área do original em resolução cheia e lê a cor ali.
- **Como o agente acorda.** O **Enviar** chama a API local de automação do OpenBot (`/v1/agents/<agente>/routines/<rotina>/run`) com uma mensagem curta. A rotina pausada do agente roda, lê os apontamentos e faz o trabalho.

## Como é feito

- `nucleo.py`: a parte comum aos tipos de revisão: estado, ciclo do apontamento, envio, aviso ao agente, servidor, cartão e comandos comuns.
- `imagem.py`: o tipo imagem: versões, pontos, recortes, cores e os comandos dele.
- `web/comum.js` + `web/imagem.html` → `web/app.js` (rode `build.py`): a tela.

O plano é passar o [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review) para o mesmo núcleo depois.

## Requisitos

- OpenBot com a automação **Local scripts** ligada para os agentes de imagem. O servidor lê o endereço e o cabeçalho da automação em `~/.config/OpenBot/automation/` do usuário do OpenBot.
- Python 3.10 ou mais novo (só a biblioteca padrão) e `ffmpeg`.
- Um endereço HTTPS que chegue ao servidor, por exemplo um proxy reverso Caddy. O cartão roda no chat e carrega a tela de lá.

## Instalação

Rode estes passos com o usuário que roda o OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-image-review.git
cd openbot-image-review
python3 build.py                        # gera o web/app.js
```

As configurações vêm de variáveis de ambiente:

| Variável | O que é |
|---|---|
| `REVISAO_URL` | O endereço HTTPS público do servidor, com `/` no fim, como o cartão vai carregá-lo |
| `REVISAO_DADOS` | Onde as revisões ficam guardadas |
| `REVISAO_AUTOMACAO` | A pasta de automação do OpenBot (`url` e `headers`); padrão `~/.config/OpenBot/automation` |
| `REVIEW_WEBHOOK_URL` | Opcional. Destino HTTPS para receber conclusão de revisão de imagem |
| `REVIEW_WEBHOOK_TOKEN` | Opcional. Enviado como `Authorization: Bearer …` junto ao webhook |

Sem `REVIEW_WEBHOOK_URL`, o comportamento permanece igual: Enviar chama a rotina do OpenBot e a aprovação final encerra a revisão como antes. Com o webhook configurado, Enviar não depende da rotina nem dos arquivos de automação: grava o feedback local e emite `review.completed` com `outcome: rejected`, encerrando a avaliação da versão atual e pedindo outra versão; o projeto de revisão continua aberto. A aprovação final emite `outcome: approved`. Editar ou reabrir um rascunho não emite evento. Cada operação de envio guarda seu evento e UUID no registro existente de envios, então uma retentativa repete o mesmo ID sem criar outra rodada. Os POSTs contêm apenas `version`, `id`, `type`, `occurred_at`, `outcome` e `source`; `Idempotency-Key` corresponde ao UUID. Uma falha ou redirecionamento HTTP não desfaz a gravação local: a tela informa a falha e permite reenviar, sem mostrar endereço ou token. HTTP sem TLS é aceito somente para `localhost`/loopback, para desenvolvimento e testes.

Use os mesmos valores no servidor e no comando dos agentes.

- **Servidor:** [`deploy/revisao-imagem.service`](deploy/revisao-imagem.service) é uma unidade do systemd que o roda em `127.0.0.1:8096`. [`deploy/Caddyfile`](deploy/Caddyfile) o publica em `/revisao-imagem/`.
- **Comando dos agentes:** [`deploy/revisao-imagem`](deploy/revisao-imagem) é um script pequeno para instalar como `/usr/local/bin/revisao-imagem`.

## Como preparar um agente de imagem

1. Na conversa do agente, crie uma rotina **pausada** do OpenBot (`active: false`) com uma instrução como:

   > Chegou um aviso da revisão de imagem (o texto vem no payload). Rode `revisao-imagem ler <id>` e abra os recortes e as imagens indicadas. Corrija a peça. Depois rode `revisao-imagem versao <id> IMAGENS...` (o conjunto inteiro, na ordem), rode `revisao-imagem corrigido <id> <ap> "o que mudou"` para cada apontamento e poste o cartão (`revisao-imagem cartao <id>`) com `openbot.html_render` onde o aviso indicar. Se for a aprovação final, entregue o original.

2. Copie o [`docs/GUIA-DO-AGENTE.md`](docs/GUIA-DO-AGENTE.md) para uma pasta que o agente lê e ponha nas instruções dele: *"Imagem para revisar vai sempre num cartão de revisão (`revisao-imagem nova`), nunca anexada."*
3. Para cada peça:

   ```bash
   revisao-imagem nova 1.png 2.png 3.png --titulo "Carrossel" --agente ID_DO_AGENTE \
     --nome "Diretor de Arte" --rotina ID_DA_ROTINA --onde "canal #redes" --revisor "Ana"
   ```

   O comando imprime o HTML do cartão. O agente o posta com `openbot.html_render` na conversa ou no canal indicado em `--onde`.

## Comandos

| Comando | O que faz |
|---|---|
| `nova IMG... --titulo T --agente ID --nome NOME --rotina ID --revisor NOME [--onde ONDE] [--canal ID_DO_CANAL]` | Cria a revisão e imprime o cartão. Com `--canal`, o aviso do Enviar volta para esse canal |
| `cartao ID [--para NOME]` | Imprime o cartão de novo; com `--para`, cria o cartão de outro revisor |
| `link ID --para NOME [--revogar]` | O mesmo que o botão "Revisores de fora" do cartão do revisor principal: link público para alguém de fora do OpenBot revisar no navegador; o Enviar dessa pessoa avisa o agente. `--revogar` corta o acesso na hora |
| `ler ID [--json]` | Lista os apontamentos enviados: imagem, ponto, cor, desenho, texto, recorte e caminhos |
| `versao ID IMG... [--nota TEXTO]` | Manda a próxima versão (v2, v3…), sempre o conjunto inteiro, na ordem |
| `corrigido ID AP "o que mudou" [--quadro N]` | Marca um apontamento como corrigido; `--quadro` se a ordem das imagens mudou |
| `ajustar ID [--titulo] [--rotina] [--onde] [--canal] [--nome]` | Muda os dados da revisão |
| `lista [--agente ID]` | Lista as revisões |
| `servir HOST PORTA` | Roda o servidor |

Formatos: PNG, JPG, WebP, GIF (primeiro quadro), BMP e TIFF. A transparência aparece sobre cinza.

## Segurança

- Todo endereço exige a chave aleatória de um revisor; sem ela, o servidor responde 404. Quem tem o link pode abrir e comentar a revisão, então mantenha os links dos cartões dentro do OpenBot. Para alguém de fora, gere um link próprio com `link` e revogue-o quando a revisão acabar; a página pública pede aos buscadores que não a indexem.
- O servidor escuta só em `127.0.0.1`, atrás do proxy reverso, e só grava na pasta de dados.
- Os desenhos enviados são JPEGs conferidos, de até 8 MB; cada pedido tem no máximo 12 MB.

## Limites

- A tela e a saída dos comandos estão em português do Brasil.
- Um cartão não consegue fechar a tela cheia nem o painel lateral do OpenBot. Depois do **Enviar**, o cartão volta para a capa.
- Se a v2 tiver outro tamanho que a v1, a cortina estica a v1 para o tamanho da v2.

## Créditos

As imagens do "Café Aurora" nos prints foram inventadas para esta demonstração. A marca não existe.

## Licença

[MIT](LICENSE)
