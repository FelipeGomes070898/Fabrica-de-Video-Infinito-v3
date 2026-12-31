"""Compara a fala de um vídeo (ou de uma transcrição) com o roteiro: o que faltou, o que sobrou, o que trocou e o que
repetiu. Serve para a narração gerada (TTS/avatar) e para o corte de uma gravação.

A transcrição automática também erra (nome próprio, número, palavra parecida): cada divergência é um ponto para
OUVIR, não uma correção automática. Número escrito por extenso x algarismo e pontuação não contam.

Uso:
    uv run python helpers/conferir_roteiro.py --roteiro roteiro.txt (--video final.mp4 | --transcricao W.json)
        [--idioma pt] [--json]
--transcricao aceita o JSON do transcribe.py ({"words": [{"text", "start", "end"}]}).
Sai 0 sem divergência, 1 com divergências, 2 entrada errada.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUM = {"zero": "0", "um": "1", "uma": "1", "dois": "2", "duas": "2", "tres": "3", "quatro": "4", "cinco": "5",
       "seis": "6", "sete": "7", "oito": "8", "nove": "9", "dez": "10", "cem": "100", "mil": "1000"}


def norm(w: str) -> str:
    w = "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")
    w = re.sub(r"[^\w]", "", w)
    return NUM.get(w, w)


def tokens(texto: str) -> list[str]:
    return [t for t in (norm(x) for x in texto.split()) if t]


def palavras_do_video(video: Path, idioma: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, str(HERE / "transcribe.py"), str(video), "--edit-dir", tmp,
                            "--language", idioma, "--no-prompt"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        js = list(Path(tmp, "transcripts").glob("*.json"))
        if r.returncode != 0 or not js:
            raise SystemExit("ERRO: não consegui transcrever o vídeo: " + (r.stderr or "")[-300:])
        return json.loads(js[0].read_text(encoding="utf-8")).get("words", [])


def comparar(roteiro: str, palavras: list[dict]) -> dict:
    ref = tokens(roteiro)
    hyp_raw = [w for w in palavras if norm(w.get("text", ""))]
    hyp = [norm(w["text"]) for w in hyp_raw]
    sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
    div = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        t = hyp_raw[j1]["start"] if j1 < len(hyp_raw) else (hyp_raw[-1]["end"] if hyp_raw else 0)
        tipo = {"delete": "faltou", "insert": "sobrou", "replace": "trocou"}[op]
        div.append({"tipo": tipo, "roteiro": " ".join(ref[i1:i2]), "fala": " ".join(hyp[j1:j2]), "t": round(t, 2)})
    # repetição: 3 palavras seguidas que aparecem duas vezes coladas na fala e não no roteiro
    rep = []
    for n in (3, 4):
        for i in range(len(hyp) - 2 * n + 1):
            if hyp[i:i + n] == hyp[i + n:i + 2 * n] and " ".join(hyp[i:i + n] * 2) not in " ".join(ref):
                rep.append({"tipo": "repetiu", "fala": " ".join(hyp[i:i + n]), "t": round(hyp_raw[i]["start"], 2)})
    return {"semelhanca": round(sm.ratio(), 3), "palavras_roteiro": len(ref), "palavras_fala": len(hyp),
            "divergencias": div + rep}


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--roteiro", type=Path, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--video", type=Path)
    g.add_argument("--transcricao", type=Path)
    ap.add_argument("--idioma", default="pt")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.roteiro.is_file():
        print(f"ERRO: não achei {a.roteiro}", file=sys.stderr)
        return 2
    pal = (palavras_do_video(a.video, a.idioma) if a.video else
           json.loads(a.transcricao.read_text(encoding="utf-8")).get("words", []))
    res = comparar(a.roteiro.read_text(encoding="utf-8"), pal)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"fala x roteiro · semelhança {res['semelhanca']:.0%} · {res['palavras_fala']} de {res['palavras_roteiro']} palavras")
        for d in res["divergencias"]:
            if d["tipo"] == "repetiu":
                print(f"  {d['t']:7.2f} s  repetiu   \"{d['fala']}\"")
            else:
                print(f"  {d['t']:7.2f} s  {d['tipo']:<8} roteiro \"{d['roteiro']}\" · fala \"{d['fala']}\"")
        if res["divergencias"]:
            print("ouça cada ponto antes de mudar: a transcrição automática também erra")
    return 1 if res["divergencias"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
