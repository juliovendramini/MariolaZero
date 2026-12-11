# Radxa ROCK S0 (RK3308B) na placa do Mariola

Estudo para trocar o Banana Pi M4 Zero pela ROCK S0 (mais barata, mesmo formato e conector de 40
pinos). **Nada aqui foi testado na S0 com a placa do Mariola.** Escrito em 08/12/2026.

**A S0 é para as equipes de entrada** (decisão do Julio, 09/12/2026) [JULIO]. O @Work não vai usar a
S0: nele só vale o Banana Pi M4 Zero com **4 GB de RAM e 32 GB de eMMC**.

## De onde vem cada informação

| marca | quer dizer |
|---|---|
| **[SCH]** | lido no `mariolaZeroBoard/MariolaZeroBoard.sch` (a placa publicada) |
| **[DTS]** | lido no Linux (master): `arch/arm64/boot/dts/rockchip/rk3308.dtsi` e `rk3308-rock-s0.dts` |
| **[ARMBIAN]** | lido no `armbian/build` (main): `config/boards/rock-s0.conf` e `patch/kernel/archive/rockchip64-6.18/overlay/` |
| **[RADXA]** | tabela do conector em `docs.radxa.com/en/rockpi/rockpis0/hardware/hardware-interface` |
| **[BPI]** | tabela do conector em `docs.banana-pi.org/en/BPI-M4_Zero/BananaPi_BPI-M4_Zero` |
| **[TESTADO]** | medido na placa (com data) |
| **[JULIO]** | dito pelo Julio |
| **[HIPÓTESE]** | dedução que ninguém conferiu |

O `contexto_app_20261208.md` desta pasta é o resumo das conversas do projeto do app do Claude ("Armbian
personalizado para placas como bananapi m4zero e radxa rock s0 para a placa mariola"). Ele foi escrito
de resumos de conversa, sem o esquemático, sem o repositório e sem o device tree, e o inventário de
hardware e as seriais dele estão errados (a própria conversa confirmou). Valem dele: a seção 6 (lições
do M4 Zero, que vieram de depuração com medição) e as decisões de software das seções 5.4 e 5.5.

Única coisa da S0 no git: o commit `379132f` (19/06/2026) pôs no `exemplos/05-pinosDigitais` os números
72, 70, 71, 19, 139, 75, 81 e 18 como P1-P8 da S0. **Estão errados** (19, 139 e 81 nem estão no
conector; ninguém sabe de onde vieram). O mesmo commit fez o menu procurar IP em `wlx`/`enx` e o
`menuPrincipal/envia.bat` ir para 192.168.2.130.

## A placa do Mariola [SCH]

* Hub USB **SL2.1A** (um só, 4 portas). Entrada (`DP`/`DM`): o FPC de 24 vias do Banana Pi **ou** o
  conector JST `USB` da placa (mesma rede, de propósito, para usar a placa sem o FPC).
* As 4 portas do hub estão **todas ocupadas**, cada uma por um **CH340N**: `SERIAL1` (ATmega328PB),
  `SERIAL2`, `SERIAL3` e `SERIAL4` (conectores PS1-PS3).
* 4 pontes **L9110**, ATmega328PB, TCA9548A (mux I2C), 2 TXS0108 (nível 3,3 V ↔ 5 V para as seriais
  do SBC e os pinos P1-P8), LM2596, MT3608.
* `REDE` (TXP/TXN/RXP/RXN), `AUDIO` (L_OUT/R_OUT) e a segunda USB (`USB2`) vêm **só do FPC**. A placa
  não tem RJ45 nem magnetics (o `REDE` é um JST de 4 pinos).

A S0 não tem o FPC. Com ela, a placa fica sem rede, sem áudio e sem a segunda USB, e o hub só funciona
se a USB da S0 for ligada no JST `USB`.

## Decisões do Julio (08/12/2026) [JULIO]

* A S0 vai com **esta placa** (a publicada); nesta versão não há áudio, e tudo bem.
* A S0 tem **duas USB**: uma vai para o hub da placa pelo JST `USB`, a outra fica num **conector XH
  só para a câmera**.
  * O `USB` é o XH que fica **embaixo do FPC** (no `.brd`, na mesma posição do `BANANAPI_M1`): é a
    mesma rede da USB do FPC que entra no hub SL2.1A, deixada de propósito para essa adaptação.
  * O `USB2` (o outro XH, ao lado) é a **segunda USB do FPC** e só se liga ao FPC: com a S0 ele fica
    morto. A câmera não vai nele; vai no XH da segunda USB da S0.
* A **rede** sai do conector da própria S0 direto para um **conversor RJ45** (não passa pela placa).

## O conector de 40 pinos

O que a placa usa do JP1, o que é no Banana Pi e o que seria na S0. Linha GPIO da S0 =
banco × 32 + grupo × 8 + número (GPIO2_A7 = 64 + 0 + 7 = 71); no `libgpiod` é o `gpiochip` do banco e
a linha `grupo × 8 + número` dentro dele (o número do `gpiochipN` pode não ser o do banco: achar pelo
rótulo, `gpioinfo`).

| pino | rede [SCH] | uso no Mariola | BPi M4 Zero [BPI] | ROCK S0 [RADXA]/[DTS] | situação na S0 |
|---|---|---|---|---|---|
| 3 / 5 | `SDA4`/`SCK4` → `I2C_0` | tela + teclado | TWI0 (PI6/PI5) | GPIO0_B3/B4 = **i2c1** | precisa de overlay (ver I2C) |
| 7 | `PWM1` | nada (a rede só vai ao JP1) | PWM2 (PI12) | GPIO2_B5 (sem PWM) | — |
| 8 / 10 | `RX1_3`/`TX1_3` → PS4 | serial | UART4 TX/RX (PI13/PI14) | GPIO2_A1/A0 = **uart0** TX/RX | é o **console** da S0 (ver seriais) |
| 11 / 13 | `RX5_3`/`TX5_3` → PS6 | serial | UART5 TX/RX (PH2/PH3) | GPIO2_B6 / GPIO2_A3 | **sem UART** nesses pinos |
| 12 | `N$15` | nada | PI1 | GPIO2_B1 | — |
| 15 | `GP2_3` → B8 | **P8** | PI11 (267) | GPIO0_C1 (17) | uart3 m1 RX, PWM5 |
| 23 / 24 | `TX2_3`/`RX2_3` → PS5 | serial | PH6 RX / PH5 TX | GPIO1_D0 RX / GPIO1_D1 TX = **uart1** | ok (overlay `uart1`) |
| 27 / 28 | `SDA3`/`SCK3` → TCA9548A | mux dos sensores | TWI1 (PI8/PI7) | GPIO0_B7/C0 = **i2c3 m0** | precisa de overlay (ver I2C) |
| 29 | `GP3_3` → B7 | **P7** | PI10 (266) | GPIO2_C0 (80) | PWM11 |
| 31 | `GP4_3` → B6 | **P6** | PI9 (265) | GPIO2_B2 (74) | PWM8 |
| 32 | `GP8_3` → B5 | **P5** | PH4 (228) | GPIO2_B4 (76) | PWM10 |
| 33 | `GP5_3` → B4 | **P4** | PH10 (234) | GPIO0_C2 (18) | uart3 m1 TX, PWM6 |
| 36 | `GP9_3` → B3 | **P3** | PC7 (71) | GPIO2_A6 (70) | |
| 38 | `GP6_3` → B2 | **P2** | PI4 (260) | GPIO2_A5 (69) | |
| 40 | `GP7_3` → B1 | **P1** | PI3 (259) | GPIO2_A7 (71) | |

* P1-P8 = B1-B8 é a ordem dos conectores da placa; bate com os pinos do Banana Pi da
  `documentação/PinosDigitais.md` e da lib (P1 = PI3 no pino 40, P6 = PI9 no 31, P7 = PI10 no 29) e
  com o P8 no PWM1 do PI11 (`pwm1-pi11`). A tabela da Banana Pi diz "PH11" no pino 15 e "3.3V" no 36;
  pela placa e pela lib, são PI11 e PC7. **[HIPÓTESE]** até conferir com um LED.
* Pinos 8/10, 23/24: a fiação da placa bate com a S0 (o TX da S0 está no mesmo pino que o TX do
  Banana Pi nos dois pares). Não precisa inverter nada.

## Seriais

**Decisão do Julio (08/12/2026) [JULIO]:** as seriais que saem direto do SBC pelo conversor de nível
(PS4, PS5 e PS6) podem ficar sem funcionar como serial do robô na S0. O **PS4 (pinos 8/10) fica como
debug**, com o console da S0, que já é o que ela faz. Não precisa mexer no console nem no carregador
da memória.

* Para ler o console pelo PS4: adaptador USB-serial a **1500000** bauds. O PS4 está do lado de **5 V**
  do TXS0108 (`TXS108_2`: VCCA = 3,3 V, VCCB = 5 V) [SCH], então o adaptador tem de aceitar 5 V no RX
  (adaptador de 5 V, ou com jumper em 5 V). Que o TXS0108 passa 1,5 Mbaud sem problema é
  **[HIPÓTESE]** (o datasheet dá bem mais que isso, mas não foi medido nesta placa).
* O **PS5 (pinos 23/24) pode funcionar** como serial com o overlay `uart1`, de bônus.
* O **PS6 (pinos 11/13) não funciona** na S0.

* **8/10 = uart0 = console da S0** [DTS]/[ARMBIAN]: `stdout-path = "serial0:1500000n8"`,
  `SERIALCON="ttyS0"`, e o blob da DDR (`rk3308_ddr_589MHz_uart0_m0_v2.07.bin`) e o U-Boot escrevem
  nela a cada boot. O que estiver ligado no PS4 recebe esse texto ao ligar. Para usar como serial do
  robô: tirar o console do kernel e do U-Boot (passar para outra UART ou ficar só com SSH) e aceitar
  (ou evitar com outro blob) o que o blob da DDR escreve. **Decisão em aberto.**
* **23/24 = uart1** [DTS]: `uart1_xfer` (GPIO1_D1 TX, GPIO1_D0 RX). O `pinctrl-0` da uart1 no
  `rk3308.dtsi` pega também RTS/CTS (GPIO1_C7/C6, pinos 19/21, que a placa não usa).
* **11/13: não há UART** nesses pinos. A serial que a placa leva ao PS6 se perde.
* Os overlays do Armbian (`rk3308-uart1/2/3.dtso`) só fazem `status = "okay"`; o pino vem do
  `rk3308.dtsi`:
  * `uart2` = `uart2m0_xfer` = GPIO1_C7/C6 = **pinos 19/21** (fora da placa e em conflito com o
    RTS/CTS da uart1). **Não usar** `overlays=uart1 uart2` (o plano antigo).
  * `uart3` = `uart3_xfer` = GPIO3_B5/B4, fora do conector.
  * `uart3m1_xfer` = GPIO0_C2 TX / GPIO0_C1 RX = **pinos 33/15 = P4/P8** da placa (passam pelo
    TXS0108, como as outras seriais). Com um overlay próprio, P4/P8 viram uma serial: troca dois pinos
    digitais pela serial que falta, sem USB a mais. **[HIPÓTESE]**
* A ideia antiga para a 3ª serial (adaptador USB-serial no hub) não cabe: o hub está cheio, e a
  segunda USB da S0 fica com a câmera.

## I2C

* Tela e teclado (pinos 3/5) = **i2c1**; mux (27/28) = **i2c3** com o `pinctrl` padrão (`i2c3m0_xfer`)
  [DTS].
* A `rk3308-rock-s0.dts` não liga nenhum I2C e o Armbian não tem overlay de I2C para o rk3308
  [ARMBIAN]. São precisos dois overlays próprios.
* Os números dos barramentos mudam (o `rk3308.dtsi` tem `aliases` `i2c0`..`i2c3`, então devem virar
  `/dev/i2c-1` e `/dev/i2c-3` **[HIPÓTESE]**); as `libs/` usam 0 (tela/teclado) e 1 (mux).

## USB da S0

* No device tree há **duas** portas [DTS]: a host (`u2phy_host` + EHCI/OHCI, ligada) e a OTG
  (`usb20_otg`, `dr_mode = "peripheral"`). O overlay `otg-host` do Armbian só põe a OTG como host.
* Como as duas vão ser usadas como host (hub e câmera), a OTG tem de virar host. **O Julio já mudou
  o DTS** para tirar o modo OTG (08/12/2026) [JULIO], em vez de usar o overlay `otg-host`. Falta
  trazer esse DTS (ou o diff) para esta pasta quando houver acesso à placa.
* Falta saber qual porta física é qual (a USB-A dessoldada era a host ou a OTG?). Isso decide em qual
  delas fica o hub e em qual a câmera; `lsusb -t` mostra em que barramento cada uma aparece. A OTG
  (dwc2) costuma ser a mais chata com hub e muitos dispositivos; **[HIPÓTESE]**: preferir o hub na
  porta host (EHCI) e a câmera na OTG.
* O jumper no lugar do resistor de 22 Ω de D+/D- ficou (risco de falha intermitente; repor 22-33 Ω).
  [JULIO, via conversa do app]

## Outras coisas lidas nas fontes

* `vdd_core` é um **regulador por PWM** (`pwm-regulator` no `pwm0`, 0,827 a 1,34 V) [DTS], não o PMIC
  RK805 que o documento antigo diz. A conclusão continua: a tensão segue a tabela OPP por software,
  sem mexer em resistor. Overlays de frequência no Armbian: `rk3308-b@1.3ghz` (o RK3308B do Julio),
  `rk3308-bs`, `rk3308-bs@1.3ghz` [ARMBIAN].
* O `rock-s0.conf` do Armbian [ARMBIAN]: U-Boot `v2026.07` por binman, `extraargs=cma=16M` já
  gravado no `armbianEnv.txt` (para a RAM pequena), `fdt_addr_r=0x08000000` e
  `ramdisk_addr_r=0x0a000000` (no U-Boot 2026.07 o kernel de ~38 MB pisava no DTB na S0 de 256 MB),
  kernel `current` e `edge`, `HAS_VIDEO_OUTPUT="no"`, `OVERLAY_PREFIX_BOARD="rk3308"`. Há também os
  overlays `rk3308-otg-host`, `rk3308-pcm5102a` e `rk3308-s0-ext-antenna`, e há pastas de patch
  `rockchip64-7.3` e `7.4` além da `6.18`.
* Wi-Fi: `brcm,bcm43430a1-fmac` no SDIO; Bluetooth na `uart4` [DTS].
* Rede: PHY RTL8201F no `gmac` [DTS]. Sai do conector da S0 para um conversor RJ45 (decisão acima);
  o `REDE` da placa fica sem uso.
* RAM: 512 MB [JULIO].

## Imagem (plano de 09/12/2026, combinado na conversa do app) [JULIO]

Refazer a imagem do zero. Primeiro uma imagem base que dê boot; enxugar só depois.

```bash
./compile.sh BOARD=rock-s0 BRANCH=current RELEASE=trixie BUILD_MINIMAL=yes BUILD_DESKTOP=no \
  KERNEL_CONFIGURE=no EXTRAWIFI=no
```

* **512 MB de RAM:**
  * swap em zram com lz4;
  * `armbian-ramlog` com ~16 MB;
  * `vm.swappiness=100`.
  * Os nomes das variáveis estão no `/etc/default/armbian-zram-config` da imagem e precisam ser
    conferidos lá.
* **CMA:** a conversa do app propõe `cma=4M` no `extraargs`. O `rock-s0.conf` do Armbian já grava
  `extraargs=cma=16M` [ARMBIAN]. Ver no `dmesg` quanto o kernel reservou e o que usa CMA antes de
  baixar (a câmera USB não usa CMA; não há vídeo na S0).
* **OpenCV:**
  * `opencv-python-headless` e `numpy` pelo `pip`, num venv na `/home` (fora da raiz somente
    leitura), sem o `python3-opencv` do apt;
  * sem `imshow`: para depurar, MJPEG por Flask;
  * `cv2.setNumThreads(2)`, mas é preciso medir.
* **`customize-image.sh`:**
  * não monta o venv dentro da imagem, porque a `/home` é montada por cima no 1º boot;
  * instala só um `mariola-setup-home.sh` que monta o venv;
  * não liga a raiz somente leitura na imagem;
  * para tirar serviços, usa `disable` + `mask`, **nunca** `apt purge` com curinga.
* A conferir na placa:
  * a NVRAM do AP6212 (o `brcmfmac43430-sdio` com o compatible da `rock-s0`);
  * o jumper no lugar do resistor de 22 Ω da USB (ver "USB da S0").

### Lições do M4 Zero, conferidas neste repositório

* **`armbian-ramlog` com raiz somente leitura:** a conversa do app diz que é obrigatório. No
  repositório há duas coisas que não combinam:
  * a seção 14 do `INSTALACAO.md` conta com ele (`/var/log` em zram);
  * a seção 16 (boot rápido, vinda da imagem @Work) manda desligá-lo, dizendo que é "redundante
    com a raiz somente leitura".
  
  Sem ele e sem um `tmpfs` no `/var/log` (como no apêndice A, Orange Pi), o `/var/log` fica na raiz
  somente leitura. **Na S0: manter o `armbian-ramlog`** (ou pôr o `tmpfs`). A seção 16 foi
  corrigida em 09/12/2026: o `armbian-ramlog` saiu do `systemctl disable` e entrou um aviso.
* **Purge de `plymouth-theme-*`** derrubou o lightdm: já está na seção 16 do `INSTALACAO.md`. Na S0
  não há interface gráfica, mas vale a regra de usar `disable`/`mask` em vez de `purge`.
* **`/dev/mmcblk2p1` fixo:** já corrigido. O `instalacao/remonta.sh` e o "Desbloquear" do
  `menuPrincipal/telaMenu.py` usam `mount -o remount,rw /`, que também serve na S0. A nota da
  seção 14 do `INSTALACAO.md` foi corrigida em 09/12/2026.
* **`fancontrol.py`:** é do Allwinner. Usa o `pwmchip0` com o overlay `pwm1-pi11`, e a thermal zone
  muda entre kernels. Na S0 não serve como está, mas também não faz falta: o cooler é só do @Work,
  e o @Work não vai usar a S0.

## Overlays próprios que faltam (rascunho, não compilado nem testado)

```dts
// rk3308-mariola-i2c.dtso: tela/teclado (pinos 3/5) e mux (27/28)
/dts-v1/;
/plugin/;

&i2c1 {
	status = "okay";
};

&i2c3 {
	status = "okay";	/* pinctrl padrão = i2c3m0_xfer (pinos 27/28) */
};
```

```dts
// rk3308-mariola-uart3-p4p8.dtso: 3ª serial nos conectores P4 (TX) e P8 (RX)
/dts-v1/;
/plugin/;

&uart3 {
	pinctrl-names = "default";
	pinctrl-0 = <&uart3m1_xfer>;
	status = "okay";
};
```

Overlay de usuário no Armbian: `armbian-add-overlay arquivo.dtso` (ou, no build, registrar no
`Makefile` do `overlay/`, senão o build o ignora: lição 3 da seção 6 do documento antigo).

## Pendências

| # | o quê | como resolver |
|---|---|---|
| 1 | ~~Qual placa vai com a S0~~ | a publicada (08/12) |
| 2 | Que imagem está gravada na S0 hoje | o Julio / `cat /etc/armbian-release`, `uname -a` |
| 3 | ~~Áudio~~ | sem áudio nesta versão (08/12) |
| 4 | Hub e câmera: qual USB física é a host e qual a OTG; trazer o DTS mudado pelo Julio | `lsusb -t`, por SSH na placa (o Julio vai dar acesso) |
| 5 | ~~Serial dos pinos 8/10 x console~~ | PS4 fica como debug (console da S0) (08/12) |
| 6 | ~~Serial do PS6 perdida~~ | aceito (08/12); PS5 com `uart1` se der; uart3 em P4/P8 continua possível se um dia faltar serial |
| 7 | I2C: overlays `i2c1` e `i2c3`, números dos barramentos | `i2cdetect -l` e `i2cdetect -y N` com a tela e o mux ligados |
| 8 | P1-P8: conferir a tabela | `gpioinfo`, LED em cada conector |
| 9 | ~~Rede~~ | conector da S0 → conversor RJ45 (08/12) |
| 10 | `libs/`: barramentos I2C, `gpiochip`/linhas dos P1-P8, portas seriais por placa | depois dos itens 5-8, com o ok do Julio |
| 11 | Variante de eMMC; teste térmico a 1,3 GHz com dissipador; repor o resistor do USB | na placa |
| 12 | Imagem nova (trixie, `current`, mínima) dando boot; depois enxugar | build no `armbian/build` (seção "Imagem") |
| 13 | CMA (4 ou 16 MB), zram, `armbian-ramlog`, NVRAM do AP6212 | `dmesg`, `/etc/default/armbian-zram-config`, `dmesg \| grep brcmf` |
