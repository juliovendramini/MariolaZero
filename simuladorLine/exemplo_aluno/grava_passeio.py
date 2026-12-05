"""Passeio para juntar fotos da câmera de linha (para treinar uma rede de segmentação).

É o seguidor_camera.py com duas mudanças:
* o robô segue a linha em zigue-zague (DESVIO_MM para cada lado, a cada PERIODO_S segundos): andando
  sempre centrado, a linha fica sempre no meio da foto e a rede nunca a vê perto da borda;
* com GRAVA_NO_PROGRAMA = True, o próprio programa grava uma foto a cada INTERVALO_FOTO_S em fotos/
  (ao lado deste arquivo). Assim funciona igual no robô (só a foto; a máscara é rotulada depois).

No simulador não precisa do GRAVA_NO_PROGRAMA: rode com a opção --grava-camera, que grava a foto E a
máscara pronta (o simulador sabe o que tem em cada pixel):
    python simulador.py --robo robo_4x4_camera.json --programa exemplo_aluno/grava_passeio.py --mapa mapas/completo.json --grava-camera dados_sim
"""

import math
import os
import time

import cv2

import seguidor_camera as S

DESVIO_MM = 30          # quanto o robô se afasta da linha para cada lado
PERIODO_S = 5.0         # um vai e volta a cada PERIODO_S segundos
PARA_NO_VERMELHO = False  # False: passa por cima da fita vermelha da chegada (senão ela sai em 1 foto só)
GRAVA_NO_PROGRAMA = False
INTERVALO_FOTO_S = 0.3
PASTA_FOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fotos')

_posicao_original = S.posicao_linha
_abre_original = S.abre_camera


def posicao_com_desvio(preto):
    """Posição da linha somada a um desvio que vai e volta: o PD persegue a linha fora do centro."""
    erro = _posicao_original(preto)
    if erro is None:
        return None
    return erro + DESVIO_MM * math.sin(2 * math.pi * time.time() / PERIODO_S)


class CameraQueGrava:
    """Embrulha o VideoCapture: cada read() devolve o quadro e, de vez em quando, grava a foto."""

    def __init__(self, cam):
        self.cam = cam
        self.ultima = 0.0
        self.numero = 0
        os.makedirs(PASTA_FOTOS, exist_ok=True)
        self.prefixo = time.strftime('%Y%m%d-%H%M%S')

    def read(self):
        ok, img = self.cam.read()
        agora = time.monotonic()
        if ok and agora - self.ultima >= INTERVALO_FOTO_S:
            self.ultima = agora
            cv2.imwrite(os.path.join(PASTA_FOTOS, f'{self.prefixo}_{self.numero:05d}.png'), img)
            self.numero += 1
        return ok, img

    def release(self):
        self.cam.release()


def abre_camera():
    cam = _abre_original()
    return CameraQueGrava(cam) if GRAVA_NO_PROGRAMA else cam


S.posicao_linha = posicao_com_desvio
S.abre_camera = abre_camera
if not PARA_NO_VERMELHO:
    S.MIN_VERMELHO = 10 ** 9

if __name__ == '__main__':
    S.main()
