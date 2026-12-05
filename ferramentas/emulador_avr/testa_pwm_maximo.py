"""PWM máximo dos motores (firmwares de 25/11/2026): o teto gravado na EEPROM vale para tudo o que chega à ponte H.

Para o brick e para a placa externa confere: EEPROM vazia = 255 (sem limite); o comando grava, responde e vale na
hora; potência, velocidade com o PID, freio travado (e os motores 3/4 do brick) nunca passam do teto; o PID não
acumula além dele (sai da saturação sem passar do ponto); o valor sobrevive a religar; a calibração mede sob o
teto; 0 só consulta."""
import sys

from emu import *
from placa import *
from testa_brick import eeprom_brick

TETO = 128
# amostras do traço (256 us cada) num ciclo do PWM: brick 244 Hz = 4,1 ms; placa externa 76 Hz = 13,1 ms
JANELA = {'brick': 16, 'placa': 51}


def pico(e, col, dur, placa='brick'):
    """maior tensão média na ponte (0 a 1) num ciclo do PWM, nos últimos 'dur' segundos"""
    tr = e.traco()
    u = np.abs(tr[tr[:, 0] > e.t - dur][:, col])
    n = JANELA[placa]
    if len(u) < n:
        return float(u.max()) if len(u) else 0.0
    return float(np.convolve(u, np.ones(n) / n, 'valid').max())


def media(e, col, dur):
    tr = e.traco()
    return float(tr[tr[:, 0] > e.t - dur][:, col].mean())


def vel(e, dur=0.4):
    tr = e.traco()
    tr = tr[tr[:, 0] > e.t - dur]
    return float((tr[-1, 5] - tr[0, 5]) / (tr[-1, 0] - tr[0, 0]))


# ------------------------------------------------------------------ brick
def brick(eeprom):
    e = Mariola(*firmware('brick', 'novo'), eeprom=eeprom)
    e.roda(0.4)
    return e


def brick_teto(e, valor):
    r = e.comando(bytes([0xEB, valor] + [0] * 8), 3)
    return r[1] if len(r) == 3 and r[0] == 0xEB else None


def testa_brick():
    ee = bytearray(eeprom_brick())
    ee[33] = 0xFF
    s = {}
    e = brick(ee)
    s['EEPROM vazia: teto informado'] = brick_teto(e, 0)
    e.anda(0.5, 100, 0, 100, 0, cmd=POTENCIA)
    s['sem teto: potência 100 (ponte, 0 a 1)'] = media(e, 1, 0.3)
    s['gravar %d: resposta' % TETO] = brick_teto(e, TETO)
    e.anda(0.5, 100, 0, 100, 0, cmd=POTENCIA)
    s['potência 100: motor 1'] = media(e, 1, 0.3)
    s['potência 100: motor 3'] = media(e, 3, 0.3)
    e.anda(0.5, -100, 0, cmd=POTENCIA)
    s['potência -100: motor 1'] = media(e, 1, 0.3)
    e.anda(0.5, 30, 0, cmd=POTENCIA)
    s['potência 30 (abaixo do teto): motor 1'] = media(e, 1, 0.3)
    e.anda(0.5, 0, 0)
    e.anda(1.5, 100, 0)
    s['velocidade 100 (PID saturado): pico'] = pico(e, 1, 1.4)
    e.anda(1.5, 30, 0)
    s['velocidade 30 depois: pico na saída da saturação'] = pico(e, 1, 1.5)
    s['velocidade 30 depois: velocidade (cont/s)'] = round(vel(e))
    e.anda(0.5, 0, 0, freio=HOLD)
    e.mao(0, 1500)
    e.anda(0.5, 0, 0, freio=HOLD)
    s['freio travado contra a mão: pico'] = pico(e, 1, 0.45)
    e.mao(0, None)
    e.anda(0.5, 0, 0)
    s['consulta (0) não muda'] = brick_teto(e, 0)
    ee2 = e.eeprom()
    s['EEPROM[33]'] = ee2[33]

    e = brick(ee2)                                       # religa
    s['religado: teto informado'] = brick_teto(e, 0)
    e.anda(0.5, 100, 0, cmd=POTENCIA)
    s['religado: potência 100'] = media(e, 1, 0.3)
    e.envia(bytes([0xF3] + [0] * 9))                     # calibração com o teto
    e.roda(31.0)
    s['calibração: pico na ponte (motor 1)'] = pico(e, 1, 30.0)
    cal_teto = struct.unpack('<4i', e.eeprom(16))
    cal_cheio = struct.unpack('<4i', bytes(ee[:16]))
    s['calibração com teto / sem teto (motor 1)'] = round(cal_teto[0] / cal_cheio[0], 2)
    s['gravar 255: resposta'] = brick_teto(e, 255)
    e.anda(0.5, 100, 0, cmd=POTENCIA)
    s['255: potência 100'] = media(e, 1, 0.3)

    q = TETO / 255
    ok = (s['EEPROM vazia: teto informado'] == 255 and s['sem teto: potência 100 (ponte, 0 a 1)'] > 0.98
          and s['gravar %d: resposta' % TETO] == TETO
          and abs(s['potência 100: motor 1'] - q) < 0.02 and abs(s['potência 100: motor 3'] - q) < 0.02
          and abs(s['potência -100: motor 1'] + q) < 0.02 and abs(s['potência 30 (abaixo do teto): motor 1'] - 0.3) < 0.02
          and s['velocidade 100 (PID saturado): pico'] < q + 0.02
          and s['velocidade 30 depois: pico na saída da saturação'] < q + 0.02
          and s['freio travado contra a mão: pico'] < q + 0.02 and s['freio travado contra a mão: pico'] > q - 0.05
          and s['consulta (0) não muda'] == TETO and s['EEPROM[33]'] == TETO
          and s['religado: teto informado'] == TETO and abs(s['religado: potência 100'] - q) < 0.02
          and s['calibração: pico na ponte (motor 1)'] < q + 0.02 and s['calibração com teto / sem teto (motor 1)'] < 0.97
          and s['gravar 255: resposta'] == 255 and s['255: potência 100'] > 0.98)
    return s, ok


# ------------------------------------------------------------------ placa externa
def placa(eeprom):
    e = Placa('novo', eeprom=eeprom)
    e.roda(0.8)
    return e


def placa_teto(e, valor):
    r = e.cmd(18, valor)
    return r[1] if r else None


def testa_placa():
    ee = bytearray(open(os.path.join(BUILDS, 'eeprom_placa.bin'), 'rb').read())
    ee[36] = 0xFF
    s = {}
    e = placa(ee)
    s['EEPROM vazia: teto informado'] = placa_teto(e, 0)
    e.anda(0.5, 100, modo=MODO_PWM)
    s['sem teto: potência 100 (ponte, 0 a 1)'] = media(e, 1, 0.3)
    s['gravar %d: resposta' % TETO] = placa_teto(e, TETO)
    e.anda(0.5, 100, modo=MODO_PWM)
    s['potência 100'] = media(e, 1, 0.3)
    e.anda(0.5, -100, modo=MODO_PWM)
    s['potência -100'] = media(e, 1, 0.3)
    e.anda(0.5, 30, modo=MODO_PWM)
    s['potência 30 (abaixo do teto)'] = media(e, 1, 0.3)
    e.anda(0.5, 0)
    e.anda(1.5, 100)
    s['velocidade 100 (PID saturado): pico'] = pico(e, 1, 1.4, 'placa')
    e.anda(1.5, 30)
    s['velocidade 30 depois: pico na saída da saturação'] = pico(e, 1, 1.5, 'placa')
    s['velocidade 30 depois: velocidade (cont/s)'] = round(vel(e))
    e.cmd(SET_FREIO, 1)
    e.anda(0.5, 0)
    e.mao(0, 3000)
    e.anda(0.5, 0)
    s['freio travado contra a mão: pico'] = pico(e, 1, 0.45, 'placa')
    e.mao(0, None)
    e.cmd(SET_FREIO, 0)
    e.anda(0.5, 0)
    s['consulta (0) não muda'] = placa_teto(e, 0)
    ee2 = e.eeprom(256)
    s['EEPROM[36]'] = ee2[36]

    e = placa(ee2)
    s['religado: teto informado'] = placa_teto(e, 0)
    e.anda(0.5, 100, modo=MODO_PWM)
    s['religado: potência 100'] = media(e, 1, 0.3)
    e.envia(pacote(CALIBRACAO))
    e.roda(15.5)
    s['calibração: pico na ponte'] = pico(e, 1, 15.0, 'placa')
    cal_teto = struct.unpack('<2i', e.eeprom(8))
    cal_cheio = struct.unpack('<2i', bytes(ee[:8]))
    s['calibração com teto / sem teto'] = round(cal_teto[0] / cal_cheio[0], 2)
    s['gravar 255: resposta'] = placa_teto(e, 255)
    e.anda(0.5, 100, modo=MODO_PWM)
    s['255: potência 100'] = media(e, 1, 0.3)

    q = TETO / 255
    ok = (s['EEPROM vazia: teto informado'] == 255 and s['sem teto: potência 100 (ponte, 0 a 1)'] > 0.98
          and s['gravar %d: resposta' % TETO] == TETO
          and abs(s['potência 100'] - q) < 0.02 and abs(s['potência -100'] + q) < 0.02
          and abs(s['potência 30 (abaixo do teto)'] - 0.3) < 0.02
          and s['velocidade 100 (PID saturado): pico'] < q + 0.02
          and s['velocidade 30 depois: pico na saída da saturação'] < q + 0.02
          and s['freio travado contra a mão: pico'] < q + 0.02 and s['freio travado contra a mão: pico'] > q - 0.05
          and s['consulta (0) não muda'] == TETO and s['EEPROM[36]'] == TETO
          and s['religado: teto informado'] == TETO and abs(s['religado: potência 100'] - q) < 0.02
          and s['calibração: pico na ponte'] < q + 0.03 and s['calibração com teto / sem teto'] < 0.97
          and s['gravar 255: resposta'] == 255 and s['255: potência 100'] > 0.98)
    return s, ok


if __name__ == '__main__':
    if not os.path.exists(os.path.join(BUILDS, 'eeprom_placa.bin')):
        sys.exit('Falta builds/eeprom_placa.bin: rode "python testa_placa.py" uma vez antes.')
    falhou = 0
    for nome, f in (('BRICK', testa_brick), ('PLACA EXTERNA', testa_placa)):
        s, ok = f()
        print('\n%s, teto de PWM %d (esperado na ponte: %.2f)' % (nome, TETO, TETO / 255))
        for k, v in s.items():
            print('   %-52s %s' % (k, ('%.3f' % v) if isinstance(v, float) else v))
        print('   -> %s' % ('ok' if ok else 'FALHOU'))
        falhou += not ok
    sys.exit(1 if falhou else 0)
