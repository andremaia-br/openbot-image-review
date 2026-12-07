# OpenBot Image Review

*English: [README.md](README.md)*

Revisão de imagens feitas por um agente, dentro de uma conversa do OpenBot. Irmão do [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review), com a mesma ideia.

## O que faz

- Um cartão de revisão abre na conversa ou no canal onde a revisão foi pedida. Funciona no app do iPhone, no app para computador e na web.
- Pinça ou roda do mouse para dar zoom, arrastar para mover, toque duplo para aproximar ou voltar. Marque um ponto numerado, desenhe por cima (traço, seta, retângulo, círculo) e escreva um comentário. O **Enviar** manda tudo de uma vez, depois de uma contagem de 10 s que dá para pular ou cancelar.
- O Enviar acorda o agente autor por uma rotina pausada. Para cada apontamento, ele recebe o recorte da área marcada, a imagem inteira com o desenho, o ponto em pixels e em % e a cor do original naquele ponto.
- O agente manda a v2 no mesmo cartão. Compare a v1 e a v2 com uma cortina arrastável, ou toque para alternar. Aprove ou reabra cada apontamento e, no fim, aprove a peça.
- Uma peça pode ter várias imagens (carrossel, série), com miniaturas para trocar.
- Guias opcionais: área segura do story (250 px de 1920) e grade de terços.
- Cada revisor tem o próprio link do cartão, e cada apontamento guarda o autor. Cada revisor envia só os próprios apontamentos.

## Requisitos

- Python 3.10 ou mais novo (só a biblioteca padrão) e ffmpeg.
- Um servidor OpenBot com a API de automação "Local scripts" (o agente é acordado por `POST /v1/agents/<agente>/routines/<rotina>/run`).
- Um proxy reverso com HTTPS na frente do servidor, para o cartão carregar a partir do chat.

## Instalação

1. Clone o repositório e gere o cartão: `python3 build.py`.
2. Rode o servidor: `REVISAO_DADOS=/caminho/dos/dados REVISAO_URL=https://example.com/revisao-imagem/ python3 imagem.py servir 127.0.0.1 8096`. Em `deploy/` há uma unidade do systemd e uma rota do Caddy.
3. Dê aos agentes um comando com as mesmas duas variáveis, por exemplo um script `revisao-imagem` em `/usr/local/bin` que roda o `imagem.py`.
4. Cada agente que faz imagens cria uma rotina pausada, cuja instrução diz o que fazer com o aviso, e passa o ID dela em `--rotina`.

`REVISAO_AUTOMACAO` aponta para a pasta com os arquivos `url` e `headers` da automação (padrão: a do OpenBot).

## Comandos

| Comando | O que faz |
|---|---|
| `nova IMG... --titulo T --agente ID --nome NOME --rotina ID --revisor NOME [--onde ONDE]` | Cria a revisão e imprime o cartão (HTML para o `openbot.html_render`) |
| `ler ID [--json]` | Lista os apontamentos enviados: imagem, ponto, cor, desenho, texto, recorte e caminhos |
| `versao ID IMG... [--nota TEXTO]` | Manda a nova versão (o conjunto inteiro, na ordem) |
| `corrigido ID AP "o que mudou" [--quadro N]` | Marca um apontamento como corrigido na versão atual |
| `cartao ID [--para NOME]` | Imprime o cartão; com `--para`, cria o cartão de outro revisor |
| `ajustar ID [--titulo] [--rotina] [--onde] [--nome]` | Muda os dados da revisão |
| `lista [--agente ID]` | Lista as revisões |
| `servir HOST PORTA` | Roda o servidor do cartão |

## Como é feito

- `nucleo.py`: a parte comum aos tipos de revisão: estado, ciclo do apontamento, envio, aviso ao agente, servidor, cartão e comandos comuns.
- `imagem.py`: o tipo imagem: versões, pontos, recortes, cores e os comandos dele.
- `web/comum.js` + `web/imagem.html` → `web/app.js` (rode `build.py`): a tela. O cartão do chat é um HTML pequeno que carrega o `app.js` do servidor com a chave secreta do revisor no caminho.

## Segurança

- Todo endereço exige a chave aleatória de um revisor; sem ela, o servidor responde 404. Mantenha os links dos cartões dentro do OpenBot.
- O servidor escuta só dentro da máquina, atrás do proxy, e só grava na pasta de dados.
- Os desenhos enviados são JPEGs conferidos, de até 8 MB; cada pedido tem no máximo 12 MB.

## Licença

[MIT](LICENSE)
