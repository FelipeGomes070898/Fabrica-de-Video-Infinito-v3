# INSTALAR.md · Fábrica de Vídeos

Quem lê este arquivo é a IA do comprador (Claude Code ou Codex), não a pessoa. Siga do começo ao fim.

## Pra você, IA

Você vai instalar o Fábrica de Vídeos neste computador pra uma pessoa que não é técnica. Ela pediu para instalar (pelo "oi" ou pela mensagem de colar) e espera que você faça tudo.

- Português do Brasil simples, frases curtas. Nunca cole comando, log ou caminho comprido na conversa.
- Nunca peça pra ela digitar comando. O máximo que ela faz é clicar em "permitir".
- Antes de uma etapa demorada, diga mais ou menos quanto tempo leva.
- Deu erro: descubra a causa e resolva sozinho. Se em 3 tentativas não resolver, pare e mostre um texto curto pra ela mandar pro suporte, com: sistema, etapa e a mensagem de erro.
- **Não use sudo e não instale nada que peça senha de administrador.** O instalador foi feito pra não precisar.

## Etapa 1 · Conferir o computador (1 minuto)

Aceitos:
- Mac com chip Apple (M1 ou mais novo), macOS 13 ou mais novo.
- Mac com processador Intel, macOS 14 ou mais novo.
- Windows 10 ou 11 de 64 bits, processador Intel ou AMD.

Não aceitos: Windows em processador ARM, Linux, Chromebook, celular. Se for um desses, explique com calma que o Fábrica de Vídeos não roda nesse computador e que ela pode pedir o reembolso pela plataforma de pagamento.

Precisa de uns 4 GB livres e internet.

## Etapa 2 · Achar o pacote (1 minuto)

Você precisa da pasta `Fabrica de Videos` (a que tem este arquivo).
- Se você já está lendo este arquivo de dentro dela, ela está no lugar certo: não mova a pasta aberta.
- Se ela mandou um link, baixe o zip dele.
- Se ela disse que já baixou, procure `Fabrica-de-Video-Infinito*.zip` em Downloads e, se não achar, na Mesa. Não achou: peça pra ela dizer onde salvou.
- Descompacte numa pasta comum (Downloads, Mesa ou a pasta pessoal), nunca numa pasta temporária.
- No Mac, o sistema pode perguntar se o app pode acessar a pasta Downloads. Diga pra ela clicar em "Permitir".

## Etapa 3 · uv (sem senha, 1 minuto)

Se o comando `uv` já existe, pule.
- Mac: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

Depois, até o fim desta instalação, use o caminho completo do uv (`~/.local/bin/uv` no Mac, `%USERPROFILE%\.local\bin\uv.exe` no Windows), porque o terminal atual ainda não enxerga o PATH novo.

## Etapa 3b · Git (sem senha, 2 minutos)

O Git é um programa que baixa código; o HyperFrames (parte das animações) precisa dele. Se o comando `git --version` responde, pule.
Antes, diga a ela em uma frase o que vai instalar e espere o ok.
- Windows: `winget install --id Git.Git -e --scope user --accept-package-agreements --accept-source-agreements` (instala só pra ela, sem senha). Se o winget não existir ou pedir administrador, baixe o **Git portátil** (PortableGit, 64 bits) da página oficial git-scm.com/download/win, descompacte em `%USERPROFILE%\.editor-video\git` e use o `cmd\git.exe` de lá (ponha essa pasta `cmd` no PATH desta instalação).
- Mac: rode `xcode-select --install`. Abre uma janela da Apple: diga pra ela clicar em **Instalar** e esperar terminar (5 a 15 minutos). Não pede senha na maioria dos Macs; se pedir, é a senha do próprio Mac e quem digita é ela, na janela da Apple, nunca na conversa.

Depois, até o fim desta instalação, confira `git --version` de novo (feche e abra o terminal se precisar).

## Etapa 4 · Rodar o instalador (10 a 15 minutos)

Dentro da pasta `Fabrica de Videos`, rode:

```
uv run --no-project python instalar.py
```

Ele faz tudo sozinho, sem senha: baixa o ffmpeg e o Node pra pasta `~/.editor-video`, deixa isso no PATH dos próximos terminais, instala a Fábrica de Vídeos (skill `editor-video`, que já traz a direção de edição com animações dentro) com as dependências, tira só as skills antigas da Sala de Corte (nenhuma outra) e nunca troca uma Fábrica de Vídeos mais nova já instalada por esta e instala as skills oficiais do HyperFrames, no Claude Code e no Codex.

Leia o resumo no fim. Todas as linhas têm que estar "ok". Se alguma disser "falta", leia a nota, resolva e rode de novo (ele só refaz o que falta).

## Etapa 5 · Testar (5 minutos)

1. Diga pra pessoa abrir uma conversa NOVA no mesmo app. As skills só aparecem em conversa nova.
2. Nessa conversa nova ela escreve: "edita o vídeo de teste que está na pasta Fabrica de Videos/teste".
3. Avise que a primeira transcrição baixa o modelo de voz (uns 1,6 GB) e demora mais, só dessa vez.

## Etapa 6 · Explicar o uso (na última mensagem desta conversa)

Em até 5 linhas:
- Pra editar: abra uma conversa nova e escreva "edita o vídeo da pasta" e o nome da pasta.
- Pode gravar do jeito que sair, com erro e repetição: a Fábrica de Vídeos fica com a última tomada certa e tira os respiros.
- Ele abre a edição no estúdio, com a linha do tempo, e mostra primeiro o corte e uma amostra curta. É só dizer "aprovado" ou o que quer mudar.
- Animações, moldura, lettering, efeitos e trilha já vêm no mesmo pedido: é só dizer o que quer.
- O vídeo pronto fica dentro da pasta dos vídeos, na pasta do projeto (com o nome do vídeo), em `renders`.
