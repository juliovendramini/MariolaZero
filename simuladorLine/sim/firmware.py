"""Firmware das placas de motor, emulado a partir do código real:

* placaBrickVendra.ino  (ATmega328PB do Mariola)  -> FirmwareMariola
* placaControleMotor.ino (ATtiny1616 one-wire)    -> FirmwarePlaca

O cliente (processo do aluno) só junta os bytes do pacote; quem decide a
resposta, os tempos e os efeitos nos motores é este módulo, porque o firmware
também age sem receber nada (PID a 40 Hz, parada por ângulo, timeouts).
"""

import math
import struct

from . import buzzer_mariola as BZ

TIMEOUT_MARIOLA = 5.0        # TIMEOUT 1250 com millis() 4x mais lento
TIMEOUT_PLACA = 5.0          # TIMEOUT_COMUNICACAO
WATCHDOG_PLACA = 12.0        # 10 s sem comunicação + watchdog de 2 s -> placa reinicia
NUM_LEDS = 10                # LEDStrip numLeds

# Timer2 do Mariola (firmware de 15/11/2026): ventoinha e buzzer dividem o timer e o pino 11, e o primeiro
# que for usado fica com ele até o brick reiniciar (aqui, até a rodada nova); o outro é ignorado. Os servos
# usam o Timer3 e funcionam junto com qualquer um dos dois. (No firmware de 26/10 os servos também entravam
# na disputa: o valor 1, TIMER2_SERVOS, não aparece mais nas respostas.) A reserva do Timer2 desliga só o
# servo 6, que é o próprio pino 11 (o simulador só tem os servos 1 a 4).
TIMER2_LIVRE, TIMER2_SERVOS, TIMER2_VENTOINHA, TIMER2_BUZZER = 0, 1, 2, 3
BUZZER_RECUSADO, BUZZER_OK, BUZZER_SOM_INVALIDO = 0, 1, 2


def _s8(b):
    return b - 256 if b > 127 else b


def _s16(v):
    v &= 0xFFFF
    return v - 65536 if v > 32767 else v


def _xor(buf):
    c = 0
    for b in buf:
        c ^= b
    return c & 0xFF


class FirmwareMariola:
    nivel_buzzer_eeprom = False      # endereço 32 da EEPROM: True = buzzer liga em HIGH (padrão: LOW)
    pwm_maximo_eeprom = 255          # endereço 33: PWM máximo dos 4 motores (firmware de 25/11/2026)

    def __init__(self, mundo):
        self.w = mundo
        self.ultimo = 0.0
        self.desativado = False
        self.ocupado_ate = -1.0
        self.velocidades = [0, 0, 0, 0]
        self.leds_porta4 = None      # porta 4 como fita de LEDs (None = servo); não aparece na tela
        self.ventoinha = None        # PWM da ventoinha (0-255) depois do primeiro ATIVA_VENTOINHA
        self.modo_timer2 = TIMER2_LIVRE
        # buzzer (só o estado, o som não toca no PC): o que está tocando e até quando (tempo simulado)
        self.buzzer_som = None       # número do som (1-23), 0 = tom avulso, None = em silêncio
        self.buzzer_freq = 0         # Hz do tom avulso
        self.buzzer_fim = -math.inf
        self.buzzer_liga_high = FirmwareMariola.nivel_buzzer_eeprom   # EEPROM: vale para o brick todo
        self._aplica_pwm_maximo(FirmwareMariola.pwm_maximo_eeprom)

    def _aplica_pwm_maximo(self, valor):
        """aplicaPwmMaximo: o teto vale para os 4 motores (potência, PID e calibração)"""
        FirmwareMariola.pwm_maximo_eeprom = valor or 255
        for m in self.w.por_mariola.values():
            m.pwm_maximo = FirmwareMariola.pwm_maximo_eeprom

    def motor(self, canal):
        return self.w.por_mariola.get(canal)

    def _estado(self):
        e = 0
        m1, m2 = self.motor(1), self.motor(2)
        if m1:
            e |= m1.estado() & 0b11
        if m2:
            e |= (m2.estado() & 0b11) << 2
        return e

    def _resposta(self, hdr, t):
        c = []
        for canal in (1, 2):
            m = self.motor(canal)
            c.append(m.le_contagem(t) if m else 0)
        return bytes([hdr]) + struct.pack('>ii', c[0], c[1]) + bytes([self._estado()])

    def quadro(self, f, t):
        """Recebe um pacote de 10 bytes. Devolve (resposta, atraso) ou None."""
        if t < self.ocupado_ate:          # calibrando: não atende a serial
            return None
        cmd = f[0]
        if cmd < 0xEB or cmd > 0xFD:
            return None
        self.ultimo = t
        if self.desativado:
            self.desativado = False
            for m in self.w.por_mariola.values():
                m.desligado = False
        if cmd == 0xFD:                                      # ENVIA_SERVOS
            servos = {}
            for i in range(1, 5):
                if f[i] <= 180:                              # Timer3: não depende do Timer2
                    servos[str(i)] = f[i]
                    if i == 4:                               # ativaPorta4ComoServo
                        self.leds_porta4 = None
                else:
                    servos[str(i)] = 200                     # detach
            self.w.servos = servos
            return (b'\xFD', 0.0002)
        if cmd in (0xEF, 0xEE, 0xED, 0xEC):
            return (self._buzzer(cmd, f, t), 0.0003)
        if cmd == 0xEB:                                      # CONFIGURA_PWM_MAXIMO: 1-255 grava, 0 consulta
            if f[1] != 0:
                self._aplica_pwm_maximo(f[1])
            return (bytes([0xEB, FirmwareMariola.pwm_maximo_eeprom, 0]), 0.0003)
        if cmd in (0xFC, 0xF8):                              # ENVIA_MOTORES / 4X4 (PID)
            modo4x4 = cmd == 0xF8
            v = [_s8(f[1]), _s8(f[2]), _s8(f[3]), _s8(f[4])]
            if modo4x4:
                v[2], v[3] = v[0], v[1]
            freio = f[9] == 1
            giros = [_s16((f[5] << 8) | f[6]), _s16((f[7] << 8) | f[8])]   # int16 no firmware!
            for i, canal in enumerate((1, 2)):
                m = self.motor(canal)
                self.velocidades[i] = v[i]
                if m is None:
                    continue
                m.travado = freio
                m.modo = 'pid'
                m.setpoint = m.mapa(v[i])
                if giros[i] != 0:
                    m.alvo = m.contagem + giros[i] if m.setpoint >= 0 else m.contagem - giros[i]
                if v[i] == 0:
                    m.alvo = None
            for i, canal in ((2, 3), (3, 4)):                 # motores sem encoder
                m = self.motor(canal)
                self.velocidades[i] = v[i]
                if m is None:
                    continue
                m.travado = freio
                if modo4x4:                                  # seguem o PID do 1 e do 2
                    src = self.motor(canal - 2)
                    m.modo = 'pid'
                    m.setpoint = m.mapa(v[i]) if src is None else src.setpoint
                    m.alvo = None
                else:
                    m.modo = 'pwm'
                    m.pwm = v[i]
            return (self._resposta(0xFC, t), 0.0004)
        if cmd in (0xFA, 0xF7):                              # ENVIA_MOTORES_POTENCIA / 4X4
            v = [_s8(f[1]), _s8(f[2]), _s8(f[3]), _s8(f[4])]
            if cmd == 0xF7:
                v[2], v[3] = v[0], v[1]
            freio = f[9] == 1
            for i, canal in enumerate((1, 2, 3, 4)):
                m = self.motor(canal)
                self.velocidades[i] = v[i]
                if m is None:
                    continue
                m.travado = freio
                m.alvo = None
                if v[i] == 0 and canal <= 2:
                    m.modo = 'pid'
                    m.setpoint = 0
                else:
                    m.modo = 'pwm'
                    m.pwm = v[i]
            return (self._resposta(0xFC, t), 0.0004)
        if cmd == 0xFB:                                      # ATUALIZA_MOTORES
            return (self._resposta(0xFB, t), 0.0004)
        if cmd == 0xF9:                                      # ENVIA_PID
            return (b'\xF9', 0.003)
        if cmd == 0xF6:                                      # LED_RGB_ALL
            self.w.leds = [(f[1], f[2], f[3])] * NUM_LEDS
            return (b'\xF6', 0.0005)
        if cmd == 0xF5:                                      # LED_RGB_ONE
            if f[4] < NUM_LEDS:
                leds = list(self.w.leds)
                leds[f[4]] = (f[1], f[2], f[3])
                self.w.leds = leds
            return (b'\xF5', 0.0005)
        if cmd in (0xF1, 0xF0):                              # LED_RGB_ALL_PORTA4 / LED_RGB_ONE_PORTA4
            if self.leds_porta4 is None:                     # ativaPorta4ComoLed: desliga o servo 4, apaga
                self.leds_porta4 = [(0, 0, 0)] * NUM_LEDS
                self.w.servos = dict(self.w.servos, **{'4': 200})
            if cmd == 0xF1:
                self.leds_porta4 = [(f[1], f[2], f[3])] * NUM_LEDS
            elif f[4] < NUM_LEDS:
                self.leds_porta4[f[4]] = (f[1], f[2], f[3])
            return (bytes([cmd]), 0.0005)
        if cmd == 0xF4:                                     # OBTEM_CALIBRACAO_MOTORES
            m1, m2 = self.motor(1), self.motor(2)
            c1 = m1.cal[0] if m1 else 0
            c2 = m2.cal[0] if m2 else 0
            # último byte: estado da calibração (firmware de 10/11/2026), 4 bits por motor: bit 0 =
            # calibrado, bit 1 = encoder invertido, bits 2-3 = resultado da última calibração (0 = ok)
            estado = (0x01 if c1 else 0) | (0x10 if c2 else 0)
            return (b'\xF4' + struct.pack('>ii', c1, c2) + bytes([estado]), 0.0004)
        if cmd == 0xF3:                                      # CALIBRA_MOTORES (bloqueia ~30 s)
            self.ocupado_ate = t + 30.0
            for canal in (1, 2):                             # mede sob o PWM máximo (sem teto: a de sempre)
                m = self.motor(canal)
                if m is not None:
                    c = int(m.cal_cheia * m.pwm_maximo / 255.0)
                    m.cal = [c, -c]
            return (b'\xF3', 0.0002)
        if cmd == 0xF2:                                      # ATIVA_VENTOINHA
            if self.modo_timer2 == TIMER2_LIVRE:             # configuraTimer2PWMVentoinha (servos 1-4 seguem)
                self._reserva_timer2(TIMER2_VENTOINHA)
                self.ventoinha = 0
            if self.modo_timer2 == TIMER2_VENTOINHA:         # ignora se o Timer2 é do buzzer
                self.ventoinha = f[1]                        # o timeout de 5 s não desliga a ventoinha
            return (b'\xF2', 0.0002)                         # responde mesmo quando ignora
        return None

    # ------------------------------------------------------------------ Timer2 e buzzer
    def _reserva_timer2(self, modo):
        if self.modo_timer2 == TIMER2_LIVRE:
            self.modo_timer2 = modo
        return self.modo_timer2 == modo

    def _reserva_buzzer(self):
        if self.modo_timer2 == TIMER2_LIVRE:                 # reservaBuzzer (os servos 1-4 seguem no Timer3)
            self._reserva_timer2(TIMER2_BUZZER)
        return self.modo_timer2 == TIMER2_BUZZER

    def buzzer_tocando(self, t):
        return t < self.buzzer_fim

    def _para_buzzer(self):
        self.buzzer_som = None
        self.buzzer_fim = -math.inf

    def _buzzer(self, cmd, f, t):
        """TOCA_BUZZER, TOCA_SOM, CONSULTA_BUZZER e CONFIGURA_BUZZER. Resposta de 3 bytes:
        [comando, status, modo do Timer2 já atualizado]."""
        status = BUZZER_RECUSADO
        if cmd == 0xEF:                                      # TOCA_BUZZER: frequência e duração
            freq = (f[1] << 8) | f[2]
            dur = (f[3] << 8) | f[4]
            if freq == 0 or dur == 0:                        # parar não reserva o Timer2
                if self.modo_timer2 == TIMER2_BUZZER:
                    self._para_buzzer()
                status = BUZZER_OK
            elif self._reserva_buzzer():                     # um som novo substitui o que estiver tocando
                self.buzzer_som, self.buzzer_freq = 0, min(20000, max(31, freq))
                self.buzzer_fim = t + BZ.duracao_tom(dur)
                status = BUZZER_OK
        elif cmd == 0xEE:                                    # TOCA_SOM: número, repetições, velocidade
            numero, repeticoes, velocidade = f[1], f[2], f[3]
            if numero > BZ.QUANTIDADE_SONS:
                status = BUZZER_SOM_INVALIDO
            elif numero == 0:
                if self.modo_timer2 == TIMER2_BUZZER:
                    self._para_buzzer()
                status = BUZZER_OK
            elif self._reserva_buzzer():
                self.buzzer_som = numero
                self.buzzer_fim = t + BZ.duracao_som(numero, repeticoes, velocidade)
                status = BUZZER_OK
        elif cmd == 0xED:                                    # CONSULTA_BUZZER
            status = 1 if self.buzzer_tocando(t) else 0
        else:                                                # CONFIGURA_BUZZER: 0/1 grava, outro só consulta
            if f[1] in (0, 1):
                self.buzzer_liga_high = f[1] == 1
                FirmwareMariola.nivel_buzzer_eeprom = self.buzzer_liga_high
            status = 1 if self.buzzer_liga_high else 0
        return bytes([cmd, status, self.modo_timer2])

    def passo(self, t):
        if not self.desativado and t - self.ultimo > TIMEOUT_MARIOLA:
            self.desativado = True
            for m in self.w.por_mariola.values():
                m.setpoint = 0
                m.pwm = 0
                m.alvo = None
                m.desligado = True
            self.w.leds = [(0, 0, 0)] * NUM_LEDS       # sem comando os LEDs também apagam
            if self.leds_porta4 is not None:
                self.leds_porta4 = [(0, 0, 0)] * NUM_LEDS
            self.w.servos = {str(i): 200 for i in range(1, 5)}   # detach (o Timer2 continua com quem tinha)
            if self.modo_timer2 == TIMER2_BUZZER:      # melodia repetindo não fica tocando sozinha
                self._para_buzzer()


class FirmwarePlaca:
    MODO_PID, MODO_PWM, SET_FREIO, RESET, CALIBRACAO = 0, 1, 2, 3, 4
    SET_KP, SET_KI, SET_KD, SET_CAL, ATUALIZA, GET_CAL = 5, 6, 7, 8, 9, 10
    SET_KP_FREIO, SET_KD_FREIO, SET_DELTA_FREIO = 11, 12, 13
    SET_PWM_MAXIMO = 18
    pwm_maximo_eeprom = {}           # id da placa -> PWM máximo (endereço 36 da EEPROM, firmware de 25/11/2026)

    def __init__(self, mundo, motor, id_placa):
        self.w = mundo
        self.m = motor
        self.id = id_placa
        self.ultimo = 0.0
        self.modo_atual = 0
        self.ocupado_ate = -1.0
        motor.pwm_maximo = FirmwarePlaca.pwm_maximo_eeprom.get(id_placa, 255)

    def _resp(self, b2, payload4, modo=None):
        p = bytes([self.id, self.modo_atual if modo is None else modo, b2 & 0xFF]) + payload4
        return p + bytes([_xor(p)])

    def _padrao(self, t):
        return self._resp(self.m.estado(), struct.pack('>i', self.m.le_contagem(t)))

    def quadro(self, f, t):
        """Pacote de 6 bytes já com CRC conferido e ID desta placa."""
        if t < self.ocupado_ate:
            return None
        m = self.m
        modo = f[1]
        self.ultimo = t
        m.desligado = False
        h, ah = struct.pack('>h', _s16(m.cal[0])), struct.pack('>h', _s16(m.cal[1]))
        if modo == self.RESET:
            m.reset()
            self.modo_atual = self.MODO_PID
            return (self._padrao(t), 0.0008)
        if modo == self.CALIBRACAO:
            self.modo_atual = self.CALIBRACAO
            self.ocupado_ate = t + 14.0
            m.para()
            m.contagem = 0.0
            c = int(0.8 * m.vlivre * (m.pwm_maximo / 255.0) / 40.0)   # mede sob o PWM máximo
            m.cal = [c, -c]
            h, ah = struct.pack('>h', c), struct.pack('>h', -c)
            return (self._resp(1, h + ah, self.CALIBRACAO), 14.0)    # [2] = estado: calibrado, ok
        if modo == self.GET_CAL:
            return (self._resp(1 if m.cal[0] != 0 else 0, h + ah, self.GET_CAL), 0.0008)
        if modo == self.SET_CAL:
            d = f[2]
            m.cal[0 if d == 0 else 1] = _s16((f[3] << 8) | f[4])
            h, ah = struct.pack('>h', _s16(m.cal[0])), struct.pack('>h', _s16(m.cal[1]))
            return (self._resp(1 if m.cal[0] != 0 else 0, h + ah, self.SET_CAL), 0.0008)
        if modo in (self.SET_KP, self.SET_KI, self.SET_KD, self.SET_KP_FREIO,
                    self.SET_KD_FREIO, self.SET_DELTA_FREIO):
            return (self._resp(0, bytes([f[2], f[3], 0, 0]), modo), 0.0008)
        if modo == self.SET_PWM_MAXIMO:                      # 1-255 grava, 0 só consulta
            if f[2] != 0:
                FirmwarePlaca.pwm_maximo_eeprom[self.id] = f[2]
                m.pwm_maximo = f[2]
            return (self._resp(m.pwm_maximo, bytes(4), modo), 0.0008)
        if modo == self.SET_FREIO:
            m.travado = f[2] == 1
            return (self._padrao(t), 0.0008)
        if modo == self.ATUALIZA:
            return (self._padrao(t), 0.0008)
        if modo in (self.MODO_PID, self.MODO_PWM):
            self.modo_atual = modo
            v = _s8(f[2])
            giro = (f[3] << 8) | f[4]                       # uint16 nesta placa
            if modo == self.MODO_PID:
                if m.cal[0] != 0:
                    m.modo = 'pid'
                    m.setpoint = m.mapa(v)
                else:                                        # sem calibração: PWM direto
                    m.modo = 'pwm'
                    m.pwm = v
                if giro > 0 and m.modo == 'pid':
                    m.alvo = m.contagem + giro if m.setpoint >= 0 else m.contagem - giro
                else:
                    m.alvo = None                            # giro 0 cancela (diferente do Mariola)
            else:
                m.alvo = None
                if v == 0:
                    m.modo = 'pid'
                    m.setpoint = 0
                else:
                    m.modo = 'pwm'
                    m.pwm = v
            if v == 0:
                m.alvo = None
            est = 1 if v > 0 else 2 if v < 0 else 0
            return (self._resp(est, struct.pack('>i', m.le_contagem(t))), 0.0008)
        return (self._padrao(t), 0.0008)

    def passo(self, t):
        ocioso = t - self.ultimo
        if ocioso > WATCHDOG_PLACA:            # watchdog reinicia a placa: contagem volta a 0
            self.m.reset()
            self.modo_atual = self.MODO_PID
            self.ultimo = t
        elif ocioso > TIMEOUT_PLACA and not self.m.desligado:
            self.m.setpoint = 0
            self.m.pwm = 0
            self.m.alvo = None
            self.m.desligado = True


def placa_pacote(fws, f, t):
    """Barramento one-wire: entrega o pacote à placa com aquele ID (se o CRC bater)."""
    if len(f) != 6 or _xor(f[:5]) != f[5]:
        return None
    if f[0] == 254:                       # broadcast das placas de servo: todas aceitam, nenhuma responde
        for fw in list(fws.values()):
            if getattr(fw, 'eh_servo', False):
                fw.quadro(f, t)
        return None
    fw = fws.get(f[0])
    if fw is None:
        return None
    return fw.quadro(f, t)
