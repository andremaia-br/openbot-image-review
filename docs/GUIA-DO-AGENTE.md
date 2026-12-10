# Revisão de imagem (para quem faz imagens)

O revisor revisa a peça num cartão dentro do chat do OpenBot. Ele dá zoom, marca um ponto ou uma área, desenha (traço, seta, retângulo, círculo), escreve e toca em "Enviar". O "Enviar" dispara uma rotina sua com o aviso. Você lê os apontamentos com `revisao-imagem ler`, corrige, manda a nova versão e marca o que corrigiu. O revisor compara as versões com uma cortina, aprova ou reabre cada item e, no fim, aprova a peça.

Uma revisão é uma peça de 1 ou mais imagens (imagem única, carrossel, série), na ordem em que você passar. Os dados ficam em `$REVISAO_DADOS/<id>/`. Não edite `revisao.json` à mão; use o comando.

## Uma vez só: a rotina que recebe o aviso

Crie uma rotina **pausada** (`active: false`) com `openbot.create_routine`. Exemplo de instrução:

> Chegou um aviso da revisão de imagem (o texto vem no payload). Rode `revisao-imagem ler <id>` e abra os recortes e as imagens indicadas. Corrija a peça. Depois rode `revisao-imagem versao <id> IMAGENS...` (o conjunto inteiro, na ordem), rode `revisao-imagem corrigido <id> <ap> "o que mudou"` para cada apontamento e poste o cartão (`revisao-imagem cartao <id>`) com `openbot.html_render` onde o aviso indicar. Se for a aprovação final, entregue o original do jeito combinado.

Passe o ID da rotina em `--rotina` ao criar cada revisão, ou depois com `revisao-imagem ajustar <id> --rotina ID`. Sem rotina, o "Enviar" do revisor mostra um erro.

## Comandos

| Comando | O que faz |
|---|---|
| `revisao-imagem nova IMG1 [IMG2...] --titulo "T" --agente SEU_ID --nome "Seu nome" --rotina ID --onde "canal #x" --revisor "Nome do revisor" [--canal ID_DO_CANAL]` | Cria a revisão e imprime o cartão em HTML. Revisão de canal: passe `--canal` para o aviso voltar ao canal |
| `revisao-imagem cartao ID` | Imprime o cartão de novo |
| `revisao-imagem cartao ID --para "Nome"` | Cria o cartão de outra pessoa que vai revisar; cada comentário sai com o nome de quem fez |
| `revisao-imagem link ID --para "Nome"` | Link público para alguém de fora do OpenBot (cliente, coordenação): abre a revisão no navegador, e o Enviar dessa pessoa dispara a sua rotina como o do revisor principal |
| `revisao-imagem link ID --para "Nome" --revogar` | Corta o acesso desse link na hora; os comentários já enviados ficam |
| `revisao-imagem ler ID` (ou `--json`) | Lista os apontamentos enviados: quadro, ponto em px, cor, desenho, texto, recorte e imagem |
| `revisao-imagem versao ID IMG1 [IMG2...] [--nota "..."]` | Manda a nova versão (v2, v3…), sempre com o conjunto inteiro, na ordem |
| `revisao-imagem corrigido ID AP "o que mudou" [--quadro N]` | Marca um apontamento como corrigido. Use `--quadro` se a ordem das imagens mudou |
| `revisao-imagem ajustar ID [--rotina] [--onde] [--canal] [--titulo] [--nome]` | Muda os dados da revisão |
| `revisao-imagem lista [--agente SEU_ID]` | Lista as revisões |

## Como postar o cartão

O comando imprime um HTML pequeno. Poste esse HTML com `openbot.html_render` na conversa ou no canal do pedido (o mesmo de `--onde`). Não anexe as imagens nem a prévia; o cartão já mostra tudo. O cartão é o mesmo para todas as versões; poste de novo a cada versão só para avisar o revisor.

## Como ler um apontamento

- **Recorte:** a área marcada, com folga, já com o desenho do revisor. Abra antes de corrigir.
- **Quadro inteiro:** a imagem toda com o desenho e o ponto.
- **Ponto:** em % e em px do original da versão indicada, a partir do canto de cima à esquerda, e a cor do original naquele ponto (hex).
- **Situações:** `enviado` (a corrigir), `corrigido` (esperando o revisor), `aprovado`, `reaberto` (o motivo aparece no histórico do item).

## Regras

- O link do cartão contém uma chave secreta. Não o mande fora do OpenBot.
- Link público: o revisor principal gera e revoga os links no próprio cartão ("Revisores de fora"). Você só usa `revisao-imagem link` quando ele pedir, um por pessoa, com o nome dela. Quem tiver o link pode comentar, aprovar itens e aprovar a peça. Você não fala com essa pessoa: o aviso diz que veio do link público, você corrige, manda a versão e posta o cartão onde `--onde` indica, para o revisor principal acompanhar; a pessoa vê a nova versão no mesmo link. Revogue quando a revisão acabar.
- Formatos: PNG, JPG, WebP, GIF (primeiro quadro), BMP e TIFF. O cartão mostra uma cópia em JPG de até 2560 px; transparência aparece sobre cinza. O original fica guardado.
- Depois que o revisor aprova a peça, entregue o original do jeito combinado com o revisor.
