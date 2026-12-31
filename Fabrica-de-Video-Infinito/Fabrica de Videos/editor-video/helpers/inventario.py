"""Inventário do que esta máquina consegue fazer HOJE, antes de prometer qualquer coisa à pessoa.

Confere programas, bibliotecas, modelos locais e chaves de serviço (só se a chave EXISTE: o valor nunca é lido para
a tela, nem gravado). Para cada recurso diz: pronto, falta (com a alternativa explícita) ou depende de configuração.

Uso:
    uv run python helpers/inventario.py [--json] [--rapido] [--saida <arquivo.json>]

--rapido  pula as conferências lentas (versão do HyperFrames pelo npx, import do mediapipe).
Sai 0 sempre que conseguiu inventariar (falta de recurso não é erro: é informação para o plano).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

# chaves que os helpers sabem usar; o valor nunca sai daqui, só "configurada" ou "ausente"
CHAVES = {
    "ELEVENLABS_API_KEY": "narração com voz autorizada, trilha e efeitos gerados (pago, conta da pessoa)",
    "HEYGEN_API_KEY": "avatar falando a narração (pago, conta da pessoa)",
    "PEXELS_API_KEY": "fotos e vídeos de banco do Pexels (grátis com chave)",
    "OPENROUTER_API_KEY": "imagem gerada por IA para inserts (pago)",
}


def _env_tem(nome: str) -> bool:
    """a chave existe no ambiente ou no .env da skill (lido só para saber se existe)"""
    if os.environ.get(nome, "").strip():
        return True
    try:
        from fetch_images import read_env_key
        return bool(read_env_key(nome))
    except Exception:
        return False


def _versao(cmd: list[str], timeout: float = 20) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        txt = (r.stdout or r.stderr or "").strip().splitlines()
        return txt[0][:80] if r.returncode == 0 and txt else None
    except Exception:
        return None


def _node_npx() -> tuple[str | None, str | None]:
    base = Path.home() / ".editor-video" / "node"
    nomes = ("npx.cmd", "npx.exe", "npx") if os.name == "nt" else ("npx",)
    for raiz in (base, base / "bin"):
        for n in nomes:
            if (raiz / n).exists():
                return str(raiz / n), str(raiz)
    npx = shutil.which("npx")
    return npx, (str(Path(npx).parent) if npx else None)


def _mod(nome: str) -> bool:
    return importlib.util.find_spec(nome) is not None


def inventariar(rapido: bool = False) -> dict:
    itens: list[dict] = []

    def add(area, recurso, estado, detalhe="", alternativa=""):
        itens.append({"area": area, "recurso": recurso, "estado": estado, "detalhe": detalhe, "alternativa": alternativa})

    # --- base
    ff = shutil.which("ffmpeg") or str(Path.home() / ".editor-video" / "ffmpeg")
    v = _versao(["ffmpeg", "-version"])
    add("base", "ffmpeg", "pronto" if v else "falta", v or "",
        "" if v else "rode o instalador da skill (põe o ffmpeg em ~/.editor-video)")
    npx, pasta = _node_npx()
    vn = _versao([str(Path(pasta) / ("node.exe" if os.name == "nt" else "node")) if pasta else "node", "--version"])
    add("base", "Node/npx (HyperFrames)", "pronto" if npx and vn else "falta", vn or "",
        "" if npx else "sem Node não há HyperFrames: use o motor antigo (compose_final.py, estilos prontos)")
    if npx and not rapido:
        hv = None
        pkg = SKILL / "modelo-projeto" / "package.json"
        if pkg.exists():
            import re
            m = re.search(r"hyperframes@([0-9.]+)", pkg.read_text(encoding="utf-8"))
            hv = m.group(1) if m else None
        add("base", "HyperFrames (versão fixa)", "pronto" if hv else "a conferir", f"hyperframes@{hv}" if hv else "",
            "o npx baixa na primeira vez (precisa de internet)")
    # --- análise
    add("analise", "Transcrição por palavra (Whisper local)",
        "pronto" if (_mod("faster_whisper") or _mod("mlx_whisper")) else "falta",
        "faster-whisper" if _mod("faster_whisper") else ("mlx-whisper" if _mod("mlx_whisper") else ""),
        "uv sync na pasta da skill")
    add("analise", "Detecção de rosto (YuNet/OpenCV)", "pronto" if _mod("cv2") else "falta",
        "face_layout.py, rastrear_rosto.py", "sem rosto medido o enquadramento usa o meio do quadro")
    modelo = SKILL / "assets" / "models" / "selfie_multiclass_256x256.onnx"
    add("analise", "Recorte da pessoa (texto atrás, tela verde)",
        "pronto" if _mod("onnxruntime") and modelo.exists() else "falta",
        "matte.py + onnxruntime", "sem recorte: texto acima da cabeça ou moldura, nunca atrás")
    mp = None
    if not rapido:
        # o link "3.12" do uv às vezes quebra no Windows; o Python 3.12 instalado pelo uv serve direto
        pys = ["3.12"] + sorted(str(p) for p in (Path(os.environ.get("APPDATA", "")) / "uv" / "python").glob(
            "cpython-3.12.*/python.exe")) if os.name == "nt" else ["3.12"]
        for py in pys:
            # --no-project: nunca mexer no .venv da skill (sem ele o uv tentaria trocar o Python do projeto)
            mp = _versao(["uv", "run", "--no-project", "--python", py, "--with", "mediapipe==0.10.21", "python", "-c",
                          "import mediapipe;print(mediapipe.__version__)"], timeout=240)
            if mp:
                break
    add("analise", "Rastreamento de mão (objeto preso na mão)", "pronto" if mp else ("a conferir" if rapido else "falta"),
        f"mediapipe {mp}" if mp else "ferramentas/rastrear_maos.py (Python 3.12 + mediapipe 0.10.21)",
        "sem rastreio: o objeto fica parado ao lado da pessoa")
    add("analise", "Rastreamento planar / câmera 3D (texto preso no chão ou na parede)", "nao implementado", "",
        "não prometa: use texto fixo na tela, atrás da pessoa (recorte) ou moldura")
    if sys.platform == "darwin" and shutil.which("swiftc"):
        add("analise", "OCR (ler texto em print ou tela gravada)", "pronto", "Apple Vision")
    elif shutil.which("tesseract"):
        add("analise", "OCR (ler texto em print ou tela gravada)", "pronto", _versao(["tesseract", "--version"]) or "tesseract")
    else:
        add("analise", "OCR (ler texto em print ou tela gravada)", "parcial", "só o modo heurístico (acha manchas de texto, não lê)",
            "instale o Tesseract (Windows: UB Mannheim) para ler palavras; ou marque a caixa do destaque à mão")
    # --- serviços
    for k, uso in CHAVES.items():
        add("servico", k, "configurada" if _env_tem(k) else "ausente", uso,
            {"ELEVENLABS_API_KEY": "narração local de rascunho (voz do sistema) ou a pessoa grava a voz",
             "HEYGEN_API_KEY": "vídeo sem avatar (cenas animadas + narração) ou a pessoa grava falando",
             "PEXELS_API_KEY": "Wikimedia Commons (sem chave, CC0/domínio público)",
             "OPENROUTER_API_KEY": "foto livre (fetch_images.py) ou cena desenhada no HyperFrames"}[k])
    local_tts = ("SAPI do Windows" if os.name == "nt" else ("say do macOS" if shutil.which("say") else
                 ("espeak" if shutil.which("espeak") else None)))
    add("servico", "Voz local de rascunho", "pronto" if local_tts else "falta", local_tts or "",
        "só para cronometrar e testar; nunca é a voz final")
    # --- trilhas
    trilhas = Path.home() / ".editor-video" / "trilhas"
    n = sum(1 for p in trilhas.rglob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")) if trilhas.exists() else 0
    add("audio", "Biblioteca de trilhas", "pronto" if n else "vazia", f"{n} trilha(s)",
        "a pessoa manda uma música com direito de uso, ou gen_music.py (ElevenLabs, pago, com ok)")
    return {"sistema": f"{platform.system()} {platform.release()} {platform.machine()}", "itens": itens}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--saida")
    a = ap.parse_args()
    inv = inventariar(a.rapido)
    if a.saida:
        Path(a.saida).write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.json:
        print(json.dumps(inv, ensure_ascii=False, indent=2))
        return 0
    print(f"inventário · {inv['sistema']}")
    area = None
    for it in inv["itens"]:
        if it["area"] != area:
            area = it["area"]
            print(f"\n[{area}]")
        alt = f"  → {it['alternativa']}" if it["alternativa"] and it["estado"] not in ("pronto", "configurada") else ""
        det = f" ({it['detalhe']})" if it["detalhe"] else ""
        print(f"  {it['estado']:<16} {it['recurso']}{det}{alt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
