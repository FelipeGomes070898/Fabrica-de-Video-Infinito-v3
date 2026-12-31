@echo off
setlocal
title Fabrica de Videos - instalacao
cd /d "%~dp0Fabrica de Videos"
if errorlevel 1 goto sem_pasta
if not exist "instalar.py" goto sem_pasta

set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set "PYTHONUTF8=1"
chcp 65001 >nul

echo.
echo  FABRICA DE VIDEOS - INSTALACAO
echo  Leva de 10 a 15 minutos. Nao feche esta janela.
echo.

where git >nul 2>nul
if not errorlevel 1 goto git_ok
if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
if exist "%LOCALAPPDATA%\Programs\Git\cmd\git.exe" set "PATH=%LOCALAPPDATA%\Programs\Git\cmd;%PATH%"
where git >nul 2>nul
if errorlevel 1 goto sem_git
:git_ok

where uv >nul 2>nul
if not errorlevel 1 goto uv_ok
echo  Passo 1 de 2: baixando o uv, programa que roda o instalador...
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
where uv >nul 2>nul
if errorlevel 1 goto sem_uv
:uv_ok

echo.
echo  Passo 2 de 2: instalando o editor...
echo.
uv run --no-project python instalar.py
if errorlevel 1 goto falhou

echo.
echo  TERMINOU SEM ERROS.
goto fim

:sem_pasta
echo  Nao achei a pasta "Fabrica de Videos" ao lado deste arquivo.
goto fim
:sem_git
echo  Nao achei o Git neste computador. Nada foi instalado.
goto fim
:sem_uv
echo  Nao consegui instalar o uv. Confira a internet e tente de novo.
goto fim
:falhou
echo.
echo  FALTOU ALGUMA COISA. Leia a mensagem acima.
goto fim

:fim
echo.
echo  Tire um print desta janela e mande para o Claude.
echo.
pause
