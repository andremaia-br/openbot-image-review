# OpenBot Video Review

**Revisão de vídeo quadro a quadro dentro de uma conversa do [OpenBot](https://github.com/nightly-labs/openbot).** Você pausa num quadro, desenha em cima, escreve o que mudar e toca em **Enviar**. O agente de vídeo é acordado e lê cada apontamento com uma imagem do quadro exato e do seu desenho. Depois ele manda a v2, e você aprova ou reabre cada item. Tudo acontece na conversa.

[Read in English](README.md)

Para imagens, veja o projeto irmão [OpenBot Image Review](https://github.com/andremaia-br/openbot-image-review).

<p align="center"><img src="docs/img/00-capa-no-chat.png" width="620" alt="Cartão de revisão na conversa: a capa do vídeo com o botão Fazer revisão"></p>

![A tela de revisão: vídeo com seta e círculo desenhados, marcas na linha do tempo e a lista de apontamentos](docs/img/01-revisao.png)

> Os prints usam um trecho de 1 minuto de *Big Buck Bunny* (veja [Créditos](#créditos)).

## Por quê

Fazemos vídeos com agentes de IA no OpenBot. Revisar esses vídeos na conversa era a parte mais lenta do trabalho:

- **Comentário em texto é vago.** "Lá pelo 0:23 o céu está claro demais" deixa o agente adivinhar o quadro e a área.
- **Vídeo anexado é pesado.** Um vídeo de 2 minutos tem 50 MB ou mais e demora para abrir no celular.
- **O app do iPhone abre todo `<video>` em tela cheia.** A página não consegue manter o vídeo dentro dela, então não dá para desenhar nele.

Esta ferramenta resolve os três. O agente posta um cartão pequeno. Um toque abre uma tela de revisão que funciona igual no app do iPhone, no app do computador e na web.

## O que dá para fazer

| | |
|---|---|
| **Revisar quadro a quadro** | Tocar, pausar, andar um quadro (`‹ 1q`, `1q ›`), pular 2 s e mudar a velocidade. O tempo aparece como `minutos:segundos:quadro`. |
| **Desenhar no quadro** | Traço livre, seta, retângulo e círculo, em vermelho, amarelo ou branco, com desfazer. O desenho é feito direto sobre o vídeo. |
| **Comentar** | Cada apontamento guarda o quadro exato, o texto e o desenho. As marcas na linha do tempo levam de volta a ele. |
| **Tipo e trecho** | Marque o assunto (Corte/ritmo, Texto/legenda, Motion, Som/música, Cor/imagem, B-roll, Outro) e, quando for um trecho, toque em **Marcar o fim**, toque ou arraste até onde ele acaba e toque em **Fim aqui**. O trecho vira uma faixa na linha do tempo, e **▶ ver trecho** toca só aquele trecho e para no fim. |
| **Nota sobre o vídeo inteiro** | **＋ Nota geral**, ao lado da lista, cria um apontamento sem ponto no tempo: a música, o ritmo ou a cor do vídeo todo. Ele aparece primeiro na lista, como **Vídeo inteiro**. |
| **Anexar arquivos** | **📎 Anexar arquivo**, na caixa do comentário, manda o que o agente deve usar: um logo, uma foto, uma música, um trecho de vídeo. Até 20 arquivos de 1 GB por apontamento, com o progresso do envio. Antes de enviar dá para tirar um arquivo; depois de enviado, ele fica. |
| **Teclado no computador** | Espaço ou K toca, J/L pulam 2 s, ←/→ andam um quadro (Shift: 2 s), Home/End, N ou Enter comenta, M tira o som, F liga a tela cheia, Ctrl/⌘+Enter salva. |
| **Tela cheia** | O botão ao lado da velocidade esconde o cabeçalho e a lista: ficam só o vídeo, a linha do tempo e o **Comentar**. Dá para desenhar e comentar nela. Esc, F ou o mesmo botão saem. |
| **Pular para qualquer ponto** | Ao arrastar a linha do tempo, nada é baixado até o dedo parar; aí carrega só aquele ponto. Um aviso **Carregando…** aparece no meio do vídeo se o pulo ou o play demorar mais que um instante. |
| **Enviar com um toque** | O **Enviar** mostra um resumo e envia sozinho em 10 s. **Revisar** cancela, **Enviar agora** não espera, e tocar numa linha abre aquele apontamento para editar. Só vão os apontamentos novos e os reabertos, nunca o mesmo duas vezes. |
| **Acompanhar as versões** | Quando o agente manda a v2, ela aparece sozinha no cartão. Cada item corrigido vem com a resposta do agente, e você **aprova** ou **reabre** com o motivo. |
| **Assistir ou revisar** | A capa do cartão tem dois botões. **Assistir vídeo** toca o arquivo inteiro na própria capa, com os controles do aparelho, começando enquanto baixa. **Revisar vídeo** abre o player da revisão. |
| **Link para quem é de fora** | **Link externo**, ao lado da lista, cria um link público para quem não usa o OpenBot: um cliente, um professor, um colega. A pessoa escreve o nome e usa o mesmo player para comentar, desenhar, anexar arquivos e enviar. O **Enviar** dispara a mesma rotina do agente, e o aviso diz que veio de fora. Ela vê só os apontamentos dela e as respostas do agente, nunca os seus, e não aprova o vídeo inteiro. O link só existe depois que você toca no botão; **Desligar o link** corta o acesso. |
| **Aprovar o vídeo** | Quando não sobra nada em aberto, **Aprovar o vídeo** avisa o agente e limpa o cache. |
| **Aprender com cada revisão** | Cada aviso pede ao agente que guarde na skill ou na memória o que dos apontamentos vale para os próximos vídeos e, na aprovação, o que funcionou. |

<table><tr>
<td width="62%"><img src="docs/img/02-desenhar.png" alt="Seta e círculo desenhados sobre o quadro pausado, com o campo de comentário embaixo"><br><sub>Desenhe e comente no quadro pausado.</sub></td>
<td><img src="docs/img/06-celular.png" alt="A tela de revisão no celular"><br><sub>A mesma tela no celular.</sub></td>
</tr></table>

![O resumo do envio com a contagem de 10 segundos](docs/img/03-enviar.png)

![A versão 2 com as respostas do agente e os botões Aprovar e Reabrir](docs/img/04-v2.png)

![Tela cheia: só o vídeo, a linha do tempo com os apontamentos e os controles](docs/img/07-tela-cheia.png)

![Uma nota sobre o vídeo inteiro com uma música anexada, e um apontamento com tempo e um logo anexado](docs/img/08-nota-geral-e-anexos.png)

### O que o agente recebe

O agente roda `revisao ler <id>` e recebe cada apontamento com o tempo, o número do quadro, o texto, a posição do desenho e a imagem do quadro exato com o seu desenho. Este é um apontamento depois da v2, com a resposta do agente:

```text
A corrigir: 0  ·  corrigidos esperando o revisor: 3  ·  aprovados: 1

[a1] CORRIGIDO · Corte/ritmo · 00:18:12 (18.50 s, quadro 444 da v2)
  Ana (enviou na v1): A borboleta entra rápido demais. Segure este plano 12 quadros a mais antes do corte.
  Videomaker (corrigiu na v2): Segurei o plano 12 quadros a mais; o corte agora cai depois que a borboleta pousa.
  Desenho: seta vermelho de (80%, 14%) apontando para (59%, 33%)
  Desenho: círculo vermelho x 25–61%, y 3–72%
  Imagem do quadro com o desenho: /…/big-buck-bunny-trailer/ap/a1.jpg
```

Um apontamento com tipo e trecho aparece assim: `[a3] CORRIGIDO · Som/música · trecho 00:39:12 → 00:44:12 (39.50–44.50 s, quadros 948–1068 da v2)`. No `--json`, cada apontamento traz também `tipo`, `fim_segundos`, `fim_tempo` e `fim_quadro`.

Uma nota sobre o vídeo inteiro, com um arquivo anexado, aparece assim:

```text
[a2] ENVIADO · Som/música · VÍDEO INTEIRO (nota geral, sem ponto no tempo; feita na v1)
  Ana (enviou na v1): A música está alta no vídeo todo e briga com os diálogos. Trocar pela trilha anexa e baixar uns 4 dB.
  Arquivo anexado para usar (1.0 MB): /…/big-buck-bunny-trailer/anexos/a2/trilha-calma.mp3
```

No `--json`: `video_inteiro`, `anexos` (os caminhos dos arquivos) e `link_publico` (o apontamento veio do link público; o `ler` também avisa em texto).

<p align="center"><img src="docs/img/05-imagem-do-agente.jpg" width="560" alt="O quadro em alta resolução com a seta e o círculo vermelhos, como o agente vê"><br><sub>A imagem que o agente abre: o quadro em alta resolução com o seu desenho.</sub></p>

## Como funciona

```mermaid
sequenceDiagram
    participant A as Agente de vídeo
    participant S as Servidor revisao
    participant C as Cartão na conversa
    participant R as Revisor
    A->>S: revisao nova video.mp4 --rotina ID
    S-->>A: cartão em HTML (pequeno)
    A->>C: openbot.html_render(cartão)
    R->>C: toca na capa
    C->>S: quadros, áudio, estado
    R->>C: pausa, desenha, comenta, Enviar
    C->>S: POST enviar
    S->>A: roda a rotina do agente no OpenBot (Local scripts)
    A->>S: revisao ler, depois revisao versao v2.mp4 e revisao corrigido
    C->>S: consulta a cada 30 s e mostra a v2
    R->>C: Aprovar ou Reabrir cada item, depois Aprovar o vídeo
```

**Sem a tag `<video>`.** O cartão toca o vídeo como imagens num `<canvas>`, e por isso o app do iPhone não consegue forçar a tela cheia:

- **Quadros:** quando chega uma versão, o servidor corta o vídeo inteiro em folhas de quadros em JPEG numa passada só do `ffmpeg`, uma folha por segundo (25 quadros de 400 px). Leva uns 10 s para um vídeo de 3 minutos, e assim nenhum pulo espera o `ffmpeg`.
- **Downloads:** o cartão baixa só a folha do ponto atual e, tocando, até 2 folhas à frente, a mais próxima primeiro. Ao arrastar, nada é baixado até parar, e as folhas que ficaram para trás são canceladas.
- **Som:** o áudio é um arquivo AAC separado. A imagem espera o som começar e depois segue o relógio dele, para os dois ficarem sincronizados.
- **Pausa:** o quadro pausado é trocado pelo quadro exato em alta resolução (1280×720).

**Assistir vídeo** é uma tag `<video>` simples com `playsinline`, de propósito: toca na própria capa do cartão, com os controles do aparelho (a tela cheia fica no botão deles), e o ✕ volta para a capa.

- **Original:** `nova` e `versao` guardam o arquivo do agente como está, só reempacotado com o índice no começo (1 a 2 s), para tocar enquanto baixa. Formato que o iPhone não toca (ProRes, H.264 de 10 bits) vira H.264.
- **Versão leve:** acima de 3,5 Mbps, um trabalho em segundo plano faz uma cópia em HEVC (até 1080p, uns 2 a 3 Mbps, um terço de um arquivo comum), uma por vez e com prioridade baixa. A capa mostra **Otimizando para celular · %**. Um vídeo de 90 s em 1080p levou uns 2 minutos num servidor de 4 núcleos.
- **Escolha:** o cartão pergunta ao navegador se ele toca HEVC. Se toca e a leve está pronta, toca a leve; se não, o original. Entregue em H.264 + AAC para o original tocar em qualquer aparelho.
- **Por que não WebM:** o original em H.264 já toca em qualquer aparelho, e o player nativo do iPhone não abre WebM. No mesmo servidor de 4 núcleos, um trecho de 20 s em 1080p levou 42 s em VP9 e 30 s em AV1 (SVT-AV1), contra 22 s em HEVC, para um tamanho parecido com o do HEVC (AV1 32%, VP9 43%, HEVC 33% do original). Se quem assiste usa mais Android ou navegador de computador, dá para trocar a versão leve por AV1 ou VP9: mude o codificador em `leve()` no `revisao.py` (`libsvtav1` ou `libvpx-vp9`, `.webm`, áudio Opus) e o tipo que o cartão confere com `canPlayType` no `web/cartao.html` (por exemplo `video/webm; codecs="av01.0.08M.08"`). A volta para o original continua igual.
- **Tamanho:** tocar um vídeo de 1 minuto em 720p baixa uns 12 MB de folhas e 1 MB de áudio. Só é baixado o que alguém assiste.
- **O cartão na conversa tem 400 bytes.** Ele carrega a tela do servidor. Antes do toque, baixa só a imagem da capa.
- **App do celular:** o app do OpenBot no celular mostra o cartão na conversa como imagem e abre outra tela ao toque ([nightly-labs/openbot#13782](https://github.com/nightly-labs/openbot/issues/13782)), então lá o **Assistir vídeo** não toca na conversa. O cartão só mostra esse botão onde existe `window.openbotPage` (o app do computador) ou na página do link público; no app do celular, a capa tem só **Revisar vídeo**. Quando o app do celular rodar os cartões na conversa, tire a conferência `podeAssistir` do `web/cartao.html`.
- **Tamanho do cartão:** o cartão sempre começa pela capa, em qualquer tamanho; só o botão **Revisar vídeo** abre a revisão. (O app do OpenBot pode abrir o cartão já alto, então a altura não serve para decidir.)

**Como o agente é acordado.** O **Enviar** chama a API local de automação do OpenBot (`/v1/agents/<agente>/routines/<rotina>/run`) com uma mensagem curta. A rotina pausada do agente roda, lê os apontamentos e faz o trabalho.

## Requisitos

- OpenBot com a automação **Local scripts** ligada para o agente de vídeo. O servidor lê o endereço e o cabeçalho da automação em `~/.config/OpenBot/automation/`, na pasta do usuário que roda o OpenBot.
- Python 3, só com a biblioteca padrão (testado no 3.12).
- `ffmpeg` e `ffprobe`, com `libx264` e `libx265`.
- Um endereço HTTPS que chegue ao servidor, por exemplo um proxy reverso no Caddy. O cartão roda na conversa e carrega a tela desse endereço.

## Instalação

Rode como o usuário que roda o OpenBot:

```bash
git clone https://github.com/andremaia-br/openbot-video-review.git
cd openbot-video-review
python3 build.py                        # gera web/app.js a partir de web/cartao.html
sudo ln -s "$PWD/revisao.py" /usr/local/bin/revisao
```

A configuração vem de variáveis de ambiente:

| Variável | Padrão | O que é |
|---|---|---|
| `REVISAO_URL` | `http://127.0.0.1:8095/` | O endereço HTTPS público do servidor, com `/` no fim, como o cartão vai carregar |
| `REVISAO_DADOS` | `~/revisao-dados` | Onde as revisões ficam guardadas |
| `REVISAO_AUTOMACAO` | `~/.config/OpenBot/automation` | A pasta de automação do OpenBot (`url` e `headers`) |
| `REVISAO_REVISOR` | `Revisor` | O nome do revisor nos apontamentos |
| `REVIEW_WEBHOOK_URL` | (desativado) | Destino opcional para decisões: HTTPS ou HTTP em `localhost`/loopback |
| `REVIEW_WEBHOOK_TOKEN` | (vazio) | Token opcional enviado como `Authorization: Bearer`; não é registrado |

Quando configurado, **Aprovar o vídeo** envia `outcome: "approved"`. A ação terminal **Enviar** envia `outcome: "rejected"`, indicando que o revisor enviou feedback e pediu outra versão. Só editar ou reabrir um apontamento não emite evento. No modo webhook essas ações não precisam de rotina, credenciais ou arquivos do OpenBot; sem `REVIEW_WEBHOOK_URL`, o aviso OpenBot padrão continua em uso.

O POST JSON contém somente `version`, UUID `id`, `type`, `occurred_at` UTC, `outcome` e `source`; o mesmo UUID é usado em `Idempotency-Key`. Eventos pendentes ficam na revisão para nova tentativa em outra ação. Redirecionamentos são recusados. Se a entrega falhar, a decisão local permanece salva e a resposta mostra um aviso.

Use os mesmos valores no servidor e nos agentes que rodam o comando `revisao`.

**Servidor:** [`deploy/revisao-video.service`](deploy/revisao-video.service) é uma unidade do systemd que o roda em `127.0.0.1:8095`, religa se ele parar e só deixa gravar na pasta de dados. [`deploy/Caddyfile`](deploy/Caddyfile) o publica em `/revisao/`.

## Como preparar um agente de vídeo

1. Na conversa do agente, crie uma rotina do OpenBot **pausada** (`active: false`) com uma instrução como:

   > Chegou um aviso da revisão de vídeo (o texto vem no payload). Rode `revisao ler <id>` e abra as imagens indicadas. Corrija o vídeo. Depois rode `revisao versao <id> NOVO.mp4`, rode `revisao corrigido <id> <ap> "o que mudou"` para cada apontamento e poste o cartão (`revisao cartao <id>`) com `openbot.html_render` onde o aviso indicar.

2. Copie [`docs/GUIA-DO-AGENTE.md`](docs/GUIA-DO-AGENTE.md) para uma pasta que o agente lê e ponha nas instruções dele: *"Vídeo para revisão vai sempre pelo cartão de revisão (`revisao nova`), nunca anexado."*
3. Para cada vídeo:

   ```bash
   revisao nova video.mp4 --titulo "Trailer" --agente ID_DO_AGENTE --nome "Videomaker" \
     --rotina ID_DA_ROTINA --onde "canal #trailer"
   ```

   O comando imprime o HTML do cartão. O agente o posta com `openbot.html_render` na conversa ou no canal informado em `--onde`.

## Comandos

| Comando | O que faz |
|---|---|
| `revisao nova VIDEO --titulo T --agente ID --nome N --rotina ID --onde ONDE` | Cria a revisão e imprime o cartão |
| `revisao cartao ID` | Imprime o cartão de novo |
| `revisao link ID [--novo] [--desligar]` | Imprime o link público para quem é de fora (cria se ainda não existe). `--novo` troca o link; `--desligar` desliga |
| `revisao ler ID [--json]` | Lista os apontamentos enviados: tempo, texto, desenho, imagem e arquivos anexados |
| `revisao versao ID VIDEO [--nota TEXTO]` | Manda a próxima versão (v2, v3…) |
| `revisao leve ID N --de VIDEO` | Prepara o vídeo do **Assistir** de uma versão anterior a esse recurso (`nova` e `versao` já fazem isso sozinhos) |
| `revisao corrigido ID AP "o que mudou" [--tempo SEG]` | Marca um apontamento como corrigido |
| `revisao ajustar ID [--rotina] [--onde] [--titulo] [--nome] [--revisor]` | Muda os dados da revisão |
| `revisao lista [--agente ID]` | Lista as revisões |
| `revisao servir HOST PORTA` | Roda o servidor |

Cada revisão é uma pasta, `REVISAO_DADOS/<id>/`, com `revisao.json` (o estado), `v<n>/` (a cópia leve de cada versão, o áudio, a capa e os quadros em cache) `ap/` (a imagem de cada apontamento) e `anexos/<apontamento>/` (os arquivos anexados a ele).

## Segurança

- Cada revisão tem uma chave aleatória (24 bytes) no endereço. Quem tem o link pode abrir e anotar aquela revisão, então não mande o link para fora do OpenBot.
- O link público tem outra chave aleatória. Cada navegador que o abre ganha um cookie `HttpOnly` só daquele link; com ele o servidor mostra e muda só os apontamentos e arquivos daquela pessoa. Sem o cookie, nada muda. A página vem marcada como `noindex`. Desligar ou trocar o link tira o acesso de todos que o tinham, e o link público aceita no máximo 5 GB de anexos por revisão.
- O servidor só escuta em `127.0.0.1`. Quem o publica é o proxy reverso.
- A chave nunca vai para os registros do servidor, e a unidade do systemd só deixa gravar na pasta de dados.
- Os anexos saem com `Content-Security-Policy: sandbox` e `nosniff`; o que não é imagem, áudio, vídeo ou PDF é baixado em vez de aberto. O nome do arquivo é limpo, então não sai da pasta do apontamento.

## Limites

- A interface e as mensagens do comando estão em português do Brasil.
- O cartão não consegue fechar a tela cheia nem o painel lateral do OpenBot. Depois do **Enviar**, ele volta para a capa.
- No computador, o OpenBot desenha os botões dele no canto de cima à direita do cartão. O cartão deixa esse canto livre.
- Quando o OpenBot não deixa o cartão usar a tela cheia do navegador, o botão de tela cheia ocupa o cartão inteiro.
- Depois de um pulo, o play leva cerca de 1 s para começar, porque a imagem espera o som.
- Um revisor do OpenBot por revisão; pelo link público, quantas pessoas de fora quiser, cada uma identificada só pelo nome que escreve.
- Os anexos não são reduzidos nem convertidos: o agente recebe o arquivo como foi enviado.

## Créditos

Os tipos, os trechos, os atalhos e a linha de aprendizado foram inspirados na revisão de vídeo do [DougBot](https://github.com/DougBotAPP/DougBot) (AGPL-3.0). Nenhum código foi copiado; este projeto foi escrito à parte.


Os prints usam um trecho de *Big Buck Bunny*, © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), sob a licença [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). A cor da v2 mostrada nos prints foi alterada para a demonstração.

## Licença

[MIT](LICENSE)
