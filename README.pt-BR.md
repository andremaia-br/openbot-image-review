# OpenBot Review

**Revise o que um agente fez, dentro do próprio chat do [OpenBot](https://github.com/nightly-labs/openbot): imagens, documentos (PDF e páginas web) e vídeos.** Dê zoom ou pause num quadro, marque um ponto, desenhe por cima e escreva o que mudar. Toque em **Enviar**. O agente que fez a peça acorda e lê cada apontamento com a imagem do ponto exato e o seu desenho. Ele sobe a v2, e você aprova ou reabre cada item.

Um núcleo de servidor e um tipo de revisão para cada tipo de peça. O objetivo é um sistema único de revisão para tudo o que um agente produz.

[Read in English](README.md)

| Tipo | Comando | O que revisa |
|---|---|---|
| **Imagem** | `revisao-imagem` | Uma imagem ou um conjunto (carrossel, série). Editor de camadas opcional |
| **Documento** | `revisao-imagem` | Páginas de PDF e páginas web fotografadas em largura de computador e de celular |
| **Vídeo** | `revisao` | Um vídeo, quadro a quadro, com trechos, tipos e anexos |

<p align="center"><img src="docs/imagem/img/00-capa-no-chat.png" width="420" alt="Cartão de revisão de imagem no chat"> <img src="docs/video/img/00-capa-no-chat.png" width="420" alt="Cartão de revisão de vídeo no chat"></p>

> As capturas usam anúncios inventados de uma marca inventada, "Café Aurora", e um trecho de *Big Buck Bunny* (veja [Créditos](#créditos)).

## Por quê

Fazemos peças para redes sociais, documentos e vídeos com agentes de IA no OpenBot. Revisar no chat era lento e vago:

- **Comentário em texto é vago.** "O botão da segunda imagem está difícil de ler" ou "lá pelo 0:23 o céu está claro demais" deixa o agente adivinhando onde.
- **Anexo pesa e se perde.** As versões se misturam no chat, e ninguém sabe qual apontamento foi corrigido.
- **Comparar versões no olho erra.**

O agente posta um cartão pequeno (uns 400 bytes). Um toque abre uma tela de revisão que funciona igual no app do iPhone, no app do computador e na web.

## Imagens

![A tela de revisão de imagem: uma imagem do carrossel com um ponto numerado, miniaturas e a lista de apontamentos](docs/imagem/img/01-revisao.png)

| | |
|---|---|
| **Zoom** | Pinça ou rolagem para zoom, arrastar para mover, toque duplo para aproximar ou voltar. Imagens grandes aparecem numa cópia de 2560 px; o original fica intacto. **Lupa** e **Terços** ajudam nos detalhes. |
| **Marcar e desenhar** | Marque um ponto numerado e desenhe por cima: traço livre, seta, retângulo ou círculo, em quatro cores, com desfazer. Um dedo desenha; dois dedos dão zoom e arrastam. Dá para ditar o apontamento: a voz vira texto, e você revisa antes de salvar. |
| **Revisar um conjunto** | Uma peça pode ter várias imagens. As miniaturas trocam entre elas, e cada versão traz o conjunto inteiro. |
| **Comparar versões** | Uma cortina arrastável mostra a v1 e a v2 lado a lado. |
| **Editar camadas** | Quando o agente manda uma versão em camadas, **Editar camadas** deixa o revisor mover, girar, escalar, reordenar, duplicar, excluir e desfocar camadas, usar guias e salvar uma versão nova direto. O revisor também pode pedir ao agente que refaça só o conteúdo de uma camada. |
| **Baixar** | **⬇ PNG** baixa o original da imagem em tela. |

<table><tr>
<td width="68%"><img src="docs/imagem/img/02-desenhar.png" alt="Desenhando um círculo em volta de uma caixa na imagem, com as ferramentas embaixo"><br><sub>Marque um ponto, desenhe e escreva o apontamento.</sub></td>
<td><img src="docs/imagem/img/06-celular.png" alt="A tela de revisão no celular, comparando v1 e v2 com a cortina"><br><sub>A mesma tela no celular.</sub></td>
</tr></table>

O agente roda `revisao-imagem ler <id>` e recebe cada apontamento com o ponto em % e em pixels do original, a cor ali, o desenho, o texto, um recorte da área marcada em resolução cheia e a imagem inteira com o desenho:

```text
[a3] ENVIADO · quadro 2 da v1
  Ponto: (50%, 81%) = (539, 1096) px · cor ali: #ffffff
  Ana (enviou na v1): O botão branco some no verde. Use o creme da marca, como nos outros.
  Desenho: retângulo vermelho x 30–70% (324–756 px), y 77–86% (1038–1157 px)
  Recorte da área: /…/carrossel-cafe-aurora/ap/a3-recorte.jpg
  Quadro inteiro com o desenho: /…/carrossel-cafe-aurora/ap/a3.jpg
```

![O editor de camadas: o selo escolhido com as alças, a lista de camadas, posição, giro, escala e desfoque, o pedido para refazer uma camada e as guias](docs/imagem/img/07-editor-camadas.png)

![Escrevendo um apontamento numa captura de página web, com as ferramentas de desenho e os botões de voz](docs/imagem/img/08-comentario-voz.png)

## Documentos

A revisão de documento é uma revisão de imagem cujos quadros vêm de um arquivo ou de uma página. Passe-os no mesmo comando, misturados com imagens se quiser:

```bash
revisao-imagem nova relatorio.pdf https://example.com/lancamento --titulo "Lançamento" --agente ID_DO_AGENTE \
  --nome "Designer" --rotina ID_DA_ROTINA --revisor "Ana" --larguras 1440,390
```

- **PDF:** cada página vira um quadro em 150 dpi (até 100 páginas), com o Ghostscript.
- **Página web:** um endereço `https://` ou um arquivo `.html`, `.htm` ou `.svg` local. Um Chrome sem janela rola a página para as imagens preguiçosas carregarem e a fotografa inteira em cada largura de `--larguras` (padrão 1440 e 390). Larguras até 600 px usam emulação de celular (toque, escala 2, navegador de celular), então o CSS de celular vale. Página comprida é cortada em partes.
- Cada quadro leva a origem como nome (`relatorio.pdf · p. 3`, `lancamento · celular 2/4`), e o cartão mostra esse nome ao lado do número do quadro.
- Na v2, mande o conjunto inteiro de novo, na mesma ordem. Apontamentos, recortes e cores funcionam como nas imagens.

<table><tr>
<td width="50%"><img src="docs/imagem/img/09-documento-pdf.png" alt="Página 1 de uma proposta em PDF em revisão, com um apontamento numerado"><br><sub>Uma página de PDF, com o nome <code>proposta.pdf · p. 1</code>.</sub></td>
<td><img src="docs/imagem/img/10-documento-celular.png" alt="A captura de celular de uma página web em revisão, com um apontamento sobre o botão"><br><sub>A mesma página web fotografada na largura de celular.</sub></td>
</tr></table>

## Vídeo

![A tela de revisão de vídeo: o player, a linha do tempo com um apontamento e um trecho, o botão Leve e a lista de apontamentos](docs/video/img/09-player.jpg)

| | |
|---|---|
| **Quadro a quadro** | Tocar, pausar, avançar um quadro, pular 2 s, mudar a velocidade. O tempo é `minutos:segundos:quadro`. Atalhos de teclado no computador. |
| **Original ou leve** | O player toca o arquivo original do agente. O botão **Leve** troca para uma versão leve (quadros pequenos desenhados num canvas) e volta, mantendo o tempo. Numa VPS, ligue `REVISAO_LEVE=1` e o cartão já abre no Leve. |
| **Desenhar no quadro** | Traço livre, seta, retângulo e círculo, direto no vídeo. |
| **Tipo e trecho** | Marque o assunto (Corte/ritmo, Texto, Motion, Som, Cor, B-roll, Outro) e onde um trecho termina. **▶ ver trecho** toca só aquele trecho. |
| **Nota sobre o vídeo inteiro** | **＋ Nota geral** cria um apontamento sem ponto no tempo. |
| **Anexar arquivos** | Logo, foto, música ou vídeo para o agente usar. Até 20 arquivos de 1 GB por apontamento. |
| **Aprovar no chat** | O agente pode registrar a aprovação que o revisor escreveu no chat (`revisao aprovar`), e `revisao final` recusa entregar arquivo antes da aprovação. |

<table><tr>
<td width="62%"><img src="docs/video/img/02-desenhar.png" alt="Desenhando uma seta e um círculo no quadro pausado, com a caixa de comentário embaixo"><br><sub>Desenhe e comente no quadro pausado.</sub></td>
<td><img src="docs/video/img/06-celular.png" alt="A tela de revisão de vídeo no celular"><br><sub>A mesma tela no celular.</sub></td>
</tr></table>

```text
[a1] CORRIGIDO · Corte/ritmo · 00:18:12 (18.50 s, quadro 444 da v2)
  Ana (enviou na v1): A borboleta entra rápido demais. Segure este plano 12 quadros a mais antes do corte.
  Videomaker (corrigiu na v2): Segurei o plano 12 quadros a mais; o corte agora cai depois que a borboleta pousa.
  Desenho: seta vermelho de (80%, 14%) apontando para (59%, 33%)
  Imagem do quadro com o desenho: /…/big-buck-bunny-trailer/ap/a1.jpg
```

Como funciona a versão leve: quando chega uma versão, o servidor guarda uma cópia leve (lado maior até 1280 px) e a corta em folhas JPEG de 25 quadros, uma por segundo, sob demanda ou todas de uma vez com `REVISAO_LEVE`. O cartão baixa só a folha onde você está e duas à frente, e a imagem segue o relógio de um áudio AAC à parte. O quadro pausado é trocado pelo quadro exato em resolução cheia. Isso deixa o vídeo leve em conexão fraca e dentro do cartão em apps que forçam `<video>` em tela cheia.

## Comum a todos os tipos

| | |
|---|---|
| **Enviar num toque** | **Enviar** mostra um resumo e envia sozinho em 10 s. Só vão os apontamentos novos e reabertos, nunca o mesmo duas vezes. |
| **Acompanhar as versões** | Quando o agente sobe a v2, o cartão mostra sozinho. Cada item corrigido vem com a resposta do agente; **Aprovar** ou **Reabrir** com o motivo. |
| **Vários revisores** | Cada revisor tem o seu link de cartão, e cada apontamento guarda o autor. |
| **Revisores de fora do OpenBot** | **Revisores de fora**, no cartão, gera um link público por pessoa. Ela revisa no navegador com as mesmas ferramentas, e o **Enviar** dela acorda a mesma rotina do agente. O link pode ser revogado a qualquer hora. |
| **Janela** | **⧉ Janela** abre a revisão inteira no navegador. |

![O resumo do envio, com contagem de 10 segundos](docs/imagem/img/03-enviar.png)

## Como funciona

```mermaid
sequenceDiagram
    participant A as Agente
    participant S as Servidor de revisão
    participant C as Cartão no chat
    participant R as Revisor
    A->>S: revisao-imagem nova 1.png doc.pdf https://… (ou revisao nova video.mp4)
    S-->>A: cartão HTML pequeno
    A->>C: openbot.html_render(cartão)
    R->>C: toca na capa
    C->>S: quadros, estado
    R->>C: marca, desenha, comenta, Enviar
    C->>S: POST enviar
    S->>A: roda a rotina do agente no OpenBot (Local scripts)
    A->>S: ler, depois versao v2, corrigido
    C->>S: consulta e mostra a v2
    R->>C: Aprovar ou Reabrir cada item, depois aprovar a peça
```

**Acordar o agente.** O **Enviar** chama a API de automação local do OpenBot (`/v1/agents/<agente>/routines/<rotina>/run`) com uma mensagem curta. A rotina pausada do agente roda, lê os apontamentos e faz o trabalho.

## Como é feito

| Arquivo | O que é |
|---|---|
| `nucleo.py` | O núcleo comum a todos os tipos: estado, ciclo dos apontamentos, revisores e links, envio, acordar o agente, o servidor HTTP, o cartão e os comandos comuns |
| `imagem.py` | O tipo imagem, e os documentos: versões, recortes, cores, páginas de PDF, capturas web, camadas |
| `video.py` | O tipo vídeo: versões original e leve, folhas de quadros, quadros, trechos, anexos, aprovação |
| `camadas.py` | Valida manifestos de camadas (só PNG raster; nunca roda HTML ou script de uma peça) |
| `transcricao.py` | Apontamento por voz, opcional: manda o áudio a um transcritor local e devolve o texto; o áudio não é guardado |
| `web/comum.js`, `web/voz.js` | Código de tela comum a todos os tipos |
| `web/imagem.html`, `web/camadas.js` → `web/app.js` | A tela de imagens e documentos |
| `web/video.html` → `web/video.js` | A tela de vídeo |

`build.py` gera `web/app.js` e `web/video.js`. Um tipo novo de peça é um módulo novo sobre o `nucleo.py`, mais a tela dele.

## Requisitos

- OpenBot com a automação **Local scripts** ligada para os agentes. O servidor lê a URL e o cabeçalho da automação em `REVISAO_AUTOMACAO` (padrão `~/.config/OpenBot/automation`).
- Python 3.10 ou mais novo (só a biblioteca padrão) e `ffmpeg`/`ffprobe` (o vídeo precisa de `libx264`; `libx265` para o arquivo leve HEVC numa VPS).
- Para documentos: Ghostscript (`gs`) para PDF, e Google Chrome ou Chromium para páginas web (ou `REVISAO_CHROME` com o caminho).
- Para apontamento por voz (opcional): um comando que recebe um arquivo WAV e imprime o texto, indicado em `REVISAO_TRANSCRIBER`. Num Mac com o app OpenBot, [`tools/transcrever-revisao`](tools/transcrever-revisao) usa o motor de voz local do próprio app (precisa do Node.js); instale como `~/.local/bin/transcrever-revisao`.
- Um endereço HTTPS que chegue ao servidor, por exemplo um proxy reverso Caddy. O cartão roda no chat e carrega a tela de lá.

## Instalação

Rode estes passos com o usuário que roda o OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-review.git /opt/openbot-review
cd /opt/openbot-review
python3 build.py                        # gera web/app.js e web/video.js
```

Cada tipo tem o seu servidor e o seu comando, com estas variáveis de ambiente:

| Variável | O que é |
|---|---|
| `REVISAO_URL` | O endereço HTTPS público do servidor daquele tipo, com `/` no fim, como o cartão vai carregar |
| `REVISAO_DADOS` | Onde ficam as revisões daquele tipo |
| `REVISAO_AUTOMACAO` | A pasta de automação do OpenBot (`url` e `headers`) |
| `REVISAO_REVISOR` | Vídeo: nome do revisor quando `nova` vem sem `--revisor` |
| `REVISAO_LEVE` | Vídeo: ligue numa VPS para o cartão abrir na versão leve e prepará-la na entrada |
| `REVISAO_CHROME` | Documentos: caminho do Chrome ou Chromium, se não for achado sozinho |

Use os mesmos valores no servidor e no comando dos agentes.

- **Servidores:** [`deploy/revisao-imagem.service`](deploy/revisao-imagem.service) (imagens e documentos, `127.0.0.1:8096`) e [`deploy/revisao-video.service`](deploy/revisao-video.service) (vídeo, `127.0.0.1:8095`) são unidades do systemd. [`deploy/Caddyfile`](deploy/Caddyfile) publica os dois em `/revisao-imagem/` e `/revisao/`.
- **Comandos dos agentes:** [`deploy/revisao-imagem`](deploy/revisao-imagem) e [`deploy/revisao`](deploy/revisao) são pequenos scripts para instalar em `/usr/local/bin/`.

## Testes

```bash
python3 build.py
python3 -m unittest discover -s tests -t .   # camadas, documentos e voz
node tests/test_voice_ui.cjs                  # os botões de voz na tela
```

Os testes de documentos pulam sozinhos sem Ghostscript ou Chrome, e o teste de voz local pula sem o app OpenBot no Mac.

## Preparar um agente

1. No chat do agente, crie uma rotina **pausada** do OpenBot (`active: false`) que roda `ler`, corrige a peça, sobe a próxima versão, marca cada item como corrigido e posta o cartão onde o aviso indicar. Os guias trazem a instrução pronta.
2. Copie o guia do tipo do agente para uma pasta que ele lê, e diga a ele para mandar peça para revisão sempre como cartão, nunca como anexo:
   - imagens e documentos: [`docs/imagem/GUIA-DO-AGENTE.md`](docs/imagem/GUIA-DO-AGENTE.md)
   - vídeo: [`docs/video/GUIA-DO-AGENTE.md`](docs/video/GUIA-DO-AGENTE.md)
3. Para cada peça, o agente roda `nova` e posta o HTML impresso com `openbot.html_render`.

Os guias listam todos os comandos.

## Segurança

- Todo endereço precisa da chave aleatória de um revisor; sem ela o servidor responde 404. Quem tem o link de um cartão abre e anota aquela revisão, então mantenha os links de cartão dentro do OpenBot. Para alguém de fora, gere um link só dele e revogue quando a revisão acabar; as páginas públicas pedem aos buscadores para não indexar.
- Os servidores escutam só em `127.0.0.1`, atrás do proxy reverso, e só gravam nas suas pastas de dados. Nunca registram as chaves no log.
- Desenhos enviados são JPEG conferidos; manifestos de camadas só aceitam PNG raster. Arquivos anexados saem com `Content-Security-Policy: sandbox` e `nosniff`.
- A captura web roda o Chrome sem janela com um perfil descartável. Fotografe só páginas confiáveis: a página roda como num navegador normal.

## Limites

- A interface e a saída dos comandos são em português do Brasil.
- O cartão não consegue fechar a tela cheia nem o painel lateral do OpenBot.
- A captura web é uma foto da página: o revisor marca a foto, não a página viva.
- Se a v2 tiver outro tamanho que a v1, a cortina estica a v1 para o tamanho da v2.

## Histórico

Este repositório junta os antigos `openbot-image-review` e `openbot-video-review`, com o histórico dos dois. O webhook opcional de revisão daqueles repositórios (`REVIEW_WEBHOOK_URL`) não veio junto; os links públicos cobrem os revisores de fora do OpenBot.

## Créditos

As imagens do "Café Aurora" foram inventadas para esta demonstração; a marca não existe. As capturas de vídeo usam um trecho de *Big Buck Bunny*, © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), sob [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Os tipos, trechos, teclas de atalho e a linha de aprendizado do vídeo foram inspirados na revisão de vídeo do [DougBot](https://github.com/DougBotAPP/DougBot) (AGPL-3.0); nenhum código foi copiado.

## Licença

[MIT](LICENSE)
