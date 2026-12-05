# Exemplo do sensor multizona VL53L7CX no Mariola (ligado num conector I2C, pelo mux)
#
# Os arquivos .py das bibliotecas usadas (vl53l7.py, vl53l7cx_firmware.py, portas.py) precisam estar
# dentro da pasta do projeto. O vl53l7cx_firmware.py é o firmware da ST (84 kB), que a lib manda
# para o sensor toda vez que ele liga.
#
# ---------------------------------------------------------------------------------------------
# Como o sensor funciona
# ---------------------------------------------------------------------------------------------
# * É um VL53L0X "com 64 olhos": mede a distância em 8x8 zonas (ou 4x4) num quadrado de 60° x 60°.
#   8x8 até 15 vezes por segundo; 4x4 até 60.
# * le() devolve uma matriz: matriz[0] é a linha de cima, matriz[l][0] a coluna da esquerda, olhando
#   para onde o sensor aponta. None = a zona não achou nada (longe demais, preto, muito de lado).
# * refletancia() dá, para o mesmo quadro, quanto cada zona reflete (%). O piso preto reflete quase
#   nada; o branco, bem mais. Dá para ver a linha ou o buraco preto à frente.
# * Montado baixo ou inclinado para baixo, as linhas de baixo veem o CHÃO: é assim que se vê um
#   degrau, um buraco ou um obstáculo baixo antes de chegar nele.
# * Ligar demora: a lib manda o firmware pelo I2C (~8 s a 100 kHz, ~2 s a 400 kHz). Crie o sensor
#   UMA vez no começo do programa, nunca dentro do laço.
# * Cada quadro 8x8 são ~390 bytes no I2C (~35 ms a 100 kHz). Nesse tempo os outros sensores do
#   mux esperam. Se precisar dos VL53L0X rápidos, use 4x4 ou uma frequência menor.
#
# Primeira vez com um sensor novo: CONFIRA A ORIENTAÇÃO. Rode este programa e ponha a mão perto
# do lado ESQUERDO do sensor (olhando para onde ele aponta): as colunas da esquerda da matriz é
# que têm de diminuir. Depois a mão em cima: as linhas de cima. Se der trocado, avise o professor
# (a lib ainda não foi testada num sensor de verdade). Sensor montado de cabeça para baixo:
# VL53L7CX(PORTA, invertido=True).
# ---------------------------------------------------------------------------------------------

import time

from portas import Portas
from vl53l7 import VL53L7CX

PORTA = Portas.I2C1      # conector onde o sensor está ligado (I2C1 a I2C8)
RESOLUCAO = 8            # 8 (8x8, até 15 Hz) ou 4 (4x4, até 60 Hz)


def mostra(dist, refl):
    print('distância (mm)'.ljust(6 * RESOLUCAO + 4) + 'refletância (%)')
    for ld, lr in zip(dist, refl):
        print(' '.join('%5s' % ('-' if v is None else v) for v in ld) + '    ' +
              ' '.join('%3s' % ('-' if v is None else v) for v in lr))


def main():
    print('Ligando o VL53L7CX (manda o firmware: alguns segundos)...')
    t = time.monotonic()
    sensor = VL53L7CX(PORTA, resolucao=RESOLUCAO)
    print(f'Pronto em {time.monotonic() - t:.1f} s. Temperatura do chip: {sensor.temperatura} °C')
    try:
        while True:
            dist = sensor.le()
            refl = sensor.refletancia()
            print()
            mostra(dist, refl)
            # a zona mais perto, ignorando as sem alvo
            perto = min((v, l, c) for l, linha in enumerate(dist) for c, v in enumerate(linha) if v is not None) \
                if any(v is not None for linha in dist for v in linha) else None
            if perto:
                print(f'mais perto: {perto[0]} mm na linha {perto[1]}, coluna {perto[2]}')
            time.sleep(0.5)
    finally:
        sensor.fecha()


if __name__ == '__main__':
    main()
