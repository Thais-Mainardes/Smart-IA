@echo off
rem ==========================================================
rem  SMART STOCK MANAGER - de dois cliques neste arquivo
rem  Na primeira vez ele prepara tudo (leva 1 ou 2 minutos).
rem ==========================================================
setlocal
title Smart Stock Manager
cd /d "%~dp0ai"

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY goto sem_python

if exist "venv\Scripts\python.exe" goto dependencias
echo.
echo  Preparando o Python (so na primeira vez)...
%PY% -m venv venv
if errorlevel 1 goto erro_venv

:dependencias
fc /b requirements.txt "venv\.instalado" >nul 2>nul
if not errorlevel 1 goto iniciar
echo.
echo  Instalando as bibliotecas (so quando elas mudam)...
"venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto erro_pip
copy /y requirements.txt "venv\.instalado" >nul

:iniciar
"venv\Scripts\python.exe" iniciar.py
if errorlevel 1 pause
exit /b

:sem_python
echo.
echo  Nao encontrei o Python neste computador.
echo  Instale em https://www.python.org/downloads/
echo  e marque a opcao "Add python.exe to PATH" na instalacao.
echo.
pause
exit /b 1

:erro_venv
echo.
echo  Nao consegui criar o ambiente do Python. Apague a pasta ai\venv e tente de novo.
pause
exit /b 1

:erro_pip
echo.
echo  Nao consegui instalar as bibliotecas. Confira a internet e tente de novo.
pause
exit /b 1
