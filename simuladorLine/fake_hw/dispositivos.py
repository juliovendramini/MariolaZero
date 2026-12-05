"""Emulação do firmware das placas, byte a byte, como o robô real responderia.

Cada dispositivo serial implementa recebe(dados) -> lista de (bytes_resposta, atraso_s).
Os dispositivos I2C implementam escrita/leitura de registradores.
"""

import hashlib
import struct

from . import cliente


def _s8(b):
    return b - 256 if b > 127 else b


def _i16(v):
    v = int(v)
    return ((v + 32768) % 65536) - 32768


def _xor(buf):
    c = 0
    for b in buf:
        c ^= b
    return c & 0xFF


# =========================================================================== serial
class Mariola:
    """ATmega328PB do brick Mariola (placaBrickVendra.ino): pacotes de 10 bytes a 250000 bps.
    A lógica do firmware fica no simulador (sim/firmware.py); aqui só se junta o pacote."""

    def __init__(self, nome):
        self.buf = bytearray()

    def recebe(self, dados):
        self.buf += dados
        out = []
        while len(self.buf) >= 10:
            if self.buf[0] < 0xEB or self.buf[0] > 0xFD:     # 0xEC-0xEF: buzzer (26/10/2026); 0xEB: PWM máximo (25/11/2026)
                del self.buf[0]          # firmware: byte desconhecido é descartado um a um
                continue
            f = bytes(self.buf[:10])
            self.buf.clear()             # firmware: depois de tratar, descarta o resto do buffer
            r = cliente.conexao.chamar('mariola_quadro', f=list(f))
            if r['r'] is not None:
                out.append((bytes(r['r']), r['d']))
        return out


class BarramentoMotores:
    """Barramento one-wire half-duplex das placas de controle de motor (placaControleMotor.ino).
    O host ouve o eco do que envia (6 bytes) e depois a resposta de 8 bytes da placa com aquele ID."""

    def __init__(self, nome):
        self.nome = nome
        self.buf = bytearray()

    def recebe(self, dados):
        out = [(bytes(dados), 0.0)]       # eco: o TX e o RX estão no mesmo fio
        self.buf += dados
        while len(self.buf) >= 6:
            f = bytes(self.buf[:6])
            del self.buf[:6]
            r = cliente.conexao.chamar('placa_quadro', porta=self.nome, f=list(f))
            if r['r'] is not None:
                out.append((bytes(r['r']), r['d']))
        return out


class Giroscopio:
    """Placa do giroscópio (giroscopio.py): recebe o modo (1 byte) e responde.
    GYRO/GYRO2 (0/1): 8 bytes (X, Y, Z e as amostras por segundo, que aqui vão 0).
    GYRO_MAG/GYRO_MAG2 (5/6): 10 bytes, os mesmos 8 e o rumo da bússola (LIS3MDL, firmware de 02/12/2026):
    0-359 a partir do norte, sentido horário, ou -1 sem magnetômetro ("magnetometro": true no
    giroscopio do robo.json; norte = para cima no mapa, ou "rumo_cima_graus").
    Trocar de modo zera o Z (como no firmware). GYRO_CAL (2) calibra e responde 1 byte; MAG_CAL (7)
    calibra a bússola e responde 1 (0 sem magnetômetro), sem precisar das 2 voltas do robô de verdade."""

    def __init__(self, nome):
        self.ultimo = None

    def recebe(self, dados):
        out = []
        con = cliente.conexao
        gc = cliente.config['giroscopio']
        for b in dados:
            if b in (0, 1, 5, 6):
                if self.ultimo is not None and b != self.ultimo:
                    con.chamar('giro_reset')
                self.ultimo = b
                v = con.chamar('giro')['v']
                resp = struct.pack('>hhh', *[_i16(x) for x in v]) + b'\x00\x00'
                if b in (5, 6):
                    rumo = con.chamar('rumo')['v']
                    resp += struct.pack('>h', -1 if rumo is None else int(rumo) % 360)
                out.append((resp, 0.0006))
            elif b == 2:
                con.chamar('giro_reset')
                self.ultimo = None
                t = float(gc.get('tempo_calibracao_s', 2.0))
                out.append((b'\x01', t))
            elif b == 7:
                con.chamar('giro_reset')
                self.ultimo = b
                if gc.get('magnetometro'):
                    out.append((b'\x01', float(gc.get('tempo_calibracao_mag_s', 8.0))))
                else:
                    out.append((b'\x00', 0.001))
        return out


class CorReflexaoV2:
    """Sensor de linha Pro1616 (sensorLinhaPro1616.ino): lê todos os bytes que chegaram e usa o
    último. 0x61 -> 16 bytes; 0x62 calibra o branco (~7 s) e 0x63 o preto (~2 s), respondendo 1."""

    def __init__(self, nome):
        pass

    def recebe(self, dados):
        validos = [b for b in dados if 0x61 <= b <= 0x63]
        if not validos:
            return []
        b = validos[-1]
        if b == 0x61:
            v = cliente.conexao.chamar('cor')['v']
            return [(bytes(v), 0.0005)]
        cc = cliente.config['cor_reflexao']
        t = float(cc.get('tempo_calibra_branco_s', 7.0) if b == 0x62 else cc.get('tempo_calibra_preto_s', 2.2))
        return [(b'\x01', t)]


class MuxVl53Serial:
    """PlacaMuxVl53l0x: modo 0 -> 4 distâncias (int16) + 4 botões (int16)."""

    def __init__(self, nome):
        c = cliente.config.get('mux_vl53_serial', {})
        nomes = [s['nome'] for s in cliente.config['vl53']]
        self.idx = [nomes.index(n) if n in nomes else None for n in c.get('vl53', [])][:4]
        self.idx += [None] * (4 - len(self.idx))
        from .pinos import pino_num
        self.botoes = [pino_num(p) for p in c.get('botoes', [])][:4]

    def recebe(self, dados):
        out = []
        con = cliente.conexao
        for b in dados:
            if b == 0:
                vals = []
                for i in self.idx:
                    vals.append(con.chamar('vl53', idx=i)['d'] if i is not None else 8190)
                bots = []
                for k in range(4):
                    if k < len(self.botoes):
                        bots.append(1 if con.chamar('gpio_le', pino=self.botoes[k])['v'] == 0 else 0)
                    else:
                        bots.append(0)
                out.append((struct.pack('>8h', *[_i16(v) for v in vals + bots]), 0.002))
        return out


TIPOS_SERIAL = {
    'mariola': Mariola,
    'barramento_motores': BarramentoMotores,
    'giroscopio': Giroscopio,
    'cor_reflexao_v2': CorReflexaoV2,
    'mux_vl53_serial': MuxVl53Serial,
}


def cria_serial(nome_porta):
    tipo = cliente.config.get('portas_serial', {}).get(nome_porta)
    if tipo is None:
        return None
    return TIPOS_SERIAL[tipo](nome_porta)


# =========================================================================== I2C
class Mux:
    """TCA9548A em 0x70."""
    def __init__(self):
        self.mascara = 0

    def escreve(self, dados):
        if dados:
            self.mascara = dados[-1]

    def le(self, n):
        return [self.mascara] * n


class PCF8574:
    """Teclado do brick (teclado.py): 4 botões nos bits 0..3 (0 = apertado), LEDs nos bits 4..7.

    Botões da esquerda para a direita: Voltar, Baixo, Cima, Enter (bits 0..3).
    LEDs da esquerda para a direita: branco, vermelho, laranja, verde (bits 4..7).

    Na placa, é um ATtiny1616 emulando um PCF8574A (firmware tecladoMariola.ino): bit 1 = pino
    em INPUT_PULLUP, bit 0 = pino em OUTPUT LOW; a leitura devolve o nível real dos pinos.
    Os pinos dos LEDs vão à base de um NPN (LED entre o VCC e o coletor): o LED acende com 1
    (o pull-up liga o transistor) e apaga com 0;
    ao ligar, os 4 ficam acesos. E um botão cujo bit foi escrito com 0 lê sempre 0 ("apertado")."""
    def __init__(self):
        self.estado = 0xFF
        self._leds = None

    def escreve(self, dados):
        if dados:
            self.estado = dados[-1]
            leds = (self.estado >> 4) & 0x0F
            if leds != self._leds:
                self._leds = leds
                cliente.conexao.chamar('teclado_leds', v=leds)

    def le(self, n):
        v = cliente.conexao.chamar('teclado')['v']
        return [((self.estado & 0xF0) | (v & self.estado & 0x0F))] * n


class VL53L0X:
    """VL53L0X no nível de registradores, suficiente para a lib vl53.py rodar inalterada."""
    PADRAO = {0x91: 0x3C, 0x92: 0x2C, 0x84: 0x01, 0x01: 0xFF, 0x50: 0x06, 0x70: 0x04, 0xC0: 0xEE,
              0xB0: 0xFF, 0xB1: 0xFF, 0xB2: 0xFF, 0xB3: 0xFF, 0xB4: 0xFF, 0xB5: 0xFF}

    def __init__(self, canal):
        self.canal = canal
        self.addr = 0x29
        self.banco = 0
        self.regs = {}
        self.ponteiro = 0
        self.sysrange = 0
        self.continuo = False
        self.pronto_em = None
        self.medida = None
        self.budget = float(cliente.config['vl53_params'].get('tempo_medida_ms', 33)) / 1000.0

    def _agora(self):
        return cliente.relogio.agora()

    def _inicia(self):
        self.pronto_em = self._agora() + self.budget
        self.medida = None

    def _w(self, reg, v):
        if reg == 0xFF:
            self.banco = v
            return
        if self.banco == 0:
            if reg == 0x8A:
                self.addr = v & 0x7F
                return
            if reg == 0x00:
                if self.continuo and v == 0x01:     # stop_continuous
                    self.continuo = False
                    self.pronto_em = None
                    self.sysrange = 0
                    return
                self.sysrange = v
                if v & 0x06:
                    self.continuo = True
                    self._inicia()
                elif v & 0x01:
                    self.continuo = False
                    self._inicia()
                return
            if reg == 0x0B:
                if self.continuo:
                    self._inicia()
                else:
                    self.pronto_em = None
                return
        self.regs[(self.banco, reg)] = v

    def _r(self, reg):
        if reg == 0x83:
            v = self.regs.get((self.banco, 0x83), 0)
            return v if v else 0x10
        if self.banco == 0:
            if reg == 0x00:
                return self.sysrange & 0xFE
            if reg == 0x13:
                return 0x07 if (self.pronto_em is not None and self._agora() >= self.pronto_em) else 0x00
            if reg in (0x1E, 0x1F):
                if self.medida is None:
                    d = cliente.conexao.chamar('vl53', canal=self.canal)['d']
                    self.medida = 8190 if d is None else max(0, min(65535, int(d)))
                return (self.medida >> 8) & 0xFF if reg == 0x1E else self.medida & 0xFF
            if reg == 0x8A:
                return self.addr
        return self.regs.get((self.banco, reg), self.PADRAO.get(reg, 0))

    def escreve(self, dados):
        if not dados:
            return
        self.ponteiro = dados[0]
        for i, v in enumerate(dados[1:]):
            self._w((self.ponteiro + i) & 0xFF, v & 0xFF)

    def le(self, n):
        out = [self._r((self.ponteiro + i) & 0xFF) for i in range(n)]
        return out


class TCS34725:
    """TCS34725 (0x29) no nível de registradores (lib tcs34725.py do Mariola).
    O simulador devolve a luz como fração do branco a ~1 cm; aqui vira contagem do ADC
    conforme o tempo de integração (ATIME) e o ganho (CONTROL), como no sensor."""
    ESCALA = 9000.0          # contagem do clear no branco, ganho 4x, ATIME 0xC0 (64 ciclos)
    GANHOS = {0: 1.0, 1: 4.0, 2: 16.0, 3: 60.0}

    def __init__(self, canal):
        self.canal = canal
        self.addr = 0x29
        self.regs = {0x00: 0x00, 0x01: 0xFF, 0x0F: 0x00, 0x12: 0x44}
        self.ponteiro = 0
        self.dados = [0, 0, 0, 0]       # c, r, g, b
        self.t_dados = -1.0
        self.ligado_em = None

    def _ciclos(self):
        return 256 - self.regs.get(0x01, 0xFF)

    def _amostra(self):
        agora = cliente.relogio.agora()
        if self.regs.get(0x00, 0) & 0x03 != 0x03:
            return
        integ = 0.0024 * self._ciclos()
        if self.t_dados >= 0 and agora - self.t_dados < integ:
            return
        v = cliente.conexao.chamar('tcs', canal=self.canal)['v']
        if v is None:
            return
        r, g, b, c = v
        k = self.ESCALA * self.GANHOS[self.regs.get(0x0F, 0) & 3] / 4.0 * self._ciclos() / 64.0
        cheio = min(65535, 1024 * self._ciclos())
        self.dados = [min(cheio, int(round(x * k))) for x in (c, r, g, b)]
        self.t_dados = agora

    def _r(self, reg):
        if reg == 0x13:                  # STATUS: AVALID
            return 0x01 if self.t_dados >= 0 else 0x00
        if 0x14 <= reg <= 0x1B:
            if reg == 0x14:
                self._amostra()
            i = (reg - 0x14) // 2
            v = self.dados[i]
            return v & 0xFF if (reg - 0x14) % 2 == 0 else (v >> 8) & 0xFF
        return self.regs.get(reg, 0)

    def escreve(self, dados):
        if not dados:
            return
        self.ponteiro = dados[0] & 0x1F          # bit 7 = comando, bits 5-6 = tipo de acesso
        for i, v in enumerate(dados[1:]):
            self.regs[(self.ponteiro + i) & 0x1F] = v & 0xFF
            if (self.ponteiro + i) & 0x1F == 0x00 and v & 0x03 == 0x03:
                self.t_dados = -1.0

    def le(self, n):
        return [self._r((self.ponteiro + i) & 0x1F) for i in range(n)]


class VL53L7CX:
    """VL53L7CX (0x29, registradores de 16 bits) no nível do protocolo do driver da ST (ULD), para a lib
    vl53l7.py do robô rodar sem mudança (a lib é a mesma em libs/ e em libs_mariola/).

    O que é imitado: a identificação (página 0x7FFF = 0, 0x0000/0x0001 = 0xF0/0x02), o reinício e o
    boot (0x06/0x07, página 1 0x21), a carga do firmware nas páginas 9, 10 e 11 (confere o md5: firmware
    errado ou incompleto = erro do MCU nas respostas, como no sensor), a área de comandos 0x2C00-0x2FFF
    da página 2 (calibração da NVM, offset, crosstalk, configuração padrão, leitura e escrita dos blocos
    "DCI", começar e parar) e o quadro em 0x0000 (montado pela lista de saídas que a lib mandou).
    Não imita: o conteúdo da calibração de fábrica (vem zerada), os blocos que a lib não liga (vão
    zerados) e os erros de quadro corrompido.

    As zonas saem espelhadas na horizontal, como a lib supõe que o sensor entrega; com "invertido":
    true no robo.json, giradas 180° (sensor montado de cabeça para baixo: a lib corrige com
    VL53L7CX(..., invertido=True)).
    O tempo do I2C conta: vl53l7_params.i2c_khz (100 = o i2c-1 do brick sem ajuste), 9 bits por byte.
    A carga do firmware leva ~8 s a 100 kHz e cada quadro 8x8 ~35 ms."""

    MD5_FIRMWARE = 'e8a1f87e53463775bd2d0bb6fedda28a'
    PAGINAS_FW = {0x09: 0x0000, 0x0A: 0x8000, 0x0B: 0x10000}

    def __init__(self, canal, cfg=None):
        self.canal = canal
        self.addr = 0x29
        self.invertido = bool((cfg or {}).get('invertido', False))
        self.ponteiro = 0
        self.pagina = 0
        self.fw = bytearray(0x15000)
        self.fw_ok = False
        self.mcu_parado = False
        self.ui = bytearray(0x400)           # 0x2C00..0x2FFF da página 2
        self.dci = {}                        # índice -> bytes no formato do sensor (big-endian)
        self.medindo = False
        self.inicio = None
        self.k_quadro = None
        self.quadro = b''
        self.tamanho = 0
        pr = cliente.config.get('vl53l7_params') or {}
        self.s_byte = 9.0 / (float(pr.get('i2c_khz', 100.0)) * 1000.0)
        self.divida = 0.0

    # ------------------------------------------------------------------ tempo do I2C
    def _custo(self, nbytes):
        self.divida += nbytes * self.s_byte
        if self.divida >= 0.002:
            d, self.divida = self.divida, 0.0
            cliente.relogio.dorme(d)

    @staticmethod
    def _troca(buf):
        b = bytearray(buf)
        for i in range(0, len(b) - len(b) % 4, 4):
            b[i:i + 4] = b[i:i + 4][::-1]
        return b

    def _mem(self, indice, n):
        """Bloco DCI no formato da memória (little-endian), com n bytes."""
        d = self._troca(self.dci.get(indice, bytes(n)))
        return bytes(d[:n]) + bytes(max(0, n - len(d)))

    def _ok(self, s0=0):
        self.ui[0:4] = bytes([s0, 0x03, 0x00, 0x00]) if self.fw_ok else bytes([0, 0, 0x7F, 0])

    # ------------------------------------------------------------------ escrita
    def escreve(self, dados):
        if len(dados) < 2:
            return
        self._custo(len(dados) + 1)
        reg = (dados[0] << 8) | dados[1]
        self.ponteiro = reg
        v = bytes(dados[2:])
        if not v:
            return
        if reg == 0x7FFF:
            self.pagina = v[0]
            return
        p = self.pagina
        if p in self.PAGINAS_FW:
            a = self.PAGINAS_FW[p] + reg
            self.fw[a:a + len(v)] = v[:max(0, 0x15000 - a)]
        elif p == 0:
            for i, b in enumerate(v):
                self._reg0(reg + i, b)
        elif p == 2 and 0x2C00 <= reg <= 0x2FFF:
            a = reg - 0x2C00
            self.ui[a:a + len(v)] = v[:0x400 - a]
            if reg + len(v) == 0x3000:
                self._comando(reg, len(v))

    def _reg0(self, reg, b):
        if reg == 0x0B and b == 0x01:            # reinicia o MCU com o firmware carregado
            self.fw_ok = hashlib.md5(bytes(self.fw)).hexdigest() == self.MD5_FIRMWARE
            self.medindo = False
            self.dci = {}
        elif reg == 0x0A and b == 0x03:          # reinício por software: apaga tudo
            self.fw_ok = False
            self.medindo = False
        elif reg == 0x14:
            self.mcu_parado = (b == 0x01)
            if self.mcu_parado:
                self.medindo = False

    def _comando(self, reg, n):
        u = self.ui
        if not self.fw_ok:
            self._ok()
            return
        if reg == 0x2FD8:                                    # lê a calibração da NVM
            u[4:4 + 492] = bytes(492)
            self._ok(2)
        elif reg in (0x2E18, 0x2CF8):                        # offset e crosstalk
            self._ok()
        elif reg == 0x2C34:                                  # configuração padrão = vários blocos DCI
            c = bytes(u[0x34:0x400])
            i = 0
            while i + 4 <= len(c):
                idx, tam, tp = (c[i] << 8) | c[i + 1], (c[i + 2] << 4) | (c[i + 3] >> 4), c[i + 3] & 0xF
                if tp == 0xF:
                    break
                k = tp * tam if 1 <= tp < 0xD else tam
                self.dci[idx] = c[i + 4:i + 4 + k]
                i += 4 + k
            self._ok()
        elif reg == 0x2FF4 and n == 12:                      # leitura de um bloco DCI
            idx, tam = (u[0x3F4] << 8) | u[0x3F5], (u[0x3F6] << 4) | (u[0x3F7] >> 4)
            dados = bytes(self.dci.get(idx, b''))[:tam]
            dados += bytes(tam - len(dados))
            u[4:4 + tam + 12] = bytes(u[0x3F4:0x3F8]) + dados + bytes(8)
            self._ok()
        elif reg == 0x2FFC and n == 4 and bytes(u[0x3FC:0x400]) == b'\x00\x03\x00\x00':
            self._comeca()
            self._ok()
        elif u[0x3FC] == 0x05 and u[0x3FD] == 0x01:           # escrita de um bloco DCI
            k = ((u[0x3FE] << 8) | u[0x3FF]) - 8
            a = 0x400 - (k + 12)
            idx = (u[a] << 8) | u[a + 1]
            self.dci[idx] = bytes(u[a + 4:a + 4 + k])
            self._ok()
        else:
            self._ok()

    # ------------------------------------------------------------------ medição
    def _comeca(self):
        z = self._mem(0x5450, 8)
        self.lado = 8 if z[0] * z[1] == 64 else 4
        self.freq = float(max(1, self._mem(0x5458, 4)[1]))
        self.lista = struct.unpack('<12I', self._mem(0xCD78, 48))
        self.ligadas = struct.unpack('<4I', self._mem(0xCD68, 16))
        self.tamanho = struct.unpack('<2I', self._mem(0xCD60, 8))[0]
        mem = bytearray(12)
        mem[8:10] = struct.pack('<H', self.tamanho & 0xFFFF)
        self.dci[0x5440] = bytes(self._troca(mem))
        self.medindo = True
        self.inicio = cliente.relogio.agora() + 1.0 / self.freq
        self.k_quadro = None

    def _k(self):
        """Índice do último quadro pronto (-1 = nenhum)."""
        if not self.medindo:
            return -1
        agora = cliente.relogio.agora()
        if agora < self.inicio:
            return -1
        return int((agora - self.inicio) * self.freq + 1e-9)

    def _monta(self, k):
        n = self.lado * self.lado
        r = cliente.conexao.chamar('vl53l7', canal=self.canal, res=self.lado)
        d, s, rf = r.get('d'), r.get('s'), r.get('r')
        if d is None:
            d, s, rf = [0] * n, [255] * n, [0] * n
        # a zona (l, c) do simulador (linha 0 em cima, coluna 0 à esquerda) vai para a posição em que
        # o sensor a entrega: espelhada na horizontal (e girada 180° se montado invertido)
        bruto = [None] * n
        for l in range(self.lado):
            for c in range(self.lado):
                ls, cs = (self.lado - 1 - l, c) if self.invertido else (l, self.lado - 1 - c)
                bruto[ls * self.lado + cs] = l * self.lado + c
        sc = k % 255
        idq = k & 0xFFFF
        mem = bytearray(16)
        mem[0:4] = bytes([0x10, 0x05, 0x05, sc])
        mem[8], mem[9] = idq >> 8, idq & 0xFF
        for i, bh in enumerate(self.lista):
            if bh == 0 or not (self.ligadas[i // 32] >> (i % 32)) & 1:
                continue
            tipo, tam, idx = bh & 0xF, (bh >> 4) & 0xFFF, bh >> 16
            msize = tipo * tam if 0x1 < tipo < 0xD else tam
            bloco = bytearray(msize)
            if idx == 0x54B4 and msize >= 9:
                bloco[8] = 30                                           # temperatura do chip
            elif idx == 0xCF7C:
                for z, j in enumerate(bruto):
                    bloco[z] = 1 if s[j] == 5 else 0
            elif idx == 0xD33C:
                for z, j in enumerate(bruto):
                    struct.pack_into('<h', bloco, 2 * z, max(-8192, min(8191, int(d[j]))) * 4)
            elif idx == 0xD43C:
                for z, j in enumerate(bruto):
                    bloco[z] = max(0, min(255, int(rf[j]) * 2))
            elif idx == 0xD47C:
                for z, j in enumerate(bruto):
                    bloco[z] = int(s[j]) & 0xFF if s[j] == 5 else 0
            mem += struct.pack('<I', bh) + bloco
        mem += bytes(8)
        mem[-4], mem[-3] = idq >> 8, idq & 0xFF
        self.quadro = bytes(self._troca(mem))
        self.k_quadro = k

    # ------------------------------------------------------------------ leitura
    def le(self, n):
        self._custo(n + 1)
        reg, p = self.ponteiro, self.pagina
        if reg == 0x7FFF:
            return [p] * n
        if p == 0:
            return [self._lreg0(reg + i) for i in range(n)]
        if p == 1:
            return [0x10 if reg + i == 0x21 else 0 for i in range(n)]
        if p == 2:
            if reg >= 0x2C00:
                a = reg - 0x2C00
                return (list(self.ui[a:a + n]) + [0] * n)[:n]
            k = self._k()
            if k < 0:
                return ([255, 0x05, 0x05, 0x10] + [0] * n)[:n]
            if n <= 4:
                return ([k % 255, 0x05, 0x05, 0x10] + [0] * n)[:n]
            if k != self.k_quadro:
                self._monta(k)
            return (list(self.quadro) + [0] * n)[reg:reg + n]
        return [0] * n

    def _lreg0(self, reg):
        if reg == 0x00:
            return 0xF0
        if reg == 0x01:
            return 0x02
        if reg == 0x06:
            return 0x81 if self.mcu_parado else 0x01
        if reg == 0x07:
            return 0x84 if self.mcu_parado else 0x00
        return 0


class BarramentoI2C:
    def __init__(self, num):
        self.num = num
        self.acima = {}       # dispositivos antes do mux
        self.canais = {}      # canal -> [dispositivos]
        self.mux = None
        # teclado (PCF8574 em 0x38): no brick atual ele fica na mesma placa da tela, no conector
        # TELA (barramento 0). "teclado": true no robo.json = placa antiga, no barramento 1.
        tec = cliente.config.get('teclado')
        if tec:
            bus_tec = 1 if tec is True else int(tec.get('barramento', 0))
            if bus_tec == num:
                self.acima[int(tec.get('endereco', 0x38)) if isinstance(tec, dict) else 0x38] = PCF8574()
        if num == 1:
            self.mux = Mux()
            self.acima[0x70] = self.mux
            from . import pinos as sim_pinos
            for s in cliente.config['vl53']:
                ch = sim_pinos.canal_mux(s['mux'])
                self.canais.setdefault(ch, []).append(VL53L0X(ch))
            for s in cliente.config.get('vl53l7', []):
                ch = sim_pinos.canal_mux(s['mux'])
                self.canais.setdefault(ch, []).append(VL53L7CX(ch, s))
            for s in cliente.config.get('tcs_i2c', []):
                ch = sim_pinos.canal_mux(s['mux'])
                self.canais.setdefault(ch, []).append(TCS34725(ch))

    def acha(self, addr):
        if addr in self.acima:
            return self.acima[addr]
        if self.mux is not None:
            for ch, devs in self.canais.items():
                if self.mux.mascara & (1 << ch):
                    for d in devs:
                        if d.addr == addr:
                            return d
        raise OSError(121, 'Remote I/O error')


_barramentos = {}


def barramento(num):
    if num not in _barramentos:
        _barramentos[num] = BarramentoI2C(num)
    return _barramentos[num]
