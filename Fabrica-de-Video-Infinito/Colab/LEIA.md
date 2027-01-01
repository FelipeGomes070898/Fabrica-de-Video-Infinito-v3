# Motor de vídeo no Google Colab

Notebook que instala e usa o motor de vídeo (OpenField + ComfyUI + LTX-2.5) no Colab, usando o `instalar.sh` da pasta `Agente de Placa de Video Alugada/programa`. Os arquivos originais não foram alterados: o notebook corrige o script na hora, dentro da máquina do Colab.

## Antes de começar
- **GPU de 48 GB ou mais.** O vídeo usa até 43 GB de memória da placa. T4 (16 GB) e A100 de 40 GB não servem. Em *Ambiente de execução → Alterar tipo de ambiente de execução*, escolha a maior GPU que o seu plano oferecer.
- **Hugging Face:** conta gratuita com a licença de `huggingface.co/Lightricks/LTX-2.5` aceita (botão "Agree and Access") e um token do tipo **Read**.
- **Segredo `HF_TOKEN`** no Colab (ícone da chave), com o acesso ao notebook ligado. Nunca cole o token em célula ou conversa.
- Uns 60 GB de disco livre (o modelo tem cerca de 37 GB).

## Como usar
1. No Colab: *Arquivo → Fazer upload de notebook* e envie `Fabrica-de-Video-Infinito-Colab.ipynb`.
2. Rode as células na ordem: 1 (GPU), 2 (token), 3 (scripts), 4 (instalar, 15 a 25 min, espere o `PRONTO`) 4b (corrige o `comfy-aimdo` e reinicia o ComfyUI, uma vez) e 4c (confere se o ComfyUI e o OpenField estão no ar).
3. Célula 5: envie a imagem. Célula 5b: renomeia para `cena1.png` (só se houver uma imagem).
4. Célula 6: gerar (o movimento em inglês). Célula 7: ver e baixar.
5. Célula 8 (opcional): abre o painel web do OpenField. Célula 9 (opcional): junta as cenas.

## O que a célula 4 corrige
O Python 3.13 do Colab não consegue criar ambientes virtuais (`ensurepip ... exit status 1`), e o instalador original para nesse ponto. A célula usa o Python do sistema (`/usr/bin/python3`) ou, se ele também falhar, o `uv`, e refaz o script a partir do original.

## Rodar a célula 4 de novo
A célula 4 pode ser repetida: ela para restos de tentativas anteriores e apaga `/workspace/.instalado` (com esse arquivo, o `instalar.sh` pula a instalação e só tenta ligar). O modelo já baixado é reaproveitado, e a reinstalação leva uns 5 a 8 minutos. Não interrompa a célula no meio: ela apaga o ambiente Python antes de recriá-lo.

## Correção da célula 4b
O ComfyUI v0.38.2 exige `comfy-aimdo==0.5.5`. Uma extensão pode trocar essa versão, e a geração falha com `No module named 'comfy_aimdo.model_mmap'`. A célula 4b reinstala a versão certa e reinicia o ComfyUI.

## Limites
- Só o modelo LTX-2.5 é baixado. Apps do painel que dependem de outros modelos (imagem, upscale, 3D) não funcionam sem os pesos deles.
- O disco do Colab é apagado quando a sessão acaba: o modelo baixa de novo numa sessão nova.
