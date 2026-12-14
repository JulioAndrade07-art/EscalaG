@echo off
title EscalaBlocos Web - Servidor Local
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m escala_web.main
) else (
    python -m escala_web.main
)
