# O que já aprendemos produzindo (leia antes das etapas 4 e 7)
Vem de produção real com este mesmo programa. Use como regra, não precisa redescobrir.

## A regra que decide tudo
O realismo vem da **imagem de entrada**, não do texto. Imagem perfeita + pedido curto = cena boa. Imagem com defeito = vídeo com defeito, e nenhum texto conserta.

## Como escrever o movimento
Inglês, 3 partes:
1. **Câmera + uma ação**, com onde começa e onde termina.
2. **O que não pode mudar**, se houver produto: `The [produto] keeps its exact shape, colors and label unchanged from the first frame to the last.`
3. **Luz e o que fica parado**: `the shelf and the window stay perfectly still; warm window light.`
O final ("keep the exact scene… no deformation…") o programa já põe sozinho. Não descreva de novo a pessoa nem o cenário: já estão na imagem.

### Modelos que funcionaram
| Situação | Pedido |
|---|---|
| Aproximar do produto | `Very slow, gentle push-in toward the [product] on the table; soft window light, the rest stays still.` |
| Passear pelo detalhe | `Very slow macro slide to the right along the [product]; shallow depth of field.` |
| Travelling numa fileira | `Slow, smooth lateral tracking shot moving to the right along the shelf; nothing in the scene moves.` |
| Colocar na mesa | `Static camera. The hand sets the [product] on the table, lets go and pulls back out of frame to the right.` |
| Luz que acende | `Static camera. A warm light slowly glows on behind the [product] while the background falls into shadow.` |
| Pessoa segurando | `Handheld, subtle. Her hands hold the [product] and tilt it only slightly as she looks down at it.` |
| Pessoa saindo | `Static locked-off camera. The man keeps walking to the left and leaves the frame without turning.` |
| Beber, usar | `She slowly lifts the [product] to her mouth and takes a small sip. Static camera.` |

## O que dá errado e como evitar
| Acontece | Faça assim |
|---|---|
| Letra pequena do rótulo entorta quando o produto chega perto da câmera (por volta de 1,2 s) | Produto do mesmo tamanho a cena toda. Entortou? Use só o começo |
| Base e cantos deformam quando a câmera gira em volta (por volta de 2 s) | Prefira aproximar ou deslizar. Se girar, só alguns graus e com a base fora do quadro |
| Objeto pequeno deforma depois de uns 2,5 s | Cena de 3 s |
| Trocar objeto de mão cria um objeto a mais | Nunca peça troca de mão nem entregar a outra pessoa; use corte entre cenas |
| Objeto ou dedo colado na câmera na imagem inicial | A IA inventa outro rosto. Use imagem com rosto nítido |
| Legenda ou texto na imagem inicial | Vira rabisco. Imagem limpa, sem texto; legenda só no editor |
| Cena longa | Deforma no fim. 3 a 5 s e corte |
| Espelhar o vídeo | Inverte o rótulo. Não espelhe |
| Água, mar, fumaça | Mexe demais. Evite ou peça quase parado |
| Boca falando | Este agente não sincroniza fala. Use voz em off (a pessoa não fala na cena) |
| Produto "colado" na mão | Na imagem: dedos por cima e por trás, mesma luz, sombra de contato |
| Vestir, montar, abrir zíper | Mostre antes e depois em duas cenas, com corte |

## Como conferir cada vídeo
Tire quadros do vídeo e **olhe** (se houver ffmpeg: `ffmpeg -i video.mp4 -vf "fps=4,scale=360:-1,tile=4x5" folha.png`). Sem ffmpeg no computador, rode isso na máquina e baixe a folha. Veja: rosto igual do começo ao fim, mãos, rótulo letra a letra, nada surgindo ou sumindo, último segundo. Se só o fim estragou, aproveite o começo: diga até que segundo está bom.

## Tempos e custo medidos (L40S 48 GB, vertical 1080p, 30 quadros por segundo)
| O quê | Tempo |
|---|---|
| Instalação completa | 13 min (37 GB de modelo) |
| Ligar o programa | cerca de 2 min |
| Primeira versão gerada | cerca de 4 min 30 s |
| Cada versão de 4 s depois | cerca de 2 min 45 s |
| Cada versão de 5 s | cerca de 3 min 30 s |
Uso de memória da placa: até 43 GB (por isso 48 GB). Uma produção nossa: 21 vídeos de cena em 1 h 21 min, US$1,47.
**Conta para mostrar antes de ligar:** 15 min + 5,5 min × número de cenas (2 versões de 4 s). Ex.: 5 cenas ≈ 45 min de máquina; a US$0,79 a US$1,09 por hora, dá US$0,60 a US$0,80. Conte mais 15 min de folga para conversa e aprovações. Compare com o saldo e deixe folga de 30%.

## Máquina: o que já nos custou dinheiro
- Máquina sem rede em 5 min: apagar e criar outra. Acontece.
- Máquina lenta: instalação sem avançar por 10 min, ou baixando menos de 1 GB por minuto, = apagar e criar outra. Se já passou de 70% e segue avançando, espere: trocar sai mais caro.
- **Não pause para continuar depois.** Máquina pausada quase nunca religa, porque a placa vai para outra pessoa. Faça tudo de uma vez e apague.
- Nunca ligue antes de imagens e movimentos aprovados. É o erro que mais queima saldo.
- A RunPod reaproveita endereços: em cada máquina nova, use um arquivo de conhecidos novo.
- Não use `pkill -f` por SSH (derruba a própria conexão). Programas na máquina sempre com `nohup … &`.
- Colete o vídeo pelo nome da cena, nunca "o arquivo mais novo".
