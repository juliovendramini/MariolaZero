@echo off
rem Grava fotos + mascaras da camera de linha nas quatro pistas feitas de foto (para treinar rede de segmentacao).
rem Cada pista roda 4 min de simulacao, sem janela, com o exemplo_aluno\grava_passeio.py (zigue-zague).
rem Uso: GravarFotos.bat [pasta]  (padrao: dados_sim, dentro desta pasta). Outras opcoes vao para o simulador,
rem      por exemplo: GravarFotos.bat dados_sim --semente 2
setlocal
set "RAIZ=%~dp0"
set "PASTA=%~1"
if "%PASTA%"=="" set "PASTA=%RAIZ%dados_sim"
shift
set "MAIS="
:junta
if "%~1"=="" goto roda
set "MAIS=%MAIS% %1"
shift
goto junta
:roda
for %%m in (pista_competicao_a pista_competicao_b pista_competicao_c pista_treino_competicao) do (
    echo.
    echo ==== %%m ====
    call "%RAIZ%Simulador.bat" --robo robo_4x4_camera.json --programa "%RAIZ%exemplo_aluno\grava_passeio.py" --mapa "%RAIZ%mapas\%%m.json" --sem-janela --velocidade 8 --tempo 240 --grava-camera "%PASTA%" %MAIS%
)
echo.
echo Fotos em %PASTA%\imagens e mascaras em %PASTA%\mascaras
pause