"""Simulador RoboCupJunior Rescue Maze para o robô com brick Mariola.

Uso:
    python simulador.py --programa ../meuRobo/main.py --mapa mapas/exemplo1.json

    # sem janela (para testes em lote): roda uma rodada e imprime o placar
    python simulador.py --programa exemplo_aluno/main.py --mapa mapas/exemplo1.json --sem-janela --velocidade 4
"""

import argparse
import json
import os
import sys
import time

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)

# Windows: com a saída redirecionada (arquivo, pipe) o Python escreve em cp1252, que não tem os
# símbolos das vítimas (Φ, Ψ, Ω), e o print do resultado quebrava. No terminal já sai Unicode.
for _f in (sys.stdout, sys.stderr):
    try:
        _f.reconfigure(errors='replace', **({} if _f.isatty() else {'encoding': 'utf-8'}))
    except Exception:
        pass

from sim.app import Simulacao, carregar_cfg  # noqa: E402
from sim.mapa import Mapa  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description='Simulador RoboCupJunior Rescue Maze (Mariola)')
    ap.add_argument('--mapa', default=os.path.join(RAIZ, 'mapas', 'exemplo1.json'))
    ap.add_argument('--programa', default=os.path.join(RAIZ, 'exemplo_aluno', 'main.py'),
                    help='main.py do programa do robô')
    ap.add_argument('--robo', default=os.path.join(RAIZ, 'robo.json'), help='configuração do robô')
    ap.add_argument('--sem-janela', action='store_true', help='roda uma rodada sem interface gráfica')
    ap.add_argument('--velocidade', type=float, default=1.0, help='fator de tempo (ex.: 2 = 2x mais rápido)')
    ap.add_argument('--tempo', type=float, default=480, help='(sem janela) duração máxima da rodada em s simulados')
    ap.add_argument('--semente', type=int, default=None, help='semente do ruído: a mesma semente repete a rodada igual (padrão: sorteia uma)')
    ap.add_argument('--tempo-real', action='store_true',
                    help='modo antigo: o programa corre no relógio real (o resultado muda com a velocidade e o PC)')
    ap.add_argument('--porta', type=int, default=0, help='porta TCP local (0 = automática)')
    ap.add_argument('--lop', choices=['reiniciar', 'botao'], default='reiniciar')
    ap.add_argument('--resultado', default=None,
                    help='(sem janela) grava o placar da rodada neste arquivo JSON (usado pelo avalia.py)')
    ap.add_argument('--pasta-trabalho', default=None,
                    help='pasta em que o programa roda e onde ficam os arquivos da rodada, como o checkpoint '
                         '(padrão: a pasta do programa; o avalia.py e o lote.py usam uma cópia por rodada)')
    ap.add_argument('--ladrilho-variavel', type=float, default=None, metavar='MM',
                    help='ladrilhos de 300-MM a 300+MM mm de eixo a eixo (ex.: 20 = de 28 a 32 cm, como nas '
                         'pistas oficiais), uma medida por coluna e por linha, sorteadas pela semente; 0 = todos de 300')
    a = ap.parse_args()

    cfg = carregar_cfg(a.robo)
    mapa = Mapa.carregar(a.mapa) if a.mapa and os.path.exists(a.mapa) else Mapa()
    if a.ladrilho_variavel is not None:
        mapa.sorteia_ladrilhos(a.ladrilho_variavel, a.semente if a.semente is not None else mapa.semente)
    if mapa.tem_ladrilho_variavel():
        xs, ys = mapa.grade()
        print('[simulador] ladrilhos (mm): colunas', [round(xs[i + 1] - xs[i]) for i in range(mapa.colunas)],
              '| linhas', [round(ys[i + 1] - ys[i]) for i in range(mapa.linhas)])
    programa = a.programa if a.programa and os.path.exists(a.programa) else None
    if a.programa and not programa:
        print(f'aviso: programa {a.programa} não encontrado')
    sim = Simulacao(mapa, cfg, programa, a.porta, a.semente)
    sim.sincronizado = not a.tempo_real
    sim.modo_lop = a.lop
    sim.set_fator(a.velocidade)
    sim.pasta_trabalho = a.pasta_trabalho

    if a.sem_janela:
        roda_sem_janela(sim, a.tempo, a.resultado)
    else:
        from sim.gui import Interface
        Interface(sim, os.path.join(RAIZ, 'mapas')).rodar()


def roda_sem_janela(sim, tempo, arq_resultado=None):
    sim.enter_automatico = True          # ninguém para apertar Enter: o input() do programa segue na hora
    sim.nova_rodada()
    sim.iniciar_rodada()
    j = sim.juiz
    t_real = time.time()
    motivo = None
    try:
        while not j.fim and j.tempo < tempo:
            time.sleep(0.2)
            if not sim.programa_rodando() and not sim.em_lop and time.time() - t_real > 3:
                time.sleep(1.0)
                if not sim.programa_rodando() and not sim.em_lop:
                    print('[simulador] o programa terminou')
                    motivo = 'o programa terminou'
                    break
    except KeyboardInterrupt:
        pass
    total, partes, info = j.placar()
    motivo = j.fim or motivo or ('acabou o tempo' if j.tempo >= tempo else 'interrompido')
    sim.encerrar()
    if arq_resultado:
        res = {
            'total': total, 'partes': partes, 'info': info, 'tempo': round(j.tempo, 2), 'fim': motivo,
            'lop': info.get('LoP', 0),
            'saida': bool(j.saida), 'erros': j.erros,
            'eventos': [[round(t, 2), txt, p] for (t, txt, p) in j.eventos],
        }
        with open(arq_resultado, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    print('\n================ RESULTADO ================')
    for (t, txt, p) in j.eventos:
        print(f'{int(t // 60)}:{t % 60:05.2f}  {p:+4d}  {txt}' if p else f'{int(t // 60)}:{t % 60:05.2f}        {txt}')
    print('-------------------------------------------')
    for k, v in partes.items():
        print(f'{k:>15}: {v}')
    print(f'{"TOTAL":>15}: {total}   {info}   tempo {j.tempo:.1f} s   (real {time.time() - t_real:.1f} s)')


if __name__ == '__main__':
    main()
