# MariolaZero Board

Placa do brick **Mariola**: recebe um **Banana Pi M4 Zero** (Linux) e põe junto um **ATmega328PB**
para os motores com encoder, os servos e os LEDs, um hub USB com conversores seriais, conversores de
nível para os sensores de 5 V e uma fileira de conectores JST-XH. É a placa dos robôs das equipes
Titãs da Robótica (Ifes Campus Colatina) na RoboCupJunior Rescue Line e Rescue Maze.

![Placa montada](../documentação/placaBrick.jpeg)

Projeto em **EAGLE 9**: placa de 2 camadas, 103,5 × 65 mm, 1,6 mm.

## Arquivos

| Arquivo | O que é |
|---|---|
| [`MariolaZeroBoard.sch`](MariolaZeroBoard.sch) | esquemático (EAGLE 9), 3 folhas A3 |
| [`MariolaZeroBoard.brd`](MariolaZeroBoard.brd) | placa (EAGLE 9). Abra os dois juntos para o EAGLE manter a ligação entre eles |
| [`esquematico.pdf`](esquematico.pdf) | o esquemático para ler sem o EAGLE |
| [`fabricacao/MariolaZeroBoard_gerber.zip`](fabricacao/MariolaZeroBoard_gerber.zip) | Gerbers e furação, prontos para mandar ao fabricante (os mesmos arquivos estão soltos em [`fabricacao/gerber/`](fabricacao/gerber/)) |
| [`fabricacao/bom_jlcpcb.csv`](fabricacao/bom_jlcpcb.csv) | lista de materiais com os códigos LCSC, para a montagem na JLCPCB |
| [`fabricacao/cpl_jlcpcb.csv`](fabricacao/cpl_jlcpcb.csv) | posição das peças SMD (coordenadas do EAGLE, em mm) |

As bibliotecas das peças estão dentro do `.sch` e do `.brd` (o EAGLE guarda uma cópia no projeto),
então não é preciso instalar nenhuma. O KiCad também abre o projeto (**Arquivo → Importar → Projeto
do EAGLE**).

## O que tem na placa

| Bloco | Peças | Para quê |
|---|---|---|
| Alimentação | `BAT`, LM2596, MT3608 | bateria 2S (VBAT); **5 V** pelo step-down LM2596 (Banana Pi, servos, LEDs, sensores); tensão dos motores pelo step-up MT3608, só para as pontes H (a rede se chama `12V`, mas de fábrica dá 9,4 V; ver [Tensão dos motores](#tensão-dos-motores-r_volt)); conector `VOLTIMETRO` com o VBAT |
| Microcontrolador | ATmega328PB, cristal de 16 MHz | motores, encoders, servos e LEDs. Código do firmware em [`mariolaZeroFirmware/`](../mariolaZeroFirmware/), `.hex` e gravação num brick em [`firmware/mariola/`](../firmware/mariola/); gravação pelo conector `SPI` (ICSP: RESET, MOSI, MISO, SCK) |
| Motores | 4 × L9110S, 4 × BC848 | `M1` e `M2` com encoder (o sinal passa por um transistor e chega ao ATmega em 5 V), `M3` e `M4` sem encoder |
| Header amarelo | 6 colunas SINAL/5V/GND | SERVO 1–4, fita de LEDs RGB, DEBUG/PWM (ventoinha ou buzzer) |
| Hub USB | SL2.1A + 4 × CH340N | a USB do Banana Pi (pelo FPC) vira 4 seriais: uma para o ATmega e três para os conectores SERIAL 1–3 (`PS1`–`PS3`). O conector `USB` está ligado na mesma entrada do hub, de propósito: com ele a placa funciona com outro computador que não tenha o FPC do Banana Pi |
| Banana Pi M4 Zero | header de 40 pinos (`JP1`) e FPC de 24 vias | o FPC traz a USB, a rede e o áudio; os conectores `REDE`, `AUDIO` e `USB2` levam isso para fora |
| Seriais 4–6 | TXS0108E | as três UARTs do Banana Pi (3,3 V) nos conectores `PS4`–`PS6` (5 V) |
| Sensores I2C | TCA9548A | 8 conectores I2C (`I2C0`–`I2C7`, marcados I2C1–I2C8 na placa), um sensor por canal |
| Pinos digitais | TXS0108E + pull-ups de 10 kΩ | 8 pinos (`B1`–`B8`) de 5 V ligados aos GPIOs do Banana Pi |
| Tela e teclado | `I2C_0` | I2C de 3,3 V direto do Banana Pi, **sem proteção** |

A pinagem de cada conector e o uso de cada um estão em
[`documentação/Conectores.md`](../documentação/Conectores.md). As bibliotecas Python que conversam
com a placa estão em [`libs/`](../libs/), e a instalação do Linux do Banana Pi em
[`INSTALACAO.md`](../INSTALACAO.md).

## Tensão dos motores (R_VOLT)

A tensão do step-up MT3608 (a rede `12V`, que alimenta as pontes H) sai do divisor do pino FB:

    Vmotores = 0,6 V × (1 + R3 / Rbaixo)        R3 = 100 kΩ (de 12V para o FB)

O `Rbaixo` (do FB para o GND) é o `R2` (6,8 kΩ, 0402, na face de cima, montado de fábrica) em
paralelo com o `R_VOLT` (1206, na face de baixo, vazio de fábrica):

* só o `R2`: **9,42 V** (como a placa vem);
* `R2` + `R_VOLT` de 22 kΩ (o valor do esquemático): **12,15 V**.

O `R_VOLT` em paralelo só **sobe** a tensão. Para ficar abaixo de 9,4 V, tire o `R2` e use o
`R_VOLT` sozinho (segunda tabela). As duas tabelas usam a conta acima com valores comerciais de
resistor (E24 = 5 %, os mais fáceis de achar; E96 = 1 %, chegam mais perto).

**Com o R2 (6,8 kΩ) soldado**, `R_VOLT` em paralelo:

| Tensão | R_VOLT calculado | E24 (5 %) | dá | E96 (1 %) | dá |
|---|---|---|---|---|---|
| 8,0 V | não dá | | | | |
| 8,5 V | não dá | | | | |
| 9,0 V | não dá | | | | |
| 9,5 V | 785 kΩ | vazio | 9,42 V | 787 kΩ | 9,50 V |
| 10,0 V | 104 kΩ | 100 kΩ | 10,02 V | 105 kΩ | 9,99 V |
| 10,5 V | 55,7 kΩ | 56 kΩ | 10,49 V | 56,2 kΩ | 10,49 V |
| 11,0 V | 38,1 kΩ | 39 kΩ | 10,96 V | 38,3 kΩ | 10,99 V |
| 11,5 V | 28,9 kΩ | 30 kΩ | 11,42 V | 28,7 kΩ | 11,51 V |
| 12,0 V | 23,3 kΩ | 22 kΩ ou 24 kΩ | 12,15 V / 11,92 V | 23,2 kΩ | 12,01 V |
| 12,5 V ⚠ | 19,5 kΩ | 20 kΩ | 12,42 V | 19,6 kΩ | 12,48 V |
| 13,0 V ⚠ | 16,8 kΩ | 16 kΩ | 13,17 V | 16,9 kΩ | 12,97 V |

**Sem o R2** (tirado da placa), `R_VOLT` sozinho:

| Tensão | R_VOLT calculado | E24 (5 %) | dá | E96 (1 %) | dá |
|---|---|---|---|---|---|
| 8,0 V | 8,11 kΩ | 8,2 kΩ | 7,92 V | 8,06 kΩ | 8,04 V |
| 8,5 V | 7,59 kΩ | 7,5 kΩ | 8,60 V | 7,68 kΩ | 8,41 V |
| 9,0 V | 7,14 kΩ | 7,5 kΩ | 8,60 V | 7,15 kΩ | 8,99 V |
| 9,5 V | 6,74 kΩ | 6,8 kΩ | 9,42 V | 6,81 kΩ | 9,41 V |
| 10,0 V | 6,38 kΩ | 6,2 kΩ | 10,28 V | 6,34 kΩ | 10,06 V |
| 10,5 V | 6,06 kΩ | 6,2 kΩ | 10,28 V | 6,04 kΩ | 10,53 V |
| 11,0 V | 5,77 kΩ | 5,6 kΩ | 11,31 V | 5,76 kΩ | 11,02 V |
| 11,5 V | 5,50 kΩ | 5,6 kΩ | 11,31 V | 5,49 kΩ | 11,53 V |
| 12,0 V | 5,26 kΩ | 5,1 kΩ | 12,36 V ⚠ | 5,23 kΩ | 12,07 V |
| 12,5 V ⚠ | 5,04 kΩ | 5,1 kΩ | 12,36 V | 4,99 kΩ | 12,62 V |
| 13,0 V ⚠ | 4,84 kΩ | 4,7 kΩ | 13,37 V | 4,87 kΩ | 12,92 V |

Cuidados:

* **Confira com o multímetro** depois de trocar (no `+` do `C11` ou nos pinos de alimentação de um
  motor). A referência do MT3608 varia de 0,588 a 0,612 V, e o resistor tem a tolerância dele: a
  tensão pode sair uns 3 % para cima ou para baixo da tabela.
* **Abaixo de ~8,5 V a tabela não vale com a bateria cheia.** O step-up só sobe a tensão: com a 2S
  carregada (8,4 V), a saída fica na tensão da bateria menos a queda do diodo `D1` (~0,4 V), e só
  passa a obedecer o divisor quando a bateria descer.
* **Capacitores de 10 V.** Os 47 µF da rede `12V` (`C5`, `C6`, `C7`, `C9`, `C28`, `C30`, `C34`;
  LCSC C96123, Samsung CL31A476MPHNNNE) são de **10 V**. Acima de ~9,5 V eles trabalham fora da
  especificação: para usar 10 V ou mais, troque por 47 µF 1206 de 16 V ou 25 V. O `C11` (2200 µF)
  também tem de ser de 16 V ou mais.
* **⚠ Acima de 12 V** passa da tensão máxima da maioria dos datasheets do L9110S (2,5 a 12 V).
* Quanto mais alta a tensão, menos corrente o step-up entrega aos motores (a mesma potência tirada
  da bateria).

## Esquemático

| Folha | Conteúdo |
|---|---|
| 1 | alimentação (bateria, 5 V, 12 V, capacitores) e motores (pontes H, encoders, conectores) |
| 2 | ATmega328PB, botões, ICSP, LED, header amarelo, hub USB e conversores USB-serial |
| 3 | conectores do Banana Pi, conversores de nível, multiplexador I2C, pinos digitais |

Redes com o mesmo nome estão ligadas, também de uma folha para outra.

![Folha 1](imagens/esquematico-1.png)
![Folha 2](imagens/esquematico-2.png)
![Folha 3](imagens/esquematico-3.png)

## Fabricar

* **Placa:** mande o `MariolaZeroBoard_gerber.zip`. Duas camadas, 1,6 mm, 103,5 × 65 mm.
* **Montagem SMD (JLCPCB):** `bom_jlcpcb.csv` e `cpl_jlcpcb.csv`. Confira a rotação das peças na
  prévia do site antes de pagar: o CPL está no padrão do EAGLE, e a JLC costuma pedir ajuste em
  algumas.
* **Solda manual:** os conectores JST-XH e JST-ZH, as barras de pinos, o conector da bateria, os
  três eletrolíticos de 2200 µF (`C10`, `C11`, `C42`).
* **Opcional:** o `R_VOLT` (1206, na face de baixo) só entra se quiser os motores numa tensão
  diferente dos 9,4 V; escolha o valor em [Tensão dos motores](#tensão-dos-motores-r_volt).

## Licença

**[Creative Commons Atribuição-NãoComercial 4.0 Internacional (CC BY-NC
4.0)](https://creativecommons.org/licenses/by-nc/4.0/deed.pt-br)** (texto em [`LICENSE`](LICENSE)).

* **Pode:** estudar, copiar, fabricar a placa para usar (na escola, na equipe, em casa), modificar e
  publicar a sua versão.
* **Tem de:** dar o crédito (nome do autor e link para este repositório) e dizer o que mudou.
* **Não pode:** vender a placa, uma versão modificada dela ou os arquivos, nem usar em produto ou
  serviço comercial. Para uso comercial, fale com o autor.

Autor: Julio Vendramini — Titãs da Robótica, Ifes Campus Colatina.
