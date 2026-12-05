"""Mostra o que o VL53L7CX (sensor multizona) vê, com o robô andando reto pela pista.

Roda no simulador com o robo_4x4.json (VL53L7 na frente, no I2C4, a 6 cm do chão, olhando reto):
    python simulador.py --programa exemplo_aluno/mostra_vl53l7.py

A cada parada imprime a matriz 8x8 de distâncias (mm; '-' = zona sem alvo) e a refletância
estimada (%). Repare:
  * as linhas de baixo veem o CHÃO (mais perto quanto mais baixa a linha);
  * a linha preta aparece com refletância perto de 0, o branco com 35-60%;
  * um obstáculo ou a rampa à frente aparecem como distâncias menores nas linhas do meio.
Na janela, os pontos laranja são o chão que o sensor mediu, os azuis os objetos, e o painel
mostra a matriz em cores. Troque altura_mm e inclinacao no robo_4x4.json e veja o que muda
(inclinacao -30 = o sensor olha para baixo: quase todas as zonas veem o chão).
"""

from portas import Portas
from robo import Robo
from vl53l7 import VL53L7CX


def mostra(sensor, titulo):
    dist = sensor.le()
    refl = sensor.refletancia()
    print(f'--- {titulo}')
    print('distância (mm)'.ljust(48) + 'refletância (%)')
    for ld, lr in zip(dist, refl):
        print(' '.join('%5s' % ('-' if v is None else v) for v in ld) + '    ' +
              ' '.join('%3s' % ('-' if v is None else v) for v in lr))


def main():
    robo = Robo()
    sensor = VL53L7CX(Portas.I2C4, resolucao=8)       # 8x8, 15 quadros por segundo
    robo.espera_botao()
    mostra(sensor, 'no início')
    for passo in range(4):
        robo.anda_mm(150)
        mostra(sensor, f'depois de andar {150 * (passo + 1)} mm')
    robo.para()
    sensor.fecha()


if __name__ == '__main__':
    main()
