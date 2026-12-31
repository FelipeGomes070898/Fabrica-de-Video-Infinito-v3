"""Narração das cenas de uma produção (producao.json): voz autorizada no ElevenLabs ou rascunho local.

Cada cena com "narracao" vira um arquivo em <PROJ>/narracao/<id>.<ext>, com o tempo de cada palavra:
  elevenlabs  POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps (referência oficial
              lida em 15/11/2026: header xi-api-key; corpo text, model_id, voice_settings, previous_text, next_text,
              seed; resposta audio_base64 + alignment por caractere). previous_text/next_text levam o texto das cenas
              vizinhas, para a entonação não recomeçar a cada cena. PAGO: só roda com --confirmo-custo.
  local       voz do sistema (SAPI no Windows, `say` no macOS, espeak no Linux). É RASCUNHO: serve para cronometrar e
              testar a montagem. O tempo das palavras sai da transcrição local (Whisper) do próprio arquivo.
  gravada     a pessoa gravou a voz: "audio": "assets/voz_c01.wav" na cena; aqui só se mede e transcreve.

Nada é pedido duas vezes: cada geração tem uma assinatura (motor, voz, modelo, texto, vizinhos, ajustes) guardada em
<PROJ>/narracao/ledger.json. Mesma assinatura e arquivo presente = reaproveita, sem nova chamada. --refazer força.
A chave vem do ambiente ou do .env da skill e só vai no header; nunca é impressa nem gravada.

Uso:
    uv run python helpers/narracao.py <PROJ> [--motor elevenlabs|local|gravada] [--cenas c01,c03]
        [--voice-id ID] [--model-id eleven_multilingual_v2] [--confirmo-custo] [--dry-run] [--refazer]
Sai 0 ok, 2 entrada errada ou recurso ausente (com a alternativa), 3 falta o ok de custo, 1 falha do serviço.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import producao as P  # noqa: E402

URL_TTS = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"


def assinatura(motor: str, cena: dict, vizinhos: tuple[str, str], cfg: dict) -> str:
    base = json.dumps([motor, cfg.get("voice_id"), cfg.get("model_id"), cena.get("narracao", ""), vizinhos,
                       cfg.get("voice_settings"), cfg.get("seed")], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


def palavras_do_alinhamento(al: dict) -> list[dict]:
    """alinhamento por caractere -> palavras {texto, t, fim}"""
    chars = al.get("characters") or []
    ini = al.get("character_start_times_seconds") or []
    fim = al.get("character_end_times_seconds") or []
    out, atual, t0, t1 = [], "", None, None
    for c, a, b in zip(chars, ini, fim):
        if c.isspace():
            if atual:
                out.append({"texto": atual, "t": round(t0, 3), "fim": round(t1, 3)})
            atual, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        atual += c
        t1 = b
    if atual:
        out.append({"texto": atual, "t": round(t0, 3), "fim": round(t1, 3)})
    return out


def palavras_por_transcricao(audio: Path, idioma: str) -> list[dict]:
    """tempo de cada palavra medido no áudio (Whisper local), não estimado"""
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, str(HERE / "transcribe.py"), str(audio), "--edit-dir", tmp,
                            "--language", idioma.split("-")[0], "--no-prompt"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        js = list(Path(tmp, "transcripts").glob("*.json"))
        if r.returncode != 0 or not js:
            raise P.Erro("não consegui transcrever a narração para medir as palavras: " + (r.stderr or "")[-300:])
        d = json.loads(js[0].read_text(encoding="utf-8"))
    return [{"texto": w["text"].strip(), "t": round(w["start"], 3), "fim": round(w["end"], 3)}
            for w in d.get("words", []) if w.get("text", "").strip()]


def voz_local(texto: str, saida: Path, idioma: str) -> Path:
    if os.name == "nt":
        wav = saida.with_suffix(".wav")
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like $env:EV_LANG + '*' } | "
              "Select-Object -First 1; if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; "
              "$s.SetOutputToWaveFile($env:EV_OUT); $s.Speak([IO.File]::ReadAllText($env:EV_TXT)); $s.Dispose()")
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(texto)
        env = dict(os.environ, EV_OUT=str(wav), EV_TXT=f.name, EV_LANG=idioma.split("-")[0])
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, env=env)
        os.unlink(f.name)
        if r.returncode != 0 or not wav.exists():
            raise P.Erro("a voz do Windows (SAPI) falhou: " + r.stderr[-300:])
        return wav
    if shutil.which("say"):
        aiff = saida.with_suffix(".aiff")
        subprocess.run(["say", "-o", str(aiff), texto], check=True)
        wav = saida.with_suffix(".wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), str(wav)], check=True)
        aiff.unlink()
        return wav
    if shutil.which("espeak"):
        wav = saida.with_suffix(".wav")
        subprocess.run(["espeak", "-v", idioma.split("-")[0], "-w", str(wav), texto], check=True)
        return wav
    raise P.Erro("não há voz local neste computador (SAPI, say ou espeak). Alternativas: a pessoa grava a voz "
                 "(--motor gravada) ou ElevenLabs com a chave dela")


def voz_elevenlabs(texto: str, saida: Path, cfg: dict, vizinhos: tuple[str, str], key: str) -> tuple[Path, list, str]:
    import requests
    payload = {"text": texto, "model_id": cfg.get("model_id") or "eleven_multilingual_v2"}
    if vizinhos[0]:
        payload["previous_text"] = vizinhos[0]
    if vizinhos[1]:
        payload["next_text"] = vizinhos[1]
    if cfg.get("voice_settings"):
        payload["voice_settings"] = cfg["voice_settings"]
    if cfg.get("seed") is not None:
        payload["seed"] = int(cfg["seed"])
    url = URL_TTS.format(voice=cfg["voice_id"]) + "?output_format=mp3_44100_128"
    for tentativa in range(3):
        try:
            r = requests.post(url, json=payload, headers={"xi-api-key": key, "Content-Type": "application/json"}, timeout=180)
        except requests.RequestException as e:
            if tentativa == 2:
                raise P.Erro(f"ElevenLabs não respondeu ({type(e).__name__}). Nada foi salvo; rode de novo mais tarde")
            continue
        if r.status_code == 429 and tentativa < 2:
            import time
            time.sleep(float(r.headers.get("retry-after", 5)))
            continue
        if r.status_code != 200:
            txt = r.text.replace(key, "***")[:300]
            raise P.Erro(f"ElevenLabs respondeu {r.status_code}: {txt}")
        break
    d = r.json()
    audio = saida.with_suffix(".mp3")
    audio.write_bytes(base64.b64decode(d["audio_base64"]))
    pal = palavras_do_alinhamento(d.get("alignment") or d.get("normalized_alignment") or {})
    return audio, pal, r.headers.get("request-id", "")


def conferir_audio(audio: Path) -> dict:
    """o arquivo abre, tem duração e não é silêncio"""
    dur = P.duracao(audio)
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(audio), "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
    pico = float(m.group(1)) if m else -99.0
    problemas = []
    if dur < 0.3:
        problemas.append("áudio curto demais")
    if pico < -45:
        problemas.append("áudio praticamente mudo")
    if pico > -0.1:
        problemas.append("pico encostando em 0 dB (pode estourar)")
    return {"duracao": round(dur, 3), "pico_db": pico, "problemas": problemas}


def main(argv=None) -> int:
    P.utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proj", type=Path)
    ap.add_argument("--motor", choices=["elevenlabs", "local", "gravada"])
    ap.add_argument("--cenas")
    ap.add_argument("--voice-id")
    ap.add_argument("--model-id")
    ap.add_argument("--confirmo-custo", action="store_true", help="a pessoa autorizou gastar créditos do ElevenLabs")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refazer", action="store_true")
    a = ap.parse_args(argv)
    try:
        man = P.carregar(a.proj)
        cfg = dict(man.get("voz") or {})
        motor = a.motor or cfg.get("motor") or "local"
        if a.voice_id:
            cfg["voice_id"] = a.voice_id
        if a.model_id:
            cfg["model_id"] = a.model_id
        idioma = man.get("idioma", "pt-BR")
        cenas = P.selecionar(man, a.cenas)
        todas = [c for c in man["cenas"] if c.get("narracao")]
        pasta = a.proj / "narracao"
        pasta.mkdir(exist_ok=True)
        ledger_p = pasta / "ledger.json"
        ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {}
        key = None
        if motor == "elevenlabs":
            from fetch_images import read_env_key
            key = os.environ.get("ELEVENLABS_API_KEY") or read_env_key("ELEVENLABS_API_KEY")
            if not key:
                raise P.Erro("ELEVENLABS_API_KEY não está configurada (ambiente ou .env da skill). Assinatura do "
                             "ElevenLabs não inclui acesso à API automaticamente. Alternativas: --motor local (rascunho) "
                             "ou --motor gravada")
            if not cfg.get("voice_id"):
                raise P.Erro("falta o voice_id da voz autorizada (\"voz\": {\"voice_id\": ...} no producao.json ou "
                             "--voice-id). Não crio nem clono voz nova")
        pend = []
        for c in cenas:
            if not c.get("narracao") and motor != "gravada":
                continue
            i = todas.index(c) if c in todas else -1
            viz = ((todas[i - 1]["narracao"] if i > 0 else ""), (todas[i + 1]["narracao"] if 0 <= i < len(todas) - 1 else ""))
            sig = assinatura(motor, c, viz, cfg)
            ant = ledger.get(c["id"])
            if not a.refazer and ant and ant.get("sig") == sig and (a.proj / ant["arquivo"]).exists():
                print(f"  {c['id']}: reaproveitada ({ant['arquivo']}, nenhuma chamada nova)")
                continue
            pend.append((c, viz, sig))
        if motor == "elevenlabs" and pend:
            chars = sum(len(c["narracao"]) for c, _, _ in pend)
            print(f"ElevenLabs: {len(pend)} cena(s), {chars} caracteres (cobrança por caractere na conta da pessoa)")
            if a.dry_run:
                return 0
            if not a.confirmo_custo:
                print("pare: confirme o gasto com a pessoa e rode de novo com --confirmo-custo")
                return 3
        if a.dry_run:
            for c, _, sig in pend:
                print(f"  {c['id']}: geraria ({motor}, assinatura {sig})")
            return 0
        for c, viz, sig in pend:
            base = pasta / c["id"]
            req = ""
            if motor == "gravada":
                if not c.get("audio"):
                    raise P.Erro(f"{c['id']}: motor gravada precisa de \"audio\" na cena (arquivo da voz da pessoa)")
                audio = a.proj / c["audio"]
                pal = palavras_por_transcricao(audio, idioma)
                estado = "pronta"
            elif motor == "local":
                audio = voz_local(c["narracao"], base, idioma)
                pal = palavras_por_transcricao(audio, idioma)
                estado = "rascunho"
            else:
                audio, pal, req = voz_elevenlabs(c["narracao"], base, cfg, viz, key)
                estado = "pronta"
            chk = conferir_audio(audio)
            rel = audio.relative_to(a.proj).as_posix() if audio.is_relative_to(a.proj) else str(audio)
            ledger[c["id"]] = {"sig": sig, "arquivo": rel, "motor": motor, "request_id": req, **chk}
            ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")   # a cada cena: retomada
            c["audio"] = rel
            c["palavras"] = pal
            c.setdefault("estado", {})["narracao"] = estado if not chk["problemas"] else "problema"
            P.salvar(a.proj, man)
            aviso = ("  ATENÇÃO: " + "; ".join(chk["problemas"])) if chk["problemas"] else ""
            print(f"  {c['id']}: {estado} · {chk['duracao']:.2f} s · {len(pal)} palavras{aviso}")
        if motor == "local" and pend:
            print("nota: voz local é rascunho para cronometrar; troque pela voz autorizada antes de entregar")
        print("próximo: producao.py tempos (ajusta as cenas à duração real da voz)")
        return 0
    except P.Erro as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
