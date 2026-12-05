"""Compila os firmwares para o emulador, em builds/:
  novo   = os firmwares como estão agora: o do brick em mariolaZeroFirmware/ (deste repositório) e o da
           placa em Documents/Arduino/placaControleMotor
  antigo = um commit do git de cada um (padrão: o estado de antes das correções de 10/11/2026). O
           mariolaZeroFirmware/ não tem histórico: o antigo do brick sai do repositório git antigo dele,
           Documents/Arduino/placaBrickVendra

    python compila.py                      os quatro
    python compila.py --so-novo            só os novos (depois de mexer num .ino)
    python compila.py --antigo-brick HEAD  compara com o último commit do brick
"""
import argparse
import io
import os
import shutil
import subprocess
import sys
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
BUILDS = os.path.join(AQUI, 'builds')
REPO = os.path.normpath(os.path.join(AQUI, '..', '..'))
ARDUINO = os.path.normpath(os.path.join(REPO, '..'))       # Documents/Arduino
FIRMWARE_BRICK = os.path.join(REPO, 'mariolaZeroFirmware')
# pasta do firmware novo, repositório git do antigo, placa para o arduino-cli, commit "antigo"
# (a placa mariola:avr:mariola328pb vem de mariolaZeroFirmware/hardware: ver USUARIO_ARDUINO)
PLACAS = {
    'brick': (FIRMWARE_BRICK, os.path.join(ARDUINO, 'placaBrickVendra'), 'mariola:avr:mariola328pb', '595fd9c'),
    'placa': (os.path.join(ARDUINO, 'placaControleMotor'), os.path.join(ARDUINO, 'placaControleMotor'),
              'megaTinyCore:megaavr:atxy6:chip=1616,clock=20internal,millis=enabled', 'ab5a195'),
}
# a definição da placa do brick fica em mariolaZeroFirmware/hardware/mariola: com essa pasta como
# "sketchbook" o arduino-cli a acha sem instalar nada (a megaTinyCore vem dos pacotes instalados)
USUARIO_ARDUINO = {'brick': FIRMWARE_BRICK, 'placa': None}


def acha_cli():
    for c in (os.environ.get('ARDUINO_CLI'), r'C:\Arduino\arduino-cli.exe', shutil.which('arduino-cli')):
        if c and os.path.exists(c):
            return c
    sys.exit('Não achei o arduino-cli (defina ARDUINO_CLI com o caminho dele).')


def compila(cli, fonte, fqbn, destino, usuario=None):
    """compila a pasta 'fonte' (sketch) e copia o .hex e o .elf para destino/firmware.ino.*"""
    nome = os.path.basename(os.path.normpath(fonte))
    tmp = os.path.join(BUILDS, 'tmp_' + os.path.basename(destino))
    amb = dict(os.environ)
    if usuario:
        amb['ARDUINO_DIRECTORIES_USER'] = usuario
    r = subprocess.run([cli, 'compile', '-b', fqbn, '--build-path', tmp, fonte], capture_output=True, text=True,
                       env=amb)
    hexa = os.path.join(tmp, nome + '.ino.hex')
    # no megaTinyCore o passo final de cópia falha no arduino-cli, mas o .hex sai: vale o arquivo
    if not os.path.exists(hexa) or os.path.getmtime(hexa) < inicio:
        sys.exit('Erro ao compilar %s:\n%s\n%s' % (fonte, r.stdout[-2000:], r.stderr[-2000:]))
    os.makedirs(destino, exist_ok=True)
    for ext in ('.ino.hex', '.ino.elf'):
        shutil.copy2(os.path.join(tmp, nome + ext), os.path.join(destino, 'firmware' + ext))
    print('%-13s %6d bytes de .hex  (%s)' % (os.path.basename(destino), os.path.getsize(hexa), fonte))


def fonte_do_commit(repo, commit, nome):
    """extrai o commit numa pasta com o nome do sketch (o arduino-cli exige) e devolve o caminho"""
    r = subprocess.run(['git', '-C', repo, 'archive', '--format=zip', commit], capture_output=True)
    if r.returncode:
        sys.exit('git archive %s em %s falhou: %s' % (commit, repo, r.stderr.decode(errors='replace')))
    pasta = os.path.join(BUILDS, 'fonte_%s_antigo' % nome, nome)
    shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(pasta)
    with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
        for item in z.namelist():
            if '/' not in item and item.endswith(('.ino', '.h', '.cpp', '.c')):
                z.extract(item, pasta)
    return pasta


if __name__ == '__main__':
    import time
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--so-novo', action='store_true')
    ap.add_argument('--antigo-brick', default=PLACAS['brick'][3], metavar='COMMIT')
    ap.add_argument('--antigo-placa', default=PLACAS['placa'][3], metavar='COMMIT')
    args = ap.parse_args()
    cli = acha_cli()
    os.makedirs(BUILDS, exist_ok=True)
    inicio = time.time() - 2
    for placa, (novo, repo, fqbn, _) in PLACAS.items():
        compila(cli, novo, fqbn, os.path.join(BUILDS, placa + '_novo'), USUARIO_ARDUINO[placa])
        if not args.so_novo:
            commit = args.antigo_brick if placa == 'brick' else args.antigo_placa
            nome = os.path.basename(repo)
            compila(cli, fonte_do_commit(repo, commit, nome), fqbn, os.path.join(BUILDS, placa + '_antigo'),
                    USUARIO_ARDUINO[placa])
