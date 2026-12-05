# mariolaZeroFirmware

Firmware do **ATmega328PB** da [placa do Mariola](../mariolaZeroBoard/) (o "Mariola", dentro do brick).
Ele recebe os comandos do Banana Pi pela serial (conversor CH340N do hub USB, 250000 bps) e cuida de:

* 4 motores pelas pontes H L9110S: `M1` e `M2` com encoder (velocidade por PID, giro por ângulo,
  freio travado, calibração e polaridade do encoder guardadas na EEPROM, PWM máximo), `M3` e `M4`
  só por potência;
* 4 servos comuns (`SERVO 1`–`4`, pelo Timer3), as fitas de LEDs WS2812B (porta LEDs e porta 4) e a
  ventoinha **ou** o buzzer no pino 11 (Timer2);
* o botão e o LED da placa.

O outro lado da conversa é a biblioteca Python [`libs/placaMariola.py`](../libs/motores.py), que roda
no Banana Pi. O uso de cada recurso está em [`documentação/Motores.md`](../documentação/Motores.md);
o histórico das mudanças fica no comentário do começo do `.ino`.

## Arquivos

| Arquivo | O que é |
|---|---|
| `mariolaZeroFirmware.ino` | o programa principal: comandos da serial, motores, PID, calibração, EEPROM |
| `led.h` | fitas de LEDs WS2812B (envio em assembly, com as interrupções desligadas) |
| `buzzer.h` | buzzer pelo Timer2 sem travar o resto (notas, varreduras, melodias) |
| `Servo.h`, `Servo.cpp` | servos pelo Timer3 (biblioteca Servo do Arduino, modificada; LGPL-2.1) |
| `SoftwareSerial.h`, `.cpp` | serial de depuração, só envio, no pino 11 (SoftwareSerial do Arduino, modificada; LGPL-2.1) |
| `PID_v1.h`, `PID_v1.cpp` | PID dos motores (Arduino PID Library 1.2.1, modificada; MIT) |
| `hardware/mariola/avr/` | a definição da placa para a IDE do Arduino e o arduino-cli (ver abaixo) |
| `compila.bat` | compila pelo arduino-cli, no Windows |

O `.hex` pronto para gravar num brick fica em [`firmware/mariola/`](../firmware/mariola/), com o
script de gravação e as instruções.

## Compilar

O ATmega328PB não vem na lista de placas da IDE do Arduino. A pasta `hardware/mariola/avr/`
acrescenta a placa **Mariola (ATmega328PB)**, a 16 MHz com o bootloader Optiboot a 115200. Ela usa o
núcleo, a variante e o avrdude do pacote **Arduino AVR Boards** (`arduino:avr`), que já vem com a
IDE. Foi testada com a versão 1.8.6.

* **arduino-cli (Windows):** rode o `compila.bat`. Ele usa a definição da placa direto desta pasta,
  sem instalar nada, e grava em `build/` o `mariolaZeroFirmware.ino.hex` (para gravar pela serial)
  e o `mariolaZeroFirmware.ino.with_bootloader.hex` (para um ATmega novo, pelo ICSP). Em outro
  sistema: `ARDUINO_DIRECTORIES_USER=<esta pasta> arduino-cli compile -b mariola:avr:mariola328pb .`
* **IDE do Arduino:** copie a pasta `hardware/mariola` para `Documentos/Arduino/hardware/` (crie a
  pasta `hardware` se não existir), reabra a IDE e escolha **Ferramentas → Placa → Mariola
  (ATmega328PB)**.

Compilado assim, com o `arduino:avr` 1.8.6, o `.hex` sai igual byte a byte ao do autor.

## Gravar

* **Num brick montado:** pela serial do próprio Mariola, com o bootloader: veja
  [`firmware/mariola/LEIAME.md`](../firmware/mariola/LEIAME.md) (o RESET é na mão). A EEPROM
  (calibração dos motores) não é apagada.
* **Numa placa nova (ATmega sem bootloader):** pelo conector `SPI` (4 vias: RESET, MOSI, MISO, SCK; o GND
  e o 5 V do gravador vão num dos headers amarelos) com um gravador (USBasp ou um Arduino com o exemplo "ArduinoISP"). Na IDE:
  **Ferramentas → Programador**, depois **Gravar bootloader** (grava os fusíveis e o Optiboot), e
  então o firmware pela serial como acima. Ou grave o `...with_bootloader.hex` de uma vez com o
  avrdude (`-p atmega328pb -F`, fusíveis L `0xFF`, H `0xDA`, E `0xFD`). Esse caminho, com esta
  definição da placa, ainda não foi testado numa placa nova.

## Licença

Código sob a **[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0)**
(texto e resumo em português em [`LICENSE`](LICENSE)): pode usar, estudar, modificar e redistribuir
para fins não comerciais (pessoal, escola, equipe, pesquisa), mantendo o crédito ao autor (a linha
`Required Notice`). Não pode vender nem usar em produto comercial; para isso, fale com o autor.

As cópias modificadas das bibliotecas do Arduino continuam com as licenças delas: `Servo` e
`SoftwareSerial` em LGPL-2.1 ([`LICENCA-LGPL-2.1.txt`](LICENCA-LGPL-2.1.txt)) e `PID_v1` em MIT. O
bootloader Optiboot em `hardware/` é GPL-2.0 (o mesmo do pacote do Arduino). O `.hex` compilado leva
também o núcleo do Arduino AVR 1.8.6 (LGPL-2.1, [ArduinoCore-avr](https://github.com/arduino/ArduinoCore-avr)).
Por causa da LGPL, o `LICENSE` dá uma permissão a mais: quem recebe o firmware compilado pode trocar
as partes LGPL e recompilar para uso próprio, mesmo fora dos fins não comerciais.

Autor: Julio Vendramini, Titãs da Robótica, Ifes Campus Colatina.
