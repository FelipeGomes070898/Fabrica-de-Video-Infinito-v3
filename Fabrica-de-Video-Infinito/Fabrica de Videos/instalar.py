#!/usr/bin/env python3
"""Instalador da Fábrica de Vídeos: a Fábrica de Vídeos (skill editor-video, com a direção de edição dentro) e o HyperFrames.

Rode dentro desta pasta:   uv run --no-project python instalar.py
Não usa sudo e não pede senha de administrador: o que precisa ser baixado vai para ~/.editor-video.

O que ele faz, nesta ordem:
  1. confere se o computador é aceito;
  2. ffmpeg e ffprobe: usa os do sistema ou baixa uma versão pronta para ~/.editor-video/bin;
  3. Node (para o HyperFrames): usa o do sistema (20 ou mais novo) ou baixa para ~/.editor-video/node;
  4. deixa essas pastas no PATH dos próximos terminais (arquivo de perfil do shell ou PATH do usuário no Windows);
  5. instala a Fábrica de Vídeos (editor-video) no Claude Code e no Codex, com as dependências;
  6. tira as skills da Sala de Corte de uma instalação antiga (agora elas estão dentro da Fábrica de Vídeos);
  7. instala as skills oficiais do HyperFrames;
  8. mostra um resumo com "ok" ou "falta" em cada item.
Pode rodar de novo quantas vezes precisar: ele só refaz o que falta.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
HOME = Path.home()
BASE = HOME / ".editor-video"
BIN = BASE / "bin"
NODE_DIR = BASE / "node"
NODE_VERSAO = "22.20.0"
HYPERFRAMES = "hyperframes@0.8.79"
WIN = os.name == "nt"
MARCA = "# Fábrica de Vídeos (ffmpeg e Node sem senha)"


def diga(msg: str = "") -> None:
    print(msg, flush=True)


def rodar(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    if kw.get("capture_output") or kw.get("stdout") or kw.get("stderr"):
        kw.setdefault("encoding", "utf-8")
        kw.setdefault("errors", "replace")
    return subprocess.run([str(c) for c in cmd], text=True, **kw)


# ------------------------------------------------------------------ computador

def plataforma() -> tuple[str, str | None]:
    """(chave, problema). Chave: mac-arm, mac-intel, win-x64. Problema = motivo em português ou None."""
    sistema, maq = platform.system(), platform.machine().lower()
    if sistema == "Darwin":
        ver = platform.mac_ver()[0] or "0"
        maior = int(ver.split(".")[0] or 0)
        if maq in ("arm64", "aarch64"):
            return "mac-arm", None if maior >= 13 else f"este Mac está no macOS {ver}; precisa do 13 ou mais novo"
        return "mac-intel", None if maior >= 14 else f"este Mac Intel está no macOS {ver}; precisa do 14 ou mais novo"
    if sistema == "Windows":
        arq = " ".join(os.environ.get(k, "") for k in ("PROCESSOR_ARCHITECTURE", "PROCESSOR_ARCHITEW6432")).upper()
        if "ARM" in arq or maq in ("arm64", "aarch64"):
            return "win-arm", "Windows em processador ARM não é aceito (a transcrição não tem versão pra ele)"
        return "win-x64", None
    return "outro", "só Mac e Windows são aceitos"


def pastas_no_path() -> list[Path]:
    return [NODE_DIR if WIN else NODE_DIR / "bin", BIN]


def por_no_path() -> None:
    atual = os.environ.get("PATH", "").split(os.pathsep)
    for pasta in pastas_no_path():
        if str(pasta) not in atual:
            os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")


def achar_uv() -> str | None:
    achado = shutil.which("uv")
    if achado:
        return achado
    exe = "uv.exe" if WIN else "uv"
    for cand in (HOME / ".local" / "bin" / exe, HOME / ".cargo" / "bin" / exe,
                 Path("/opt/homebrew/bin/uv"), Path("/usr/local/bin/uv")):
        if cand.is_file():
            return str(cand)
    return None


def baixar(url: str, destino: Path) -> None:
    """Baixa com o curl do sistema (vem no macOS e no Windows 10/11), que usa os certificados do sistema."""
    curl = shutil.which("curl") or ("curl.exe" if WIN else "curl")
    r = rodar([curl, "-fL", "--retry", "3", "-o", destino, url], capture_output=True)
    if r.returncode != 0 or not destino.is_file():
        raise RuntimeError(f"não consegui baixar {url}: {(r.stderr or '').strip()[-300:]}")


# ------------------------------------------------------------------ ffmpeg

def garantir_ffmpeg(uv: str) -> tuple[bool, str]:
    por_no_path()
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return True, "já estava instalado"
    diga("Baixando o ffmpeg (uns 30 segundos)...")
    codigo = ("from static_ffmpeg import run; a, b = run.get_or_fetch_platform_executables_else_raise(); "
              "print(a); print(b)")
    r = rodar([uv, "run", "--no-project", "--with", "static-ffmpeg", "python", "-c", codigo], capture_output=True)
    linhas = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    if r.returncode != 0 or len(linhas) < 2:
        return False, "o download do ffmpeg falhou: " + (r.stderr or "").strip()[-300:]
    BIN.mkdir(parents=True, exist_ok=True)
    for origem in linhas[-2:]:
        o = Path(origem)
        alvo = BIN / o.name
        shutil.copy2(o, alvo)
        alvo.chmod(alvo.stat().st_mode | 0o755)
    por_no_path()
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return True, f"baixado em {BIN}"
    return False, "baixei o ffmpeg mas ele não roda neste computador"


# ------------------------------------------------------------------ Node

def versao_node(node: str) -> int:
    try:
        v = rodar([node, "--version"], capture_output=True, timeout=20).stdout.strip().lstrip("v")
        return int(v.split(".")[0])
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def garantir_node(chave: str) -> tuple[bool, str]:
    por_no_path()
    node = shutil.which("node")
    if node and versao_node(node) >= 20:
        return True, f"versão {versao_node(node)} já instalada ({node})"
    arquivo = {"mac-arm": f"node-v{NODE_VERSAO}-darwin-arm64.tar.gz",
               "mac-intel": f"node-v{NODE_VERSAO}-darwin-x64.tar.gz",
               "win-x64": f"node-v{NODE_VERSAO}-win-x64.zip"}.get(chave)
    if not arquivo:
        return False, "sem Node pronto para este computador"
    diga("Baixando o Node (uns 50 MB, 1 ou 2 minutos)...")
    BASE.mkdir(parents=True, exist_ok=True)
    pacote = BASE / arquivo
    baixar(f"https://nodejs.org/dist/v{NODE_VERSAO}/{arquivo}", pacote)
    temp = BASE / "node_novo"
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir()
    if arquivo.endswith(".zip"):
        with zipfile.ZipFile(pacote) as z:
            z.extractall(temp)
    else:
        with tarfile.open(pacote) as t:
            t.extractall(temp)
    dentro = next(temp.iterdir())
    shutil.rmtree(NODE_DIR, ignore_errors=True)
    shutil.move(str(dentro), str(NODE_DIR))
    shutil.rmtree(temp, ignore_errors=True)
    pacote.unlink(missing_ok=True)
    por_no_path()
    node = shutil.which("node")
    if node and versao_node(node) >= 20:
        return True, f"versão {NODE_VERSAO} baixada em {NODE_DIR}"
    return False, "baixei o Node mas ele não roda"


# ------------------------------------------------------------------ PATH permanente

def gravar_path() -> str:
    if os.environ.get("FABRICA_NAO_GRAVAR_PATH") == "1":
        return "PATH não gravado (modo de teste)"
    if WIN:
        # Escrita segura: lê o PATH do usuário direto do registro, guarda uma cópia, só ACRESCENTA as pastas
        # que faltam e nunca grava um valor menor ou vazio no lugar do antigo.
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
                try:
                    antigo, tipo = winreg.QueryValueEx(k, "Path")
                except FileNotFoundError:
                    antigo, tipo = "", winreg.REG_EXPAND_SZ
                if not isinstance(antigo, str):
                    return "não mexi no PATH do usuário (formato inesperado)"
                partes = [x for x in antigo.split(";") if x]
                faltam = [str(d) for d in pastas_no_path() if not any(x.rstrip("\\").lower() == str(d).rstrip("\\").lower() for x in partes)]
                if not faltam:
                    return "PATH já estava gravado"
                backup = HOME / ".editor-video" / "path-usuario-antes.txt"
                backup.parent.mkdir(parents=True, exist_ok=True)
                if not backup.exists():
                    backup.write_text(antigo, encoding="utf-8")
                novo = ";".join(faltam + partes)
                if not novo or len(novo) < len(antigo.strip(";")) or novo.split(";")[len(faltam):] != partes:
                    return "não mexi no PATH do usuário (conferência de segurança falhou)"
                winreg.SetValueEx(k, "Path", 0, tipo if tipo in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) else winreg.REG_EXPAND_SZ, novo)
        except OSError as e:
            return f"não consegui gravar o PATH do usuário ({e.__class__.__name__})"
        try:  # avisa o Windows para os próximos terminais enxergarem o PATH novo
            import ctypes
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
        except Exception:  # noqa: BLE001
            pass
        return "PATH do usuário atualizado (cópia do anterior em ~/.editor-video/path-usuario-antes.txt)"
    linha = 'export PATH="$HOME/.editor-video/bin:$HOME/.editor-video/node/bin:$PATH"'
    gravados = []
    for nome in (".zshrc", ".zprofile", ".bash_profile"):
        arq = HOME / nome
        if nome == ".bash_profile" and not arq.exists():
            continue
        texto = arq.read_text(encoding="utf-8") if arq.exists() else ""
        if MARCA in texto or ".editor-video/bin" in texto:
            continue
        with arq.open("a", encoding="utf-8") as f:
            f.write(("\n" if texto and not texto.endswith("\n") else "") + f"\n{MARCA}\n{linha}\n")
        gravados.append(nome)
    return ("PATH gravado em " + ", ".join(gravados)) if gravados else "PATH já estava gravado"


# ------------------------------------------------------------------ skills

def destinos() -> list[Path]:
    claude = Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser() if os.environ.get("CLAUDE_CONFIG_DIR") else HOME / ".claude"
    codex = Path(os.environ["CODEX_HOME"]).expanduser() if os.environ.get("CODEX_HOME") else HOME / ".codex"
    return [base / "skills" for base in (claude, codex) if base.is_dir()]


def instalar_fabrica(uv: str) -> tuple[bool, str]:
    diga("Instalando a Fábrica de Vídeos e as dependências (5 a 10 minutos na primeira vez)...")
    r = rodar([uv, "run", "--no-project", "python", AQUI / "editor-video" / "install.py"], cwd=AQUI / "editor-video")
    return (r.returncode == 0, "instalado" if r.returncode == 0 else "o instalador da Fábrica de Vídeos avisou um problema (veja acima)")


# Skills que as versões de 27/09/2026 instalavam separadas e que agora estão dentro do editor-video.
SALA_ANTIGA = ("sala-de-corte", "sc-animacao-no-momento", "sc-aplicar-referencia", "sc-corte-seco",
               "sc-direcao-por-blocos", "sc-moldura-e-tela-verde", "sc-referencia-medida", "sc-som-e-trilha")


def tirar_sala_antiga(dests: list[Path]) -> tuple[bool, str]:
    """Apaga as skills da Sala de Corte de uma instalação antiga, pra IA não ter duas instruções pro mesmo
    trabalho. Só apaga pasta com esse nome E com o SKILL.md dela (name: igual ao nome da pasta)."""
    tiradas = 0
    for dest in dests:
        for nome in SALA_ANTIGA:
            alvo = dest / nome
            skill = alvo / "SKILL.md"
            if not skill.is_file():
                continue
            cabeca = skill.read_text(encoding="utf-8", errors="replace")[:400]
            if f"name: {nome}" not in cabeca:
                continue
            shutil.rmtree(alvo, ignore_errors=True)
            tiradas += 1
    return True, (f"{tiradas} skills antigas tiradas (agora estão dentro da Fábrica de Vídeos)" if tiradas
                  else "nada antigo pra tirar")


def instalar_hyperframes() -> tuple[bool, str]:
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        return False, "sem npx (o Node não ficou pronto)"
    if not shutil.which("git"):
        return False, "falta o Git (programa que baixa código). Instale como diz o INSTALAR.md (etapa 3b) e rode de novo"
    diga("Instalando as skills do HyperFrames (1 ou 2 minutos)...")
    # o HyperFrames baixa as skills do GitHub; uma queda de rede no meio dá erro de "clone". Tenta 3 vezes.
    for tentativa in range(3):
        r = rodar([npx, "--yes", HYPERFRAMES, "skills", "update"], capture_output=True, cwd=HOME, timeout=900,
                  input="\n")
        saida = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode == 0:
            break
        if "git not found" in saida.lower():
            return False, "falta o Git (programa que baixa código). Instale como diz o INSTALAR.md (etapa 3b) e rode de novo"
        if tentativa < 2:
            diga("A internet oscilou no download das skills do HyperFrames. Tentando de novo...")
            time.sleep(10)
    if r.returncode != 0:
        return False, ("não consegui baixar as skills do HyperFrames do GitHub depois de 3 tentativas (internet ou "
                       "GitHub fora do ar). Rode o instalador de novo daqui a pouco. Detalhe: " + saida[-200:])
    # Sem o comando `claude` no PATH, o HyperFrames instala só em ~/.agents/skills (que o Codex lê).
    # O Claude Code só lê ~/.claude/skills: copia pra lá o que não estiver.
    agentes = HOME / ".agents" / "skills"
    nomes = sorted(p.name for p in agentes.iterdir()
                   if p.is_dir() and (p.name.startswith("hyperframes") or p.name == "media-use")) if agentes.is_dir() else []
    claude = Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser() if os.environ.get("CLAUDE_CONFIG_DIR") else HOME / ".claude"
    copiadas = 0
    if nomes and claude.is_dir():
        destino = claude / "skills"
        destino.mkdir(parents=True, exist_ok=True)
        for nome in nomes:
            if not (destino / nome / "SKILL.md").is_file():
                shutil.rmtree(destino / nome, ignore_errors=True)
                shutil.copytree(agentes / nome, destino / nome, symlinks=False)
                copiadas += 1
    if not nomes:
        return False, "o HyperFrames terminou mas não achei as skills dele"
    return True, f"{len(nomes)} skills oficiais" + (f" (copiei {copiadas} pro Claude Code)" if copiadas else "")


# ------------------------------------------------------------------ principal

def main() -> int:
    diga("Fábrica de Vídeos · instalador")
    diga("")
    chave, problema = plataforma()
    if problema:
        diga(f"Este computador não é aceito: {problema}.")
        diga("Se você comprou e não consegue usar, peça o reembolso pela plataforma de pagamento.")
        return 2
    uv = achar_uv()
    if not uv:
        diga("Falta o uv. Instale com o comando do INSTALAR.md (etapa 3) e rode de novo.")
        return 2
    if not shutil.which("git"):
        diga("Falta o Git (programa que baixa código; o HyperFrames precisa dele).")
        diga("Instale como diz o INSTALAR.md (etapa 3b), feche e abra o terminal e rode de novo.")
        return 2
    if not destinos():
        diga("Não achei o Claude Code (pasta .claude) nem o Codex (pasta .codex) neste computador.")
        diga("Abra o Claude Code ou o Codex pelo menos uma vez e rode o instalador de novo.")
        return 2

    itens: list[tuple[str, bool, str]] = []
    for nome, passo in (("ffmpeg", lambda: garantir_ffmpeg(uv)), ("Node", lambda: garantir_node(chave))):
        try:
            ok, nota = passo()
        except Exception as e:  # noqa: BLE001  (explicar em português em vez de despejar o erro)
            ok, nota = False, str(e)[-300:]
        itens.append((nome, ok, nota))
    itens.append(("PATH", True, gravar_path()))
    dests = destinos()
    ok_fab, nota_fab = instalar_fabrica(uv)
    itens.append(("Fábrica de Vídeos", ok_fab, nota_fab))
    ok_sala, nota_sala = tirar_sala_antiga(dests)
    itens.append(("Versão antiga", ok_sala, nota_sala))
    try:
        ok_hf, nota_hf = instalar_hyperframes()
    except Exception as e:  # noqa: BLE001
        ok_hf, nota_hf = False, str(e)[-300:]
    itens.append(("HyperFrames", ok_hf, nota_hf))

    diga("")
    diga("Resumo")
    for nome, ok, nota in itens:
        diga(f"  {'ok   ' if ok else 'falta'} {nome}: {nota}")
    diga("")
    if all(ok for _, ok, _ in itens):
        diga("Pronto. Abra uma conversa NOVA e peça: \"edita o vídeo de teste que está na pasta Fabrica de Videos/teste\".")
        diga("A primeira transcrição baixa o modelo de voz (uns 1,6 GB), só uma vez.")
        return 0
    diga("Falta pouco: resolva os itens marcados como \"falta\" e rode o instalador de novo.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
