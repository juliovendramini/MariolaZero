# MariolaZero

Brick de robótica **Mariola**: um Banana Pi M4 Zero (Linux Armbian) com uma placa própria
(ATmega328PB) para motores com encoder, servos, LEDs e uma fileira de conectores para sensores.
Usado pelas equipes Titãs da Robótica (Ifes Colatina) na RoboCupJunior Rescue Line e Rescue Maze.

![MariolaZero](mariolaZero.jpg)

## O que tem aqui

| Pasta / arquivo | O que é |
|---|---|
| [`INSTALACAO.md`](INSTALACAO.md) | como instalar e configurar o Linux do brick (Armbian, kernel, Python, rede, serviços, recuperação) |
| [`instalacao/`](instalacao/) | arquivos de apoio da instalação (cooler, regra das câmeras, overlays, `remonta.sh`, scripts de gravar a eMMC) |
| [`documentação/`](documentação/) | manual das bibliotecas e dos [conectores](documentação/Conectores.md) |
| [`mariolaZeroBoard/`](mariolaZeroBoard/) | a placa do Mariola, aberta: esquemático e placa (EAGLE 9), PDF, Gerbers, BOM e posição das peças para fabricar |
| [`mariolaZeroFirmware/`](mariolaZeroFirmware/) | o código do firmware do ATmega328PB da placa (Arduino), aberto |
| [`firmware/mariola/`](firmware/mariola/) | firmware da placa do Mariola (`.hex`) e [como regravar](firmware/mariola/LEIAME.md) num brick |
| [`libs/`](libs/) | bibliotecas Python do Mariola (rodam no robô) |
| [`exemplos/`](exemplos/) | programas de exemplo de cada biblioteca |
| [`menuPrincipal/`](menuPrincipal/) | o menu da tela e do teclado, que inicia os programas no robô |
| [`curso/`](curso/) | curso para os alunos: site em https://juliovendramini.github.io/MariolaZero/curso/ |
| [`simuladorLine/`](simuladorLine/), [`simuladorMaze/`](simuladorMaze/) | simuladores da Rescue Line e da Rescue Maze que rodam os programas do robô sem alteração |
| [`telemetria/`](telemetria/) | telemetria pela rede |

## Por onde começar

* **Montar um brick novo:** baixe a imagem pronta da Line/Maze e grave a eMMC por ela
  ([`INSTALACAO.md`](INSTALACAO.md), seção 17, "Gravar a imagem num brick novo"), ou faça a
  instalação completa pelo mesmo arquivo.
* **Programar o robô:** o [curso](https://juliovendramini.github.io/MariolaZero/curso/), a partir
  do módulo 1.
* **Testar sem o robô:** os simuladores (`simuladorLine/README.md`, `simuladorMaze/README.md`).

## Licenças

Cada parte do repositório tem a sua licença. Cada pasta da tabela tem um `LICENSE` com o texto
completo; o que não está na tabela segue o [`LICENSE`](LICENSE) da raiz.

| Parte | Licença | Em resumo |
|---|---|---|
| [`libs/`](libs/) (e as cópias delas nos exemplos e nos simuladores) | [MIT](libs/LICENSE) | use à vontade, inclusive no código da equipe e em projeto comercial; mantenha o aviso de copyright |
| [`exemplos/`](exemplos/), [`curso/codigos/`](curso/codigos/), [`documentação/`](documentação/) | MIT ([exemplos](exemplos/LICENSE), [curso/codigos](curso/codigos/LICENSE), [documentação](documentação/LICENSE)) | idem: copie à vontade para o seu programa |
| [`curso/`](curso/) (o texto, as imagens e o site) | [CC BY-NC-SA 4.0](curso/LICENSE) | pode usar em aula, adaptar e publicar a sua versão, com crédito, sem vender e com esta mesma licença |
| [`mariolaZeroBoard/`](mariolaZeroBoard/) (a placa) | [CC BY-NC 4.0](mariolaZeroBoard/LICENSE) | pode fabricar para usar, modificar e publicar, com crédito; não pode vender |
| [`mariolaZeroFirmware/`](mariolaZeroFirmware/) e o `.hex` em [`firmware/mariola/`](firmware/mariola/) | [PolyForm Noncommercial 1.0.0](mariolaZeroFirmware/LICENSE) (bibliotecas do Arduino em LGPL-2.1, PID em MIT) | uso não comercial (pessoal, escola, equipe, pesquisa), com crédito |
| todo o resto: simuladores, `ferramentas/`, instalação, `menuPrincipal/`, `telemetria/`, `tutor/` | [PolyForm Noncommercial 1.0.0](LICENSE) | uso não comercial, com crédito |

Exceções: `libs/vl53l7cx_firmware.py` e `libs/vl53l7.py` (e as cópias) são da STMicroelectronics,
BSD de 3 cláusulas; as fontes DejaVu e os desenhos dos ladrilhos do rcj-rescue-cms nos simuladores, e
os arquivos de terceiros nas bibliotecas do Paçoca (`simuladorLine/pacoca/libs_pacoca/`), seguem as
licenças originais (lista no [`LICENSE`](LICENSE)). Para uso comercial do que é não comercial, fale com
o autor.

Autor: Julio Vendramini, Titãs da Robótica, Ifes Campus Colatina.
