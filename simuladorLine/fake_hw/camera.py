"""cv2.VideoCapture do simulador: a câmera de linha (embaixo do robô, olhando para o chão).

O OpenCV de verdade continua sendo usado para todo o resto (cvtColor, threshold, findContours...);
só a captura é trocada. O dispositivo da câmera de linha vem do robo.json
(camera_linha.dispositivos, padrão '/dev/video_usb2'). Arquivos de vídeo/imagem que existem no PC
abrem com o VideoCapture verdadeiro.

Tempo: a câmera solta um quadro a cada 1/fps (relógio do simulador). read() devolve o quadro mais
novo; se ele já foi lido, espera o próximo (como no robô, o laço fica preso no fps da câmera).
O tempo que o PC leva processando a imagem não conta (no Banana Pi conta: veja o README).

Gravação (para treinar rede de segmentação): com SIM_GRAVA_CAMERA = pasta (o simulador põe essa
variável com a opção --grava-camera), cada quadro lido pelo programa, no máximo um a cada
SIM_GRAVA_INTERVALO s simulados (padrão 0,3), vai para pasta/imagens/<prefixo>_<n>.png e, se
SIM_GRAVA_MASCARA não for '0', a máscara de classes para pasta/mascaras/ com o mesmo nome:
0 fundo (branco, madeira, fora da pista), 1 linha (preto), 2 verde, 3 vermelho, 4 prata e
255 = ignorar (rodas e tampas que tapam o chão). O prefixo (SIM_GRAVA_PREFIXO) é o mapa + a hora
em que o programa começou: uma gravação por prefixo, para separar treino e validação por gravação.
"""

import math
import os
import sys
import time

import numpy as np

from . import cliente
from sim import camera_linha as CL

CAP_PROP_POS_MSEC, CAP_PROP_FRAME_WIDTH, CAP_PROP_FRAME_HEIGHT, CAP_PROP_FPS = 0, 3, 4, 5
CAP_PROP_BUFFERSIZE = 38

# material do chão (sim/ladrilhos.py: branco, preto, verde, vermelho, prata, madeira, fora) -> classe
CLASSE_DO_MATERIAL = np.array([0, 1, 2, 3, 4, 0, 0], np.uint8)
CLASSE_IGNORAR = 255

_geometrias = {}
_avisados = set()


class _Gravador:
    """Grava as fotos da câmera de linha (e as máscaras) quando SIM_GRAVA_CAMERA existe."""

    def __init__(self):
        self.pasta = os.environ.get('SIM_GRAVA_CAMERA') or None
        self.intervalo = float(os.environ.get('SIM_GRAVA_INTERVALO') or 0.3)
        self.com_mascara = os.environ.get('SIM_GRAVA_MASCARA', '1') != '0'
        self.prefixo = os.environ.get('SIM_GRAVA_PREFIXO') or 'camera'
        self.t_ultima = -math.inf
        self.n = 0
        self.pronto = False

    def _prepara(self):
        self.pasta_img = os.path.join(self.pasta, 'imagens')
        self.pasta_msk = os.path.join(self.pasta, 'mascaras')
        os.makedirs(self.pasta_img, exist_ok=True)
        if self.com_mascara:
            os.makedirs(self.pasta_msk, exist_ok=True)
        self.pronto = True
        _avisa(f'gravando a câmera de linha em {self.pasta} (1 quadro a cada {self.intervalo:g} s, '
               f'{"foto e máscara" if self.com_mascara else "só a foto"}, nomes {self.prefixo}_NNNNN.png)')

    def talvez(self, t, img, mats, geo):
        if self.pasta is None or t - self.t_ultima < self.intervalo - 1e-9:
            return
        import cv2
        if not self.pronto:
            self._prepara()
        self.t_ultima = t
        nome = f'{self.prefixo}_{self.n:05d}.png'
        while os.path.exists(os.path.join(self.pasta_img, nome)):
            self.n += 1
            nome = f'{self.prefixo}_{self.n:05d}.png'
        self.n += 1
        # a máscara antes da foto: se o programa for interrompido no meio (fim da rodada, LoP), não sobra
        # foto sem máscara (quem junta os pares parte das fotos)
        if self.com_mascara:
            msk = CLASSE_DO_MATERIAL[np.minimum(mats, len(CLASSE_DO_MATERIAL) - 1)].reshape(geo.h, geo.w)
            msk[geo.tapado] = CLASSE_IGNORAR
            cv2.imwrite(os.path.join(self.pasta_msk, nome), msk)
        cv2.imwrite(os.path.join(self.pasta_img, nome), img)


_gravador = _Gravador()


def _geometria(w, h):
    if (w, h) not in _geometrias:
        _geometrias[(w, h)] = CL.Geometria(cliente.config, w, h)
    return _geometrias[(w, h)]


def _avisa(msg):
    if msg not in _avisados:
        _avisados.add(msg)
        print('[simulador] ' + msg, file=sys.stderr, flush=True)


def instala():
    """Troca cv2.VideoCapture (se o OpenCV estiver instalado neste Python)."""
    try:
        import cv2
    except ImportError:
        return
    VideoCapture._Real = cv2.VideoCapture
    cv2.VideoCapture = VideoCapture


class VideoCapture:
    _Real = None

    def __init__(self, fonte=None, api=None, *args):
        self._real = None
        self._aberta = False
        if fonte is not None:
            self.open(fonte, api, *args)

    def open(self, fonte, api=None, *args):
        self.release()
        if isinstance(fonte, str) and os.path.isfile(fonte) and self._Real is not None:
            self._real = self._Real(fonte) if api is None else self._Real(fonte, api, *args)
            return self._real.isOpened()
        c = CL.config(cliente.config)
        if c is None:
            _avisa(f'VideoCapture({fonte!r}): este robô não tem câmera de linha ("camera_linha" no robo.json)')
            return False
        if fonte not in c['dispositivos']:
            _avisa(f'VideoCapture({fonte!r}): não existe no simulador. A câmera de linha é '
                   f'{" ou ".join(repr(d) for d in c["dispositivos"])}; a das vítimas é simulada pelo módulo visao')
            return False
        self._w, self._h = int(c['largura_px']), int(c['altura_px'])
        self._fps = float(c['fps'])
        self._t_quadro = -math.inf
        self._quadro = None
        self._aberta = True
        return True

    def isOpened(self):
        return self._real.isOpened() if self._real is not None else self._aberta

    def release(self):
        if self._real is not None:
            self._real.release()
            self._real = None
        self._aberta = False

    def grab(self):
        if self._real is not None:
            return self._real.grab()
        if not self._aberta:
            return False
        p = 1.0 / self._fps
        agora = time.monotonic()
        t = math.floor(agora / p + 1e-6) * p            # último quadro que a câmera soltou
        if t <= self._t_quadro + 1e-9:                  # esse já foi lido: espera o próximo
            t = self._t_quadro + p
            time.sleep(max(0.0, t - agora))
        self._t_quadro = t
        r = cliente.conexao.chamar('camera_linha', largura=self._w, altura=self._h)
        geo = _geometria(self._w, self._h)
        mats = CL.decodifica(r['m'], self._w * self._h)
        self._quadro = CL.compoe(geo, mats, np.random.default_rng(r['s']))
        _gravador.talvez(t, self._quadro, mats, geo)
        return True

    def retrieve(self, image=None, flag=0):
        if self._real is not None:
            return self._real.retrieve()
        if self._quadro is None:
            return False, None
        return True, self._quadro.copy()

    def read(self, image=None):
        if self._real is not None:
            return self._real.read()
        if not self.grab():
            return False, None
        return self.retrieve()

    def set(self, prop, valor):
        if self._real is not None:
            return self._real.set(prop, valor)
        if not self._aberta:
            return False
        if prop == CAP_PROP_FRAME_WIDTH and valor >= 16:
            self._w = int(valor)
        elif prop == CAP_PROP_FRAME_HEIGHT and valor >= 16:
            self._h = int(valor)
        elif prop == CAP_PROP_FPS and valor > 0:
            self._fps = min(float(valor), float(CL.config(cliente.config)['fps']))
        elif prop != CAP_PROP_BUFFERSIZE:
            return False
        return True

    def get(self, prop):
        if self._real is not None:
            return self._real.get(prop)
        if not self._aberta:
            return 0.0
        if prop == CAP_PROP_FRAME_WIDTH:
            return float(self._w)
        if prop == CAP_PROP_FRAME_HEIGHT:
            return float(self._h)
        if prop == CAP_PROP_FPS:
            return float(self._fps)
        if prop == CAP_PROP_POS_MSEC:
            return max(0.0, self._t_quadro) * 1000.0
        return 0.0

    def getBackendName(self):
        return 'SIMULADOR'

    def setExceptionMode(self, ligado):
        pass

    def __del__(self):
        try:
            self.release()
        except Exception:
            pass
