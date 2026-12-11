"""Converte mapas exportados do sistema oficial da RoboCupJunior (rcj-rescue-cms / rcj.cloud) para o
formato do simulador e confere o caminho com o caminho oficial que vem no arquivo.

    python ferramentas/importa_cms.py ARQUIVO.json [...] --pasta mapas/mundial [--prefixo 2026_]

O simulador também abre o export direto (botão Abrir), mas o mapa convertido guarda a área de resgate
montada (entrada, saída, triângulos), abre mais rápido e pode ser editado e salvo. O que a importação
faz (sim/mapa.py, Mapa.importar_cms): ladrilhos pelo _id do CMS; andar do CMS (z) vira camada só onde
a célula tem ponte; rampa (levelUp/levelDown) de 20°; lombadas, obstáculos (tamanho padrão) e
checkpoints; a área de resgate pelos ladrilhos ev1/ev2/ev3 (entrada e saída em graus; os triângulos
o CMS não diz, ficam em dois cantos permitidos). Não importa área de resgate com ponte passando por
cima (o simulador não tem isso) nem fora do chão.

Para cada arquivo ele diz se o caminho calculado pelo simulador é igual ao oficial (index/next do CMS),
ladrilho a ladrilho.
"""
import argparse
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
from sim.mapa import Mapa   # noqa: E402


def caminho_oficial(d):
    """[(x, y)] do caminho oficial (os 'index' de cada ladrilho), ou None se o export não tem."""
    tiles = d['tiles'].values() if isinstance(d['tiles'], dict) else d['tiles']
    lst = [(i, (int(t['x']), int(t['y']))) for t in tiles for i in (t.get('index') or [])]
    return [c for _, c in sorted(lst)] or None


def nome_saida(arq, prefixo):
    """Day1-1 / Day_1-1 / RL2025D1_1 -> dia1_1."""
    base = os.path.splitext(os.path.basename(arq))[0]
    m = re.search(r'D(?:ay)?_?(\d+)[-_](\d+)', base, re.I)
    nome = f'dia{m.group(1)}_{m.group(2)}' if m else re.sub(r'[^A-Za-z0-9_]+', '_', base).lower()
    return prefixo + nome


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('arquivos', nargs='+')
    ap.add_argument('--pasta', default=os.path.join(RAIZ, 'mapas'))
    ap.add_argument('--prefixo', default='')
    ap.add_argument('--titulo', default=None, help='nome do mapa; {n} = nome do arquivo de saída')
    a = ap.parse_args()
    os.makedirs(a.pasta, exist_ok=True)
    ok = 0
    for arq in a.arquivos:
        with open(arq, encoding='utf-8') as f:
            d = json.load(f)
        if 'tiles' not in d:
            print(f'{arq}: não é export do CMS (sem "tiles")')
            continue
        m = Mapa.de_dict(d)
        n = nome_saida(arq, a.prefixo)
        erro = m.erro_caminho()
        avisos = list(getattr(m, 'avisos_importacao', []) or [])
        if erro:
            print(f'{n}: NÃO convertido: {erro}' + (f' ({"; ".join(avisos)})' if avisos else ''))
            continue
        nosso = [p['k'][:2] for p in m.passos() if not p.get('zona')]
        of = caminho_oficial(d)
        conf = 'sem caminho oficial no arquivo' if of is None else (
            'caminho igual ao oficial' if nosso == of else 'CAMINHO DIFERENTE do oficial')
        m.nome = (a.titulo or '{n}').format(n=n)
        saida = os.path.join(a.pasta, n + '.json')
        m.salvar(saida)
        ok += 1
        z = m.zona
        print(f'{n}: {m.largura}x{m.altura}, {len(m.passos())} passos, área '
              f'{z["larg"]}x{z["alt"] if z else "-"}; {conf}' + (f'; {"; ".join(avisos)}' if avisos else ''))
    print(f'{ok} de {len(a.arquivos)} convertidos em {os.path.relpath(a.pasta, RAIZ)}')


if __name__ == '__main__':
    main()
