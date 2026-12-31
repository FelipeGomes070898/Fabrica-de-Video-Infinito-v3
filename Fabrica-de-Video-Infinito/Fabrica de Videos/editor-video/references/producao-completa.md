# Produção completa a partir de um briefing (Fluxo B)

Use quando a pessoa NÃO traz gravação para cortar: traz uma ideia, um briefing ou um roteiro e quer o vídeo pronto
(explicativo, vídeo com avatar, vinheta, "vídeo que mostra como ele mesmo foi feito"). Gravação para cortar é o
Fluxo A (`references/corte.md` e o resto do SKILL.md). Os dois podem se juntar: um vídeo do Fluxo B pode usar um
trecho gravado como cena (`"fundo": "assets/trecho.mp4"`, ou `"avatar": "assets/eu_falando.mp4"`).

O motor é `helpers/producao.py` (manifesto + HyperFrames por cena + FFmpeg), com `narracao.py` (voz),
`avatar_heygen.py` (avatar), `conferir_roteiro.py` (fala x roteiro) e `inventario.py` (o que a máquina tem).

## 0. Briefing e inventário (antes de prometer)

1. Deduza do pedido; pergunte no máximo uma coisa que falte: objetivo, público, idioma, formato (9:16, 16:9, 4:5,
   1:1), duração, destino (Meta, YouTube...), materiais que a pessoa já tem (logo, prints, gravações, música), se
   quer avatar e se a voz é dela.
2. `uv run --directory '<SKILL>' python helpers/inventario.py` e conte, em linguagem simples, o que está pronto e o
   que falta com a alternativa. Exemplo: "Não há chave do ElevenLabs aqui: faço a narração de rascunho com a voz do
   computador para acertar o tempo; a voz final é a sua gravada ou a do ElevenLabs, quando você configurar."
   **Assinatura de um serviço não é acesso à API.** Nunca suponha chave; nunca peça para colar chave na conversa
   (ela vai no `.env` da skill, que a pessoa edita).

## 1. Roteiro e plano de cenas

- Roteiro: se a pessoa não trouxe, escreva com gancho claro nos 3 primeiros segundos, uma ideia por parágrafo,
  frases curtas para fala, e a chamada só se houver oferta real. Mostre o roteiro antes de gastar qualquer crédito.
- `uv run --directory '<SKILL>' python helpers/producao.py novo '<PROJ>' --roteiro roteiro.txt --formato 9:16`
  cria `<PROJ>/producao.json`: um parágrafo = uma cena. O modelo comentado está em `fichas/producao.json`.
- Para cada cena escreva o `visual` com propósito (`references/direcao-por-blocos.md`, "Que peça para cada tipo
  de fala"): número vira número, processo vira etapas, comparação vira antes/depois. Nada decorativo: se a cena não
  ajuda a entender, ela é só o avatar ou o texto-chave. Vídeo sobre IA ou sobre o próprio processo: **mostre a
  técnica no momento em que ela é falada** (fala "a legenda entra palavra por palavra" e a legenda faz isso; fala
  "recortei o fundo" e o texto passa atrás da pessoa).
- Peça pronta do catálogo (lettering, lista, contador, esquema, medidor...) cabe numa cena: escreva a cena como
  sub-composição em `cenas/<id>/` adaptando o kit 2D/3D (`references/animacao.md`), ou monte a cena no projeto do
  Fluxo A (`modelo-projeto`) quando ela precisar do motor completo.

## 2. Voz (a base de tempo)

```
uv run --directory '<SKILL>' python helpers/narracao.py '<PROJ>' --motor local          # rascunho, grátis
uv run --directory '<SKILL>' python helpers/narracao.py '<PROJ>' --motor elevenlabs --dry-run   # mostra o custo
uv run --directory '<SKILL>' python helpers/narracao.py '<PROJ>' --motor elevenlabs --confirmo-custo
uv run --directory '<SKILL>' python helpers/narracao.py '<PROJ>' --motor gravada        # "audio" em cada cena
uv run --directory '<SKILL>' python helpers/producao.py tempos '<PROJ>'
```

- ElevenLabs: endpoint `with-timestamps` (tempo por caractere → por palavra), `previous_text`/`next_text` com as
  cenas vizinhas para a entonação não recomeçar. Só com o `voice_id` de uma voz que a pessoa já tem e autorizou;
  não clone voz nova sem pedido explícito.
- Cada geração tem assinatura no `narracao/ledger.json`: rodar de novo não cobra de novo o que não mudou. Mudou o
  texto de uma cena: só ela é refeita (`--cenas c03`).
- O `tempos` mede a voz real e fixa cada cena em quadros inteiros (fps do manifesto). Nunca use tempo estimado.
- Confira cada narração: duração, pico, mudo (o helper avisa). Pronúncia de nomes: ouça; corrija escrevendo o nome
  como se fala no texto da cena (ou um dicionário de pronúncia na conta da pessoa).

## 3. Avatar (opcional)

```
uv run --directory '<SKILL>' python helpers/avatar_heygen.py '<PROJ>' --avatar-id <ID> --dry-run
uv run --directory '<SKILL>' python helpers/avatar_heygen.py '<PROJ>' --avatar-id <ID> --confirmo-custo
```

- O avatar fala o ÁUDIO da narração (mesma voz e mesmos tempos em todas as cenas). Recusa narração de rascunho.
- O `video_id` é gravado assim que o HeyGen responde; caiu a internet ou demorou: rode de novo e ele retoma a espera,
  sem pedir outro vídeo. Os pedidos levam `Idempotency-Key`.
- Sincronia labial: o helper confere a duração (vídeo x áudio). A boca em si só se confere assistindo: diga isso.
- Sem chave ou sem avatar: o vídeo sai com as cenas animadas e a narração, ou a pessoa grava falando (Fluxo A).

## 4. Amostra antes do todo

```
uv run --directory '<SKILL>' python helpers/producao.py montar '<PROJ>'
uv run --directory '<SKILL>' python helpers/producao.py amostra '<PROJ>' --cena c02
```

Escolha a cena mais representativa (texto animado + fundo + som). Confira a folha de quadros e, se der, abra o
`cenas/c02/index.html` no estúdio (`npx hyperframes@<versão> preview` dentro da pasta da cena). Só depois do padrão
aprovado (ou conferido, se a pessoa autorizou tudo) gere avatar e renderize o resto.

## 5. Render, junção e conferência

```
uv run --directory '<SKILL>' python helpers/producao.py render '<PROJ>' --qualidade delivery
uv run --directory '<SKILL>' python helpers/producao.py juntar '<PROJ>' --destino meta
uv run --directory '<SKILL>' python helpers/producao.py conferir '<PROJ>' --fala
uv run --directory '<SKILL>' python helpers/producao.py estado '<PROJ>'
```

- `render` só refaz a cena cujo HTML ou arquivos mudaram (assinatura). Uma cena alterada não refaz o vídeo todo.
- `juntar` corta cada cena no quadro exato, emenda, põe a trilha com duck (`mixar_trilha.py`) e acerta o volume do
  destino (`helpers/destinos.py`).
- `conferir` faz a revisão técnica em camadas (`references/revisao.md`, "Revisão em camadas"): arquivo, resolução,
  fps, duração contra o manifesto, faixa de áudio, quadro preto, volume, folha com o meio de cada cena e cada emenda,
  e com `--fala` a fala final contra o roteiro. Corrija só o que falhou (a cena), rode de novo; no máximo 3 voltas por
  problema e conte o que ficou.

## 6. O vídeo que explica a própria produção

É o Fluxo B com uma regra a mais: cada técnica citada aparece na tela no momento em que é falada, feita de verdade
neste projeto. Fala "cada palavra entra no tempo da voz" → o texto da cena faz isso. Fala "o avatar fala a minha
narração" → corte para o avatar. Não cite ferramenta, modelo, número de cenas ou "zero correções" que não sejam
deste projeto; o que não foi usado não entra no roteiro. Um registro honesto vale mais: o `producao.json`,
os ledgers e `renders/conferencia.json` dizem exatamente o que foi feito.

## Recursos que faltam (alternativas)

| falta | alternativa explícita |
|---|---|
| chave do ElevenLabs | voz local (rascunho, para tempo) → a pessoa grava (`--motor gravada`) |
| chave do HeyGen / avatar | cenas animadas sem avatar, ou a pessoa grava falando (Fluxo A) |
| Node / HyperFrames | motor antigo (`compose_final.py`, `references/estilos-prontos.md`) só para corte + legenda |
| música | sem trilha (diga), música da pessoa com direito de uso, ou `gen_music.py` com o ok do gasto |
| imagem de banco | `fetch_images.py` (Wikimedia sem chave; Pexels com chave), crédito em `assets/credits.json` |
