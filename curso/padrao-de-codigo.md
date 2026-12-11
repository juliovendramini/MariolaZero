# Regras da Robótica 2027

Estas são as regras de todas as equipes em 2027. Elas têm duas partes:

* **Parte 1, como a equipe trabalha** (P1 a P4): o robô, o repositório do código, o grupo no
  Telegram e o projeto 3D.
* **Parte 2, padrão de código** (C1, N1... e R1 a R6): como o código é escrito.

Cada regra tem um código (P1, C1, N1...). É esse código que aparece no verificador, nos avisos dos
commits e nas respostas do bot.

* **equipe:** vale desde o começo do ano, para a equipe inteira.
* **ERRO:** arrume antes de levar o código para o robô de competição.
* **aviso:** arrume quando mexer naquela parte do código.

---

## Parte 1. Como a equipe trabalha

### P1. O robô usa o brick Mariola
Todas as equipes, de todas as modalidades, usam o brick Mariola e as bibliotecas dele (`libs/`).
Assim o que uma equipe aprende serve para as outras, e o curso, os simuladores e o bot valem para
todo mundo.

### P2. Cada equipe tem um repositório no GitHub com o código do robô
* Um repositório por equipe (pode ser privado), criado no começo do ano.
* O código que vai para o robô está lá. Código que só existe no PC de alguém não existe: se o PC
  estragar na véspera da competição, a equipe perde o código.
* O professor tem acesso de leitura: cadastre a chave que ele passar em **Settings → Deploy keys**
  (sem marcar "Allow write access").
* Um `README.md` na raiz diz o nome da equipe, a modalidade, quem são os integrantes e como rodar o
  programa (no robô e no simulador).
* Commit a cada coisa que funcionou, com uma mensagem que diz o que mudou (regra R6).

### P3. Cada equipe tem um grupo no Telegram com o professor e o bot
* Um grupo por equipe: os integrantes, o professor e o bot especialista do Mariola.
* Dúvida técnica vai no grupo. Chame o bot com `@` e o nome dele, respondendo a uma mensagem dele
  ou com `/pergunta`, e mande junto o print do erro, a foto ou o arquivo.
* O bot lê o código do repositório **da sua equipe** (nenhuma equipe vê o código da outra). Ele lê o
  que está no GitHub: o que vocês ainda não enviaram, mandem na conversa.
* O bot só responde no grupo da equipe, não no privado: assim todos da equipe veem a resposta e o
  professor acompanha.
* O bot explica, acha o erro e mostra exemplos curtos; ele não entrega o programa pronto. Cada aluno
  tem um limite de perguntas por dia.

### P4. O projeto do robô fica no Onshape, e o STEP vai para o repositório
* O robô é desenhado no Onshape, num documento da equipe. O link dele fica no `README.md`.
* A cada mudança importante na montagem (e antes de cada competição), exporte a montagem inteira
  em **STEP** e ponha no repositório como `cad/robo.step` (sempre o mesmo nome: o git guarda as
  versões antigas), com um commit que diz o que mudou. Passou de 50 MB? Compacte em `cad/robo.zip`.
* **Cada tipo de peça tem a sua cor**, sempre a mesma em todas as equipes (no Onshape: botão direito
  na peça → *Edit appearance*, e digite o código da cor). O STEP leva as cores junto, e quem abre o
  arquivo acha cada sensor de olho, sem procurar peça por peça.
* **Cada peça tem um nome que diz o que é e onde fica:** `VL53_frente`, `VL53_direita_tras`,
  `sensor_linha`, `motor_esquerdo`. Nada de `Part 12`.

| peça | cor | código |
|---|---|---|
| sensor de linha e cor (Pro1616, TCS) | verde | `#00B050` |
| sensor de distância (VL53) | vermelho | `#E00000` |
| câmera | azul | `#0070FF` |
| giroscópio | amarelo | `#FFD000` |
| para-choque, botões e chaves de fim de curso | ciano | `#00C8E0` |
| motores | laranja | `#FF8000` |
| servos (comuns e inteligentes) | roxo | `#8030C0` |
| brick Mariola | branco | `#FFFFFF` |
| bateria | rosa | `#FF60B0` |
| rodas e pneus | preto | `#202020` |
| estrutura, garra, suportes e o resto | cinza | `#A0A0A0` |

Sensor que não está na tabela fica com a cor do tipo mais parecido (um sensor de cor de outra marca
é verde; um ultrassom, vermelho). Antes de mandar o STEP, abra-o num visualizador (o próprio
Onshape importa) e confira se as cores e os nomes foram junto.

Com o STEP, o professor e o Claude medem o robô (rodas, altura dos sensores, centro de massa,
tamanho) e montam no simulador um robô igual ao de verdade.

**Robô com peças de LEGO misturadas, sem desenho no Onshape?** Tudo bem: no lugar do STEP, mande
fotos do robô de vários ângulos **sempre que mudar alguma coisa** nele, e a gente monta o robô no
simulador a partir delas.

* Ponha no repositório numa pasta com a data, como `cad/fotos/2027-03-15/`, com um commit que diz o
  que mudou no robô.
* Fotos de frente, de trás, dos dois lados, de cima, de baixo e de uma diagonal, com o robô inteiro
  na foto e os sensores aparecendo.
* Ponha uma régua ou trena ao lado do robô em algumas fotos, e uma foto de lado mostrando a altura
  dos sensores até o chão.

## Parte 2. Padrão de código

O código do robô é lido por muita gente: por quem entra na equipe no ano que vem, pelos colegas na
véspera da competição, pelo professor e pelo Claude, que confere cada commit. Um padrão único faz o
código de todo mundo parecer escrito por uma pessoa só, e o erro aparece mais rápido.

### Como conferir

O verificador é um arquivo só, `ferramentas/padrao_codigo/confere_padrao.py`, e só precisa do
Python. Copie-o para a pasta do projeto (ele não confere a si mesmo) e rode no terminal:

```
python confere_padrao.py .                  todos os .py da pasta e das subpastas (menos libs/)
python confere_padrao.py . main.py robo.py  só esses arquivos
python confere_padrao.py . --so-erros       só os erros
python confere_padrao.py . --resumo         a contagem por arquivo
```

A pasta `libs/` (as bibliotecas do Mariola) fica de fora: ela não é da equipe.

## 1. Comentários

### C1. Todo arquivo começa dizendo o que ele faz
Uma docstring ou um bloco de comentários `#` antes do primeiro comando:

```python
"""robo.py: o hardware do robô (motores, sensores, LEDs) com ações de nome fácil.

Só este arquivo importa as libs do Mariola. O main.py e a navegação só chamam o Robo.
"""
```

### C2. Toda função tem uma docstring (C3: toda classe também)
A docstring é o texto entre `"""` logo abaixo do `def`. Ela diz **o que a função faz**, não como.
Aparece no VS Code quando o mouse passa em cima do nome da função, em qualquer arquivo.

### C4. A docstring explica cada parâmetro, com a unidade
E diz o que a função devolve, se devolver alguma coisa:

```python
def andar_mm(self, distancia_mm, velocidade=VELOCIDADE_NORMAL):
    """Anda reto e para depois de distancia_mm (mm; negativo = de ré).

    velocidade: -100 a 100 (com o PID das placas).
    Devolve True se andou tudo e False se o para-choque bateu antes.
    """
```

**O jeito mais simples.** A docstring não precisa ser grande: uma linha só, que cite cada
parâmetro, já cumpre C2 e C4. É escrever um comentário com `"""` no lugar do `#`, logo abaixo do
`def`:

```python
def girar_graus(self, graus, velocidade=VELOCIDADE_GIRO):
    """Gira graus (positivo = direita) na velocidade (-100 a 100)."""
```

A diferença para o `#` é que a docstring aparece quando o mouse passa no nome da função, em qualquer
arquivo, e o comentário `#` não aparece.

**Para não digitar o esqueleto:** no VS Code, a extensão *autoDocstring* escreve a docstring
sozinha. Digite `"""` na linha de baixo do `def` e aperte Enter: ela cria o esqueleto com o nome de
cada parâmetro (em inglês: `Args:`, `Returns:`), e é só trocar os textos marcados pela explicação.

O `__init__` não precisa de docstring se a classe tiver uma. Os outros métodos especiais
(`__str__`, `__del__`...) também não precisam.

**Comentário de linha** (`#`) explica o **porquê**, não repete o código:

```python
time.sleep(TEMPO_GIRO_ASSENTAR_S)   # ruim: "# espera"
                                    # bom:  "# o robô ainda gira um pouco depois de parar o motor"
```

## 2. Números e constantes

### N1. Nenhum número solto no código
Todo número com significado (velocidade, distância, tempo, limiar, ganho, porta, cor) vira uma
**constante**: um nome em `MAIÚSCULAS`, criado no topo do arquivo, com a unidade no nome ou num
comentário.

Antes:
```python
if distancia < 160:
    motores.velocidade_motores(63, 63)
    time.sleep(0.3)
```

Depois:
```python
DISTANCIA_SEM_PAREDE_MM = 160   # o VL53 lateral leu mais que isso: não tem parede daquele lado
VELOCIDADE_NORMAL = 63          # -100 a 100
TEMPO_ASSENTAR_S = 0.3          # segundos parado para o robô parar de balançar

if distancia < DISTANCIA_SEM_PAREDE_MM:
    motores.velocidade_motores(VELOCIDADE_NORMAL, VELOCIDADE_NORMAL)
    time.sleep(TEMPO_ASSENTAR_S)
```

Por quê:
* o nome explica o número (ninguém sabe o que é `160` daqui a um mês);
* para ajustar no robô, mude **um lugar só**, no topo, sem caçar o número pelo código;
* o mesmo valor usado em três lugares não fica diferente num deles.

Sufixos de unidade: `_MM`, `_CM`, `_S` (segundos), `_MS`, `_GRAUS`. Velocidade é sempre de -100 a
100: não precisa de sufixo.

**Podem ficar soltos** (não precisam de constante):

* `0`, `1`, `-1` e `2`;
* índice simples: `resultado[0]`, `leituras[-1]` (uma fatia como `img[10:240]` **precisa** de
  constante);
* expoente: `x ** 2`, `x ** 0.5`;
* casas decimais do `round(valor, 2)`;
* valor padrão de parâmetro (`def girar(graus, velocidade=40)`), porque o nome do parâmetro já
  diz o que ele é;
* texto repetido: `print('-' * 40)`.

**Onde ficam as constantes.** Elas ficam no topo do arquivo que as usa. As que mais de um arquivo
usa ficam num `constantes.py`, importado como `import constantes as c` e usado como
`c.TAMANHO_LADRILHO_MM`. Constante de calibração (contagens por mm, descontos dos sensores,
limiares de cor) fica sempre no `constantes.py` ou no topo do `robo.py`.

### N2. Valor fixo tem o nome em MAIÚSCULAS
`velocidade = 50` no topo do arquivo, que nunca muda, é uma constante: escreva `VELOCIDADE = 50`.

### N3. Constante não muda durante o programa
Se o valor muda (`global VELOCIDADE` e depois `VELOCIDADE = 30`, ou `c.KP = 2`), ele não é
constante. Use uma variável em minúsculas, de preferência dentro de um objeto (`self.velocidade`).

### N6. Constante não nasce dentro de função (aviso)
`KP = 3` dentro de uma função esconde o ajuste. Suba para o topo do arquivo.

## 3. Nomes

### N4. Cada tipo de nome tem o seu jeito de escrever (aviso)

| o quê | como | exemplo |
|---|---|---|
| função, método, variável, parâmetro | `snake_case` | `tem_parede_frente`, `andar_mm`, `distancia_frente` |
| classe | `PascalCase` | `SensorChao`, `Navegacao` |
| constante | `MAIUSCULAS` | `VELOCIDADE_NORMAL`, `TAMANHO_LADRILHO_MM` |
| arquivo | minúsculas com `_` | `navegacao.py`, `sensor_chao.py` |

Nomes em **português** e sem acento. Função faz algo, então o nome é um verbo: `girar_graus`,
`ler_cor`. Pergunta que devolve verdadeiro ou falso começa com `tem_`, `esta_` ou `eh_`:
`tem_parede_esquerda()`, `esta_na_rampa()`.

### N5. Nome diz o que guarda (aviso)
Nada de `a`, `aa`, `temp`, `v2`. Nomes curtos aceitos: `i`, `j`, `k`, `n` (contadores), `x`, `y`,
`z`, `dx`, `dy` (coordenadas), `r`, `g`, `b` (cor), `ve`, `vd` (velocidade da esquerda e da
direita), `e` (o erro do `except`), `kp`, `ki`, `kd`, `ir`, `id`, `ok`.

## 4. Funções

### F1. Função curta: no máximo 50 linhas (aviso)
Uma função faz **uma** coisa. Passou de 50 linhas, ela está fazendo várias: separe em funções
menores com nomes que digam cada passo. Assim a função de cima vira uma lista de passos legível.

### F2. Lista ou dicionário não é valor padrão de parâmetro
`def anota(x, lista=[])` usa **a mesma** lista em todas as chamadas: o que uma chamada guarda
aparece na outra. Use `lista=None` e, dentro, `if lista is None: lista = []`.

## 5. Erros

### E1. Nada de `except:` sem tipo
O `except:` sozinho pega até o **Ctrl+C**: o programa não para mais e o robô sai andando. Use o
erro que você espera (`except OSError:`, `except ValueError:`) ou, no mínimo,
`except Exception as e:`.

### E2. Erro não fica escondido (aviso)
`except ...: pass` engole o erro, e o robô falha calado. Pelo menos mostre o erro:

```python
except OSError as e:
    print('VL53 da frente não respondeu:', e)
```

## 6. Organização

### I1. Nada de `from modulo import *`
Importe só o que usa (`from libs.placaMariola import PlacaMariola`) ou o módulo inteiro (`import constantes
as c`). Com `*` não dá para saber de onde veio cada nome.

### G1. Evite `global` (aviso)
O que o programa precisa lembrar fica num objeto (`self.relogio`, `self.mapa`), como no `robo.py` e
no `navegacao.py` dos exemplos.

### M1. Nada de código comentado (aviso)
Linha de código desligada com `#` vira lixo que ninguém tem coragem de apagar. Apague: o **git**
guarda a versão antiga (`git log -p arquivo.py`). Exemplo de uso dentro de um comentário que
explica algo pode ficar.

### S1. O arquivo compila
Inclui não deixar marcadores de conflito do git (`<<<<<<<`) depois de um merge.

---

## 7. Regras que o verificador não confere

O Claude confere estas regras lendo o commit.

* **R1. Toda espera tem tempo máximo.** Laço que espera um sensor ou uma manobra tem um limite de
  tempo (`while not chegou() and relogio.tempo() < TEMPO_MAXIMO_S`). Nenhum estado pode prender o
  robô para sempre (módulo 13).
* **R2. Laço de controle sem `print` a cada volta** e sem `sleep` longo: o `print` atrasa o laço
  (em especial com a saída num arquivo, como no menu do robô).
* **R3. Só o `robo.py` importa as libs do Mariola**, e ninguém muda os arquivos de `libs/`. As
  portas e os endereços ficam em constantes (`Portas.SERIAL1`), nunca `/dev/ttyUSB0`.
* **R4. Caminho de arquivo a partir da pasta do programa** (`os.path.dirname(__file__)`): o menu do
  robô roda com outra pasta atual (módulo 13.5).
* **R5. O `main.py` do commit é o de competição.** Teste fica em outro arquivo (`teste_giro.py`),
  não no `main.py` com a linha da estratégia comentada.
* **R6. Commit limpo:** mensagem que diz o que mudou (e o resultado no simulador ou no robô); nada
  de `__pycache__/`, `.pyc`, `checkpoint.json` ou fotos de teste no commit (use um `.gitignore`).

## Exceção a uma regra

Às vezes a exceção é legítima: o número de um registrador num datasheet, um nome que vem de outra
biblioteca. Ponha no fim da linha `# padrao: ok` seguido do código da regra **e do motivo**:

```python
escreve(0x8A, 0x29)   # padrao: ok N1 (registrador e endereço do datasheet do VL53)
```

Sem o código da regra, a linha fica fora de todas. Use pouco: quem lê o commit vai perguntar o
motivo.

## Antes de cada commit (opcional, automático)

Para o git conferir sozinho a cada commit, crie o arquivo `.git/hooks/pre-commit` (sem extensão) na
pasta do repositório da equipe, com:

```sh
#!/bin/sh
python confere_padrao.py . --so-erros
```

Com erro, o commit não acontece e a lista aparece. Para passar mesmo assim (numa emergência na
competição): `git commit --no-verify`.
