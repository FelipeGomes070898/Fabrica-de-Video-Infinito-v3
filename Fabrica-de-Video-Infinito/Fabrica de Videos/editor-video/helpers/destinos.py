"""Presets de volume por destino (usados pelo portao.py e pelo producao.py).

Não existe um nível único certo para todas as redes: cada plataforma normaliza de um jeito e muda isso sem aviso.
Estes são pontos de partida documentados, não exigências. O padrão da skill continua "meta" (-14 LUFS), que foi o
alvo usado até aqui; troque com --destino quando o vídeo for para outro lugar.
"""
DESTINOS = {
    # alvo integrado (LUFS), margem aceita, pico verdadeiro máximo (dBTP), observação
    "meta":      {"lufs": -14.0, "margem": 1.5, "pico": -1.0, "nota": "Reels, Stories e anúncios do Meta (Instagram e Facebook)"},
    "tiktok":    {"lufs": -14.0, "margem": 1.5, "pico": -1.0, "nota": "TikTok e Kwai"},
    "youtube":   {"lufs": -14.0, "margem": 1.5, "pico": -1.0, "nota": "YouTube e Shorts (o YouTube só abaixa o que vier mais alto)"},
    "web":       {"lufs": -16.0, "margem": 1.5, "pico": -1.0, "nota": "página de vendas, VSL no player próprio"},
    "podcast":   {"lufs": -16.0, "margem": 1.0, "pico": -1.0, "nota": "áudio falado, fones"},
    "broadcast": {"lufs": -23.0, "margem": 1.0, "pico": -1.0, "nota": "TV (EBU R128)"},
}
PADRAO = "meta"


def alvo(destino: str | None) -> dict:
    d = (destino or PADRAO).lower()
    if d not in DESTINOS:
        raise SystemExit(f"destino '{destino}' desconhecido. Use um de: {', '.join(DESTINOS)}")
    return dict(DESTINOS[d], nome=d)
