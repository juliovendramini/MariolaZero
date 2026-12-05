# Padrão de código das equipes

O código do robô é lido por muita gente: por quem entra na equipe no ano que vem, pelos colegas na
véspera da competição, pelo professor e pelo Claude, que confere cada commit. Um padrão único faz o
código de todo mundo parecer escrito por uma pessoa só, e o erro aparece mais rápido.

Cada regra tem um código (C1, N1...). É esse código que aparece no verificador e nos avisos dos
commits.

* **ERRO:** arrume antes de levar o código para o robô de competição.
* **aviso:** arrume quando mexer naquela parte do código.

## Como conferir

O verificador é um arquivo só, `ferramentas/padrao_codigo/confere_padrao.py`, e só precisa do
Python. Copie-o para a pasta do projeto (ele não confere a si mesmo) e rode no terminal:

```
python confere_padrao.py .                  todos os .py da pasta e das subpastas (menos libs/)
python confere_padrao.py . main.py robo.py  só esses arquivos
python confere_padrao.py . --so-erros       só os erros
python confere_padrao.py . --resumo         a contagem por arquivo
```

A pasta `libs/` (as bibliotecas do Mariola) fica de fora: ela não é da equipe.

---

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
