@echo off
rem Cria um ladrilho proprio (pista de treino) a partir de um desenho.
rem   1. Rode este arquivo sem nada: ele grava os modelos para desenhar em ladrilhos_proprios\modelos
rem      (1x1, 2x1 e 2x2) e abre a pasta. Abra um modelo no Paint, desenhe a linha em preto por cima das
rem      marcas cinza e salve com outro nome (ex.: minha_curva.png).
rem   2. Arraste a imagem desenhada para cima deste arquivo (ou: NovoLadrilho.bat minha_curva.png).
rem      O ladrilho entra no fim da paleta do editor do simulador.
rem Outras opcoes vao para o ladrilho_proprio.py novo: --tamanho 2x2, --nome meu_ladrilho, --refaz.
rem Usa o Python do pacote portatil (pasta portatil\python) quando ele existe; senao, o Python do PC.
setlocal
set "RAIZ=%~dp0"
set "PY=%RAIZ%portatil\python\python.exe"
if exist "%PY%" (
    set "PYTHONHOME="
    set "PYTHONPATH="
    set "PYTHONNOUSERSITE=1"
) else (
    set "PY=python"
)
if "%~1"=="" (
    for %%t in (1x1 2x1 2x2) do "%PY%" "%RAIZ%ferramentas\ladrilho_proprio.py" modelo %%t
    start "" "%RAIZ%ladrilhos_proprios\modelos"
    pause
    exit /b
)
"%PY%" "%RAIZ%ferramentas\ladrilho_proprio.py" novo %* --abre
pause
