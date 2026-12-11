> **Histórico, não fonte.** Resumo das conversas do projeto do app do Claude, escrito em 08/12/2026 a
> partir de resumos de conversa, sem o esquemático, o repositório ou o device tree. A própria conversa
> confirmou depois que o inventário de hardware (seção 2), as seriais (3.8) e a linha
> `overlays=uart1 uart2 otg-host` (5.3) estão errados, e que os comandos da seção 8 nunca tiveram saída
> mostrada. Pela `rk3308-rock-s0.dts`, o `vdd_core` é um regulador por PWM, não o PMIC RK805 da 3.2. O que vale está no `LEIAME.md` desta pasta. Aproveitáveis daqui: a seção 6 e as 5.4/5.5.
# Contexto do projeto — Radxa ROCK S0 (RK3308B) na placa Mariola

Documento de handoff. Reúne tudo que já foi levantado, decidido e testado sobre o
ROCK S0 neste projeto, para que o trabalho continue sem redescobrir o que já se sabe.

Autor do projeto: Julio Vendramini — Ifes Campus Colatina / Titãs da Robótica
Repositório relacionado: `juliovendramini/MariolaZero`
Última atualização: 2026-12-08

---

## 1. Objetivo

Avaliar e colocar em produção o **Radxa ROCK S0 (RK3308B)** como substituto do
**Banana Pi M4 Zero (Allwinner H618)** na shield de robótica própria ("Mariola"),
usada nos robôs de **RoboCupJunior Rescue Line / OBR**.

O alvo imediato é **gerar uma imagem Armbian própria** para o S0, equivalente à que
já existe para o M4 Zero, mas adaptada à restrição de **512 MB de RAM**.

---

## 2. A shield Mariola — o que a placa espera do SBC

Shield própria, projetada no Eagle, fabricada na JLCPCB, 2 camadas, conector de 40 pinos.

| Bloco | CI | Função |
|---|---|---|
| Hub USB | GL850G (em cascata) | Fan-out da única porta USB host do SBC |
| Seriais USB | CH344 | 4 seriais sobre USB |
| I²C/GPIO/SPI | CH347 | Ponte USB → I²C/GPIO/SPI |
| Motores | ATmega328PB | PWM + 2 entradas de encoder nativas |
| Potência | 2× L9110S | ~800 mA/canal — dimensionado para motor TT amarelo |
| I²C | MUX (TCA9548A) | Multiplexação de sensores |

**Alimentação:** a shield já gera e entrega 5 V pelo conector de 40 pinos. O S0 aceita
5 V por esse caminho, igual ao M4 Zero. Nenhuma mudança necessária.

**Consequência arquitetural importante:** como quase todo o I/O passa por USB
(CH344/CH347 atrás do hub GL850G), **o código de aplicação é praticamente agnóstico
de SBC**. O acoplamento com o Allwinner está no boot, nos overlays e no controle do
cooler — não na lógica do robô. Isso é o que torna a troca de placa viável.

---

## 3. ROCK S0 — inventário técnico confirmado

### 3.1 SoC

- **RK3308B** (variante **sem** sufixo `-S`), quad Cortex-A35, ARMv8-A.
- Confirmado empiricamente por:
  ```bash
  cat /sys/bus/nvmem/devices/rockchip-otp0/nvmem | xxd | head
  ```
  Retornou `RK3308` **sem** o `c` final → é o B, não o B-S.
  (Os métodos via `/proc/cpuinfo` e `rockchip-efuse0` **não** funcionaram.)
- O **RK3308B é pin-to-pin compatível com o RK3308 original** — mesmo ballmap BGA,
  só muda o processo. O datasheet do RK3308 V1.1 vale para o B.

### 3.2 Overclock

| Overlay | Chip alvo | Freq. |
|---|---|---|
| `bs` | RK3308B-S | padrão |
| `bs@1.3ghz` | RK3308B-S | 1,3 GHz |
| **`b@1.3ghz`** | **RK3308B** ← o nosso | 1,3 GHz |

**Decisão tomada:** usar `b@1.3ghz` **com dissipador**.

A tensão de VDD_CORE é ajustada **automaticamente** pela tabela OPP via PMIC **RK805**
(I²C). **Não há modificação de resistor a fazer.** Isso difere de outras placas
RK3308B com regulador buck discreto (ex.: Sakura Pi), onde seria necessário trocar
R9 de 100K para 169K. No ROCK S0 o PMIC resolve em software.

Throttling térmico atua em **80 °C**. Falta ainda rodar o stress test monitorando a
thermal zone.

### 3.3 Memória

- **512 MB** — esta é a restrição dominante do projeto.
- DDR3. Sem GPU no SoC → **não há reserva de CMA para vídeo**, ao contrário do H618.
  Vale conferir o que o DTS reserva: `dmesg | grep -i cma`.

### 3.4 Ethernet — OK, sem pendências

- MAC integrado ao RK3308B, **PHY externo Realtek RTL8201F**, Fast Ethernet 10/100
  via RMII. Driver mainline maduro, sem histórico de problemas.
- **Não exige nenhum trabalho de DTS.** Contraste importante: no H618 a Ethernet
  (AC300 / EPHY interno via FPC 24 vias) exigiu correção de device tree que virou o
  **PR armbian/build#10328** (aceito). No S0 isso não se repete.
- Lado da shield: já tem chokes de modo comum **BCMEF122P900H** para filtragem EMI, e
  o conector **RJ45 com magnetics integrado** — a cadeia de isolação está completa,
  nada a acrescentar.

### 3.5 Wi-Fi — funciona, com limitação aceita

- Módulo **AP6212** (`brcmfmac43430-sdio`), **somente 2,4 GHz**.
- **Decisão:** aceitável, porque o Wi-Fi é usado só para desenvolvimento/telemetria,
  não durante a prova.
- **Risco a vigiar:** o driver carrega o arquivo NVRAM pelo `compatible` do device
  tree. Se a rootfs for transplantada ou o `armbian-firmware` divergir, o rádio não
  associa. O arquivo tem de casar com o board.
- Para desenvolvimento, o rádio de verdade continua sendo o dongle externo
  **Mercusys MA20N (RTL8811AU)**, já validado no M4 Zero: 114–218 Mbps em 5 GHz,
  retransmissão quase nula. No kernel ≥ 6.11 ele é coberto pelo módulo mainline
  `rtw88_8821au` — **não precisa de DKMS** (`EXTRAWIFI=no` no build).

### 3.6 USB — depende de overlay

- A porta USB do S0 é **OTG**, e por padrão opera em modo **device** (gadget).
- O overlay **`otg-host`** é obrigatório para que a shield funcione — é ele que
  permite alimentar e enumerar o hub GL850G.
- **Contrapartida:** em modo host perde-se o console serial/gadget via USB para o PC.
  O acesso de desenvolvimento passa a ser por SSH (Ethernet/Wi-Fi) ou pela UART de
  console.
- O conector USB-A do S0 é de 4 pinos (VBUS, D−, D+, GND). O que define OTG **não é
  o conector**, e sim o pino ID — que no USB-A não existe. No S0 o modo é 100%
  controlado por software/overlay.

### 3.7 Áudio — **esta é a perda real na migração**

- O RK3308B **tem** codec/DAC analógico de 24 bits integrado ao SoC.
- **Mas a Radxa não roteou LINEOUT_L / LINEOUT_R** para test pad nem para o conector
  no ROCK S0 (o Rock Pi S expunha nos pinos 25/26 do header 2; o S0 não).
- Pelo esquemático v1.2, os sinais de áudio existem apenas como **pads BGA do SoC**:
  - `CODEC_VCM_LINEOUT` → T20
  - `CODEC_AVSS` → T19
  - `CODEC_MICBIAS1` → Y18
  - `CODEC_MICBIAS2` → U18

  Inacessíveis com ferro de solda comum.
- **Caminho viável:** DAC I²S externo (**PCM5102A**), usando os pinos I²S do conector
  de 40 pinos. Existe overlay upstream `rk3308-pcm5102a.dtbo`, então é configuração,
  não patch de kernel. Para alto-falante direto, somar um amplificador tipo PAM8403.
- Isso deve ser avaliado contra o M4 Zero, onde o áudio analógico já funciona via
  bloco `&codec` (routing LINEOUT, no estilo do OrangePi Zero 2W).

### 3.8 Seriais — o ponto mais trabalhoso

Uso atual na shield, **sobre o M4 Zero**:

| Pino | Uso na shield | M4 Zero |
|---|---|---|
| 8 | RX | UART4_TX |
| 10 | TX | UART4_RX |
| 11 | RX | UART5_TX |
| 13 | TX | UART5_RX |
| 23 | TX | — |
| 24 | RX | — |
| 3 / 5 | I²C0 (TWI0) | SDA / SCL |
| 27 / 28 | I²C1 | SDA / SCL |

**Conclusão após cruzar esquemático v1.2 + datasheet RK3308 + docs Radxa:**

| Serial | Pinos | Situação no S0 |
|---|---|---|
| 1 | 8 / 10 | ✅ **UART1** disponível no MUX |
| 2 | 23 / 24 | ✅ **UART2** via MUX (SPI2_CSN / SPI2_CLK = GPIO2_A4 / GPIO2_A5) |
| 3 | 11 / 13 | ❌ **não disponível** — verificado e descartado |

**Solução adotada para a terceira serial:** adaptador **USB-serial (CH340/CP2102)**
pendurado no hub USB da shield. Aparece como `/dev/ttyUSB*`. É a opção mais barata e
não exige modificar a PCB. (Alternativa descartada: bridge I²C→UART SC16IS750/752,
complexidade extra de hardware.)

> ⚠️ **Atenção a TX/RX invertido.** Nos pinos 8/10 a shield usa 8→RX e 10→TX; a
> documentação da Radxa indica 8→TX e 10→RX. Funcionalmente TX sempre vai no RX do
> outro lado, mas **é preciso conferir como está fiado na shield** antes de ligar.

> ⚠️ **Conflito de documentação conhecido.** O esquemático v1.2 mostra os pinos 8/10
> como GPIO14/GPIO15 sem função UART, enquanto a documentação oficial
> (`docs.radxa.com/en/rockpi/rockpis0/low-level-dev/serial`) os declara como UART.
> A documentação oficial prevaleceu e a imagem do Armbian confirma: **há overlays
> prontos para uart1, uart2, uart3 e otg-host**. Porém o `uart3` do overlay **não cai
> nos pinos que a shield usa** — por isso a terceira serial vai para USB.

---

## 4. Modificações físicas já feitas na placa

1. **Conector USB-A removido**, fios soldados direto nos pads (VBUS, D−, D+, GND)
   para ligar no hub da shield.
2. Durante a remoção, **um resistor de 22 Ω das linhas D+/D− se perdeu** (SMD muito
   pequeno, possivelmente 0201). Foi feito **jumper direto** no lugar.
   > ⚠️ **Risco em aberto:** esses são os resistores de terminação série do USB.
   > Sem eles há reflexão de sinal. Está funcionando com o jumper, mas é candidato a
   > falha intermitente — vale repor o resistor (22R ou 33R) quando possível.
3. Dissipador a instalar, em função da decisão de rodar a 1,3 GHz.

---

## 5. Plano de software — imagem Armbian própria

### 5.1 Decisão de arquitetura

Foi **descartado** converter a imagem existente do M4 Zero trocando o kernel.
Motivo técnico decisivo: o layout de boot é incompatível.

| | sunxi (M4 Zero) | rockchip64 (S0) |
|---|---|---|
| U-Boot | offset 8 KB (setor 16) | idbloader setor 64 + `u-boot.itb` **setor 16384 (8 MB)** |

A p1 da imagem sunxi começa em 4 MB → o `u-boot.itb` do Rockchip cairia **dentro do
filesystem**. Não há `dd` que resolva. *(Confirmar os offsets exatos na família
`rockchip64` do framework antes de gravar.)*

O rootfs em si **é** reaproveitável (H618 e RK3308B são ambos arm64, mesma ABI), mas
a decisão foi **refazer a imagem do zero**.

### 5.2 Comando de build

```bash
./compile.sh \
  BOARD=rock-s0 \
  BRANCH=current \
  RELEASE=trixie \
  BUILD_MINIMAL=yes \
  BUILD_DESKTOP=no \
  KERNEL_CONFIGURE=no \
  EXTRAWIFI=no \
  COMPRESS_OUTPUTIMAGE=sha,img
```

- Board target no Armbian: **`rock-s0`**, tier *Standard*, mantido por "Brent".
  `rockchip64-current` está na série **6.18.x**. Imagem Debian 13 minimal oficial
  ~299 MB.
- `KERNEL_CONFIGURE=no` **na primeira rodada** — validar boot antes de enxugar kernel.
- `EXTRAWIFI=no` — RTL8811AU coberto por `rtw88_8821au` mainline. Se não subir,
  rebuildar com `=yes`.

### 5.3 Overlays a habilitar em `/boot/armbianEnv.txt`

```
overlay_prefix=rk3308
overlays=uart1 uart2 otg-host
verbosity=1
bootlogo=false
# extraargs=cma=4M      # só depois de medir com: dmesg | grep -i cma
```

### 5.4 Otimizações para 512 MB

O grosso do ganho **não está no kernel**:

| Alvo | Onde | Observação |
|---|---|---|
| zram swap | `/etc/default/armbian-zram-config` → `SWAP_ALGORITHM=lz4` | lz4 custa ~metade da CPU do zstd no A35 |
| armbian-ramlog | `/etc/default/armbian-ramlog` → `SIZE=16M` | padrão é 50M |
| CMA | `extraargs=cma=4M` | medir antes |
| sysctl | `vm.swappiness=100` | com zram, swap é RAM comprimida — trocar página sai mais barato que descartar page cache |

> ⚠️ Os nomes das variáveis em `/etc/default/armbian-zram-config` **mudam entre
> versões do Armbian**. Conferir com `cat` no primeiro boot antes de confiar no
> `sed`/`set_kv`.

**O maior consumidor será o processo Python**, não o sistema: OpenCV + numpy
importados dão 100–150 MB de RSS antes de abrir a primeira câmera.

### 5.5 OpenCV — decisão

- **Não instalar `python3-opencv` do apt.** No Debian ele é linkado contra o OpenCV
  completo e arrasta GTK, Qt, GStreamer e ffmpeg como dependência — mais que dobra
  uma rootfs minimal, para nada.
- **Usar `opencv-python-headless` via pip**, dentro do venv em `/home`:
  - wheel aarch64 pronto, sem GTK/GStreamer;
  - fica **fora da rootfs read-only** → atualiza sem `remonta.sh`.
- **Perde-se `cv2.imshow()`** — e isso **não é problema**: o robô não tem saída de
  vídeo e o debug visual é feito por **MJPEG sobre Flask** (`cv2.imencode('.jpg', …)`),
  acessado pelo notebook via Wi-Fi.
- Em 512 MB, limitar o pool de threads do OpenCV no início do `main.py`:
  ```python
  cv2.setNumThreads(2)   # medir; talvez 1
  ```
  Em pipeline de Rescue Line (frame pequeno, operações sequenciais) o paralelismo
  interno do OpenCV quase não ajuda e ainda causa thrashing.

### 5.6 Arquitetura de armazenamento (herdada do M4 Zero)

- **rootfs ext4 montada `ro` por design**, com **partição `/home` separada e gravável**.
- Remontagem para manutenção: **`mount -o remount,rw /`**.
  > ⚠️ O `remonta.sh` original tinha **`/dev/mmcblk2p1` hardcoded** e quebrava quando
  > o eMMC enumerava como `mmcblk1`. A ordem de enumeração MMC **não é estável entre
  > boots**. Usar sempre a forma sem device. O `fstab` usa UUID e está seguro; o
  > problema é qualquer script com caminho `/dev/mmcblkNpX` fixo.
- `/var/log` em zram via `armbian-ramlog`.
- tmpfs adicionais no `/etc/fstab` para qualquer caminho que precise escrever em runtime.

### 5.7 `customize-image.sh`

Já existe um esqueleto gerado para `userpatches/customize-image.sh` (chmod 755)
contemplando: pacotes com `--no-install-recommends`, corte de serviços, blacklist de
Bluetooth, initramfs `MODULES=dep`+`zstd`, tuning de zram/ramlog/sysctl, overlays,
`remonta.sh` corrigido, unit systemd do robô e criação de usuário pulando o
`armbian-firstlogin`.

**Três decisões embutidas nele que precisam ser respeitadas:**

1. **O venv não é assado na imagem.** O build gera uma partição só; a `/home`
   separada só existe depois do particionamento. Um venv criado em
   `/home/<user>/.venv` dentro do chroot seria **escondido no primeiro boot** quando
   a partição real montasse por cima. Por isso o script apenas *instala* um
   `mariola-setup-home.sh`, a ser rodado uma vez após montar a `/home`.
2. **O rootfs read-only não é ativado na imagem.** O primeiro boot ainda precisa
   escrever (resize2fs, chaves SSH). O flip para `ro` é passo pós-boot.
3. **Serviços são `disable`+`mask`, nunca `purge` com wildcard** (ver §6).

---

## 6. Lições do M4 Zero que **precisam** ser transportadas

Estas custaram caro e não devem ser redescobertas:

1. **`armbian-ramlog` é OBRIGATÓRIO com rootfs read-only.** Ele monta `/var/log` em
   zram e é a única coisa que torna `/var/log` gravável. Desabilitá-lo "porque o
   rootfs é ro" é exatamente o inverso do correto — quebra X/lightdm e qualquer
   serviço que logue. Custo: ~920 ms de boot. Vale.
2. **Nunca `apt purge 'plymouth-theme-*'`.** No M4 Zero isso cascateou
   `armbian-plymouth-theme` → lightdm → slick-greeter → light-locker e **removeu o
   desktop inteiro**, além de levar conffiles que sabiam lidar com rootfs ro.
3. **Overlays precisam estar registrados no `Makefile` dentro de `overlay_64/`**, ou
   são silenciosamente ignorados no build.
4. **Para algumas placas o DTB não é patch de kernel** — é arquivo copiado pelo
   framework. Editar o `.dts` fonte em `patch/kernel/archive/` diretamente. Foi assim
   que a Ethernet do M4 Zero foi corrigida (PR #10328).
5. **U-Boot aplica overlays em memória (`fdt apply`)** e entrega ao kernel um blob
   único já mesclado. O kernel nunca processa overlay. Toda mesclagem é volátil e
   refeita a cada boot.
6. **O benchmark do raid6 roda dentro do initramfs**, antes do rootfs montar —
   blacklist no rootfs não pega. Resolver com `MODULES=dep` + `COMPRESS=zstd` em
   `/etc/initramfs-tools/initramfs.conf` e `update-initramfs -u -k all`.
7. **Enumeração USB é o piso do boot.** Cada CH340 custa ~0,38 s serializado no EHCI;
   4 adaptadores + hub ≈ 2,5 s. Não há otimização de software que corte isso.
8. **`NetworkManager-wait-online` custava ~9 s** no M4 Zero. Desabilitar, ou restringir
   com override `nm-online -s -q --timeout=10 -i wlan0`. O NM em si foi mantido de
   propósito: trocar de rede em competição (arena, hotspot, casa) vale mais que os
   ~4 s de boot.
9. **O que importa não é `multi-user.target`** e sim quando o controle do robô está no
   ar. Usar unit própria com `After=network.target` (não `network-online`) e deixar o
   Flask fazer retry no bind.

Resultado obtido no M4 Zero com essas medidas: **boot de 27,4 s → 14,7 s**.

---

## 7. Pendências e riscos em aberto

| # | Item | Status |
|---|---|---|
| 1 | Variante/capacidade de eMMC do S0 em mãos | **desconhecida** — definir se boot será SD ou eMMC |
| 2 | Resistor 22 Ω do USB substituído por jumper | risco de integridade de sinal |
| 3 | Stress test térmico a 1,3 GHz com dissipador | não executado |
| 4 | Offsets exatos do u-boot rockchip64 no framework | a confirmar antes de gravar |
| 5 | Nomes das variáveis de `armbian-zram-config` | a confirmar no primeiro boot |
| 6 | NVRAM do AP6212 casando com o `compatible` do DT | a validar |
| 7 | Áudio via PCM5102A | não iniciado — decidir se o Rescue Line precisa de áudio |
| 8 | Controle de cooler | `fancontrol.py` do M4 Zero usa PWM1 em `PI11` (pinout Allwinner) e `thermal_zone2`. **Ambos mudam no S0** — reescrever |
| 9 | Boot com `cma=` | medir antes de aplicar |

---

## 8. Referências

**Documentação**

- Esquemático ROCK S0 v1.2 — `https://dl.radxa.com/rockpis0/radxa_rock_s0_v1200_schematic.pdf`
  (página 05 = RK3308 LCDC/MAC/I2S1/USB/ADC; página 10 = PHY; página 12 = conector 40 pinos)
- Datasheet RK3308 V1.0 — `https://dl.radxa.com/rockpis/docs/hw/datasheets/Rockchip%20RK3308%20Datasheet%20V1.0-2018027.pdf`
  (**Table 2-3 "Function IO description"**, p. 28 — funções alternativas de cada pino)
- TRM Part1 (registradores IOMUX/GRF) — `https://dl.radxa.com/rockpis/docs/hw/datasheets/Rockchip%20RK3308TRM%20V1.1%20Part1-20180810.pdf`
- TRM Part2 (UART, I2C, SPI) — `https://dl.radxa.com/rockpis/docs/hw/datasheets/Rockchip%20RK3308TRM%20V1.1%20Part2-20180810.pdf`
- Serial no ROCK S0 (Radxa) — `https://docs.radxa.com/en/rockpi/rockpis0/low-level-dev/serial`

**Comandos de diagnóstico usados no projeto**

```bash
# variante do SoC
cat /sys/bus/nvmem/devices/rockchip-otp0/nvmem | xxd | head

# frequência de CPU
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_available_frequencies
cat /sys/kernel/debug/opp/opp-table-0/opp*/rate_hz
cat /sys/class/regulator/regulator.*/microvolts

# PHY / rede
dmesg | grep -i phy
iperf3 -c <host>

# I2C
i2cdetect -l
i2cdetect -y <bus>

# boot
systemd-analyze blame
systemd-analyze critical-chain

# memória
free -h
dmesg | grep -i cma
```

---

## 9. Alternativas já avaliadas e descartadas

Para não refazer o estudo:

- **SBCs descartados:** Orange Pi Zero LTS, Orange Pi Zero 2W, Cubie A7Z,
  Raspberry Pi Zero 2W.
- **Raspberry Pi 4** — cogitado (adaptação da shield ao form factor; exigiria
  level shifter TXS0108E para proteger os GPIOs 3,3 V de seriais 5 V; a USB-C é
  só alimentação, sem dados).
- **Buildroot** — há `radxa_rockpis_defconfig` oficial para o S0 (imagem < 50 MB,
  boot 3–5 s), mas sem gerenciador de pacotes em runtime. Para o H618 não há
  defconfig oficial. **Avaliado, não adotado** — Armbian mantém a flexibilidade de
  `apt install` na placa, que importa no ciclo de desenvolvimento com alunos.
- **Alpine / Void / Yocto** — sem imagens prontas para as duas placas; descartados.
- **Módulo stamp do S0 em carrier de 4 camadas** — cogitado como passo futuro, com a
  vantagem de o sequenciamento de energia já vir resolvido internamente.

---

## 10. Como trabalhar neste projeto

- Passos **pequenos e discretos**, com medição a cada etapa. Não aplicar blocos
  grandes de mudança de uma vez.
- Abordagem **empírica**: testar barato, medir, decidir. Evitar superespecificar.
- Ferramentas de validação padrão: `systemd-analyze blame` (boot) e `iperf3` (rede).
- **Afirmação sobre risco de dano a hardware ou incompatibilidade elétrica exige
  consultar o datasheet oficial antes.** Se a verificação não foi feita, dizer
  explicitamente que é hipótese não verificada.
- Componentes recomendados precisam ser **compráveis no Brasil**.

