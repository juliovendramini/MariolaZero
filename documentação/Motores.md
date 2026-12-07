# Motores

A classe `PlacaMariola` é responsável por controlar os motores e servos da placa do novo brick. Ela fornece métodos para configurar velocidades, direções, ângulos e modos de operação dos motores e servos, além de realizar a comunicação com a placa via porta serial com suporte a controle PID.

---

## Atributos da Classe

- **`motor_invertido`**: Lista de 4 valores booleanos indicando se cada motor está invertido.
- **`DEBUG`**: Flag para ativar ou desativar mensagens de depuração.
- **`NORMAL`**: Constante para indicar a direção normal do motor.
- **`INVERTIDO`**: Constante para indicar a direção invertida do motor.
- **`angulo_motor1`**: Ângulo atual do motor 1.
- **`angulo_motor2`**: Ângulo atual do motor 2.
- **`modo_freio`**: Modo de frenagem dos motores (`BREAK` ou `HOLD`).
- **`BREAK`**: Constante para o modo de frenagem "break".
- **`HOLD`**: Constante para o modo de frenagem "hold".
- **`angulo_absoluto_motor1`**: Ângulo absoluto do motor 1.
- **`angulo_absoluto_motor2`**: Ângulo absoluto do motor 2.
- **`angulo_delta_motor1`**: Diferença de ângulo do motor 1 desde o último reset.
- **`angulo_delta_motor2`**: Diferença de ângulo do motor 2 desde o último reset.
- **`estado_motores`**: Estado atual dos motores.
- **`PARADO`**: Constante para indicar que o motor está parado.
- **`GIRANDO_NORMAL`**: Constante para indicar que o motor está girando no sentido normal.
- **`GIRANDO_INVERTIDO`**: Constante para indicar que o motor está girando no sentido invertido.
- **`atualiza_instantaneo`**: Flag para ativar ou desativar a atualização instantânea dos motores.
- **`ser`**: Objeto de comunicação serial.
- **`lista_servos`**: Lista de valores para controlar os servos.
- **`lista_motores`**: Lista de valores para controlar os motores.
- **`lista_pid`**: Lista de valores para configurar o controle PID dos motores.

---

## Métodos da Classe

### `__init__(self, atualiza_instantaneo=False)`
Construtor da classe. Inicializa os atributos e configura a comunicação serial com a placa.

- **Parâmetros**:
  - `atualiza_instantaneo` (bool): Define se as atualizações dos motores e servos devem ser instantâneas.

- **Exceções**:
  - Lança uma exceção se a porta serial não puder ser aberta.

---

### `__del__(self)`
Destrutor da classe (roda quando o programa termina). Manda os motores pararem, desliga a ventoinha e o
buzzer se estiverem em uso e fecha a porta serial. Desde 10/11/2026 o comando de parar é enviado também
com `PlacaMariola()` / `PlacaMariola(False)` (antes só saía com `PlacaMariola(True)`). Programa morto com `kill` não
passa por aqui: os motores só param no timeout de 5 s do firmware.

---

### `move_servo(self, servo, angulo)`
Move um servo para o ângulo especificado.

- **Parâmetros**:
  - `servo` (int): Número do servo (1 a 6).
  - `angulo` (int): Ângulo desejado (0 a 180).

---

### `atualiza_servos(self)`
Atualiza os valores dos servos na placa.

- **Exceções**:
  - Lança uma exceção se houver erro ao ler o estado dos servos.

---

### `atualiza_motores(self)`
Atualiza os valores dos motores na placa.

- **Exceções**:
  - Lança uma exceção se houver erro ao ler o estado dos motores.

---

### `estado(self)`
Obtém o estado atual dos motores sem atualizar as velocidades.

- **Exceções**:
  - Lança uma exceção se houver erro ao ler o estado dos motores.

---

### `direcao_motor(self, motor, direcao)`
Define a direção de um motor.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 a 4).
  - `direcao` (int): Direção (`NORMAL` ou `INVERTIDO`).

---

### `desativa_servo(self, servo)`
Desativa um servo.

- **Parâmetros**:
  - `servo` (int): Número do servo (1 a 6).

---

### `velocidade_motor(self, motor, velocidade)`
Define a velocidade de um motor.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 a 4).
  - `velocidade` (int): Velocidade do motor (-120 a 120).

---

### `move_motor(self, motor, velocidade, angulo)`
Move um motor para um ângulo específico com uma velocidade definida.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 ou 2).
  - `velocidade` (int): Velocidade do motor (-120 a 120).
  - `angulo` (int): Ângulo desejado (0 a 65535).

---

### `move_motores(self, velocidade1, angulo1, velocidade2, angulo2)`
Move os motores 1 e 2 simultaneamente para ângulos específicos com velocidades definidas.

- **Parâmetros**:
  - `velocidade1` (int): Velocidade do motor 1 (-120 a 120).
  - `angulo1` (int): Ângulo do motor 1 (0 a 65535).
  - `velocidade2` (int): Velocidade do motor 2 (-120 a 120).
  - `angulo2` (int): Ângulo do motor 2 (0 a 65535).

---

### `velocidade_motores(self, velocidade1, velocidade2)`
Define as velocidades dos motores 1 e 2.

- **Parâmetros**:
  - `velocidade1` (int): Velocidade do motor 1 (-120 a 120).
  - `velocidade2` (int): Velocidade do motor 2 (-120 a 120).

---

### `potencia_motores(self, potencia1, potencia2)`
Define a potência (PWM) dos motores 1 e 2.

- **Parâmetros**:
  - `potencia1` (int): Potência do motor 1 (-100 a 100).
  - `potencia2` (int): Potência do motor 2 (-100 a 100).

---

### `para_motores(self)`
Para todos os motores: velocidade 0 nos quatro e nenhum giro por ângulo pendente. O modo de freio continua
o do `set_modo_freio`. Com `PlacaMariola(False)` só preenche a lista: chame `atualiza_motores()` depois.

Desde 10/11/2026 o comando mantém o tipo do último enviado (4x4 ou normal). Antes ia sempre como 4x4, e
nesse modo o firmware copia nos motores 3 e 4 o que faz nos motores 1 e 2, inclusive as correções do
freio `HOLD`: num robô de duas rodas com `HOLD`, o motor 3 ou 4 (uma garra, por exemplo) se mexia depois
do `para_motores()`.

---

### `set_modo_freio(self, modo)`
Define o modo de frenagem dos motores.

- **Parâmetros**:
  - `modo` (int): Modo de frenagem (`BREAK` ou `HOLD`).

---

### `pid_motor(self, kp, ki, kd)`
Configura os parâmetros PID dos motores.

- **Parâmetros**:
  - `kp` (float): Constante proporcional (multiplicada por 100 internamente).
  - `ki` (float): Constante integral (multiplicada por 100 internamente).
  - `kd` (float): Constante derivativa (multiplicada por 100 internamente).

---

### `reseta_angulo_motor(self, motor)`
Reseta o ângulo de um motor.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 ou 2).

---

### `angulo_motor(self, motor)`
Obtém o ângulo atual de um motor, considerando o delta.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 ou 2).

- **Retorno**:
  - (int): Ângulo atual do motor.

---

### `estado_motor(self, motor)`
Obtém o estado atual de um motor.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 ou 2).

- **Retorno**:
  - (int): Estado do motor (`PARADO`, `GIRANDO_NORMAL`, ou `GIRANDO_INVERTIDO`).

---

### `potencia_motor(self, motor, potencia)`
Define a potência (PWM direto, sem PID) de um motor.

- **Parâmetros**:
  - `motor` (int): Número do motor (1 a 4).
  - `potencia` (int): Potência (-100 a 100).

---

### Tração 4x4: `velocidade_motores_4x4(v1, v2)` · `potencia_motores_4x4(p1, p2)` · `move_motores_4x4(v1, angulo1, v2, angulo2)`
Iguais a `velocidade_motores`, `potencia_motores` e `move_motores`, mas o motor 3 (sem encoder)
recebe o mesmo comando do motor 1 e o motor 4 o do motor 2, dentro do firmware. No modo velocidade,
os motores 3 e 4 seguem o PID dos motores 1 e 2.

- **Parâmetros**: velocidades de -100 a 100 (-120 a 120 no `move_motores_4x4`), potências de -100
  a 100, ângulos (contagens do encoder) de 0 a 65535.

---

## LEDs RGB

O Mariola tem uma fita de **10 LEDs RGB** (WS2812B) ligada na coluna **LEDs** do header amarelo (a
5ª coluna, depois dos 4 servos). Os comandos de LED são enviados na hora (não dependem de
`atualiza_instantaneo`). O timeout de 5 s sem comando apaga os LEDs.

### `set_led_rgb_all(self, r, g, b)`
Acende todos os LEDs com a mesma cor (0 a 255 cada).

### `set_led_rgb_one(self, index, r, g, b)`
Acende um LED (`index` de 0 a 9) com a cor dada.

### `set_led_rgb_all_porta4(self, r, g, b)` · `set_led_rgb_one_porta4(self, index, r, g, b)`
Uma **segunda fita** de 10 LEDs na coluna **SERVO 4** do header (firmware de 19/10/2026 ou mais
novo). O primeiro comando desliga o servo 4 e liga a fita; `move_servo(4, angulo)` apaga a fita e a
porta volta a ser servo.

---

## Ventoinha ou buzzer: um de cada vez (Timer2 e pino 11)

A ventoinha e o buzzer ficam no mesmo pino (11, coluna DEBUG/PWM) e usam o mesmo timer do ATmega
(Timer2). **O primeiro que for usado fica com eles até o brick reiniciar** e o firmware ignora os
comandos do outro:

| primeiro uso | conta como uso | depois disso |
|---|---|---|
| ventoinha | o primeiro `set_ventoinha` | buzzer recusado |
| buzzer | o primeiro som ou tom (parar o buzzer e configurar o nível não contam) | ventoinha recusada |

- Os dois desligam o serial de debug do ATmega (o pino 11 é o TX do debug).
- **Servos comuns funcionam junto com qualquer um dos dois** desde o firmware de 15/11/2026: a lib
  de servos do firmware passou para o Timer3 (16 bits, resolução de 0,5 µs; antes eram 16 µs, ~1,5°
  por passo). No firmware de 26/10/2026 os servos também entravam na regra (o primeiro dos três
  ficava com o Timer2) e as respostas podiam trazer o modo `1` (servos); no novo, nunca.
- A lib acompanha o que ela mesma usou (`ventoinha_ativa`, `buzzer_ativo`) e lança exceção antes de
  mandar o comando. O estado de verdade fica no firmware (vale também para um programa anterior que
  rodou desde o último reinício): as respostas do buzzer trazem o modo do Timer2 e a lib avisa quem
  está com ele.

## Ventoinha

### `set_ventoinha(self, potencia)` · `desliga_ventoinha(self)`
Liga a ventoinha na coluna **DEBUG/PWM** do header amarelo (a 6ª, pino 11 do ATmega) com potência
de 0 a 100 (%). `desliga_ventoinha()` = `set_ventoinha(0)`.

- Segue a regra acima: lança exceção se o buzzer já foi usado; depois do primeiro `set_ventoinha`,
  o buzzer lança exceção. Os servos continuam funcionando.
- O timeout de 5 s **não** desliga a ventoinha. A classe desliga no `__del__`.

## Buzzer

Buzzer na coluna **DEBUG/PWM** (pino 11 = PB3/OC2A do ATmega), gerado pelo Timer2 (firmware de
26/10/2026). O firmware toca tudo sozinho, **sem travar**: a função volta na hora e os motores,
o PID e a serial continuam funcionando enquanto o som toca. Segue a regra do Timer2 acima.

### `toca_som(self, som, vezes=1, velocidade=100, esperar=False)`
Toca um som pronto (constantes `SOM_*` e `MELODIA_*`, de 1 a 23).

- `vezes`: quantas vezes toca (`0` = repete até `para_buzzer()`; com `0` não dá para usar `esperar`).
- `velocidade`: % do andamento original, de 10 a 255 (`200` = duas vezes mais rápido, `50` = metade).
- `esperar=True` só volta quando o som termina.

### `toca_tom(self, frequencia, duracao_ms, esperar=False)`
Toca um tom de 31 a 20000 Hz por até 65535 ms.

### `para_buzzer(self)`
Para o som. Pode chamar sempre: não reserva o Timer2.

### `buzzer_tocando(self)` · `espera_buzzer(self, timeout=None)`
`True` enquanto toca; `espera_buzzer` espera terminar (`timeout` em segundos; devolve `False` se
estourou).

### `set_nivel_buzzer(self, nivel)` · `nivel_buzzer(self)`
Nível que liga o buzzer: `BUZZER_LIGA_LOW` (**padrão**, os buzzers usados no Mariola) ou `BUZZER_LIGA_HIGH`.
Fica salvo na EEPROM do ATmega (endereço 32), então basta configurar uma vez por brick. Em
silêncio o pino fica no nível contrário. Não reserva o Timer2.

- O timeout de 5 s sem comando para o buzzer (uma melodia com `vezes=0` não fica tocando sozinha).
- Exemplo: `exemplos/13-buzzer/`.

| nº | constante | som |
|---|---|---|
| 1 | `SOM_BIPE` | 1 bipe curto |
| 2 | `SOM_BIPE_DUPLO` | 2 bipes rápidos |
| 3 | `SOM_SUCESSO` | arpejo subindo (dó-mi-sol-dó) |
| 4 | `SOM_ERRO` | dois tons graves descendo |
| 5 | `SOM_ALERTA` | 3 bipes agudos rápidos |
| 6 | `SOM_LIGANDO` | notas subindo |
| 7 | `SOM_DESLIGANDO` | notas descendo |
| 8 | `SOM_LARGADA` | 3 bipes médios e 1 longo agudo |
| 9 | `SOM_RE` | bipe de caminhão de ré (1 ciclo: use `vezes`) |
| 10 | `SOM_SIRENE_DOIS_TONS` | dois tons alternando |
| 11 | `SOM_SIRENE` | varredura subindo e descendo |
| 12 | `SOM_MOEDA` | dois tons agudos rápidos |
| 13 | `SOM_POWER_UP` | varredura rápida subindo |
| 14 | `SOM_LASER` | varredura rápida descendo |
| 15 | `SOM_BATERIA_FRACA` | tons descendo devagar |
| 16 | `SOM_ROBO` | bipes de tons aleatórios |
| 17 | `MELODIA_ESCALA` | dó-ré-mi-fá-sol-lá-si-dó |
| 18 | `MELODIA_PARABENS` | Parabéns pra você |
| 19 | `MELODIA_BRILHA_ESTRELINHA` | Brilha, brilha estrelinha |
| 20 | `MELODIA_ODE_ALEGRIA` | Ode à Alegria (Beethoven) |
| 21 | `MELODIA_JINGLE_BELLS` | Jingle Bells |
| 22 | `MELODIA_FUR_ELISE` | começo de Für Elise (Beethoven) |
| 23 | `MELODIA_GRAN_VALS` | trecho do Gran Vals (Tárrega), o toque de celular |

As notas, durações e varreduras de cada som estão na tabela `sonsBuzzer` do `buzzer.h` do firmware.
As melodias separam um pouco cada nota (1/8 da duração, no máximo 40 ms) e fazem 250 ms de silêncio
entre as repetições; os sons de sinalização não. As varreduras andam em passos de 10 ms.

### Protocolo (para quem emula o firmware)

Pacote de 10 bytes como os outros comandos (os bytes que sobram são ignorados). Todos respondem
**3 bytes**: `[comando, status, modo do Timer2]`, com modo `0` livre, `2` ventoinha, `3` buzzer
(o modo já atualizado por este comando). O modo `1` (servos) só existia no firmware de 26/10/2026.

Desde o firmware de 15/11/2026, `ENVIA_SERVOS` (0xFD) não reserva mais nada: os servos funcionam
com o Timer2 livre, com a ventoinha ou com o buzzer.

| comando | bytes enviados | status na resposta |
|---|---|---|
| `0xEF` TOCA_BUZZER (239) | frequência (Hz, 2 bytes, alto primeiro), duração (ms, 2 bytes, alto primeiro). Frequência ou duração 0 = parar | `1` ok, `0` Timer2 de outro |
| `0xEE` TOCA_SOM (238) | número do som (1-23; 0 = parar), repetições depois da primeira (255 = para sempre), velocidade em % (0 = 100) | `1` ok, `0` Timer2 de outro, `2` som inválido (> 23) |
| `0xED` CONSULTA_BUZZER (237) | nada | `1` tocando, `0` em silêncio |
| `0xEC` CONFIGURA_BUZZER (236) | nível: `0` liga em LOW, `1` liga em HIGH, outro valor = só consulta | nível atual (`0`/`1`) |

- Parar (`0xEF` com 0, `0xEE` com som 0) e `0xEC` **não** reservam o Timer2; parar com o Timer2 de
  outro devolve status `1` e não muda nada.
- Um som novo substitui o que estiver tocando.
- O timeout de 5 s sem pacote para o buzzer (só se o Timer2 for do buzzer).
- A frequência é limitada a 31-20000 Hz; o firmware ajusta para o que o Timer2 consegue gerar.

---

## Calibração

### `obtem_calibracao_motores(self)`
Retorna `(calibracao_motor1, calibracao_motor2)`: a velocidade (contagens a cada 25 ms) que vale 100.
Zero = motor sem calibração.

### `calibra_motores(self)`
Manda a placa medir a velocidade máxima dos motores e gravar a calibração. Os motores giram sozinhos
e a placa fica ~30 s sem responder: faça com o robô suspenso.

Desde o firmware de 10/11/2026 a calibração também:

- **descobre a polaridade do encoder.** Se com potência positiva o encoder conta para baixo (motor ou
  encoder ligado ao contrário), a placa passa a inverter a contagem desse motor. Antes disso o PID e
  o freio HOLD disparavam o motor a 100%. O sentido em que o motor gira não muda: se a roda anda
  para trás, continua sendo com `direcao_motor()`. Não há como a placa saber qual dos dois está
  trocado, só que estão diferentes entre si;
- **não grava resultado ruim.** Se o encoder não contou (motor ou encoder desligado, ou um canal do
  encoder solto), fica valendo a calibração que já estava gravada;
- **vale na hora** (antes só depois de religar o brick).

Na EEPROM a polaridade é o sinal do valor "horário" (negativo = encoder invertido), sem campo novo:
um brick calibrado com o firmware antigo e o encoder invertido passa a funcionar só com a troca do
firmware. EEPROM vazia vale como "sem calibração": os motores 1 e 2 andam por potência, sem PID. Com
só um dos dois calibrado, o outro não anda nos comandos de velocidade.

### `estado_calibracao_motores(self)`
Lista com um dicionário por motor (1 e 2):

| chave | valor |
|---|---|
| `'calibrado'` | `True` se há calibração válida em uso |
| `'encoder_invertido'` | `True` se a calibração achou o encoder contando ao contrário do motor (já corrigido: é só um aviso) |
| `'resultado'` | `'ok'` ou o que deu errado na última calibração feita desde que o brick ligou: `'o encoder não contou'`, `'contou para o mesmo lado nos dois sentidos'` (os dois não gravam) ou `'um sentido bem mais lento que o outro'` (aviso; grava) |

Com firmware antigo, que não informa o estado, devolve `None`. No protocolo é o último byte da
resposta do `OBTEM_CALIBRACAO_MOTORES`: 4 bits por motor (bit 0 calibrado, bit 1 encoder invertido,
bits 2-3 resultado).

---

## PWM máximo (firmware de 25/11/2026)

### `set_pwm_maximo(self, valor)` · `pwm_maximo(self)`
Teto do PWM nos 4 canais de motor, de 1 a 255 (255 = sem limite). Fica na EEPROM do brick
(endereço 33; EEPROM vazia = 255) e vale na hora. O firmware só grava se o valor mudou.

- **Corte, não escala:** a `setMotorPWMSpeed` do firmware corta em ±teto tudo o que vai para a ponte
  H: potência, saída do PID, freio travado, motores 3 e 4 e a própria calibração. Com teto 150 toda
  potência acima de 59% dá 150.
- O PID também fica limitado no teto (`SetOutputLimits` e o integral), para não acumular uma
  potência que o motor não vai receber.
- A calibração mede sob o teto: mudou o valor, calibre de novo. Sem recalibrar, as velocidades que
  pedem mais que o teto saturam.
- `set_pwm_maximo` dá `ValueError` fora de 1 a 255 e `Exception` se o brick não confirmar;
  `pwm_maximo()` devolve `None` se o brick não responder (firmware anterior, que ignora o comando).

Protocolo: `CONFIGURA_PWM_MAXIMO` (0xEB) `[0xEB, valor, 0, ...]`, 1 a 255 grava, 0 só consulta;
resposta de 3 bytes `[0xEB, teto, 0]`. Na placa de motor externa é o modo 18
(`MODO_SET_PWM_MAXIMO`, `buf[2]` = valor, resposta com o teto em `resp[2]`; EEPROM endereço 36), na
lib `PlacaControleMotor.set_pwm_maximo()` / `pwm_maximo()`.

---

## Exceções
A classe pode lançar exceções em várias situações, como:
- Erros de comunicação serial.
- Valores inválidos para ângulos, velocidades ou números de motores/servos.

---

## Exemplo de Uso

```python
from placaMariola import PlacaMariola

# Inicializa a classe PlacaMariola
motores = PlacaMariola(atualiza_instantaneo=True)

# Define a velocidade dos motores
motores.velocidade_motor(1, 100)
motores.velocidade_motor(2, -100)

# Move o motor 1 para um ângulo específico
motores.move_motor(1, 50, 360)

# LEDs: todos verdes, o LED 9 vermelho
motores.set_led_rgb_all(0, 80, 0)
motores.set_led_rgb_one(9, 255, 0, 0)

# Para todos os motores
motores.para_motores()