"""Avatar falando a narração de cada cena, no HeyGen da própria pessoa (opcional, PAGO).

Referência oficial lida em 15/11/2026 (developers.heygen.com, API v3, header X-Api-Key):
  POST https://api.heygen.com/v3/assets          multipart, campo "file" (mp3/wav)      -> data.asset_id
  POST https://api.heygen.com/v3/videos          {"type": "avatar", "avatar_id", "audio_asset_id", "aspect_ratio",
                                                  "resolution", "background"}            -> data.video_id, data.status
  GET  https://api.heygen.com/v3/videos/{id}     status até "completed", depois video_url
  Os dois POST aceitam o header Idempotency-Key (24 h): reenviar a mesma chave devolve a resposta original.

O avatar fala o ÁUDIO da narração (narracao.py), não um texto: a voz é a mesma em todas as cenas e o tempo das palavras
já medido continua valendo. Uma chamada por cena marcada com "visual.avatar": true (ou --cenas).

Nada é pago duas vezes:
  - cada pedido leva uma Idempotency-Key tirada da assinatura (avatar + áudio): repetir dentro de 24 h não cobra de novo;
  - o video_id é gravado em <PROJ>/avatar/ledger.json ASSIM que volta: rodar de novo retoma a espera e o download, sem
    criar outro vídeo;
  - mesma assinatura com o arquivo já baixado = reaproveita.
Não cria nem treina avatar: usa o avatar_id que a pessoa já tem e autorizou. Assinatura do HeyGen não inclui API.

Uso:
    uv run python helpers/avatar_heygen.py <PROJ> --avatar-id ID [--cenas c01,c03] [--resolucao 1080p]
        [--confirmo-custo] [--dry-run] [--esperar 1800]
Sai 0 ok, 2 entrada/recurso ausente, 3 falta o ok de custo, 1 falha do serviço (o que já voltou fica no ledger).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import producao as P  # noqa: E402

BASE = "https://api.heygen.com"
ASPECTO = {"9:16": "9:16", "16:9": "16:9", "4:5": "auto", "1:1": "1:1"}


def chave() -> str | None:
    from fetch_images import read_env_key
    return os.environ.get("HEYGEN_API_KEY") or read_env_key("HEYGEN_API_KEY")


def _req(metodo, url, key, **kw):
    import requests
    for tentativa in range(4):
        try:
            r = requests.request(metodo, url, headers={"X-Api-Key": key, **kw.pop("headers", {})}, timeout=120, **kw)
        except requests.RequestException as e:
            if tentativa == 3:
                raise P.Erro(f"HeyGen não respondeu ({type(e).__name__})")
            time.sleep(3)
            continue
        if r.status_code in (409, 429) and tentativa < 3:      # pedido em andamento / limite: espera e repete a MESMA chave
            time.sleep(float(r.headers.get("Retry-After", 5)))
            continue
        if r.status_code >= 400:
            raise P.Erro(f"HeyGen respondeu {r.status_code}: {r.text.replace(key, '***')[:300]}")
        return r.json()
    raise P.Erro("HeyGen: limite de tentativas")


def main(argv=None) -> int:
    P.utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proj", type=Path)
    ap.add_argument("--avatar-id")
    ap.add_argument("--cenas")
    ap.add_argument("--resolucao", default="1080p", choices=["720p", "1080p", "4k"])
    ap.add_argument("--fundo", default=None, help="cor de fundo do avatar (#rrggbb); sem ela, o padrão do avatar")
    ap.add_argument("--confirmo-custo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--esperar", type=float, default=1800, help="segundos esperando cada vídeo ficar pronto")
    a = ap.parse_args(argv)
    try:
        man = P.carregar(a.proj)
        av = man.get("avatar") or {}
        avatar_id = a.avatar_id or av.get("avatar_id")
        if not avatar_id:
            raise P.Erro("falta o avatar_id (o avatar que a pessoa já tem no HeyGen). Não crio avatar novo")
        cenas = P.selecionar(man, a.cenas) if a.cenas else [c for c in man["cenas"] if (c.get("visual") or {}).get("avatar")]
        if not cenas:
            raise P.Erro("nenhuma cena pede avatar (\"visual\": {\"avatar\": true}) e --cenas não foi dado")
        sem_audio = [c["id"] for c in cenas if not c.get("audio") or not (a.proj / c["audio"]).exists()]
        if sem_audio:
            raise P.Erro(f"sem narração em {', '.join(sem_audio)}: rode narracao.py antes (o avatar fala o áudio)")
        rascunho = [c["id"] for c in cenas if c.get("estado", {}).get("narracao") == "rascunho"]
        if rascunho and not a.dry_run:
            raise P.Erro(f"narração de rascunho (voz local) em {', '.join(rascunho)}: não gaste avatar com voz provisória")
        pasta = a.proj / "avatar"
        pasta.mkdir(exist_ok=True)
        lp = pasta / "ledger.json"
        led = json.loads(lp.read_text(encoding="utf-8")) if lp.exists() else {}
        pend = []
        for c in cenas:
            audio = a.proj / c["audio"]
            sig = hashlib.sha256(f"{avatar_id}|{a.resolucao}|{a.fundo}|{man['formato']}|".encode()
                                 + audio.read_bytes()).hexdigest()[:24]
            e = led.get(c["id"], {})
            if e.get("sig") == sig and e.get("arquivo") and (a.proj / e["arquivo"]).exists():
                print(f"  {c['id']}: reaproveitado ({e['arquivo']}, nenhuma chamada nova)")
                continue
            pend.append((c, sig, e if e.get("sig") == sig else {}))
        novos = [x for x in pend if not x[2].get("video_id")]
        if novos:
            seg = sum(P.duracao(a.proj / c["audio"]) for c, _, _ in novos)
            print(f"HeyGen: {len(novos)} vídeo(s) novo(s), {seg:.0f} s de avatar (cobrança na conta da pessoa)")
            if a.dry_run:
                for c, sig, _ in novos:
                    print(f"  {c['id']}: criaria (Idempotency-Key ev-{sig})")
                return 0
            if not a.confirmo_custo:
                print("pare: confirme o gasto com a pessoa e rode de novo com --confirmo-custo")
                return 3
        if a.dry_run:
            return 0
        key = chave()
        if pend and not key:
            raise P.Erro("HEYGEN_API_KEY não está configurada (ambiente ou .env da skill). Alternativa: vídeo sem "
                         "avatar (cenas animadas + narração) ou a pessoa grava falando")
        for c, sig, e in pend:
            e = dict(e, sig=sig)
            if not e.get("video_id"):
                if not e.get("asset_id"):
                    with open(a.proj / c["audio"], "rb") as f:
                        d = _req("POST", f"{BASE}/v3/assets", key, headers={"Idempotency-Key": f"ev-a-{sig}"},
                                 files={"file": (Path(c["audio"]).name, f)})
                    e["asset_id"] = d["data"]["asset_id"]
                    led[c["id"]] = e
                    lp.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")
                corpo = {"type": "avatar", "avatar_id": avatar_id, "audio_asset_id": e["asset_id"],
                         "aspect_ratio": ASPECTO[man["formato"]], "resolution": a.resolucao, "title": f"{man.get('titulo')} {c['id']}"}
                if a.fundo:
                    corpo["background"] = {"type": "color", "value": a.fundo}
                d = _req("POST", f"{BASE}/v3/videos", key, headers={"Idempotency-Key": f"ev-v-{sig}"}, json=corpo)
                e["video_id"] = d["data"]["video_id"]
                led[c["id"]] = e
                lp.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")   # gravado antes de esperar
                print(f"  {c['id']}: pedido criado ({e['video_id']})")
            fim = time.time() + a.esperar
            while True:
                d = _req("GET", f"{BASE}/v3/videos/{e['video_id']}", key).get("data", {})
                st = d.get("status")
                if st == "completed" and d.get("video_url"):
                    break
                if st in ("failed", "error"):
                    raise P.Erro(f"{c['id']}: o HeyGen marcou o vídeo como {st}: {str(d.get('error') or d)[:200]}")
                if time.time() > fim:
                    raise P.Erro(f"{c['id']}: ainda {st} depois de {a.esperar:.0f} s. Rode de novo para retomar (não cobra de novo)")
                time.sleep(10)
            import requests
            arq = pasta / f"{c['id']}.mp4"
            with requests.get(d["video_url"], stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(arq, "wb") as f:
                    for bloco in r.iter_content(1 << 20):
                        f.write(bloco)
            e["arquivo"] = arq.relative_to(a.proj).as_posix()
            # sincronia: a duração do vídeo tem que bater com a do áudio (a boca em si só se confere assistindo)
            dv, da = P.duracao(arq), P.duracao(a.proj / c["audio"])
            e["diferenca_s"] = round(dv - da, 3)
            led[c["id"]] = e
            lp.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")
            c.setdefault("visual", {})["avatar"] = e["arquivo"]
            c.setdefault("estado", {})["avatar"] = "pronto" if abs(dv - da) < 0.15 else "duração diferente"
            P.salvar(a.proj, man)
            print(f"  {c['id']}: baixado · vídeo {dv:.2f} s x áudio {da:.2f} s"
                  + ("" if abs(dv - da) < 0.15 else "  ATENÇÃO: durações diferentes, confira a sincronia"))
        print("próximo: producao.py montar (as cenas com avatar usam o vídeo baixado, mudo, com a narração por baixo)")
        return 0
    except P.Erro as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
