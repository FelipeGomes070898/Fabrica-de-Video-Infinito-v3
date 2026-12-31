# O que a skill faz de verdade (estado em 15/11/2026)

Três níveis. Escrever uma instrução não é implementar: só o que está em **testado** foi rodado nesta máquina.
Confira o computador da pessoa com `helpers/inventario.py` antes de prometer.

## Testado (rodado de ponta a ponta)

| capacidade | onde |
|---|---|
| Transcrição por palavra local, corte pela onda, respiros, verificação do corte | `transcribe.py`, `corte_por_onda.py`, `conferir_corte.py`, `references/corte.md` |
| Montagem HyperFrames do Fluxo A (blocos, peças, lettering, kit 2D/3D, câmera viva, sons) | `modelo-projeto/`, `references/animacao*.md` |
| Rosto: onde evitar texto, enquadramento por trecho e acompanhando dentro da tomada | `face_layout.py`, `rastrear_rosto.py` |
| Recorte da pessoa (texto atrás, tela verde), com estabilidade entre quadros | `matte.py`, `tela_verde.py`, `ferramentas/pessoa_recortada.py` |
| Rastreamento de mão (objeto preso na mão) com perda de rastreio segurando a última posição | `ferramentas/rastrear_maos.py` (Python 3.12 + mediapipe 0.10.21) |
| Trilha com duck medido contra a voz; efeitos casados com o movimento | `mixar_trilha.py`, `plano_sfx.py` |
| Portão de qualidade com preset por destino (`--destino`) | `portao.py`, `destinos.py` |
| Fluxo B: manifesto, voz local de rascunho, tempos pela voz real em quadros, montagem por cena, render só do que mudou, junção, trilha, volume do destino, conferência com folha e fala x roteiro | `producao.py`, `narracao.py --motor local`, `conferir_roteiro.py` (teste sintético de 2 cenas, 15/11/2026) |
| Inventário de recursos com alternativas | `inventario.py` |

## Implementado, depende de configuração (não validado de ponta a ponta aqui)

| capacidade | depende de | o que foi testado sem gastar |
|---|---|---|
| Narração com voz autorizada (ElevenLabs `with-timestamps`, continuidade entre cenas, ledger anti-cobrança dupla) | `ELEVENLABS_API_KEY` + `voice_id` da pessoa | mensagem de chave ausente, `--dry-run`, trava `--confirmo-custo` |
| Avatar (HeyGen API v3: upload do áudio, vídeo, espera, download; `Idempotency-Key`; retomada pelo `video_id`) | `HEYGEN_API_KEY` + `avatar_id` existente | recusa sem narração, `--dry-run` |
| Trilha e efeitos gerados | `ELEVENLABS_API_KEY` | `gen_music.py`, `gen_sfx.py` (já existiam) |
| Imagens de banco com licença e cache | Wikimedia (sem chave) ou `PEXELS_API_KEY` | `fetch_images.py` (já existia); créditos em `assets/credits.json` |
| Imagem gerada por IA | `OPENROUTER_API_KEY` | `gen_image.py` (já existia) |
| OCR que LÊ palavras (destaques e zoom no print, dado pessoal) | Apple Vision no Mac ou Tesseract instalado | no Windows sem Tesseract só o modo heurístico (acha manchas de texto) |

## Só orientação (sem implementação: não prometa)

- **Rastreamento planar e reconstrução de câmera** (texto preso no chão, numa parede ou num celular que se move). O
  que existe é rastreio de rosto e de mão (ponto). Para "texto no chão": texto fixo na tela, texto atrás da pessoa
  (recorte) ou cena 3D desenhada. Diga a diferença à pessoa.
- **Vídeo de banco (Pexels Videos)**: só imagens têm helper. Vídeo de banco entra se a pessoa mandar o arquivo.
- **Remotion**: não é usado. A skill já tem HyperFrames (HTML + GSAP + Three.js, render determinístico por quadro) e
  FFmpeg; trocar de motor não traria nada que falte hoje. Só considere se a pessoa exigir React.
- **Revisão de movimento automática**: a folha de quadros e as medidas não veem tremida, transição ou boca fora de
  sincronia. Diga "conferi os quadros e as medidas", nunca "assisti ao vídeo", a menos que a pessoa assista.

## Escolha da tecnologia (a menor que resolve)

1. Corte, legenda e trilha: FFmpeg + helpers (Fluxo A, `modelo-projeto` só com `build.py corte`).
2. Motion, lettering, cenas 2D: HyperFrames + GSAP (já instalados, versão fixa no `package.json`).
3. Volume, câmera, luz: o kit 3D (Three.js dentro do HyperFrames, `references/3d.md`) só quando a cena pede volume.
4. Produção a partir do roteiro: `producao.py` (HyperFrames por cena + FFmpeg na junção).
Regras que valem para todos: animação pelo tempo da timeline (nunca relógio real), fonte e GSAP locais carregados
antes da captura, sem escala animada (render muda entre máquinas), keyframes com easing.
