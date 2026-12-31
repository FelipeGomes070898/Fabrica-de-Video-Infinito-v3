"""Produção de um vídeo completo a partir de um roteiro (Fluxo B): manifesto de cenas, tempo pela voz real, montagem
HyperFrames por cena, render só do que mudou, junção, trilha e conferência.

O manifesto é <PROJ>/producao.json (modelo comentado em fichas/producao.json). Base de tempo: QUADROS no fps do
manifesto (30). A duração de cada cena é a voz medida, arredondada para cima em quadros inteiros, mais o respiro da
cena; o começo de cada cena é a soma dos quadros das anteriores. Como tudo é inteiro, não há deriva acumulada.

Subcomandos (rodar na ordem; cada um retoma de onde parou):
    novo <PROJ> --roteiro roteiro.txt [--titulo T] [--formato 9:16|16:9|4:5|1:1] [--idioma pt-BR]
         um parágrafo do roteiro (separado por linha em branco) = uma cena
    estado <PROJ>              o que está pronto, o que falta e o que ficou desatualizado
    tempos <PROJ>              ajusta as cenas à duração real da narração (narracao.py antes)
    montar <PROJ> [--cenas c01,c02]
         escreve cenas/<id>/index.html (sub-projeto HyperFrames de cada cena) a partir do manifesto
    render <PROJ> [--cenas ...] [--qualidade draft|looks|delivery] [--forcar]
         renderiza só as cenas cujo conteúdo mudou (assinatura do HTML + arquivos usados)
    amostra <PROJ> --cena c02 [--qualidade draft]
         renderiza uma cena só, para aprovar o padrão antes de gastar no resto
    juntar <PROJ> [--destino meta]
         emenda as cenas na ordem, põe a trilha (se houver) com duck e acerta o volume do destino
    conferir <PROJ> [--destino meta] [--fala]
         verificação técnica + folha de quadros (meio de cada cena e cada emenda); --fala transcreve o final e
         compara com o roteiro (conferir_roteiro.py)

Nada aqui chama serviço pago: narração e avatar são narracao.py e avatar_heygen.py, com o ok da pessoa.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
MODELO = SKILL / "modelo-projeto"
FORMATOS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "4:5": (1080, 1350), "1:1": (1080, 1080)}
GSAP_URL = "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"
QUALIDADES = ["draft", "looks", "delivery", "standard", "high"]   # as do `hyperframes render --quality`
ESTADOS_NARRACAO = ("pendente", "rascunho", "pronta", "problema")


class Erro(Exception):
    pass


def utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


# ------------------------------------------------------------------ manifesto
def carregar(proj: Path) -> dict:
    p = Path(proj) / "producao.json"
    if not p.exists():
        raise Erro(f"não achei {p}. Comece com: producao.py novo <PROJ> --roteiro roteiro.txt")
    man = json.loads(p.read_text(encoding="utf-8"))
    validar(man)
    return man


def salvar(proj: Path, man: dict) -> None:
    p = Path(proj) / "producao.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)                       # grava inteiro ou nada: retomada segura


def validar(man: dict) -> None:
    if man.get("formato") not in FORMATOS:
        raise Erro(f"formato {man.get('formato')!r}: use {', '.join(FORMATOS)}")
    ids = [c.get("id") for c in man.get("cenas", [])]
    if not ids or any(not i for i in ids) or len(set(ids)) != len(ids):
        raise Erro("cada cena precisa de um \"id\" único")
    for c in man["cenas"]:
        if not re.fullmatch(r"[a-z0-9_-]+", c["id"]):
            raise Erro(f"id {c['id']!r}: só minúsculas, números, - e _")


def selecionar(man: dict, cenas: str | None) -> list[dict]:
    if not cenas:
        return list(man["cenas"])
    quero = [x.strip() for x in cenas.split(",") if x.strip()]
    ids = {c["id"]: c for c in man["cenas"]}
    falta = [q for q in quero if q not in ids]
    if falta:
        raise Erro(f"cena(s) inexistente(s): {', '.join(falta)}")
    return [ids[q] for q in quero]


def duracao(arq: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(arq)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise Erro(f"não consegui ler a duração de {arq}")


def sem_acento(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(ch) != "Mn")


def tempo_da_palavra(cena: dict, alvo, padrao: float = 0.0, depois: float = 0.0) -> float:
    """número = segundos da cena; texto = começo da palavra falada (medida), a partir de 'depois'"""
    if isinstance(alvo, (int, float)):
        return float(alvo)
    if not alvo:
        return padrao
    a = sem_acento(str(alvo)).strip("*.,!?;: ")
    for w in cena.get("palavras") or []:
        if w["t"] >= depois - 1e-6 and sem_acento(w["texto"]).strip(".,!?;:\"'()").startswith(a):
            return float(w["t"])
    return padrao


# ------------------------------------------------------------------ novo
def cmd_novo(a) -> int:
    proj = Path(a.proj)
    if (proj / "producao.json").exists():
        raise Erro(f"{proj} já tem producao.json: use estado/tempos/montar (nada foi sobrescrito)")
    roteiro = Path(a.roteiro).read_text(encoding="utf-8")
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", roteiro) if p.strip()]
    if not paras:
        raise Erro("roteiro vazio")
    proj.mkdir(parents=True, exist_ok=True)
    (proj / "assets").mkdir(exist_ok=True)
    (proj / "roteiro.txt").write_text(roteiro, encoding="utf-8")
    try:                                   # GSAP local: render sem internet e sem depender do CDN na captura
        import requests
        r = requests.get(GSAP_URL, timeout=30)
        if r.ok and b"gsap" in r.content[:2000].lower():
            (proj / "assets" / "gsap.min.js").write_bytes(r.content)
    except Exception:
        print("aviso: não baixei o GSAP; as cenas usam o CDN (precisa de internet no render)")
    man = {
        "versao": 1, "titulo": a.titulo or proj.name, "formato": a.formato, "fps": 30, "idioma": a.idioma,
        "objetivo": "", "publico": "", "destino": "meta",
        "voz": {"motor": "local", "voice_id": None, "model_id": "eleven_multilingual_v2"},
        "avatar": {"usar": False, "avatar_id": None},
        "trilha": {"arquivo": None, "abaixo_da_voz": 22},
        "estilo": {"fundo": "#0c0d13", "tinta": "#f5f5f7", "destaque": "#ff7a1a", "fonte": "Montserrat"},
        "legenda": {"ligada": True, "max_palavras": 3},
        "cenas": [{"id": f"c{i:02d}", "narracao": t, "respiro": 0.3,
                   "visual": {"fundo": None, "avatar": None, "texto": []}, "sfx": [],
                   "estado": {"narracao": "pendente"}} for i, t in enumerate(paras, 1)],
    }
    salvar(proj, man)
    print(f"ok: {len(paras)} cena(s) em {proj / 'producao.json'}")
    print("próximo: escreva o visual de cada cena (texto, fundo, avatar, sfx), depois narracao.py e producao.py tempos")
    return 0


# ------------------------------------------------------------------ tempos
def cmd_tempos(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    fps = int(man.get("fps", 30))
    q = 0
    faltam = []
    for c in man["cenas"]:
        if c.get("audio") and (proj / c["audio"]).exists():
            voz = duracao(proj / c["audio"])
        elif c.get("duracao"):
            voz = float(c["duracao"])          # cena sem fala (vinheta): duração escrita
        else:
            faltam.append(c["id"])
            continue
        n = math.ceil((voz + float(c.get("respiro", 0.3))) * fps)
        c["voz_s"] = round(voz, 3)
        c["inicio_q"], c["quadros"] = q, n
        q += n
    man["total_quadros"] = q
    salvar(proj, man)
    if faltam:
        print(f"faltam narração ou duração em: {', '.join(faltam)} (narracao.py ou \"duracao\" na cena)")
        return 2
    print(f"ok: {len(man['cenas'])} cenas · {q} quadros · {q / fps:.2f} s a {fps} fps")
    for c in man["cenas"]:
        print(f"  {c['id']}  {c['inicio_q'] / fps:7.2f} s  +{c['quadros'] / fps:5.2f} s  voz {c['voz_s']:.2f} s")
    return 0


# ------------------------------------------------------------------ montar
def _rico(texto: str, destaque: str) -> list[tuple[str, bool]]:
    """'A *música* toca' -> [('A', False), ('música', True), ('toca', False)]"""
    out, dentro = [], False
    for parte in re.split(r"(\*)", texto):
        if parte == "*":
            dentro = not dentro
            continue
        for w in parte.split():
            out.append((w, dentro))
    return out


def _midia(src: str) -> str:
    ext = Path(src).suffix.lower()
    return "video" if ext in (".mp4", ".mov", ".webm", ".m4v") else "imagem"


def montar_cena(proj: Path, man: dict, c: dict) -> Path:
    if "quadros" not in c:
        raise Erro(f"{c['id']}: sem tempo. Rode narracao.py e producao.py tempos antes de montar")
    W, H = FORMATOS[man["formato"]]
    fps = int(man.get("fps", 30))
    D = round(c["quadros"] / fps, 4)
    est = {**{"fundo": "#0c0d13", "tinta": "#f5f5f7", "destaque": "#ff7a1a"}, **(man.get("estilo") or {})}
    vis = c.get("visual") or {}
    pasta = proj / "cenas" / c["id"]
    (pasta / "assets").mkdir(parents=True, exist_ok=True)
    usados: list[str] = []

    def usar(rel: str) -> str:
        src = proj / rel
        if not src.exists():
            raise Erro(f"{c['id']}: arquivo não encontrado: {rel}")
        dst = pasta / "assets" / Path(rel).name
        if not dst.exists() or dst.stat().st_size != src.stat().st_size or dst.stat().st_mtime < src.stat().st_mtime:
            if dst.exists():
                dst.unlink()
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        usados.append(rel)
        return "assets/" + dst.name

    # fontes e GSAP locais (render sem internet e determinístico)
    fonte = usar_fixo(pasta, MODELO / "assets" / "fontes" / "Montserrat.ttf")
    gsap = GSAP_URL
    g = proj / "assets" / "gsap.min.js"
    if g.exists():
        gsap = usar("assets/gsap.min.js")
    css, corpo, js, aud = [], [], [], []
    trk = 0
    fundo = vis.get("fundo") or est["fundo"]
    if isinstance(fundo, str) and fundo.startswith("#"):
        corpo.append(f'<div id="fundo" style="position:absolute;inset:0;background:{fundo}"></div>')
        corpo.append('<div id="brilho"></div>')
        css.append(f"#brilho{{position:absolute;left:-20%;top:-10%;width:140%;height:70%;opacity:.0;"
                   f"background:radial-gradient(ellipse at center,{est['destaque']}55,transparent 60%)}}")
        js.append("tl.fromTo('#brilho',{opacity:0,y:-60},{opacity:1,y:0,duration:1.2,ease:'power2.out'},0);")
    elif fundo:
        rel = usar(fundo)
        if _midia(fundo) == "video":
            ini = float(vis.get("fundo_inicio", 0))
            corpo.append(f'<video id="fundo" src="{rel}" muted playsinline data-start="0" data-duration="{D}" '
                         f'data-media-start="{ini}" data-track-index="{trk}" '
                         f'style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover"></video>')
            trk += 1
        else:
            # Ken Burns sem escala (escala dá render diferente entre máquinas): imagem 12% maior, só desliza
            corpo.append(f'<img id="fundo" src="{rel}" alt="" style="position:absolute;left:-6%;top:-6%;width:112%;'
                         f'height:112%;object-fit:cover"/>')
            if vis.get("movimento", "lento"):
                js.append(f"tl.fromTo('#fundo',{{x:-{W*0.04:.0f},y:{H*0.02:.0f}}},{{x:{W*0.04:.0f},y:-{H*0.02:.0f},"
                          f"duration:{D},ease:'none'}},0);")
        if vis.get("escurecer", 0.35):
            corpo.append(f'<div style="position:absolute;inset:0;background:rgba(0,0,0,{float(vis.get("escurecer", 0.35))})"></div>')
    if vis.get("avatar") is True:
        print(f"  aviso: {c['id']}: avatar pedido mas ainda não gerado (avatar_heygen.py); a cena sai sem avatar")
    elif vis.get("avatar"):
        rel = usar(vis["avatar"])
        pos = vis.get("avatar_posicao", "inteiro")
        box = {"inteiro": "left:0;top:0;width:100%;height:100%",
               "direita": "right:4%;bottom:0;width:52%;height:62%",
               "esquerda": "left:4%;bottom:0;width:52%;height:62%",
               "baixo": "left:15%;bottom:0;width:70%;height:55%"}.get(pos, "left:0;top:0;width:100%;height:100%")
        corpo.append(f'<video id="avatar" src="{rel}" muted playsinline data-start="0" data-duration="{D}" '
                     f'data-media-start="{float(vis.get("avatar_inicio", 0))}" data-track-index="{trk}" '
                     f'style="position:absolute;{box};object-fit:cover;border-radius:{0 if pos == "inteiro" else 28}px"></video>')
        trk += 1
    # textos animados: cada palavra entra no tempo em que é dita (ou logo depois da anterior)
    zona_y = {"topo": 0.12, "meio": 0.38, "baixo": 0.60}
    for k, t in enumerate(vis.get("texto") or []):
        tid = f"t{k}"
        palavras = _rico(t["texto"], est["destaque"])
        tam = int(t.get("tamanho") or (W * (0.085 if t.get("estilo", "titulo") == "titulo" else 0.05)))
        y = zona_y.get(t.get("lugar", "topo"), 0.12)
        spans = []
        for j, (w, d) in enumerate(palavras):
            cor = est["destaque"] if d else est["tinta"]
            spans.append(f'<span id="{tid}w{j}" style="display:inline-block;opacity:0;margin:0 {tam*0.12:.0f}px;color:{cor}">'
                         f'{html.escape(w)}</span>')
        corpo.append(f'<div id="{tid}" class="txt" style="top:{H*y:.0f}px;font-size:{tam}px">{"".join(spans)}</div>')
        t0 = max(0.0, tempo_da_palavra(c, t.get("em"), 0.15) - 0.08)
        ultimo = t0
        for j, (w, _) in enumerate(palavras):
            tj = tempo_da_palavra(c, w, ultimo + 0.12, depois=t0) if t.get("palavra_a_palavra", True) else t0 + j * 0.06
            tj = max(ultimo, min(tj - 0.05, D - 0.6))
            ultimo = tj + 0.04
            js.append(f"tl.fromTo('#{tid}w{j}',{{opacity:0,y:{tam*0.45:.0f}}},{{opacity:1,y:0,duration:0.35,"
                      f"ease:'back.out(1.8)'}},{tj:.3f});")
        sai = tempo_da_palavra(c, t.get("sai"), D - 0.3) if t.get("sai") is not None else D - 0.3
        js.append(f"tl.to('#{tid}',{{opacity:0,y:-{tam*0.3:.0f},duration:0.25,ease:'power2.in'}},{max(ultimo + 0.4, sai):.3f});")
    # legenda: até N palavras por vez, sempre na palavra medida
    if (man.get("legenda") or {}).get("ligada", True) and c.get("palavras") and vis.get("legenda", True):
        mx = int((man.get("legenda") or {}).get("max_palavras", 3))
        ws = c["palavras"]
        grupos = [ws[i:i + mx] for i in range(0, len(ws), mx)]
        for gi, gr in enumerate(grupos):
            a0 = gr[0]["t"]
            a1 = grupos[gi + 1][0]["t"] if gi + 1 < len(grupos) else min(D, gr[-1]["fim"] + 0.4)
            txt = html.escape(" ".join(w["texto"] for w in gr))
            corpo.append(f'<div id="cap{gi}" class="cap">{txt}</div>')
            js.append(f"tl.set('#cap{gi}',{{opacity:1}},{a0:.3f});tl.set('#cap{gi}',{{opacity:0}},{a1:.3f});")
    # áudio: narração + efeitos
    if c.get("audio"):
        rel = usar(c["audio"])
        aud.append(f'<audio id="voz" src="{rel}" data-start="0" data-duration="{min(D, c.get("voz_s", D)):.3f}" '
                   f'data-track-index="80"></audio>')
    for k, s in enumerate(c.get("sfx") or []):
        rel = usar(s["arquivo"])
        t = max(0.0, tempo_da_palavra(c, s.get("em"), 0.0) - float(s.get("antecipa", 0.0)))
        dur = min(duracao(proj / s["arquivo"]), max(0.1, D - t))
        aud.append(f'<audio id="sfx{k}" src="{rel}" data-start="{t:.3f}" data-duration="{dur:.3f}" '
                   f'data-volume="{float(s.get("volume", 0.6)):.3f}" data-track-index="{81 + k}"></audio>')
    pagina = f"""<!doctype html>
<html><head><meta charset="utf-8"/>
<style>
@font-face{{font-family:Montserrat;src:url("{fonte}") format("truetype");font-weight:100 900;font-display:block}}
html,body{{margin:0;background:#000}}
#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;font-family:Montserrat;background:{est['fundo']}}}
.txt{{position:absolute;left:{W*0.08:.0f}px;right:{W*0.08:.0f}px;text-align:center;font-weight:900;line-height:1.08;
  text-transform:uppercase;text-shadow:0 6px 24px rgba(0,0,0,.55)}}
.cap{{position:absolute;left:{W*0.1:.0f}px;right:{W*0.1:.0f}px;top:{H*0.78:.0f}px;text-align:center;font-weight:800;
  font-size:{W*0.048:.0f}px;color:{est['tinta']};opacity:0;text-shadow:0 3px 12px rgba(0,0,0,.8)}}
{chr(10).join(css)}
</style></head><body>
<script src="{gsap}"></script>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="{W}" data-height="{H}" data-fps="{fps}">
{chr(10).join(corpo)}
{chr(10).join(aud)}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines["main"] = tl;
</script>
</body></html>
"""
    (pasta / "index.html").write_text(pagina, encoding="utf-8")
    for nome in ("hyperframes.json", "package.json"):
        if (MODELO / nome).exists():
            shutil.copy2(MODELO / nome, pasta / nome)
    c.setdefault("estado", {})["montada"] = assinatura_cena(pasta)
    c["estado"]["usados"] = sorted(set(usados))
    return pasta


def usar_fixo(pasta: Path, src: Path) -> str:
    dst = pasta / "assets" / src.name
    if not dst.exists():
        shutil.copy2(src, dst)
    return "assets/" + src.name


def assinatura_cena(pasta: Path) -> str:
    h = hashlib.sha256()
    for p in sorted([pasta / "index.html", *(pasta / "assets").glob("*")]):
        h.update(p.name.encode())
        if p.name == "index.html":
            h.update(p.read_bytes())
        else:
            st = p.stat()
            h.update(f"{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:16]


def cmd_montar(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    for c in selecionar(man, a.cenas):
        pasta = montar_cena(proj, man, c)
        print(f"  {c['id']}: {pasta.relative_to(proj).as_posix()}/index.html")
    salvar(proj, man)
    return 0


# ------------------------------------------------------------------ render
def achar_npx() -> str | None:
    base = Path.home() / ".editor-video"
    nomes = ("npx.cmd", "npx.exe", "npx") if os.name == "nt" else ("npx",)
    for pasta in (base / "node" / "bin", base / "node", base / "bin"):
        for n in nomes:
            if (pasta / n).is_file():
                return str(pasta / n)
    return shutil.which("npx")


def versao_hf() -> str:
    m = re.search(r"hyperframes@([0-9.]+)", (MODELO / "package.json").read_text(encoding="utf-8"))
    return m.group(1) if m else "0.8.79"


def render_cena(proj: Path, c: dict, qualidade: str, forcar: bool) -> tuple[Path, bool]:
    pasta = proj / "cenas" / c["id"]
    if not (pasta / "index.html").exists():
        raise Erro(f"{c['id']}: não montada (producao.py montar)")
    sig = assinatura_cena(pasta)
    saida = proj / "renders" / "cenas" / f"{c['id']}.mp4"
    est = c.setdefault("estado", {})
    if not forcar and saida.exists() and est.get("render_sig") == sig and est.get("render_qualidade") == qualidade:
        return saida, False
    npx = achar_npx()
    if not npx:
        raise Erro("não achei o Node (npx): sem ele não há render HyperFrames. Rode o instalador da skill")
    saida.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PATH=str(Path(npx).parent) + os.pathsep + os.environ.get("PATH", ""))
    r = subprocess.run([npx, "--yes", f"hyperframes@{versao_hf()}", "render", "--quality", qualidade,
                        "--output", str(saida.resolve())], cwd=pasta, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=3600)
    if r.returncode != 0 or not saida.exists():
        raise Erro(f"{c['id']}: o render falhou:\n" + (r.stdout + r.stderr)[-1200:])
    est.update(render_sig=sig, render_qualidade=qualidade)
    return saida, True


def cmd_render(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    feitas = 0
    for c in selecionar(man, a.cenas):
        saida, novo = render_cena(proj, c, a.qualidade, a.forcar)
        salvar(proj, man)                     # a cada cena: retomada sem perder o que já saiu
        print(f"  {c['id']}: {'renderizada' if novo else 'sem mudança, reaproveitada'} · {saida.name}")
        feitas += novo
    print(f"ok: {feitas} cena(s) renderizada(s) agora")
    return 0


def cmd_amostra(a) -> int:
    a.cenas, a.forcar = a.cena, False
    return cmd_render(a)


# ------------------------------------------------------------------ juntar
def cmd_juntar(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    import destinos
    alvo = destinos.alvo(a.destino or man.get("destino"))
    arqs = []
    for c in man["cenas"]:
        p = proj / "renders" / "cenas" / f"{c['id']}.mp4"
        if not p.exists():
            raise Erro(f"{c['id']}: sem render (producao.py render)")
        if c.get("estado", {}).get("render_sig") != assinatura_cena(proj / "cenas" / c["id"]):
            raise Erro(f"{c['id']}: o render está desatualizado (a cena mudou depois). Rode producao.py render")
        arqs.append(p)
    fps = int(man.get("fps", 30))
    sem = proj / "renders" / "final_sem_trilha.mp4"
    ent = []
    for p in arqs:
        ent += ["-i", str(p)]
    n = len(arqs)
    filtro = "".join(f"[{i}:v][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *ent, "-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
                        "-r", str(fps), "-frames:v", str(int(man["total_quadros"])), "-t", f"{man['total_quadros'] / fps:.4f}",
                        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(sem)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Erro("a junção falhou: " + r.stderr[-500:])
    final = proj / "renders" / "final.mp4"
    tr = (man.get("trilha") or {})
    if tr.get("arquivo"):
        r = subprocess.run([sys.executable, str(HERE / "mixar_trilha.py"), "--video", str(sem), "--trilha", str(proj / tr["arquivo"]),
                            "--abaixo-da-voz", str(tr.get("abaixo_da_voz", 22)), "--fade-fim", "1.5", "--saida", str(final)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise Erro("a trilha falhou: " + (r.stdout + r.stderr)[-500:])
        print((r.stdout or "").strip().splitlines()[-1] if r.stdout else "trilha ok")
    else:
        shutil.copy2(sem, final)
    import portao
    portao.ALVO_LUFS = alvo["lufs"]
    vol = portao.volume(final)
    if abs(vol["lufs"] - alvo["lufs"]) > alvo["margem"] or vol["pico_db"] > alvo["pico"]:
        antes = portao.ajustar_volume(final)
        if antes.exists() and antes != final:
            antes.unlink()                      # o original sem ajuste já está em final_sem_trilha.mp4
        vol = portao.volume(final)
    print(f"ok: {final} · {duracao(final):.2f} s · {vol['lufs']:.1f} LUFS (alvo {alvo['nome']}: {alvo['lufs']:g})"
          + ("" if tr.get("arquivo") else " · sem trilha"))
    return 0


# ------------------------------------------------------------------ conferir
def cmd_conferir(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    import destinos
    import portao
    alvo = destinos.alvo(a.destino or man.get("destino"))
    final = proj / "renders" / (a.arquivo or "final.mp4")
    if not final.exists():
        raise Erro(f"não achei {final} (producao.py juntar)")
    W, H = FORMATOS[man["formato"]]
    fps = int(man.get("fps", 30))
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(final)],
                                   capture_output=True, text=True).stdout or "{}")
    vs = [s for s in pr.get("streams", []) if s.get("codec_type") == "video"]
    as_ = [s for s in pr.get("streams", []) if s.get("codec_type") == "audio"]
    prob, ok = [], []
    if not vs:
        prob.append("o arquivo não tem imagem decodificável")
    else:
        v = vs[0]
        if (int(v["width"]), int(v["height"])) != (W, H):
            prob.append(f"resolução {v['width']}x{v['height']} (esperado {W}x{H})")
        else:
            ok.append(f"resolução {W}x{H}")
        num, den = (v.get("avg_frame_rate") or "0/1").split("/")
        f = float(num) / float(den or 1)
        (ok if abs(f - fps) < 0.05 else prob).append(f"fps {f:.2f}" + ("" if abs(f - fps) < 0.05 else f" (esperado {fps})"))
    if not as_:
        prob.append("sem faixa de áudio")
    else:
        ok.append("áudio presente")
    dur = float(pr.get("format", {}).get("duration", 0))
    esperado = man.get("total_quadros", 0) / fps
    (ok if abs(dur - esperado) <= 1.5 / fps else prob).append(
        f"duração {dur:.3f} s" + ("" if abs(dur - esperado) <= 1.5 / fps else f" (manifesto: {esperado:.3f} s)"))
    pretos = portao.quadros_pretos(final, dur)
    if pretos:
        prob.append("quadro preto: " + ", ".join(f"{x:.2f}-{y:.2f} s" for x, y in pretos))
    if as_:
        vol = portao.volume(final)
        if abs(vol["lufs"] - alvo["lufs"]) > alvo["margem"]:
            prob.append(f"volume {vol['lufs']:.1f} LUFS (alvo {alvo['nome']} {alvo['lufs']:g})")
        else:
            ok.append(f"volume {vol['lufs']:.1f} LUFS ({alvo['nome']})")
        if vol["pico_db"] > alvo["pico"]:
            prob.append(f"pico {vol['pico_db']:.1f} dBTP (limite {alvo['pico']:g})")
    # folha: meio de cada cena e cada emenda (0,1 s antes e depois)
    tempos, rot = [], []
    for c in man["cenas"]:
        i0, n = c["inicio_q"] / fps, c["quadros"] / fps
        tempos.append(round(i0 + n / 2, 2))
        if c["inicio_q"] > 0:
            tempos += [round(i0 - 0.1, 2), round(i0 + 0.1, 2)]
    tempos = sorted(set(t for t in tempos if 0 <= t < dur))
    folha = proj / "renders" / "conferencia.png"
    subprocess.run([sys.executable, str(HERE / "contact_sheet.py"), str(final), "--times", *map(str, tempos), "-o", str(folha)],
                   capture_output=True, text=True)
    fala = None
    if a.fala:
        r = subprocess.run([sys.executable, str(HERE / "conferir_roteiro.py"), "--roteiro", str(proj / "roteiro.txt"),
                            "--video", str(final), "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            fala = json.loads(r.stdout)
        except json.JSONDecodeError:
            prob.append("não consegui comparar a fala com o roteiro: " + r.stderr[-200:])
        else:
            ok.append(f"fala x roteiro: semelhança {fala['semelhanca']:.0%}")
            if fala.get("divergencias"):
                prob.append(f"{len(fala['divergencias'])} divergência(s) entre fala e roteiro (confirme ouvindo: "
                            "a transcrição automática também erra)")
    pend = [c["id"] for c in man["cenas"] if c.get("estado", {}).get("narracao") == "rascunho"]
    rel = {"arquivo": str(final), "ok": ok, "problemas": prob, "folha": str(folha), "tempos_da_folha": tempos,
           "narracao_rascunho": pend, "fala": fala,
           "nao_verificado": ["movimento e sincronia labial só se confirmam assistindo; a folha mostra quadros parados"]}
    (proj / "renders" / "conferencia.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"conferência · {final.name}")
    for x in ok:
        print(f"  ok        {x}")
    for x in prob:
        print(f"  PROBLEMA  {x}")
    if pend:
        print(f"  aviso     narração de rascunho (voz local) em: {', '.join(pend)}")
    print(f"  folha     {folha} ({len(tempos)} quadros: meio de cada cena e cada emenda)")
    print("  não verificado: movimento, transições e sincronia labial (assista ao arquivo)")
    return 1 if prob else 0


# ------------------------------------------------------------------ estado
def cmd_estado(a) -> int:
    proj = Path(a.proj)
    man = carregar(proj)
    fps = int(man.get("fps", 30))
    print(f"{man.get('titulo')} · {man['formato']} · {fps} fps · voz {man.get('voz', {}).get('motor')} · "
          f"avatar {'sim' if man.get('avatar', {}).get('usar') else 'não'}")
    for c in man["cenas"]:
        e = c.get("estado", {})
        pasta = proj / "cenas" / c["id"]
        mont = "montada" if (pasta / "index.html").exists() else "não montada"
        if (pasta / "index.html").exists():
            sig = assinatura_cena(pasta)
            rend = ("render ok" if e.get("render_sig") == sig and (proj / "renders" / "cenas" / f"{c['id']}.mp4").exists()
                    else ("render desatualizado" if e.get("render_sig") else "sem render"))
        else:
            rend = "sem render"
        t = f"{c['quadros'] / fps:5.2f} s" if "quadros" in c else "  sem tempo"
        av = f" · avatar {e.get('avatar', '?')}" if (c.get("visual") or {}).get("avatar") or e.get("avatar") else ""
        print(f"  {c['id']}  {t}  narração {e.get('narracao', 'pendente'):<9} {mont:<11} {rend}{av}")
    return 0


def main(argv=None) -> int:
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("novo"); s.add_argument("proj"); s.add_argument("--roteiro", required=True)
    s.add_argument("--titulo"); s.add_argument("--formato", default="9:16", choices=list(FORMATOS)); s.add_argument("--idioma", default="pt-BR")
    for nome in ("estado", "tempos"):
        sub.add_parser(nome).add_argument("proj")
    s = sub.add_parser("montar"); s.add_argument("proj"); s.add_argument("--cenas")
    s = sub.add_parser("render"); s.add_argument("proj"); s.add_argument("--cenas")
    s.add_argument("--qualidade", default="looks", choices=QUALIDADES); s.add_argument("--forcar", action="store_true")
    s = sub.add_parser("amostra"); s.add_argument("proj"); s.add_argument("--cena", required=True)
    s.add_argument("--qualidade", default="draft", choices=QUALIDADES)
    s = sub.add_parser("juntar"); s.add_argument("proj"); s.add_argument("--destino")
    s = sub.add_parser("conferir"); s.add_argument("proj"); s.add_argument("--destino"); s.add_argument("--fala", action="store_true")
    s.add_argument("--arquivo")
    a = ap.parse_args(argv)
    try:
        return {"novo": cmd_novo, "estado": cmd_estado, "tempos": cmd_tempos, "montar": cmd_montar, "render": cmd_render,
                "amostra": cmd_amostra, "juntar": cmd_juntar, "conferir": cmd_conferir}[a.cmd](a)
    except Erro as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
