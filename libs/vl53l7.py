"""VL53L7CX (ST): sensor de distância multizona (4x4 ou 8x8 zonas, 60° x 60°), no mux I2C do Mariola.

É o driver oficial da ST (ULD "VL53L7CX_1.2.3", da biblioteca STM32duino VL53L7CX 1.0.3) passado
para Python, só com o que o robô usa: liga o sensor (carrega os 84 kB de firmware do arquivo
vl53l7cx_firmware.py, que tem de estar na mesma pasta), escolhe 4x4 ou 8x8 e a frequência, mede sem
parar e lê distância, estado e refletância de cada zona. Os simuladores emulam o mesmo protocolo,
então o programa é o mesmo no robô e no simulador.

Uso:
    from vl53l7 import VL53L7CX
    sensor = VL53L7CX(Portas.I2C8, resolucao=8)     # 8x8 até 15 Hz, 4x4 até 60 Hz
    matriz = sensor.le()                            # 8 linhas de 8 distâncias em mm
    # matriz[0] = linha de cima, matriz[i][0] = coluna da esquerda (olhando para onde o sensor
    # aponta); None = zona sem alvo (nada perto o bastante, chão preto, superfície muito de lado)
    refl = sensor.refletancia()                     # refletância estimada (%) do mesmo quadro

Com o sensor baixo ou inclinado para baixo, as linhas de baixo veem o chão.

Tempo para ligar: o firmware vai pelo I2C toda vez. Com o i2c-1 a 100 kHz são ~8 s; a 400 kHz,
~2 s. Crie o sensor uma vez no começo do programa. Cada quadro 8x8 são ~390 bytes no I2C (~35 ms
a 100 kHz), e o mux fica nesse canal enquanto isso: os outros sensores esperam.

ATENÇÃO, ainda não testado num sensor de verdade (03/12/2026): só contra o sensor emulado dos
simuladores. Confira a orientação (ESPELHA_HORIZONTAL/ESPELHA_VERTICAL, abaixo) com a mão na
frente do sensor antes de confiar nas colunas e linhas.

Licença: tradução do driver ULD da STMicroelectronics (COPYRIGHT(c) 2021 STMicroelectronics),
distribuído sob a BSD de 3 cláusulas; esta tradução fica sob a mesma licença, cujo texto está no
vl53l7cx_firmware.py (que tem de ir junto deste arquivo).
"""

import struct
import time

from smbus2 import SMBus, i2c_msg

try:                                     # from libs.vl53l7 import ... (pasta libs/ como pacote)
    from . import vl53l7cx_firmware as _fw
except ImportError:                      # from vl53l7 import ... (o arquivo na pasta do programa)
    import vl53l7cx_firmware as _fw

# ----------------------------------------------------------------------------- constantes da ST
_UI_CMD_STATUS = 0x2C00
_UI_CMD_START = 0x2C04
_UI_CMD_END = 0x2FFF

_DCI_ZONE_CONFIG = 0x5450
_DCI_FREQ_HZ = 0x5458
_DCI_RANGING_MODE = 0xAD30
_DCI_DSS_CONFIG = 0xAD38
_DCI_TARGET_ORDER = 0xAE64
_DCI_SINGLE_RANGE = 0xCD5C
_DCI_OUTPUT_CONFIG = 0xCD60
_DCI_OUTPUT_ENABLES = 0xCD68
_DCI_OUTPUT_LIST = 0xCD78
_DCI_PIPE_CONTROL = 0xCF78

# cabeçalhos dos blocos do quadro (1 alvo por zona): tipo (4 bits), tamanho (12 bits), índice (16 bits)
_START_BH = 0x0000000D
_METADATA_BH = 0x54B400C0
_COMMONDATA_BH = 0x54C00040
_AMBIENT_RATE_BH = 0x54D00104
_SPAD_COUNT_BH = 0x55D00404
_NB_TARGET_DETECTED_BH = 0xCF7C0401
_SIGNAL_RATE_BH = 0xCFBC0404
_RANGE_SIGMA_MM_BH = 0xD2BC0402
_DISTANCE_BH = 0xD33C0402
_REFLECTANCE_BH = 0xD43C0401
_TARGET_STATUS_BH = 0xD47C0401
_MOTION_DETECT_BH = 0xCC5008C0

_METADATA_IDX = 0x54B4
_NB_TARGET_DETECTED_IDX = 0xCF7C
_DISTANCE_IDX = 0xD33C
_REFLECTANCE_IDX = 0xD43C
_TARGET_STATUS_IDX = 0xD47C

# saídas ligadas: as obrigatórias (início, metadados, dados comuns) + nº de alvos, distância,
# refletância e estado. As outras (luz ambiente, SPADs, sinal, sigma, movimento) ficam desligadas
# para o quadro ser pequeno (8x8: 388 bytes; com tudo seriam ~1,4 kB)
_SAIDAS_LIGADAS = 0x7 | (1 << 5) | (1 << 8) | (1 << 9) | (1 << 10)


def _troca(buf):
    """SwapBuffer da ST: inverte a ordem dos bytes de cada grupo de 4 (o sensor fala big-endian)."""
    b = bytearray(buf)
    assert len(b) % 4 == 0
    for i in range(0, len(b), 4):
        b[i:i + 4] = b[i:i + 4][::-1]
    return b


def _div_c(a, b):
    """Divisão inteira do C (corta em direção ao zero)."""
    q = abs(a) // b
    return -q if a < 0 else q


class VL53L7CX:
    ENDERECO = 0x29
    MUX_ADDR = 0x70
    I2C_BUS = 1
    FREQ_MAX = {4: 60, 8: 15}
    STATUS_OK = 5
    STATUS_VALIDOS = (5, 9)          # a ST considera válidas as zonas com estado 5 e 9
    STATUS_SEM_ALVO = 255
    # Ordem das zonas que o sensor entrega x a da lib (linha 0 em cima, coluna 0 à esquerda, olhando
    # para onde o sensor aponta, com o conector do sensor para baixo). Pelas bibliotecas da ST e da
    # SparkFun o sensor entrega espelhado na horizontal. A CONFERIR NUM SENSOR DE VERDADE: ponha a
    # mão perto do lado esquerdo e veja se a coluna 0 é a que muda.
    ESPELHA_HORIZONTAL = True
    ESPELHA_VERTICAL = False
    TAMANHO_ESCRITA = 4096           # bytes por mensagem I2C (o i2c-dev do Linux aceita até 8192)

    def __init__(self, porta_mux=None, resolucao=8, frequencia_hz=None, invertido=False):
        """porta_mux: canal do mux (Portas.I2C1 a I2C8). resolucao: 4 ou 8. frequencia_hz: até 15
        (8x8) ou 60 (4x4); None = a máxima. invertido=True: sensor montado de cabeça para baixo
        (gira a matriz 180°; no simulador não muda nada, porque lá a montagem vem do robo.json)."""
        if porta_mux is None or porta_mux > 7 or porta_mux < 0:
            raise ValueError('Canal inválido (deve ser 0 a 7)')
        self.porta_mux = porta_mux
        self.invertido = bool(invertido)
        self.bus = SMBus(self.I2C_BUS)
        self.resolucao = 8
        self.frequencia_hz = 15
        self.medindo = False
        self.temperatura = None          # °C do chip, do último quadro
        self.quadros_corrompidos = 0
        self._ultimo = None
        self._tamanho_quadro = 0
        self._contador = 255
        self._offset = b''
        self._xtalk = b''
        self._seleciona()
        if not self._vivo():
            raise OSError(f'[VL53L7CX] Sensor não encontrado no canal {porta_mux}')
        self._inicializa()
        self._modo_continuo()
        self.configura(resolucao, frequencia_hz)
        self.inicia()

    # ------------------------------------------------------------------ I2C (plataforma da ST)
    def _seleciona(self):
        self.bus.write_byte(self.MUX_ADDR, 1 << self.porta_mux)

    def _escreve(self, reg, dados):
        """WrMulti: escreve a partir do registrador reg (16 bits), em pedaços de TAMANHO_ESCRITA."""
        dados = bytes(dados)
        for i in range(0, len(dados), self.TAMANHO_ESCRITA):
            r = reg + i
            msg = i2c_msg.write(self.ENDERECO, bytes([(r >> 8) & 0xFF, r & 0xFF]) + dados[i:i + self.TAMANHO_ESCRITA])
            self.bus.i2c_rdwr(msg)

    def _wr(self, reg, valor):
        self._escreve(reg, [valor & 0xFF])

    def _le(self, reg, n):
        """RdMulti: lê n bytes a partir do registrador reg (escrita do endereço + leitura, sem stop)."""
        w = i2c_msg.write(self.ENDERECO, [(reg >> 8) & 0xFF, reg & 0xFF])
        r = i2c_msg.read(self.ENDERECO, n)
        self.bus.i2c_rdwr(w, r)
        return bytes(list(r))

    def _rd(self, reg):
        return self._le(reg, 1)[0]

    # ------------------------------------------------------------------ funções internas da ST
    def _espera_resposta(self, tamanho, pos, reg, mascara, esperado):
        """_vl53l7cx_poll_for_answer: lê até (buf[pos] & mascara) == esperado, 10 ms entre leituras,
        no máximo 2 s."""
        tentativas = 0
        while True:
            buf = self._le(reg, tamanho)
            time.sleep(0.010)
            if tentativas >= 200:
                raise TimeoutError(f'[VL53L7CX] canal {self.porta_mux}: o sensor não respondeu '
                                   f'(registrador 0x{reg:04X})')
            if tamanho >= 4 and buf[2] >= 0x7F:
                raise OSError(f'[VL53L7CX] canal {self.porta_mux}: erro no MCU do sensor (0x{buf[2]:02X})')
            tentativas += 1
            if (buf[pos] & mascara) == esperado:
                return buf

    def _espera_boot_mcu(self):
        """_vl53l7cx_poll_for_mcu_boot (como na ST, 500 tentativas sem erro de tempo)."""
        for _ in range(500):
            s0 = self._rd(0x06)
            if s0 & 0x80:
                s1 = self._rd(0x07)
                if s1:
                    raise OSError(f'[VL53L7CX] canal {self.porta_mux}: erro no boot do MCU (0x{s1:02X})')
                return
            time.sleep(0.001)
            if s0 & 0x01:
                return

    def _vivo(self):
        """vl53l7cx_is_alive: identificação 0xF0 / 0x02."""
        try:
            self._wr(0x7FFF, 0x00)
            ident = self._le(0x0000, 2)
            self._wr(0x7FFF, 0x02)
        except OSError:
            return False
        return ident[0] == 0xF0 and ident[1] == 0x02

    def _dci_le(self, indice, n):
        """vl53l7cx_dci_read_data: pede ao firmware n bytes do índice e devolve no formato da memória."""
        cmd = bytes([(indice >> 8) & 0xFF, indice & 0xFF, (n & 0xFF0) >> 4, (n & 0xF) << 4,
                     0x00, 0x00, 0x00, 0x0F, 0x00, 0x02, 0x00, 0x08])
        self._escreve(_UI_CMD_END - 11, cmd)
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)
        buf = _troca(self._le(_UI_CMD_START, n + 12))
        return bytearray(buf[4:4 + n])

    def _dci_escreve(self, dados, indice):
        """vl53l7cx_dci_write_data: dados no formato da memória (inteiros little-endian)."""
        n = len(dados)
        cab = bytes([(indice >> 8) & 0xFF, indice & 0xFF, (n & 0xFF0) >> 4, (n & 0xF) << 4])
        rod = bytes([0x00, 0x00, 0x00, 0x0F, 0x05, 0x01, ((n + 8) >> 8) & 0xFF, (n + 8) & 0xFF])
        self._escreve(_UI_CMD_END - (n + 12) + 1, cab + bytes(_troca(dados)) + rod)
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)

    def _dci_troca(self, indice, n, pos, novo):
        """vl53l7cx_dci_replace_data."""
        d = self._dci_le(indice, n)
        d[pos:pos + len(novo)] = novo
        self._dci_escreve(d, indice)

    def _envia_offset(self, zonas):
        """_vl53l7cx_send_offset_data (a calibração de fábrica que veio da NVM do sensor)."""
        t = bytearray(self._offset)
        if zonas == 16:
            t[0x10:0x18] = bytes([0x0F, 0x04, 0x04, 0x00, 0x08, 0x10, 0x10, 0x07])
            t = _troca(t)
            sinal = list(struct.unpack_from('<64I', t, 0x3C))
            dist = list(struct.unpack_from('<64h', t, 0x140))
            for j in range(4):
                for i in range(4):
                    a = 2 * i + 16 * j
                    sinal[i + 4 * j] = ((sinal[a] + sinal[a + 1] + sinal[a + 8] + sinal[a + 9]) & 0xFFFFFFFF) // 4
                    dist[i + 4 * j] = _div_c(dist[a] + dist[a + 1] + dist[a + 8] + dist[a + 9], 4)
            sinal[16:] = [0] * 48
            dist[16:] = [0] * 48
            struct.pack_into('<64I', t, 0x3C, *sinal)
            struct.pack_into('<64h', t, 0x140, *dist)
            t = _troca(t)
        t = t[8:488] + bytes([0x00, 0x00, 0x00, 0x0F, 0x03, 0x01, 0x01, 0xE4])
        self._escreve(0x2E18, t)
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)

    def _envia_xtalk(self, zonas):
        """_vl53l7cx_send_xtalk_data (a forma padrão do crosstalk, da ST)."""
        t = bytearray(self._xtalk)
        if zonas == 16:
            t[0x08:0x10] = bytes([0x0F, 0x04, 0x04, 0x17, 0x08, 0x10, 0x10, 0x07])
            t[0x20:0x28] = bytes([0x00, 0x78, 0x00, 0x08, 0x00, 0x00, 0x00, 0x08])
            t = _troca(t)
            sinal = list(struct.unpack_from('<64I', t, 0x34))
            for j in range(4):
                for i in range(4):
                    a = 2 * i + 16 * j
                    sinal[i + 4 * j] = ((sinal[a] + sinal[a + 1] + sinal[a + 8] + sinal[a + 9]) & 0xFFFFFFFF) // 4
            sinal[16:] = [0] * 48
            struct.pack_into('<64I', t, 0x34, *sinal)
            t = _troca(t)
            t[0x134:0x138] = bytes([0xA0, 0xFC, 0x01, 0x00])
            t[0x78:0x7C] = bytes(4)
        self._escreve(0x2CF8, t)
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)

    def _inicializa(self):
        """vl53l7cx_init: reinicia o sensor, carrega o firmware, lê a calibração de fábrica e manda a
        configuração padrão. É a parte demorada (o firmware tem 84 kB)."""
        w, r = self._wr, self._rd
        # reinício por software
        w(0x7FFF, 0x00); w(0x0009, 0x04); w(0x000F, 0x40); w(0x000A, 0x03); r(0x7FFF); w(0x000C, 0x01)
        w(0x0101, 0x00); w(0x0102, 0x00); w(0x010A, 0x01); w(0x4002, 0x01); w(0x4002, 0x00)
        w(0x010A, 0x03); w(0x0103, 0x01); w(0x000C, 0x00); w(0x000F, 0x43)
        time.sleep(0.001)
        w(0x000F, 0x40); w(0x000A, 0x01)
        time.sleep(0.100)
        # espera o sensor ligar
        w(0x7FFF, 0x00)
        self._espera_resposta(1, 0, 0x06, 0xFF, 1)
        w(0x000E, 0x01); w(0x7FFF, 0x02)
        # libera o acesso ao firmware
        w(0x03, 0x0D); w(0x7FFF, 0x01)
        self._espera_resposta(1, 0, 0x21, 0x10, 0x10)
        w(0x7FFF, 0x00)
        r(0x7FFF); w(0x0C, 0x01)
        # liga
        w(0x7FFF, 0x00); w(0x101, 0x00); w(0x102, 0x00); w(0x010A, 0x01); w(0x4002, 0x01)
        w(0x4002, 0x00); w(0x010A, 0x03); w(0x103, 0x01); w(0x400F, 0x00); w(0x21A, 0x43)
        w(0x21A, 0x03); w(0x21A, 0x01); w(0x21A, 0x00); w(0x219, 0x00); w(0x21B, 0x00)
        # acorda o MCU
        w(0x7FFF, 0x00); r(0x7FFF); w(0x0C, 0x00); w(0x7FFF, 0x01); w(0x20, 0x07); w(0x20, 0x06)
        # carrega o firmware (3 páginas)
        fw = _fw.FIRMWARE
        w(0x7FFF, 0x09); self._escreve(0, fw[0x0000:0x8000])
        w(0x7FFF, 0x0A); self._escreve(0, fw[0x8000:0x10000])
        w(0x7FFF, 0x0B); self._escreve(0, fw[0x10000:0x15000])
        w(0x7FFF, 0x01)
        # confere se carregou
        w(0x7FFF, 0x02); w(0x03, 0x0D); w(0x7FFF, 0x01)
        self._espera_resposta(1, 0, 0x21, 0x10, 0x10)
        w(0x7FFF, 0x00); r(0x7FFF); w(0x0C, 0x01)
        # reinicia o MCU e espera
        w(0x7FFF, 0x00); w(0x114, 0x00); w(0x115, 0x00); w(0x116, 0x42); w(0x117, 0x00)
        w(0x0B, 0x00); r(0x7FFF); w(0x0C, 0x00); w(0x0B, 0x01)
        self._espera_boot_mcu()
        w(0x7FFF, 0x02)
        # calibração de fábrica (offset) da NVM
        self._escreve(0x2FD8, _fw.COMANDO_NVM)
        self._espera_resposta(4, 0, _UI_CMD_STATUS, 0xFF, 2)
        self._offset = self._le(_UI_CMD_START, 492)[:488]
        self._envia_offset(16)
        # crosstalk padrão
        self._xtalk = bytes(_fw.XTALK_PADRAO)
        self._envia_xtalk(16)
        # configuração padrão
        self._escreve(0x2C34, _fw.CONFIGURACAO_PADRAO)
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)
        self._dci_escreve(bytes([1, 0x00, 0x01, 0x00]), _DCI_PIPE_CONTROL)   # 1 alvo por zona
        self._dci_escreve(struct.pack('<I', 1), _DCI_SINGLE_RANGE)

    def _modo_continuo(self):
        """vl53l7cx_set_ranging_mode(CONTINUOUS): mede sem parar, com o maior tempo de integração que a
        frequência permite (alcance maior que o autônomo, que é o padrão da ST e gasta menos)."""
        d = self._dci_le(_DCI_RANGING_MODE, 8)
        d[0x01] = 0x1
        d[0x03] = 0x3
        self._dci_escreve(d, _DCI_RANGING_MODE)
        self._dci_escreve(struct.pack('<I', 0), _DCI_SINGLE_RANGE)

    def _resolucao_sensor(self):
        """vl53l7cx_get_resolution: 16 ou 64 zonas."""
        d = self._dci_le(_DCI_ZONE_CONFIG, 8)
        return d[0] * d[1]

    def _define_resolucao(self, lado):
        """vl53l7cx_set_resolution."""
        dss = self._dci_le(_DCI_DSS_CONFIG, 16)
        if lado == 4:
            dss[0x04], dss[0x06], dss[0x09] = 64, 64, 4
        else:
            dss[0x04], dss[0x06], dss[0x09] = 16, 16, 1
        self._dci_escreve(dss, _DCI_DSS_CONFIG)
        zona = self._dci_le(_DCI_ZONE_CONFIG, 8)
        zona[0x00] = zona[0x01] = lado
        zona[0x04] = zona[0x05] = 8 if lado == 4 else 4
        self._dci_escreve(zona, _DCI_ZONE_CONFIG)
        self._envia_offset(lado * lado)
        self._envia_xtalk(lado * lado)

    def _comeca(self):
        """vl53l7cx_start_ranging."""
        zonas = self._resolucao_sensor()
        self._tamanho_quadro = 0
        self._contador = 255
        saidas = [_START_BH, _METADATA_BH, _COMMONDATA_BH, _AMBIENT_RATE_BH, _SPAD_COUNT_BH,
                  _NB_TARGET_DETECTED_BH, _SIGNAL_RATE_BH, _RANGE_SIGMA_MM_BH, _DISTANCE_BH,
                  _REFLECTANCE_BH, _TARGET_STATUS_BH, _MOTION_DETECT_BH]
        ligadas = [_SAIDAS_LIGADAS, 0x00000000, 0x00000000, 0xC0000000]
        for i, bh in enumerate(saidas):
            if bh == 0 or not (ligadas[i // 32] >> (i % 32)) & 1:
                continue
            tipo, tam, idx = bh & 0xF, (bh >> 4) & 0xFFF, bh >> 16
            if 0x1 <= tipo < 0x0D:
                tam = zonas          # (0x54D0 a 0x54D0+960) ou zonas x alvos por zona, que é 1
                saidas[i] = (bh & ~0xFFF0) | (tam << 4)
                self._tamanho_quadro += tipo * tam
            else:
                self._tamanho_quadro += tam
            self._tamanho_quadro += 4
        self._tamanho_quadro += 24
        self._dci_escreve(struct.pack('<12I', *saidas), _DCI_OUTPUT_LIST)
        self._dci_escreve(struct.pack('<2I', self._tamanho_quadro, len(saidas) + 1), _DCI_OUTPUT_CONFIG)
        self._dci_escreve(struct.pack('<4I', *ligadas), _DCI_OUTPUT_ENABLES)
        # começa (modo com interrupção)
        self._wr(0x7FFF, 0x00); self._wr(0x09, 0x05); self._wr(0x7FFF, 0x02)
        self._escreve(_UI_CMD_END - 3, bytes([0x00, 0x03, 0x00, 0x00]))
        self._espera_resposta(4, 1, _UI_CMD_STATUS, 0xFF, 0x03)
        d = self._dci_le(0x5440, 12)
        if struct.unpack_from('<H', d, 8)[0] != self._tamanho_quadro:
            raise OSError(f'[VL53L7CX] canal {self.porta_mux}: o sensor não aceitou a lista de saídas')

    def _termina(self):
        """vl53l7cx_stop_ranging."""
        erro = 0
        parada = struct.unpack('<I', self._le(0x2FFC, 4))[0]
        if parada != 0x4FF:
            self._wr(0x7FFF, 0x00)
            self._wr(0x15, 0x16); self._wr(0x14, 0x01)
            tmp, tentativas = 0, 0
            while not (tmp & 0x80):
                tmp = self._rd(0x06)
                time.sleep(0.010)
                tentativas += 1
                if tentativas > 500:
                    erro = tmp
                    break
        tmp = self._rd(0x06)
        if tmp & 0x80:
            tmp = self._rd(0x07)
            if tmp not in (0x84, 0x85):
                erro = tmp
        self._wr(0x7FFF, 0x00); self._wr(0x14, 0x00); self._wr(0x15, 0x00)
        self._wr(0x09, 0x04); self._wr(0x7FFF, 0x02)
        if erro:
            raise OSError(f'[VL53L7CX] canal {self.porta_mux}: erro ao parar (0x{erro:02X})')

    def _quadro_pronto(self):
        """vl53l7cx_check_data_ready."""
        t = self._le(0x0000, 4)
        if t[0] != self._contador and t[0] != 255 and t[1] == 0x05 and (t[2] & 0x05) == 0x05 \
                and (t[3] & 0x10) == 0x10:
            return True
        if t[3] & 0x80:
            raise OSError(f'[VL53L7CX] canal {self.porta_mux}: erro no sensor (0x{t[2]:02X})')
        return False

    def _le_quadro(self):
        """vl53l7cx_get_ranging_data: (distâncias, estados, refletâncias) na ordem do sensor, ou None se
        o quadro veio corrompido."""
        t = self._le(0x0000, self._tamanho_quadro)
        self._contador = t[0]
        t = _troca(t)
        zonas = self.resolucao * self.resolucao
        nalvos = dist = refl = estado = None
        i = 16
        while i < self._tamanho_quadro:
            bh = struct.unpack_from('<I', t, i)[0]
            tipo, tam, idx = bh & 0xF, (bh >> 4) & 0xFFF, bh >> 16
            msize = tipo * tam if 0x1 < tipo < 0xD else tam
            p = i + 4
            if idx == _METADATA_IDX:
                self.temperatura = struct.unpack_from('<b', t, i + 12)[0]
            elif idx == _NB_TARGET_DETECTED_IDX:
                nalvos = list(t[p:p + zonas])
            elif idx == _DISTANCE_IDX:
                dist = list(struct.unpack_from('<%dh' % zonas, t, p))
            elif idx == _REFLECTANCE_IDX:
                refl = list(t[p:p + zonas])
            elif idx == _TARGET_STATUS_IDX:
                estado = list(t[p:p + zonas])
            i += msize + 4
        cab = (t[0x8] << 8) | t[0x9]
        rod = (t[self._tamanho_quadro - 4] << 8) | t[self._tamanho_quadro - 3]
        if cab != rod or None in (nalvos, dist, refl, estado):
            return None
        dist = [max(0, _div_c(d, 4)) for d in dist]
        refl = [r // 2 for r in refl]
        estado = [255 if n == 0 else s for n, s in zip(nalvos, estado)]
        return dist, estado, refl

    def _ordem(self):
        """Para cada zona da lib (linha 0 em cima, coluna 0 à esquerda), o índice da zona no sensor."""
        n = self.resolucao
        eh = self.ESPELHA_HORIZONTAL != self.invertido
        ev = self.ESPELHA_VERTICAL != self.invertido
        return [(n - 1 - l if ev else l) * n + (n - 1 - c if eh else c) for l in range(n) for c in range(n)]

    # ------------------------------------------------------------------ configuração
    def configura(self, resolucao=8, frequencia_hz=None):
        """resolucao 4 (4x4, até 60 Hz) ou 8 (8x8, até 15 Hz)."""
        if resolucao not in (4, 8):
            raise ValueError('resolucao deve ser 4 ou 8')
        if frequencia_hz is None:
            frequencia_hz = self.FREQ_MAX[resolucao]
        frequencia_hz = int(frequencia_hz)
        if not 1 <= frequencia_hz <= self.FREQ_MAX[resolucao]:
            raise ValueError(f'frequência de 1 a {self.FREQ_MAX[resolucao]} Hz na {resolucao}x{resolucao}')
        estava = self.medindo
        if estava:
            self.para()
        self._seleciona()
        self._define_resolucao(resolucao)
        self._dci_troca(_DCI_FREQ_HZ, 4, 0x01, bytes([frequencia_hz]))
        self.resolucao = resolucao
        self.frequencia_hz = frequencia_hz
        self._ultimo = None
        if estava:
            self.inicia()

    def inicia(self):
        self._seleciona()
        self._comeca()
        self.medindo = True

    def para(self):
        self._seleciona()
        self._termina()
        self.medindo = False

    # ------------------------------------------------------------------ leitura
    def dados_prontos(self):
        self._seleciona()
        return self._quadro_pronto()

    def le_tudo(self, timeout=2.0):
        """Espera um quadro novo: (distâncias, status, refletância), listas de resolucao² itens,
        zona 0 em cima à esquerda, linha por linha. Status 5 (ou 9) = válida, 255 = sem alvo
        (distância 0); os outros números são os da ST (zona duvidosa). Refletância = estimativa do
        sensor em % (supõe o alvo de frente enchendo a zona: chão visto de lado e chão preto dão bem
        menos que uma parede branca)."""
        if not self.medindo:
            self.inicia()
        fim = time.monotonic() + timeout
        while True:
            if self.dados_prontos():
                q = self._le_quadro()
                if q is not None:
                    break
                self.quadros_corrompidos += 1
            if time.monotonic() > fim:
                raise TimeoutError('[VL53L7CX] sem quadro novo')
            time.sleep(0.005)
        ordem = self._ordem()
        dist, stat, refl = ([v[k] for k in ordem] for v in q)
        self._ultimo = (dist, stat, refl)
        return dist, stat, refl

    def _matriz(self, valores, stat):
        r = self.resolucao
        return [[valores[l * r + c] if stat[l * r + c] in self.STATUS_VALIDOS else None for c in range(r)]
                for l in range(r)]

    def le(self, timeout=2.0):
        """Espera um quadro novo e devolve a matriz: resolucao linhas de resolucao distâncias em mm
        (linha 0 em cima, coluna 0 à esquerda); None onde a zona não tem alvo."""
        dist, stat, _ = self.le_tudo(timeout)
        return self._matriz(dist, stat)

    def refletancia(self):
        """Matriz da refletância estimada (%) do último quadro lido (None = zona sem alvo)."""
        if self._ultimo is None:
            return None
        dist, stat, refl = self._ultimo
        return self._matriz(refl, stat)

    def fecha(self):
        try:
            if self.medindo:
                self.para()
        except OSError:
            pass
        try:
            self.bus.close()
        except OSError:
            pass
