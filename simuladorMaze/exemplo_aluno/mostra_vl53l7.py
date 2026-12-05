"""Mostra o que o VL53L7CX (sensor multizona) vê, com o robô andando pelo labirinto.

Roda no simulador com o robo.json (VL53L7 na frente, no I2C7, a 6 cm do chão, olhando reto):
    python simulador.py --programa exemplo_aluno/mostra_vl53l7.py

A cada parada imprime a matriz 8x8 de distâncias (mm; '-' = zona sem alvo) e a refletância
estimada (%). Repare:
  * as linhas de baixo veem o CHÃO (mais perto quanto mais baixa a linha);
  * as linhas de cima passam por cima das paredes que estão longe (a parede tem 15 cm);
  * o piso preto aparece com refletância perto de 0 (o branco, ~25-40% visto de lado).
Na janela, os pontos laranja são o chão que o sensor mediu, os azuis as paredes, e o painel
mostra a matriz em cores. Troque altura_mm e inclinacao no robo.json e veja o que muda.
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
    sensor = VL53L7CX(Portas.I2C7, resolucao=8)       # 8x8, 15 quadros por segundo
    robo.espera_botao()
    mostra(sensor, 'no início')
    for passo in range(8):
        robo.anda_mm(300)
        mostra(sensor, f'depois de andar um ladrilho ({passo + 1})')
        robo.gira(90 if passo % 2 else -90)
        mostra(sensor, 'depois de girar')
    robo.para()
    sensor.fecha()


if __name__ == '__main__':
    main()
