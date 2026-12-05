@echo off
rem Compila o mariolaZeroFirmware pelo arduino-cli, sem instalar a placa: a pasta deste .bat faz o papel
rem do "sketchbook" e a definicao da placa vem de hardware\mariola\avr\boards.txt.
rem Precisa do pacote "Arduino AVR Boards" (arduino:avr, testado com o 1.8.6) instalado no arduino-cli.
rem Saida: build\mariolaZeroFirmware.ino.hex (gravar pela serial) e ...with_bootloader.hex (ICSP).
setlocal
cd /d "%~dp0"
set "CLI=arduino-cli"
where arduino-cli >nul 2>nul || set "CLI=C:\Arduino\arduino-cli.exe"
if defined ARDUINO_CLI set "CLI=%ARDUINO_CLI%"
set "ARDUINO_DIRECTORIES_USER=%~dp0."
"%CLI%" compile -b mariola:avr:mariola328pb --output-dir build .
if errorlevel 1 (echo. & echo ERRO ao compilar.) else (certutil -hashfile build\mariolaZeroFirmware.ino.hex MD5 | findstr /v ":")
if not defined SEM_PAUSA pause
