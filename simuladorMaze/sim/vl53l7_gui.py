"""Desenho do VL53L7CX na janela (o mesmo arquivo nos simuladores da Maze e da Line).

desenha_l7: os pontos que cada zona mediu, no mapa (laranja = chão, azul = parede/objeto).
painel_l7: a matriz de distâncias de cada sensor no painel (vermelho = perto, azul = longe,
cinza = zona sem alvo)."""

import pygame

COR_CHAO = (255, 150, 40)
COR_OBJ = (80, 200, 255)


def desenha_l7(tela, T, snap, cfg):
    for sc in cfg.get('vl53l7', []):
        q = snap.get('l7', {}).get(sc['nome'])
        if q is None:
            continue
        t, res, p0, dist, stat, escolha, pontos, acertos = q
        velho = snap['t'] - t > 0.5
        for (z, x, y, zz, piso), a in zip(pontos, acertos):
            if x is None or a is None or escolha[z] is None or a[1] != escolha[z]:
                continue        # só os raios do alvo que a zona escolheu
            cor = COR_CHAO if piso else COR_OBJ
            if velho:
                cor = tuple(c // 3 for c in cor)
            pygame.draw.circle(tela, cor, T(x, y), 2)
        pygame.draw.circle(tela, (230, 80, 230), T(p0.x, p0.y), 4)


def _cor(d, longe=1500.0):
    f = max(0.0, min(1.0, d / longe))
    return (int(230 * (1 - f) + 40 * f), int(70 + 60 * (1 - abs(f - 0.5) * 2)), int(60 * (1 - f) + 230 * f))


def painel_l7(gui, l7, x, y, larg):
    """Desenha a matriz de cada VL53L7 do último quadro; devolve o y seguinte."""
    fonte = gui.f12
    for nome, q in sorted(l7.items()):
        t, res, p0, dist, stat, escolha, pontos, acertos = q
        y = gui._txt(f'VL53L7 {nome} ({res}x{res}, mm)', x, y, fonte)
        cel = max(12, min(30, (larg - 4) // res))
        for l in range(res):
            for c in range(res):
                i = l * res + c
                r = pygame.Rect(x + c * cel, y + l * cel, cel - 1, cel - 1)
                if stat[i] == 5:
                    pygame.draw.rect(gui.tela, _cor(dist[i]), r)
                    if cel >= 26:
                        s = fonte.render(str(dist[i]) if dist[i] < 1000 else f'{dist[i] / 1000:.1f}k',
                                         True, (255, 255, 255))
                        gui.tela.blit(s, (r.centerx - s.get_width() / 2, r.centery - s.get_height() / 2))
                else:
                    pygame.draw.rect(gui.tela, (70, 70, 76), r)
        y += res * cel + 4
    return y
