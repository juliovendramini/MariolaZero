"""VL53L7CX (ST): sensor de distância ToF multizona, 4x4 ou 8x8 zonas num campo de visão quadrado.

O mesmo arquivo nos simuladores da Maze e da Line (mudou um, copie para o outro). Aqui fica o que
é igual nos dois: as direções dos raios de cada zona, a conta do sinal de cada alvo, a escolha do
alvo de cada zona, o ruído e o status. Cada simulador traça os raios no mundo dele
(`Mundo.vl53l7()` no `sim/fisica.py`): paredes, obstáculos e o chão.

Modelo (dados do datasheet do VL53L7CX; o resto é estimativa, ajustável no `vl53l7_params`):
* campo de visão de 60° x 60° (90° na diagonal), dividido em 4x4 ou 8x8 zonas iguais;
* cada zona é amostrada por alguns raios (`raios_por_lado` no total, por lado do campo: 16 = 4x4
  raios por zona na 4x4, 2x2 na 8x8); cada raio pega a primeira coisa que encontra em 3D
  (parede, obstáculo ou o chão);
* sinal de um raio = refletância / refletância de referência x cos(ângulo de incidência)
  x (alcance / distância)²; somado por alvo dentro da zona e dividido pelos raios da zona. Um alvo
  branco, de frente e enchendo a zona tem sinal 1 no alcance. Alvo com sinal >= 1 é detectado;
* a zona devolve um alvo (como o padrão do sensor): o de sinal mais forte (`ordem_alvo`
  'mais_forte', padrão) ou o mais perto ('mais_perto'). Distância = média dos raios do alvo,
  pesada pelo sinal;
* o chão conta como alvo: com o sensor baixo ou inclinado para baixo, as zonas de baixo veem o
  chão. Chão preto reflete pouco infravermelho (pode sumir); chão visto muito de lado também;
* distância 'radial' (ao longo do raio, padrão) ou 'perpendicular' (projetada no eixo do sensor);
* status 5 = medida válida, 255 = sem alvo (distância 0), como no driver da ST;
* refletância estimada (%) por zona, como a do driver da ST (ver agrega()).
Ordem das zonas: linha 0 = de cima, coluna 0 = da esquerda, olhando na mesma direção que o sensor
(como uma imagem). O sensor emulado (fake_hw/dispositivos.py) entrega espelhado, como o de verdade,
e a lib vl53l7.py (a do robô, a mesma nos dois lugares) põe nesta ordem.
"""

import math

PADRAO = {
    'fov_graus': 60.0,
    'alcance_mm': 3500.0,
    'alcance_minimo_mm': 20.0,
    'raios_por_lado': 16,
    'ruido_mm': 4.0,
    'ruido_percentual': 1.0,
    'i2c_khz': 100.0,               # velocidade do i2c-1 (o tempo da carga do firmware e dos quadros)
    'ordem_alvo': 'mais_forte',
    'distancia': 'radial',
    'refletancia_referencia': 0.88,
    'refletancia_parede': 0.85,
    'refletancia_objeto': 0.6,
    # infravermelho (940 nm): o preto do piso quase não reflete (é o que o IR do sensor de linha vê
    # como 0); a prata é espelhada (o retorno difuso é baixo). Estimativas: medir no robô.
    'refletancia_piso': {'branco': 0.85, 'preto': 0.04, 'azul': 0.45, 'prata': 0.35,
                         'vermelho': 0.75, 'verde': 0.4, 'madeira': 0.5, 'checkpoint': 0.35},
    # Line: objetos pelo tipo (vítima viva = bola prata espelhada, morta = preta)
    'refletancia_objetos': {'parede': 0.85, 'obstaculo': 0.6, 'pilar': 0.6, 'vermelho': 0.75,
                            'verde': 0.4, 'viva': 0.35, 'morta': 0.04},
}

STATUS_OK = 5
STATUS_SEM_ALVO = 255
FREQ_MAX = {4: 60.0, 8: 15.0}


def params(cfg):
    """vl53l7_params do robo.json por cima do PADRAO."""
    pr = dict(PADRAO)
    pr['refletancia_piso'] = dict(PADRAO['refletancia_piso'])
    pr['refletancia_objetos'] = dict(PADRAO['refletancia_objetos'])
    extra = cfg.get('vl53l7_params') or {}
    for k, v in extra.items():
        if k.startswith('_'):
            continue
        if k in ('refletancia_piso', 'refletancia_objetos'):
            pr[k].update(v)
        else:
            pr[k] = v
    return pr


_cache_dir = {}


def direcoes(res, fov_graus, raios_por_lado):
    """Raios no referencial do sensor (x = para onde ele aponta, y = esquerda, z = cima):
    lista de (zona, x, y, z) com o vetor unitário. Cada zona é um quadrado do campo de visão (em
    ângulo), amostrado por n x n raios no meio de sub-quadrados iguais."""
    chave = (res, float(fov_graus), int(raios_por_lado))
    if chave in _cache_dir:
        return _cache_dir[chave]
    n = max(1, int(round(raios_por_lado / res)))
    fov = math.radians(float(fov_graus))
    out = []
    for lin in range(res):
        for col in range(res):
            z = lin * res + col
            for i in range(n):
                for j in range(n):
                    # ângulo horizontal: coluna 0 à esquerda; vertical: linha 0 em cima
                    ah = -fov / 2 + (col + (j + 0.5) / n) * fov / res      # + = direita
                    av = fov / 2 - (lin + (i + 0.5) / n) * fov / res       # + = cima
                    x, y, zz = 1.0, -math.tan(ah), math.tan(av)
                    m = math.sqrt(x * x + y * y + zz * zz)
                    out.append((z, x / m, y / m, zz / m))
    _cache_dir[chave] = out
    return out


def no_robo(sc, d):
    """Direção do sensor (x, y, z) para o referencial do robô: inclinação do sensor (graus,
    + = para cima) e depois o ângulo dele no robô (graus, + = para a esquerda)."""
    p = math.radians(float(sc.get('inclinacao', 0.0)))
    a = math.radians(float(sc.get('angulo', 0.0)))
    x, y, z = d
    x1, z1 = x * math.cos(p) - z * math.sin(p), x * math.sin(p) + z * math.cos(p)
    return x1 * math.cos(a) - y * math.sin(a), x1 * math.sin(a) + y * math.cos(a), z1


def agrega(res, raios, acertos, pr, rng):
    """Junta os raios em zonas. raios = saída de direcoes(); acertos = um item por raio: None ou
    (distância ao longo do raio, chave do alvo, cos da incidência, refletância). Devolve
    (distâncias, status, refletância estimada em %, alvo escolhido por zona), res*res itens cada.

    A refletância estimada é a do driver da ST: sai do sinal e da distância supondo um alvo de
    frente enchendo a zona. Por isso o chão visto de lado ou um alvo que pega só parte da zona
    aparecem com refletância menor que a de verdade (e o preto, bem menor)."""
    alcance = float(pr['alcance_mm'])
    ref = float(pr['refletancia_referencia'])
    nz = res * res
    por_zona = [0] * nz
    alvos = [dict() for _ in range(nz)]
    for (z, x, y, zz), a in zip(raios, acertos):
        por_zona[z] += 1
        if a is None:
            continue
        d, chave, cosi, refl = a
        d = max(d, 1.0)
        s = refl / ref * max(cosi, 0.0) * (alcance / d) ** 2
        if s <= 0:
            continue
        o = alvos[z].setdefault(chave, [0.0, 0.0, 0.0])      # sinal, sinal x distância, sinal x cos
        o[0] += s
        o[1] += s * d
        o[2] += s * x
    dist, stat, refl, escolha = [], [], [], []
    mais_perto = pr.get('ordem_alvo') == 'mais_perto'
    perpendicular = pr.get('distancia') == 'perpendicular'
    for z in range(nz):
        cand = []
        for chave, (s, sd, sx) in alvos[z].items():
            s_n = s / max(1, por_zona[z])
            if s_n >= 1.0:
                cand.append((s_n, sd / s, sx / s, chave))
        if not cand:
            dist.append(0)
            stat.append(STATUS_SEM_ALVO)
            refl.append(0)
            escolha.append(None)
            continue
        if mais_perto:
            s_n, d, cx, chave = min(cand, key=lambda c: c[1])
        else:
            s_n, d, cx, chave = max(cand, key=lambda c: c[0])
        r = s_n * ref * (d / alcance) ** 2 * 100.0
        refl.append(max(0, min(255, int(round(r * (1.0 + rng.gauss(0, 0.05)))))))
        if perpendicular:
            d *= cx
        d += rng.gauss(0, float(pr['ruido_mm']) + d * float(pr['ruido_percentual']) / 100.0)
        d = max(float(pr['alcance_minimo_mm']), d)
        dist.append(int(round(d)))
        stat.append(STATUS_OK)
        escolha.append(chave)
    return dist, stat, refl, escolha
