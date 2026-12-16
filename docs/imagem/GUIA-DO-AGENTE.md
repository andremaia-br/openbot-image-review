# Revisão de imagem e documentos (para quem faz imagens, PDFs e páginas web)

O revisor revisa a peça num cartão dentro do chat do OpenBot. Ele dá zoom, marca um ponto ou uma área, desenha (traço, seta, retângulo, círculo), escreve e toca em "Enviar". O "Enviar" dispara uma rotina sua com o aviso. Você lê os apontamentos com `revisao-imagem ler`, corrige, manda a nova versão e marca o que corrigiu. O revisor compara as versões com uma cortina, aprova ou reabre cada item e, no fim, aprova a peça.

Uma revisão é uma peça de 1 ou mais quadros (imagem única, carrossel, série, páginas de um PDF, capturas de uma página web), na ordem em que você passar. Os dados ficam em `$REVISAO_DADOS/<id>/`. Não edite `revisao.json` à mão; use o comando.

## Uma vez só: a rotina que recebe o aviso

Crie uma rotina **pausada** (`active: false`) com `openbot.create_routine`. Exemplo de instrução:

> Chegou um aviso da revisão de imagem (o texto vem no payload). Rode `revisao-imagem ler <id>` e abra os recortes e as imagens indicadas. Corrija a peça. Depois rode `revisao-imagem versao <id> ARQUIVOS...` (o conjunto inteiro, na ordem), rode `revisao-imagem corrigido <id> <ap> "o que mudou"` para cada apontamento e poste o cartão (`revisao-imagem cartao <id>`) com `openbot.html_render` onde o aviso indicar. Se for a aprovação final, entregue o original do jeito combinado.

Passe o ID da rotina em `--rotina` ao criar cada revisão, ou depois com `revisao-imagem ajustar <id> --rotina ID`. Sem rotina, o "Enviar" do revisor mostra um erro.

## Comandos

| Comando | O que faz |
|---|---|
| `revisao-imagem nova ARQ1 [ARQ2...] --titulo "T" --agente SEU_ID --nome "Seu nome" --rotina ID --onde "canal #x" --revisor "Nome do revisor" [--canal ID_DO_CANAL] [--larguras 1440,390]` | Cria a revisão e imprime o cartão em HTML. `ARQ` é imagem, PDF ou página web (veja "Documentos") |
| `revisao-imagem cartao ID` | Imprime o cartão de novo |
| `revisao-imagem cartao ID --para "Nome"` | Cria o cartão de outra pessoa que vai revisar; cada comentário sai com o nome de quem fez |
| `revisao-imagem link ID --para "Nome"` | Link público para alguém de fora do OpenBot (cliente, coordenação): abre a revisão no navegador, e o Enviar dessa pessoa dispara a sua rotina como o do revisor principal |
| `revisao-imagem link ID --para "Nome" --revogar` | Corta o acesso desse link na hora; os comentários já enviados ficam |
| `revisao-imagem ler ID` (ou `--json`) | Lista os apontamentos enviados: quadro, ponto em px, cor, desenho, texto, recorte e imagem |
| `revisao-imagem versao ID ARQ1 [ARQ2...] [--nota "..."]` | Manda a nova versão (v2, v3…), sempre com o conjunto inteiro, na ordem |
| `revisao-imagem corrigido ID AP "o que mudou" [--quadro N]` | Marca um apontamento como corrigido. Use `--quadro` se a ordem dos quadros mudou |
| `revisao-imagem editavel ID MANIFESTO.json --versao N` | Liga o editor de camadas numa versão (veja "Edição de camadas") |
| `revisao-imagem camada ID TROCA atual.png` / `trocar ID TROCA nova.png` | Salva o PNG atual de uma camada e entrega o novo (veja "Troca de camada") |
| `revisao-imagem ajustar ID [--rotina] [--onde] [--canal] [--titulo] [--nome] [--revisor]` | Muda os dados da revisão |
| `revisao-imagem lista [--agente SEU_ID] [--busca "palavras"]` | Lista as revisões |

## Documentos

- **PDF:** cada página vira um quadro (150 dpi, até 100 páginas). Precisa do Ghostscript (`gs`).
- **Página web:** passe `https://...` ou um arquivo `.html`, `.htm` ou `.svg`. A página é fotografada inteira num Chrome sem janela, em computador (1440 px) e celular (390 px). Página comprida é cortada em partes. Mude as larguras com `--larguras 1440,768,390`; até 600 px é celular. Precisa do Google Chrome ou do Chromium (ou `REVISAO_CHROME` com o caminho).
- Cada quadro leva o nome de onde veio (`relatorio.pdf · p. 3`, `site · celular 2/4`), e o cartão mostra esse nome.
- Pode misturar imagens, PDFs e páginas na mesma revisão. Na nova versão, mande o conjunto inteiro de novo, na mesma ordem.

## Como postar o cartão

O comando imprime um HTML pequeno. Poste esse HTML com `openbot.html_render` na conversa ou no canal do pedido (o mesmo de `--onde`). Não anexe as imagens nem a prévia; o cartão já mostra tudo. O cartão é o mesmo para todas as versões; poste de novo a cada versão só para avisar o revisor.

## Revisão de canal

A rotina roda fora do canal e não tem como postar nele. Quando a revisão for pedida num canal, passe também `--canal ID_DO_CANAL` (o id vem de `openbot.list_channels`). Aí o aviso do Enviar diz para você repassar o trabalho ao canal com `openbot.send_to_channel` (você mesmo como destinatário) e terminar o turno; a correção e o cartão saem no canal.

## Como ler um apontamento

- **Recorte:** a área marcada, com folga, já com o desenho do revisor. Abra antes de corrigir.
- **Quadro inteiro:** a imagem toda com o desenho e o ponto.
- **Ponto:** em % e em px do original da versão indicada, a partir do canto de cima à esquerda, e a cor do original naquele ponto (hex).
- **Situações:** `enviado` (a corrigir), `corrigido` (esperando o revisor), `aprovado`, `reaberto` (o motivo aparece no histórico do item).

## Edição de camadas

Quando a peça tem camadas, mande o manifesto da versão com `revisao-imagem editavel ID MANIFESTO.json --versao N`. O manifesto é um JSON com um item por quadro, na ordem:

```json
{"capa": {"size": [1080, 1350], "base": "data:image/png;base64,...",
          "layers": [{"name": "Logo", "src": "data:image/png;base64,...", "x": 80, "y": 60, "rotation": 0, "scale": 1, "blur": 0}]}}
```

`x` e `y` são o canto de cima à esquerda da camada, em px; `rotation` em graus. Só PNG em data URL (nada de HTML ou script). Até 8 quadros e 32 camadas por quadro.

O cartão passa a mostrar **Editar camadas**: mover, girar, escala, ordem, duplicar, excluir e desfoque. Quem tem o link pode salvar uma nova versão direto. Quando alguém salva uma versão pelo editor, você recebe um aviso: só avise quem pediu; não corrija nada.

O editor também tem **guias** (horizontais, verticais ou inclinadas), guardadas por quadro; as camadas grudam nas guias retas. O botão **⬇ PNG** do cartão baixa o arquivo original do quadro e da versão em vista.

**Troca de camada.** No editor, o revisor escolhe uma camada e pede que você troque só o conteúdo dela. Você recebe um aviso com a camada, o formato e o pedido:

1. `revisao-imagem camada ID TROCA atual.png` salva o PNG atual da camada, como referência de tamanho e transparência.
2. Crie o PNG novo, transparente, só com essa camada. Não mexa no resto da arte.
3. `revisao-imagem trocar ID TROCA nova.png` entrega o PNG. Isso não cria versão.
4. Poste o cartão. O revisor abre o editor, a camada nova já está no lugar (mesmo centro, giro e escala) e ele salva a versão.

## Versões descartadas

O revisor pode descartar uma versão no cartão (**Descartar vN**). As seguintes são renumeradas, e os apontamentos acompanham. Se a descartada era a última, as correções feitas nela voltam a `enviado`: refaça-as. Nada se apaga: a pasta vai para `<id>/descartadas/`. Antes de mandar uma versão nova ou marcar uma correção, rode `revisao-imagem ler ID` para ver a numeração atual.

## Regras

- O link do cartão contém uma chave secreta. Não o mande fora do OpenBot.
- Link público: o revisor principal gera e revoga os links no próprio cartão ("Revisores de fora"). Você só usa `revisao-imagem link` quando ele pedir, um por pessoa, com o nome dela. Você não fala com essa pessoa: o aviso diz que veio do link público, você corrige, manda a versão e posta o cartão onde `--onde` indica; a pessoa vê a nova versão no mesmo link. Revogue quando a revisão acabar.
- Formatos de imagem: PNG, JPG, WebP, GIF (primeiro quadro), BMP e TIFF. O cartão mostra uma cópia em JPG de até 2560 px; transparência aparece sobre cinza. O original fica guardado.
- Depois que o revisor aprova a peça, entregue o original do jeito combinado.
