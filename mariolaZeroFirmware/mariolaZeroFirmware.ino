/*
mariolaZeroFirmware: firmware do ATmega328PB da placa do brick Mariola (MariolaZero Board)
https://github.com/juliovendramini/MariolaZero

Required Notice: Copyright (c) 2025-2026 Julio Vendramini - Titãs da Robótica, Ifes Campus Colatina (https://github.com/juliovendramini/MariolaZero)

Licença: PolyForm Noncommercial 1.0.0 (arquivo LICENSE desta pasta). As cópias modificadas das
bibliotecas Servo e SoftwareSerial (LGPL-2.1) e PID_v1 (MIT) continuam com as licenças delas.

O que faz: recebe os comandos do Banana Pi pela serial (conversor CH340N do hub USB, 250000 bps) e
cuida de:
- 4 motores pelas pontes H L9110S: M1 e M2 com encoder (velocidade por PID, ângulo, freio travado,
  calibração guardada na EEPROM), M3 e M4 só por potência;
- 4 servos comuns (SERVO 1 a 4, pelo Timer3), as fitas de LEDs WS2812B (porta LEDs e porta 4) e a
  ventoinha ou o buzzer no pino 11 (Timer2);
- o botão e o LED da placa.
O outro lado do protocolo é a lib placaMariola.py (libs/ do repositório).

Histórico:
2025-04-20 - Primeira versão: 4 motores (M1 e M2 com encoder e PID), servos e LED da serial
2026-01-05 - Suporte a leds RGB endereçáveis WS2812B na porta de servo/led
2026-02-17 - Mudança na lib de controle dos servos
2026-04-13 - Correção de falha de hold nos motores
2026-10-19 - Porta 4 pode ser servo ou leds WS2812B (segundo grupo de leds), conforme o comando recebido
2026-10-26 - Buzzer no pino 11 (PB3/OC2A) pelo Timer2, sem bloquear. O Timer2 fica com a primeira função usada
             (servos, ventoinha ou buzzer) até reiniciar
2026-11-15 - Servos passaram para o Timer3 (16 bits, 0,5 us de resolução). O Timer2 fica só para a ventoinha ou o
             buzzer (os dois no pino 11): servos funcionam junto com qualquer um deles.
             Os trechos longos com as interrupções desligadas (envio da fita de LEDs, ~400 us, e cada byte do
             serialDebug, ~80 us) esperam os pulsos dos servos terminarem (servoEsperaJanelaLivre), para não
             esticar um pulso (espasmo). serialDebug.end() agora para de verdade (antes não fazia nada e os
             print() continuavam mexendo no pino 11 do buzzer/ventoinha)
2026-11-10 - Correção dos trancos dos motores no começo e no fim dos programas:
             - a troca do pino de direção é feita junto com o PWM (trocaDirecaoComPWM). Antes a direção mudava na hora
               e o PWM só no ciclo seguinte (até 4 ms): parado -> frente dava 100% de potência nesse intervalo e
               frente -> parado dava ré;
             - parar não troca mais o pino de direção (o pino de PWM fica no mesmo nível dele);
             - o freio travado (HOLD) é rearmado ao voltar do timeout e quando o modo de freio muda (antes o motor
               voltava para a posição em que o programa anterior tinha parado);
             - o hold pega a posição do momento do comando de parar (antes pegava a da última conta do PID);
             - o timeout zera o estado dos motores e não conta duas vezes os pulsos do encoder, e desliga as pontes H
               de uma vez (desativaTimers_0_1);
             - leitura do contador do encoder sem a interrupção no meio (leEncoder / leEZeraEncoder);
             - Servo::detach() espera o pulso em andamento terminar (o pino ficava em HIGH)
2026-11-10 - Polaridade do encoder descoberta na calibração:
             - se com potência positiva o encoder conta para baixo (motor ou encoder ligado ao contrário), a
               contagem passa a ser invertida (encoderInvertido). Antes o PID e o freio travado disparavam a 100%;
             - a calibração não grava resultado ruim (encoder sem contar, ou contando para o mesmo lado nos dois
               sentidos) e avisa quando um sentido é bem mais lento que o outro;
             - o estado vai no último byte da resposta do OBTEM_CALIBRACAO_MOTORES (estadoCalibracao);
             - a calibração pelo comando passa a valer na hora (antes só depois de religar a placa);
             - EEPROM vazia vale como "não calibrado" (os motores andam por potência, sem PID)
2026-11-25 - PWM máximo dos motores (pwmMaximo, 1 a 255, na EEPROM, endereço 33; EEPROM vazia = 255, sem limite):
             nenhum canal de motor recebe mais que isso (modo potência, PID, freio travado, motores 3 e 4 e a
             calibração, que passa a medir a velocidade máxima sob o limite). É um corte, não uma escala: com 150,
             toda potência acima de 59% dá 150. O PID também fica limitado nele (sem acumular além do limite).
             Comando CONFIGURA_PWM_MAXIMO (0xEB): [0xEB, valor, ...], 1 a 255 grava, 0 só consulta;
             resposta [0xEB, pwmMaximo, 0]
*/
#include <EEPROM.h>
#include "Servo.h"
#include "SoftwareSerial.h"
#include "led.h"
#include "buzzer.h"
#include <util/delay.h>

#include "PID_v1.h"
#define VELOCIDADE_SERIAL 250000
//#define SYNC_BYTE 0XFF

#define TAMANHO_MENSAGEM 10

#define ENVIA_SERVOS 0xFD //253
#define ENVIA_MOTORES 0xFC //252
#define ATUALIZA_MOTORES 0xFB //251
#define ENVIA_MOTORES_POTENCIA 0xFA //250
#define ENVIA_PID 0xF9 //249
#define ENVIA_MOTORES_4X4 0xF8 //248
#define ENVIA_MOTORES_4X4_POTENCIA 0xF7//247
#define LED_RGB_ALL 0xF6 //246
#define LED_RGB_ONE 0xF5 //245
#define OBTEM_CALIBRACAO_MOTORES 0xF4 //244
#define CALIBRA_MOTORES 0xF3 //243
#define ATIVA_VENTOINHA 0xF2 //242
#define LED_RGB_ALL_PORTA4 0xF1 //241
#define LED_RGB_ONE_PORTA4 0xF0 //240
#define TOCA_BUZZER 0xEF //239
#define TOCA_SOM 0xEE //238
#define CONSULTA_BUZZER 0xED //237
#define CONFIGURA_BUZZER 0xEC //236
#define CONFIGURA_PWM_MAXIMO 0xEB //235: [0xEB, valor, ...] 1 a 255 grava, 0 só consulta; resposta [0xEB, pwmMaximo, 0]

// resposta dos comandos do buzzer: [comando, status, modoTimer2]
#define BUZZER_RECUSADO 0     // Timer2 já é da ventoinha
#define BUZZER_OK 1
#define BUZZER_SOM_INVALIDO 2
//#define UPDATE_BYTE 0xFE



#define TIMEOUT 1250 // 5 seconds (o tempo ta 4x mais devagar)
SoftwareSerial serialDebug(11); //TX
#define QUANTIDADE_SERVOS 4
#define QUANTIDADE_MAXIMA_SERVOS 6
Servo servos[QUANTIDADE_MAXIMA_SERVOS];
const int servoPins[QUANTIDADE_MAXIMA_SERVOS] = {14, 15, 16, 17, 12, 11};
unsigned long lastReceiveTime = 0;
bool servoActive[QUANTIDADE_MAXIMA_SERVOS] = {false, false, false, false, false, false};
bool motoresDesativados = false;

#define PINO_VENTOINHA 11
#define PINO_BUZZER 11 // PB3 / OC2A

// O Timer2 e o pino 11 são usados por apenas uma função: ventoinha ou buzzer (os servos usam o Timer3).
// A primeira que for usada fica reservada até a placa reiniciar; comandos da outra são ignorados.
#define TIMER2_LIVRE 0
//#define TIMER2_SERVOS 1 // até 15/11/2026 os servos usavam o Timer2 (o valor 1 não aparece mais nas respostas)
#define TIMER2_VENTOINHA 2
#define TIMER2_BUZZER 3
uint8_t modoTimer2 = TIMER2_LIVRE;

//const int motorPWMPins[4] = {9, 10, 6, 5};
//const int motorDirPins[4] = {PE2, PE3, 7, 4};
const int motorPWMPins[4] = {9, 10, 6, 5};

const int motorDirPins[4] = {PD4, PE3, PD7, PE2};
const int encoderPins[2] = {2, 3};
const int encoderDirPins[2] = {PE0, PE1};
int8_t motorSpeeds[4] = {0, 0, 0, 0};

float kp, ki, kd;

#define LED 13
#define BOTAO 8
volatile int16_t encoderCount1 = 0;
volatile int16_t encoderCount2 = 0;

// PID variables
double Setpoint1, Input1, Output1;
double Setpoint2, Input2, Output2;
PID myPID1(&Input1, &Output1, &Setpoint1, 2.8, 0.5, 5);
PID myPID2(&Input2, &Output2, &Setpoint2, 2.8, 0.5, 5);
int32_t contadorAbsoluto1 = 0;
int32_t contadorAbsoluto2 = 0;
int32_t contadorAbsolutoDesejadoMotor1 = 0;
int32_t contadorAbsolutoDesejadoMotor2 = 0;
int32_t contadorHold1 = 0;
int32_t contadorHold2 = 0;
int16_t giroComandoMotor1 = 0;
int16_t giroComandoMotor2 = 0;
bool comandoGirarPorAnguloMotor1 = false;
bool comandoGirarPorAnguloMotor2 = false;
bool modo4x4 = false;

uint8_t estadoMotores = 0; // dois bits para cada motor (direção e ligado) (00 desligado, 01, ligado horário, 10 ligado anti-horário)

#define MODO_FREIO_BREAK 0
#define MODO_FREIO_TRAVADO 1
int8_t modoFreioMotor1 = MODO_FREIO_BREAK;
int8_t modoFreioMotor2 = MODO_FREIO_BREAK;

#define KP_FREIO_TRAVADO 15
int32_t DELTA_FREIO_TRAVADO = 1;


#define ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_HORARIO 0 //vou guardar 4 bytes
#define ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_ANTIHORARIO 4 //vou guardar 4 bytes
#define ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_HORARIO 8 //vou guardar 4 bytes
#define ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_ANTIHORARIO 12 //vou guardar 4 bytes

#define ENDERECO_EEPROM_PID 16 // 3 floats: kp, ki, kd (12 bytes)
#define ENDERECO_EEPROM_BUZZER_NIVEL 32 // 1 byte: 1 = buzzer liga em HIGH; outro valor (0xFF da EEPROM nova) = liga em LOW
#define ENDERECO_EEPROM_PWM_MAXIMO 33 // 1 byte: PWM máximo dos motores, 1 a 255 (0xFF da EEPROM nova = sem limite; 0 vale 255)

// PWM máximo em qualquer canal de motor (0 a 255). Quem garante é a setMotorPWMSpeed; os PIDs também ficam
// limitados nele, para o integral não acumular uma potência que o motor não vai receber.
uint8_t pwmMaximo = 255;

int32_t contadorGiroMaximoMotor1Horario = 0;
int32_t contadorGiroMaximoMotor1AntiHorario = 0;
int32_t contadorGiroMaximoMotor2Horario = 0;
int32_t contadorGiroMaximoMotor2AntiHorario = 0;
bool encoder1Ativo = false;
bool encoder2Ativo = false;

// Polaridade do encoder em relação ao motor, descoberta na calibração: com potência positiva o encoder tem de
// contar para cima. Se contou para baixo (motor ou encoder ligado ao contrário), é a contagem que é invertida.
// O sentido do PWM nunca muda: o modo potência e os motores 3 e 4 ficam como sempre foram.
// Não dá para saber qual dos dois está trocado, nem para que lado a roda gira: isso continua com o programa.
// Na EEPROM não há campo novo: o valor "horário" gravado com sinal negativo quer dizer encoder invertido.
bool encoderInvertido[2] = {false, false};

// Estado da calibração, enviado no último byte da resposta do OBTEM_CALIBRACAO_MOTORES.
// 4 bits por motor (motor 1 nos bits 0-3, motor 2 nos bits 4-7):
//   bit 0: calibrado (há valores válidos em uso)      bit 1: encoder invertido (já corrigido)
//   bits 2-3: resultado da última calibração feita desde que a placa ligou:
#define CALIBRACAO_OK 0            // deu certo (ou nenhuma calibração foi feita)
#define CALIBRACAO_NAO_CONTOU 1    // o encoder não contou: motor ou encoder desligado, ou um canal do encoder solto. Não gravou
#define CALIBRACAO_MESMO_SENTIDO 2 // contou para o mesmo lado nos dois sentidos (ligação errada). Não gravou
#define CALIBRACAO_DESIGUAL 3      // um sentido deu menos de 70% do outro (aviso; gravou)
#define CALIBRACAO_MINIMA 2        // contagens por período do PID; menos que isso não vale como calibração
uint8_t resultadoCalibracao[2] = {CALIBRACAO_OK, CALIBRACAO_OK};

void setupPE0(bool isOutput) {
    if (isOutput) {
        DDRE |= (1 << DDE0); // Configura PE0 como saída
    } else {
        DDRE &= ~(1 << DDE0); // Configura PE0 como entrada
        PORTE |= (1 << PE0);  // Ativa pull-up interno em PE0
    }
}



uint8_t getPE0() {
    return (PINE & (1 << PE0)) ? HIGH : LOW; // Lê o estado de PE0
}

void setupPE1(bool isOutput) {
    if (isOutput) {
        DDRE |= (1 << DDE1); // Configura PE1 como saída
    } else {
        DDRE &= ~(1 << DDE1); // Configura PE1 como entrada
        PORTE |= (1 << PE1);  // Ativa pull-up interno em PE1
    }
}


uint8_t getPE1() {
    return (PINE & (1 << PE1)) ? HIGH : LOW; // Lê o estado de PE1
}  



// Funções genéricas para controlar pinos de direção dos motores usando registradores
void setupMotorPinDir(uint8_t motor, bool isOutput) {
    if (motor == 0) {
        // Motor 0: Pino 4 (PD4)
        if (isOutput) {
            DDRD |= (1 << DDD4);
        } else {
            DDRD &= ~(1 << DDD4);
        }
    } else if (motor == 1) {
        // Motor 1: PE3
        if (isOutput) {
            DDRE |= (1 << DDE3); // Configura PE2 como saída
        } else {
            DDRE &= ~(1 << DDE3); // Configura PE2 como entrada
        }
    } else if (motor == 2) {
        // Motor 2: Pino 7 (PD7)
        if (isOutput) {
            DDRD |= (1 << DDD7);
        } else {
            DDRD &= ~(1 << DDD7);
        }
    } else if (motor == 3) {
        // Motor 3: PE2
        if (isOutput) {
            DDRE |= (1 << DDE2); // Configura PE2 como saída
        } else {
            DDRE &= ~(1 << DDE2); // Configura PE2 como entrada
        }
    }
}

void setMotorPinValue(uint8_t motor, uint8_t value) {
    if(value > 0){
        if (motor == 0) {
            // Motor 0: Pino 4 (PD4)
            PORTD |= (1 << PD4);
        } else if (motor == 1) {
            // Motor 1: PE3
            PORTE |= (1 << PE3); // Define PE3 como alto
        } else if (motor == 2) {
            // Motor 2: Pino 7 (PD7)
            PORTD |= (1 << PD7);
        } else if (motor == 3) {
            // Motor 3: PE2
            PORTE |= (1 << PE2); // Define PE2 como alto
        }
    }else{
        if (motor == 0) {
            // Motor 0: Pino 4 (PD4)
            PORTD &= ~(1 << PD4);
        } else if (motor == 1) {
            // Motor 1: PE3
            PORTE &= ~(1 << PE3); // Define PE3 como baixo
        } else if (motor == 2) {
            // Motor 2: Pino 7 (PD7)
            PORTD &= ~(1 << PD7);
        } else if (motor == 3) {
            // Motor 3: PE2
            PORTE &= ~(1 << PE2); // Define PE2 como baixo
        }
    }
}

// Lê o nível atual do pino de direção do motor (HIGH = sentido positivo)
uint8_t getMotorPinValue(uint8_t motor) {
    if (motor == 0) {
        return (PORTD & (1 << PD4)) ? HIGH : LOW;
    } else if (motor == 1) {
        return (PORTE & (1 << PE3)) ? HIGH : LOW;
    } else if (motor == 2) {
        return (PORTD & (1 << PD7)) ? HIGH : LOW;
    }
    return (PORTE & (1 << PE2)) ? HIGH : LOW;
}

// O contador do encoder tem 2 bytes e muda dentro da interrupção. Ler (ou ler e zerar) com a interrupção
// ligada pode pegar um byte de cada valor (um salto de 256 pulsos, que no freio travado vira um tranco)
// ou perder o pulso que chegou entre a leitura e o zerar.
int16_t leEncoder(volatile int16_t *contador) {
    uint8_t sreg = SREG;
    cli();
    int16_t valor = *contador;
    SREG = sreg;
    return valor;
}

int16_t leEZeraEncoder(volatile int16_t *contador) {
    uint8_t sreg = SREG;
    cli();
    int16_t valor = *contador;
    *contador = 0;
    SREG = sreg;
    return valor;
}

// Função genérica para controlar PWM dos 4 motores usando registradores diretos
void setPWM(uint8_t motor, uint16_t value) {
    // Garante que o valor está no range correto
    if (value > 255) value = 255;
    
    if (motor == 0) {
        // Motor 0: Pino 9 (OCR1A) - Timer1 (8-bit)
        OCR1A = value;
    } else if (motor == 1) {
        // Motor 1: Pino 10 (OCR1B) - Timer1 (8-bit)
        OCR1B = value;
    } else if (motor == 2) {
        // Motor 2: Pino 6 (OCR0A) - Timer0 (8-bit)
        OCR0A = value;
    } else if (motor == 3) {
        // Motor 3: Pino 5 (OCR0B) - Timer0 (8-bit)
        OCR0B = value;
    }
}

// Troca o pino de direção do motor junto com o valor do PWM.
// Em Fast PWM o OCRnx só passa a valer no começo do ciclo seguinte (até 4 ms depois, a 244 Hz), mas o
// pino de direção muda na hora. Nesse intervalo o motor ficava com a combinação errada: parado -> frente
// dava 100% de potência e frente -> parado dava ré, o que aparecia como um tranco.
// Aqui o contador do timer é levado para o fim do ciclo: no próximo pulso do prescaler (no máximo 16 us)
// ele recomeça já com o valor novo. O outro motor do mesmo timer tem só aquele ciclo encurtado.
// No Timer0 isso adianta o millis() em no máximo um ciclo por troca de sentido.
void trocaDirecaoComPWM(uint8_t motor, uint8_t direcao, uint8_t value) {
    uint8_t sreg = SREG;
    cli();
    setPWM(motor, value);
    if (motor < 2) {
        TCNT1 = 255;
    } else {
        TCNT0 = 255;
    }
    setMotorPinValue(motor, direcao);
    SREG = sreg;
}

double kpCalculado;

// Configura Timer0 para PWM ~244 Hz (preservando timing functions)
void configureTimer0_244Hz() {
    cli(); // Desabilita interrupções globais
    
    // IMPORTANTE: Timer0 é usado para millis(), _delay_ms(), etc.
    // Vamos alterar APENAS o modo PWM, preservando o overflow interrupt
    
    // Salva a configuração atual do Timer0 overflow interrupt
    uint8_t old_timsk0 = TIMSK0;
    
    // Configura Timer0 para Fast PWM com prescaler /256 para ~244Hz
    // MANTÉM o overflow interrupt para millis()/_delay_ms()
    TCCR0A = _BV(COM0A1) | _BV(COM0B1) | _BV(WGM01) | _BV(WGM00); // Fast PWM
    TCCR0B = _BV(CS02); // Prescaler /256 (era /64)
    TCNT0 = 255; // começa um ciclo novo no próximo pulso: a saída não fica até 4 ms no estado em que o timer parou

    // Restaura o overflow interrupt para preservar millis()/_delay_ms()
    TIMSK0 = old_timsk0;
    
    sei(); // Reabilita interrupções globais
    
    #if DEBUG == 1
        serialDebug.println("Timer0 PWM configurado para ~244Hz (timing preservado)");
        serialDebug.print("Frequência PWM: ");
        serialDebug.print(16000000.0 / (256.0 * 256.0));
        serialDebug.println(" Hz");
    #endif
}

// Configura Timer1 para PWM ~244 Hz
void configureTimer1_244Hz() {
    cli(); // Desabilita interrupções globais
    TCCR1A = 0;
    TCCR1B = 0;
    // Configura Timer1 para Fast PWM 8-bit com prescaler /256 para ~244Hz
    // Fast PWM, 8-bit: WGM13:0 = 0101 (TOP = 0x00FF = 255)
    // Clear OC1A/OC1B on Compare Match, set at BOTTOM (non-inverting mode)
    // COM1A1=1, COM1A0=0: Clear OC1A on compare match (non-inverting)
    // COM1B1=1, COM1B0=0: Clear OC1B on compare match (non-inverting)
    // WGM10=1: parte de Fast PWM 8-bit
    TCCR1A = _BV(COM1A1) | _BV(COM1B1) | _BV(WGM10); 
    
    // WGM12=1: completa Fast PWM 8-bit
    // CS12=1: Prescaler = 256
    TCCR1B = _BV(WGM12) | _BV(CS12);
    TCNT1 = 255; // começa um ciclo novo no próximo pulso (ver configureTimer0_244Hz)

    // Frequência = 16MHz / (256 * 256) = 244.14 Hz
    // Resolução = 8-bit (0-255)
    
    sei(); // Reabilita interrupções globais
    
    #if DEBUG == 1
        serialDebug.println("Timer1 PWM configurado para ~244Hz (8-bit)");
        serialDebug.print("Frequência PWM: ");
        serialDebug.print(16000000.0 / (256.0 * 256.0));
        serialDebug.println(" Hz");
    #endif
}

// Desliga as 4 pontes H e para os timers do PWM.
// Os pinos de direção vão para LOW e, no mesmo instante (interrupções desligadas, poucos ciclos de diferença),
// o PWM sai dos pinos, que voltam para o valor do PORT (LOW): os dois pinos de cada ponte ficam em LOW.
// Não baixe o pino de direção antes, em outro lugar: com o motor parado depois de andar para frente os dois
// pinos estão em HIGH, e direção em LOW com o PWM ainda em HIGH é ré a 100%.
void desativaTimers_0_1(){
    cli(); // Desabilita interrupções globais
    PORTD &= ~((1 << PD4) | (1 << PD7)); // direção dos motores 1 e 3
    PORTE &= ~((1 << PE3) | (1 << PE2)); // direção dos motores 2 e 4
    TCCR1A = 0;
    TCCR0A = 0;
    TCCR0B = 0;
    TCCR1B = 0;
    for (uint8_t i = 0; i < 4; i++) {
        setPWM(i, 0); // com os timers parados o OCR é escrito direto
    }
    sei(); // Reabilita interrupções globais
}

// Reserva o Timer2 para uma função. Retorna false se ele já pertence a outra.
bool reservaTimer2(uint8_t modo) {
    if (modoTimer2 == TIMER2_LIVRE) {
        modoTimer2 = modo;
        return true;
    }
    return modoTimer2 == modo;
}

// Libera o pino 11 para a ventoinha ou o buzzer. Os servos usam o Timer3, então continuam funcionando
// (só a porta de servo 6, que é o próprio pino 11, para; hoje ela nem é usada).
void liberaPino11() {
    const int INDICE_SERVO_PINO11 = 5;
    if (servoActive[INDICE_SERVO_PINO11]) {
        servos[INDICE_SERVO_PINO11].detach();
        servoActive[INDICE_SERVO_PINO11] = false;
    }
    serialDebug.end(); // libera o pino 11, usado como TX do serialDebug
}

void configuraTimer2PWMVentoinha() {
    liberaPino11();

    cli(); // Desabilita interrupções globais
    TCCR2A = _BV(COM2A1) | _BV(WGM21) | _BV(WGM20); // Fast PWM, não-inversor no OC2A (pino 11)
    TCCR2B = _BV(CS22); // Prescaler /64 -> ~976Hz
    OCR2A = 0;
    sei(); // Reabilita interrupções globais

    pinMode(PINO_VENTOINHA, OUTPUT);
}

void setVentoinhaPWM(uint8_t valor) {
    OCR2A = valor;
}

// Reserva o Timer2 para o buzzer no primeiro uso. Retorna false se ele já é da ventoinha.
bool reservaBuzzer() {
    if(modoTimer2 == TIMER2_LIVRE){
        reservaTimer2(TIMER2_BUZZER);
        liberaPino11();
        buzzerPreparaPino(); // pino 11 em silêncio (HIGH se o buzzer liga em LOW)
    }
    return modoTimer2 == TIMER2_BUZZER;
}

void respondeBuzzer(uint8_t comando, uint8_t status) {
    Serial.write(comando);
    Serial.write(status);
    Serial.write(modoTimer2);
}

LEDStrip leds;

// A porta 4 (pino 17) pode ser servo ou fita de leds, conforme o último comando recebido
#define INDICE_SERVO_PORTA4 3
LEDStrip ledsPorta4(17);
bool porta4ModoLed = false;

void ativaPorta4ComoLed() {
    if(porta4ModoLed) return;
    if(servoActive[INDICE_SERVO_PORTA4]) {
        servos[INDICE_SERVO_PORTA4].detach();
        servoActive[INDICE_SERVO_PORTA4] = false;
    }
    ledsPorta4.inicializa(); // apaga os leds
    porta4ModoLed = true;
}

void ativaPorta4ComoServo() {
    if(!porta4ModoLed) return;
    // apaga os leds antes de começar a mandar pulsos de servo no pino
    ledsPorta4.limpar();
    ledsPorta4.atualiza();
    porta4ModoLed = false;
}

void setup() {
    pinMode(LED, OUTPUT);
    digitalWrite(LED, HIGH);
    pinMode(BOTAO, INPUT_PULLUP);
    Serial.begin(VELOCIDADE_SERIAL);
    Serial.setTimeout(100);
    serialDebug.begin(115200);
    serialDebug.println("Iniciando...");
    /*while(1){
        setPE3Low(); // Define PE2 como baixo
        setPWM(1, 150); // Define o PWM do motor 1 como 150
        _delay_ms(2000);
        setPE3High(); // Define PE2 como alto
        setPWM(1, 50); // Define o PWM do motor 1 como 50
        _delay_ms(2000);
    }*/
    for (int i = 0; i < QUANTIDADE_SERVOS; i++) {
        servos[i].attach(servoPins[i]);
        servoActive[i] = true; // Marca o servo como ativo
    }
    
    
    for (int i = 0; i < 4; i++) {
        setupMotorPinDir(i, true); // Configura pino de direção como saída usando registradores
        setMotorPinValue(i, LOW); // Inicializa pino de direção como LOW
        
        pinMode(motorPWMPins[i], OUTPUT);
        setPWM(i, 0); // Inicializa PWM como 0
    }
    // Configura Timer0 para PWM 244Hz (preservando timing functions)
    configureTimer0_244Hz();
    configureTimer1_244Hz();

     // Configure PE0 e PE1 como entrada com pull-up
    setupPE0(false); // Configura PE0 como entrada com pull-up
    setupPE1(false); // Configura PE1 como entrada com pull-up

    for (int i = 0; i < 2; i++) {
        pinMode(encoderPins[i], INPUT_PULLUP);
    }

    attachInterrupt(digitalPinToInterrupt(encoderPins[0]), encoder1ISRDiferente, CHANGE);
    attachInterrupt(digitalPinToInterrupt(encoderPins[1]), encoder2ISRDiferente, CHANGE);

    // antes da calibração pelo botão: ela também mede com o limite
    aplicaPwmMaximo(EEPROM.read(ENDERECO_EEPROM_PWM_MAXIMO));

    _delay_ms(100);
    digitalWrite(LED, LOW);
    //setMotorSpeed(1, 50); // Set initial speed for motor 1
    Setpoint1 = 0;
    Setpoint2 = 0;
    if(digitalRead(BOTAO) == LOW) {
        while(digitalRead(BOTAO) == LOW) {
            digitalWrite(LED, HIGH); // Acende o LED enquanto o botão estiver pressionado
            _delay_ms(100); // Aguarda o botão ser solto
            digitalWrite(LED, LOW); // Apaga o LED
            _delay_ms(100); // Aguarda o botão ser solto
        }
        calibrarVelocidadeGiroMaximaMotores(); // Chama a função de calibração
    }
    carregaCalibracao(); // valores da EEPROM, polaridade dos encoders e encoders ativos ou não
    buzzerAtivoEmHigh = (EEPROM.read(ENDERECO_EEPROM_BUZZER_NIVEL) == 1); // padrão: liga em LOW
    // kpCalculado = 300/(abs(contadorGiroMaximoMotor2Horario)+abs(contadorGiroMaximoMotor2AntiHorario)); // Calcula o valor de kp
    // myPID2.SetTunings(kpCalculado,3,3);
    // // o kp tem q sempre ser positivo
    // kpCalculado = 300/(abs(contadorGiroMaximoMotor1Horario)+abs(contadorGiroMaximoMotor1AntiHorario)); // Calcula o valor de kp
    // myPID1.SetTunings(kpCalculado,3,3);
    carregaPIDdaEEPROM();
    
    DELTA_FREIO_TRAVADO = contadorGiroMaximoMotor1Horario / 4;

    serialDebug.print("Contagem maxima do motor 1 horario: ");
    serialDebug.println(contadorGiroMaximoMotor1Horario); // Imprime a contagem máxima do motor 1 horário
    serialDebug.print("Contagem maxima do motor 1 antihorario: ");
    serialDebug.println(contadorGiroMaximoMotor1AntiHorario); // Imprime a contagem máxima do motor 1 anti-horário
    serialDebug.print("Contagem maxima do motor 2 horario: ");
    serialDebug.println(contadorGiroMaximoMotor2Horario); // Imprime a contagem máxima do motor 2 horário
    serialDebug.print("Contagem maxima do motor 2 antihorario: ");
    serialDebug.println(contadorGiroMaximoMotor2AntiHorario); // Imprime a contagem máxima do motor 2 anti-horário
    serialDebug.print("Delta freio travado: ");
    serialDebug.println(DELTA_FREIO_TRAVADO);
    /*velocidadeMaximaMotor2(1); // Define a velocidade máxima do motor 2
    _delay_ms(2000); // Aguarda 2 segundos para medir a velocidade
    */
    /*
    motorSpeeds[0] = 25; // Inicializa a velocidade do motor 1
    motorSpeeds[1] = 25; // Inicializa a velocidade do motor 2
    if(motorSpeeds[0] >= 0) {
        Setpoint1 = map(motorSpeeds[0], 0, 100, 0, contadorGiroMaximoMotor1Horario); // Define a velocidade máxima do motor 1
    }else{
        Setpoint1 = map(motorSpeeds[0], 0, -100, 0, contadorGiroMaximoMotor1AntiHorario); // Define a velocidade máxima do motor 1
        //Setpoint1 *= -1; // Inverte a direção do motor 1
    }
    if(motorSpeeds[1] >= 0) {
        Setpoint2 = map(motorSpeeds[1], 0, 100, 0, contadorGiroMaximoMotor2Horario); // Define a velocidade máxima do motor 2
    }else{
        Setpoint2 = map(motorSpeeds[1], 0, -100, 0, contadorGiroMaximoMotor2AntiHorario); // Define a velocidade máxima do motor 2
        //Setpoint2 *= -1; // Inverte a direção do motor 2
    }
    Serial.print("Setpoint motor 1: ");
    Serial.println(Setpoint1); // Imprime o setpoint do motor 1
    Serial.print("Setpoint motor 2: ");
    Serial.println(Setpoint2); // Imprime o setpoint do motor 2
    */

    leds.inicializa();
    leds.setTodos(100,100,100);
    leds.atualiza();
    delay(25);
    leds.setTodos(0,0,0);
    leds.atualiza();
}

uint32_t tempoPassado = 0;
uint32_t contador = 0;
void loop(){
    //protocolo da mensagem: 
    //recebo sempre 10 bytes do host
    //primeiro byte de identificação
    buzzerServico(); // prepara a próxima nota do buzzer (não bloqueia)
    processaMensagem();

    //timeout para nao andar sozinho caso dê problema na comunicação
    if (motoresDesativados == false && (millis() - lastReceiveTime > TIMEOUT)) {
        // primeiro os motores: desliga as pontes H de uma vez (ver desativaTimers_0_1)
        desativaTimers_0_1();
        Setpoint1 = 0;
        Setpoint2 = 0;
        estadoMotores = 0; // Desativa os motores
        for (int i = 0; i < QUANTIDADE_SERVOS; i++) {
            servos[i].detach();
            servoActive[i] = false;
        }
        //sem comando os leds tbm ficam apagados
        leds.setTodos(0,0,0);
        leds.atualiza();
        if(porta4ModoLed){
            ledsPorta4.limpar();
            ledsPorta4.atualiza();
        }
        if(modoTimer2 == TIMER2_BUZZER){
            buzzerPara(); // não deixa uma melodia em repetição tocando sem comunicação
        }
        motoresDesativados = true;
        // estado limpo: o próximo programa não herda velocidade, giro por ângulo nem PID do que parou de falar
        for (int i = 0; i < 4; i++) {
            motorSpeeds[i] = 0;
        }
        comandoGirarPorAnguloMotor1 = false;
        comandoGirarPorAnguloMotor2 = false;
        myPID1.Clear();
        myPID2.Clear();
        contadorAbsoluto1 += leEZeraEncoder(&encoderCount1); // zera: antes esses pulsos eram contados de novo depois
        contadorHold1 = contadorAbsoluto1;
        contadorAbsoluto2 += leEZeraEncoder(&encoderCount2);
        contadorHold2 = contadorAbsoluto2;
        return;
    }
    if(motoresDesativados){
        return;
    }
    

    if(encoder1Ativo) {
        if(Setpoint1 != 0){
            // Update PID control
            Input1 = leEncoder(&encoderCount1);
            if(myPID1.Compute()){
                contadorAbsoluto1 += leEZeraEncoder(&encoderCount1);
                // serialDebug.print(Setpoint1);
                // serialDebug.print("M1 ");
                // serialDebug.print(" ");
                // serialDebug.print(Input1);
                // serialDebug.print(" ");
                // serialDebug.println(Output1);
                //setPWM(0, abs(Output1));
                //digitalWrite(motorDirPins[0], Output1 > 0 ? HIGH : LOW);
                if(Setpoint1 >= 0){
                    if(Output1 >= 0) {
                        setMotorPWMSpeed(0, abs(Output1));
                        if(modo4x4){
                            setMotorPWMSpeed(2, abs(Output1));
                        }
                        // serialDebug.print("pwm1: ");
                        // serialDebug.println(255 - abs(Output1)); // Imprime o valor do PWM do motor 1
                    } else if(Output1 < 0) {
                        //setPE2Low(); // Define PE2 como baixo
                        setMotorPWMSpeed(0, -1*abs(Output1));
                        if(modo4x4){
                            setMotorPWMSpeed(2, -1*abs(Output1));
                        }
                        // serialDebug.print("pwm1: ");
                        // serialDebug.println(abs(Output1)); // Imprime o valor do PWM do motor 1
                    }
                }else{
                    if(Output1 > 0) {
                        //setPE2High(); // Define PE2 como alto
                        setMotorPWMSpeed(0, -1*abs(Output1));
                        if(modo4x4){
                            setMotorPWMSpeed(2, -1*abs(Output1));
                        }
                        // serialDebug.print("pwm1: ");
                        // serialDebug.println(255 - abs(Output1)); // Imprime o valor do PWM do motor 1
                    } else if(Output1 <= 0) {
                        //setPE2Low(); // Define PE2 como baixo
                        setMotorPWMSpeed(0, abs(Output1));
                        if(modo4x4){
                            setMotorPWMSpeed(2, abs(Output1));
                        }
                        // serialDebug.print("pwm1: ");
                        // serialDebug.println(abs(Output1)); // Imprime o valor do PWM do motor 1
                    }
                }
                if(Setpoint1 != 0){
                    //altero o estado do motor 1
                    if(Setpoint1 > 0) {
                        if(Output1 > 0) {
                            estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000001; // Motor 1 horário
                        }else if(Output1 < 0) {
                            estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000010; // Motor 1 anti-horário
                        }
                    }else{
                        if(Output1 < 0) {
                            estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000001; // Motor 1 horário
                        }else if(Output1 > 0) {
                            estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000010; // Motor 1 anti-horário
                        }
                    }
                }
                //sempre pego o valor novo para quando o setpoint for 0 eu saber exatamente onde o motor parou e manter lá
                contadorHold1 = contadorAbsoluto1; // Atualiza o contador de hold do motor 1
            }
        }else{ //motor na velocidade zero
            myPID1.Clear();

            contadorAbsoluto1 += leEZeraEncoder(&encoderCount1); // acumula e reseta o contador do encoder 1
            if(modoFreioMotor1 == MODO_FREIO_BREAK) {
                //setPE2Low(); // Define PE2 como baixo
                setMotorPWMSpeed(0, 0); //desligo
                if(modo4x4){
                    setMotorPWMSpeed(2, 0); //desligo
                }
                estadoMotores &= 0b11111100; // Motor 1 desligado
            }else if(modoFreioMotor1 == MODO_FREIO_TRAVADO){
                int32_t erroGiro = contadorAbsoluto1 - contadorHold1; // Calcula o erro de giro
                int32_t potenciaCalculada1 = abs(KP_FREIO_TRAVADO * erroGiro); // em 32 bits: com erro grande a conta estourava os 16 bits
                if(potenciaCalculada1 > pwmMaximo) potenciaCalculada1 = pwmMaximo; // Limita a potência do motor 1 ao PWM máximo
                uint16_t potenciaMotor1 = potenciaCalculada1;
                if((erroGiro) < -DELTA_FREIO_TRAVADO) { 
                    //potenciaMotor1 = 255 - potenciaMotor1; // Inverte a potência do motor 1
                    setMotorPWMSpeed(0,potenciaMotor1);
                    if(modo4x4){
                        setMotorPWMSpeed(2,potenciaMotor1);
                    }
                    estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00000001; // Motor 1 horário
                }else if((erroGiro) > DELTA_FREIO_TRAVADO) { 
                    setMotorPWMSpeed(0, -1*potenciaMotor1); // Para o motor 1
                    if(modo4x4){
                        setMotorPWMSpeed(2, -1*potenciaMotor1); // Para o motor 1
                    }
                    estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00000010; // Motor 1 anti-horário
                }else{
                    setMotorPWMSpeed(0, 0); //desligo
                    if(modo4x4){
                        setMotorPWMSpeed(2, 0); //desligo
                    }
                    estadoMotores &= 0b11111100; // Motor 1 desligado
                }
                _delay_ms(1);  
            }
        }
    }

    if(encoder2Ativo){
        if(Setpoint2 != 0){
            // Update PID control
            Input2 = leEncoder(&encoderCount2);
            //uint32_t tempoAntes = millis();
            if(myPID2.Compute()){
                contadorAbsoluto2 += leEZeraEncoder(&encoderCount2);
                // serialDebug.print("M2 ");
                // serialDebug.print(Setpoint2);
                // serialDebug.print(" ");
                // serialDebug.print(Input2);
                // serialDebug.print(" ");
                // serialDebug.println(Output2);
                if(Setpoint2 >= 0){
                    if(Output2 < 0) {
                        setMotorPWMSpeed(1, -1*abs(Output2));
                        if(modo4x4){
                            setMotorPWMSpeed(3, -1*abs(Output2));
                        }
                        // serialDebug.print("pwm2: ");
                        // serialDebug.println(255 - abs(Output2)); // Imprime o valor do PWM do motor 2
                    } else if(Output2 >= 0) {
                        setMotorPWMSpeed(1, abs(Output2));
                        if(modo4x4){
                            setMotorPWMSpeed(3, abs(Output2));
                        }
                        // serialDebug.print("pwm2: ");
                        // serialDebug.println(abs(Output2)); // Imprime o valor do PWM do motor 2
                    }
                }else{
                    if(Output2 > 0) {
                        setMotorPWMSpeed(1, -1*abs(Output2));
                        if(modo4x4){
                            setMotorPWMSpeed(3, -1*abs(Output2));
                        }
                        // serialDebug.print("pwm2: ");
                        // serialDebug.println(255 - abs(Output2)); // Imprime o valor do PWM do motor 2
                    } else if(Output2 <= 0) {
                        setMotorPWMSpeed(1, abs(Output2));
                        if(modo4x4){
                            setMotorPWMSpeed(3, abs(Output2));
                        }
                        // serialDebug.print("pwm2: ");
                        // serialDebug.println(abs(Output2)); // Imprime o valor do PWM do motor 2
                    }
                }
                if(Setpoint2 != 0){
                    //altero o estado do motor 2
                    if(Setpoint2 > 0) {
                        if(Output2 > 0) {
                            estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000100; // Motor 2 horário
                        }else if(Output2 < 0) {
                            estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00001000; // Motor 2 anti-horário
                        }
                    }else{
                        if(Output2 < 0) {
                            estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00000100; // Motor 2 horário
                        }else if(Output2 > 0) {
                            estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                            estadoMotores |= 0b00001000; // Motor 2 anti-horário
                        }
                    }
                }
                contadorHold2 = contadorAbsoluto2; // Atualiza o contador de hold do motor 2
            }
        }else{
            myPID2.Clear();

            contadorAbsoluto2 += leEZeraEncoder(&encoderCount2); // acumula e reseta o contador do encoder 2
            if(modoFreioMotor2 == MODO_FREIO_BREAK) {
                setMotorPWMSpeed(1, 0); //desligo
                if(modo4x4){
                    setMotorPWMSpeed(3, 0); //desligo
                }
                estadoMotores &= 0b11110011; // Motor 2 desligado
            }
            else if(modoFreioMotor2 == MODO_FREIO_TRAVADO) {
                int32_t erroGiro = contadorAbsoluto2 - contadorHold2; // Calcula o erro de giro
                int32_t potenciaCalculada2 = abs(KP_FREIO_TRAVADO * erroGiro); // em 32 bits: com erro grande a conta estourava os 16 bits
                if(potenciaCalculada2 > pwmMaximo) potenciaCalculada2 = pwmMaximo; // Limita a potência do motor 2 ao PWM máximo
                uint16_t potenciaMotor2 = potenciaCalculada2;
                if(erroGiro < -DELTA_FREIO_TRAVADO) { 
                    //potenciaMotor2 = 255 - potenciaMotor2; // Inverte a potência do motor 2
                    setMotorPWMSpeed(1, potenciaMotor2); // Para o motor 2 
                    if(modo4x4){
                        setMotorPWMSpeed(3, potenciaMotor2); // Para o motor 4
                    }
                    estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00000100; // Motor 2 horário
                }else if(erroGiro > DELTA_FREIO_TRAVADO) { 
                    setMotorPWMSpeed(1, -1*potenciaMotor2); // Para o motor 2
                    if(modo4x4){
                        setMotorPWMSpeed(3, -1*potenciaMotor2); // Para o motor 4
                    }
                    estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00001000; // Motor 2 anti-horário
                }else{
                    setMotorPWMSpeed(1, 0); //desligo
                    if(modo4x4){
                        setMotorPWMSpeed(3, 0); //desligo
                    }
                    estadoMotores &= 0b11110011; // Motor 2 desligado
                }
            }
            _delay_ms(1);
        }
    }
    if(encoder1Ativo){
        //se chegar no angulo desejado eu devo parar:
        if(comandoGirarPorAnguloMotor1) {
            if(Setpoint1 > 0) {
                if(contadorAbsoluto1 >= contadorAbsolutoDesejadoMotor1) {
                    Setpoint1 = 0; // Para o motor 1
                    comandoGirarPorAnguloMotor1 = false; // Desativa o comando de girar por ângulo
                    contadorHold1 = contadorAbsoluto1; // Atualiza o contador de hold do motor 1
                }
            }else{
                if(contadorAbsoluto1 <= contadorAbsolutoDesejadoMotor1) {
                    Setpoint1 = 0; // Para o motor 1
                    comandoGirarPorAnguloMotor1 = false; // Desativa o comando de girar por ângulo
                    contadorHold1 = contadorAbsoluto1; // Atualiza o contador de hold do motor 1
                }
            }
        }
    }
    if(encoder2Ativo){
        if(comandoGirarPorAnguloMotor2) {
            if(Setpoint2 > 0) {
                if(contadorAbsoluto2 >= contadorAbsolutoDesejadoMotor2) {
                    Setpoint2 = 0; // Para o motor 2
                    comandoGirarPorAnguloMotor2 = false; // Desativa o comando de girar por ângulo
                    contadorHold2 = contadorAbsoluto2; // Atualiza o contador de hold do motor 2
                }
            }else{
                if(contadorAbsoluto2 <= contadorAbsolutoDesejadoMotor2) {
                    Setpoint2 = 0; // Para o motor 2
                    comandoGirarPorAnguloMotor2 = false; // Desativa o comando de girar por ângulo
                    contadorHold2 = contadorAbsoluto2; // Atualiza o contador de hold do motor 2
                }
            }
        }
    }
    //setMotorSpeed(1, Output2); // Set motor 2 speed using PID output
    //digitalWrite(motorDirPins[1], Output2 > 0 ? HIGH : LOW);
    
    /*Serial.println(encoderCount2);
    _delay_ms(1000);*/
}

void setMotorSpeed(int motor, int speed) {
    // serialDebug.print("Motor ");
    // serialDebug.println(motor);
    if(speed > 100) speed = 100;
    if(speed < -100) speed = -100;
    // mesma conta de antes (0 a 100 -> 0 a 255); quem mexe nos pinos é a setMotorPWMSpeed
    if(speed >= 0){
        setMotorPWMSpeed(motor, map(speed, 0, 100, 0, 255));
    }else{
        setMotorPWMSpeed(motor, -1 * (int)map(-speed, 0, 100, 0, 255));
    }
}

// pwm de -255 a 255. No L9110 o motor recebe potência quando o pino de PWM e o de direção estão diferentes:
//   sentido positivo: direção em HIGH e o pino de PWM em LOW durante a parte ligada (por isso 255 - pwm)
//   sentido negativo: direção em LOW e o pino de PWM em HIGH durante a parte ligada
//   parado: os dois pinos no mesmo nível, com a direção como estava (sem troca de direção não há tranco)
void setMotorPWMSpeed(int motor, int pwm){
    if(pwm > pwmMaximo) pwm = pwmMaximo;   // o limite vale para tudo: potência, PID, freio travado e calibração
    if(pwm < -pwmMaximo) pwm = -pwmMaximo;
    uint8_t direcaoAtual = getMotorPinValue(motor);
    if(pwm == 0){
        setPWM(motor, direcaoAtual == HIGH ? 255 : 0);
    }else if(pwm > 0){
        if(direcaoAtual == HIGH){
            setPWM(motor, 255 - pwm);
        }else{
            trocaDirecaoComPWM(motor, HIGH, 255 - pwm);
        }
    }else{
        if(direcaoAtual == LOW){
            setPWM(motor, -pwm);
        }else{
            trocaDirecaoComPWM(motor, LOW, -pwm);
        }
    }
}



void encoder1ISRIgual() {
    if (digitalRead(encoderPins[0]) == getPE0()) {
        encoderCount1++;
    } else {
        encoderCount1--;
    }
}

void encoder2ISRIgual() {
    if (digitalRead(encoderPins[1]) == getPE1()) {
        encoderCount2++;
    } else {
        encoderCount2--;
    }
}

void encoder1ISRDiferente() {
    if (digitalRead(encoderPins[0]) != getPE0()) {
        encoderCount1++;
    } else {
        encoderCount1--;
    }
}

void encoder2ISRDiferente() {
    if (digitalRead(encoderPins[1]) != getPE1()) {
        encoderCount2++;
    } else {
        encoderCount2--;
    }
}


#define QUANTIDADE_REPETICAO_CALIBRACAO 4


// Liga a interrupção do encoder com a rotina da polaridade atual do motor (0 ou 1)
void aplicaPolaridadeEncoder(uint8_t motor) {
    uint8_t sreg = SREG;
    cli(); // o attachInterrupt troca um ponteiro de 2 bytes que a interrupção usa
    if (motor == 0) {
        attachInterrupt(digitalPinToInterrupt(encoderPins[0]), encoderInvertido[0] ? encoder1ISRIgual : encoder1ISRDiferente, CHANGE);
    } else {
        attachInterrupt(digitalPinToInterrupt(encoderPins[1]), encoderInvertido[1] ? encoder2ISRIgual : encoder2ISRDiferente, CHANGE);
    }
    SREG = sreg;
}

bool valorCalibracaoValido(int32_t valor) {
    return valor >= CALIBRACAO_MINIMA || valor <= -CALIBRACAO_MINIMA;
}

// Lê a calibração da EEPROM e deixa pronta para uso: polaridade de cada encoder, valores máximos (horário
// positivo e anti-horário negativo, já com a contagem corrigida) e encoders ativos ou não.
// Usada ao ligar e no fim da calibração.
void carregaCalibracao() {
    int32_t horario[2], antiHorario[2];
    EEPROM.get(ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_HORARIO, horario[0]);
    EEPROM.get(ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_ANTIHORARIO, antiHorario[0]);
    EEPROM.get(ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_HORARIO, horario[1]);
    EEPROM.get(ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_ANTIHORARIO, antiHorario[1]);
    for (uint8_t i = 0; i < 2; i++) {
        if (valorCalibracaoValido(horario[i]) && valorCalibracaoValido(antiHorario[i])) {
            // com potência positiva a contagem veio negativa: encoder invertido em relação ao motor
            encoderInvertido[i] = (horario[i] < 0);
            horario[i] = labs(horario[i]);
            antiHorario[i] = -labs(antiHorario[i]);
        } else {
            // EEPROM vazia (0xFFFFFFFF = -1) ou zero: motor não calibrado
            encoderInvertido[i] = false;
            horario[i] = 0;
            antiHorario[i] = 0;
        }
        aplicaPolaridadeEncoder(i);
    }
    if (horario[0] != 0 && horario[1] != 0) {
        // os dois calibrados: o menor valor vale para os dois (mantém o sincronismo de velocidade)
        if (horario[0] < horario[1]) {
            horario[1] = horario[0];
        } else {
            horario[0] = horario[1];
        }
        if (antiHorario[0] > antiHorario[1]) {
            antiHorario[1] = antiHorario[0];
        } else {
            antiHorario[0] = antiHorario[1];
        }
    }
    contadorGiroMaximoMotor1Horario = horario[0];
    contadorGiroMaximoMotor1AntiHorario = antiHorario[0];
    contadorGiroMaximoMotor2Horario = horario[1];
    contadorGiroMaximoMotor2AntiHorario = antiHorario[1];
    if (contadorGiroMaximoMotor1Horario == 0 && contadorGiroMaximoMotor2Horario == 0) {
        encoder1Ativo = false; // nenhum calibrado: os motores andam por potência, sem PID
        encoder2Ativo = false;
    } else {
        encoder1Ativo = true;
        encoder2Ativo = true;
    }
    DELTA_FREIO_TRAVADO = contadorGiroMaximoMotor1Horario / 4;
}

// Último byte da resposta do OBTEM_CALIBRACAO_MOTORES (ver os bits junto do encoderInvertido)
uint8_t estadoCalibracao() {
    uint8_t estado = 0;
    if (contadorGiroMaximoMotor1Horario != 0) estado |= 0x01;
    if (encoderInvertido[0]) estado |= 0x02;
    estado |= resultadoCalibracao[0] << 2;
    if (contadorGiroMaximoMotor2Horario != 0) estado |= 0x10;
    if (encoderInvertido[1]) estado |= 0x20;
    estado |= resultadoCalibracao[1] << 6;
    return estado;
}

// Mede a velocidade máxima de um motor num sentido (potência 100 ou -100): contagens por período do PID, já
// com os 80%. O valor sai com o sinal que o encoder deu: é ele que mostra a polaridade.
int32_t medeGiroMaximo(uint8_t motor, int8_t potencia) {
    volatile int16_t *contador = (motor == 0) ? &encoderCount1 : &encoderCount2;
    setMotorSpeed(motor, potencia);
    _delay_ms(2000); // espera o motor chegar na velocidade máxima
    leEZeraEncoder(contador);
    int32_t contagem = 0;
    for (int i = 0; i < QUANTIDADE_REPETICAO_CALIBRACAO; i++) {
        _delay_ms(1000);
        contagem += leEZeraEncoder(contador); // soma a cada segundo: o contador da interrupção tem só 16 bits
        serialDebug.print("Contagem do motor ");
        serialDebug.print(motor + 1);
        serialDebug.print(": ");
        serialDebug.println(contagem);
    }
    setMotorSpeed(motor, 0);
    contagem /= QUANTIDADE_REPETICAO_CALIBRACAO; // média por segundo
    contagem /= FREQUENCIA_PID; // por período do PID
    contagem *= 80; // 80% do máximo
    contagem /= 100;
    return contagem;
}

// Calibra um motor: mede os dois sentidos, confere o resultado e grava na EEPROM (com o sinal medido).
void calibraMotor(uint8_t motor, int enderecoHorario, int enderecoAntiHorario) {
    // mede com a contagem direta do encoder, sem a inversão de uma calibração anterior
    encoderInvertido[motor] = false;
    aplicaPolaridadeEncoder(motor);

    int32_t horario = medeGiroMaximo(motor, 100);
    _delay_ms(2000); // espera parar
    int32_t antiHorario = medeGiroMaximo(motor, -100);

    if (!valorCalibracaoValido(horario) || !valorCalibracaoValido(antiHorario)) {
        resultadoCalibracao[motor] = CALIBRACAO_NAO_CONTOU; // fica valendo o que já estava na EEPROM
    } else if ((horario > 0) == (antiHorario > 0)) {
        resultadoCalibracao[motor] = CALIBRACAO_MESMO_SENTIDO; // idem
    } else {
        int32_t maior = labs(horario), menor = labs(antiHorario);
        if (menor > maior) {
            int32_t troca = maior;
            maior = menor;
            menor = troca;
        }
        resultadoCalibracao[motor] = (menor * 10 < maior * 7) ? CALIBRACAO_DESIGUAL : CALIBRACAO_OK;
        EEPROM.put(enderecoHorario, horario);
        EEPROM.put(enderecoAntiHorario, antiHorario);
    }
    serialDebug.print("Calibracao do motor ");
    serialDebug.print(motor + 1);
    serialDebug.print(": ");
    serialDebug.print(horario);
    serialDebug.print(" ");
    serialDebug.print(antiHorario);
    serialDebug.print(" resultado ");
    serialDebug.println(resultadoCalibracao[motor]);
}

void calibrarVelocidadeGiroMaximaMotores() {
    calibraMotor(0, ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_HORARIO, ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR1_ANTIHORARIO);
    _delay_ms(2000); // espera parar
    calibraMotor(1, ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_HORARIO, ENDERECO_EEPROM_GIRO_MAXIMO_MOTOR2_ANTIHORARIO);

    // a calibração vale na hora: polaridade, valores máximos e contadores zerados
    carregaCalibracao();
    leEZeraEncoder(&encoderCount1);
    leEZeraEncoder(&encoderCount2);
    contadorAbsoluto1 = 0;
    contadorAbsoluto2 = 0;
    contadorHold1 = 0;
    contadorHold2 = 0;
    myPID1.Clear();
    myPID2.Clear();
}

// PWM máximo dos motores: 1 a 255 (0 vale 255, sem limite). Não grava na EEPROM: quem grava é o comando.
void aplicaPwmMaximo(uint8_t valor) {
    pwmMaximo = (valor == 0) ? 255 : valor;
    myPID1.SetOutputLimits(-(double)pwmMaximo, (double)pwmMaximo);
    myPID2.SetOutputLimits(-(double)pwmMaximo, (double)pwmMaximo);
}

void salvaPIDnaEEPROM(float kp, float ki, float kd) {
    EEPROM.put(ENDERECO_EEPROM_PID, kp);
    EEPROM.put(ENDERECO_EEPROM_PID + sizeof(float), ki);
    EEPROM.put(ENDERECO_EEPROM_PID + 2 * sizeof(float), kd);
}

void carregaPIDdaEEPROM() {
    
    EEPROM.get(ENDERECO_EEPROM_PID, kp);
    EEPROM.get(ENDERECO_EEPROM_PID + sizeof(float), ki);
    EEPROM.get(ENDERECO_EEPROM_PID + 2 * sizeof(float), kd);
    if (!isnan(kp) && !isnan(ki) && !isnan(kd)) {
        myPID1.SetTunings(kp, ki, kd);
        myPID2.SetTunings(kp, ki, kd);
    }
    //imprime os valores carregados do PID
    serialDebug.print("PID carregado: ");
    serialDebug.print("Kp: ");
    serialDebug.print(kp);
    serialDebug.print(" Ki: ");
    serialDebug.print(ki);
    serialDebug.print(" Kd: ");
    serialDebug.println(kd);
}

void processaMensagem() {
    if (Serial.available() >= TAMANHO_MENSAGEM){
        digitalWrite(LED, HIGH);
        if(motoresDesativados){ //ativo os timers
            // com os timers parados o OCR é escrito direto: garante tudo desligado antes de religar o PWM
            for (int i = 0; i < 4; i++) {
                setMotorPinValue(i, LOW);
                setPWM(i, 0);
            }
            configureTimer0_244Hz();
            configureTimer1_244Hz();
            motoresDesativados = false;
            // Enquanto os motores estavam desativados o encoder continuou contando (robô carregado, roda girada
            // com a mão). Sem isto o freio travado tentava voltar para a posição em que o programa anterior parou.
            contadorAbsoluto1 += leEZeraEncoder(&encoderCount1);
            contadorHold1 = contadorAbsoluto1;
            contadorAbsoluto2 += leEZeraEncoder(&encoderCount2);
            contadorHold2 = contadorAbsoluto2;
            myPID1.Clear();
            myPID2.Clear();
        }
        if(Serial.peek() == ENVIA_SERVOS) { 
            Serial.read(); //descarto o byte de sincronia
            lastReceiveTime = millis();
            for (int i = 0; i < QUANTIDADE_SERVOS; i++) {
                int value = Serial.read();
                if (value <= 180) {
                    if (i == INDICE_SERVO_PORTA4) ativaPorta4ComoServo();
                    if (!servoActive[i]) {
                        servos[i].attach(servoPins[i]);
                        servoActive[i] = true;
                    }
                    servos[i].write(value);
                } else {
                    if (servoActive[i]) {
                        servos[i].detach();
                        servoActive[i] = false;
                    }
                }
            }
            while(Serial.available() != 0) {
                //leio e descarto
                Serial.read();
            }
            Serial.write(ENVIA_SERVOS); // Send back a response
            digitalWrite(LED, LOW);
        }
        else if(Serial.peek() == ENVIA_MOTORES || Serial.peek() == ENVIA_MOTORES_4X4) { //modo velocidade
            lastReceiveTime = millis();
            uint8_t tipoEnvio = Serial.read(); 
            if(tipoEnvio == ENVIA_MOTORES_4X4){
                modo4x4 = true;
            }else{
                modo4x4 = false;
            }
            bool velocidadeAntigaZeroMotor1 = false;
            bool velocidadeAntigaZeroMotor2 = false;
            if(motorSpeeds[0] == 0){
                velocidadeAntigaZeroMotor1 = true;
            }
            if(motorSpeeds[1] == 0){
                velocidadeAntigaZeroMotor2 = true;
            }
            motorSpeeds[0] = Serial.read(); // Convert to range -100 to 100;
            motorSpeeds[1] = Serial.read(); // Convert to range -100 to 100;
            // serialDebug.println("###Lido da serial###");
            //caso tenha encoder, eu preciso ativar novamente eles
            if(contadorGiroMaximoMotor1Horario == 0 && contadorGiroMaximoMotor2Horario == 0) {
                encoder1Ativo = false; // Desativa o encoder 1
                encoder2Ativo = false; // Desativa o encoder 2
            }else{
                encoder1Ativo = true; // Ativa o encoder 1
                encoder2Ativo = true; // Ativa o encoder 2
            }

            if(motorSpeeds[0] >= 0) {
                Setpoint1 = map(motorSpeeds[0], 0, 100, 0, contadorGiroMaximoMotor1Horario); // Define a velocidade máxima do motor 1
            }else{
                Setpoint1 = map(motorSpeeds[0], 0, -100, 0, contadorGiroMaximoMotor1AntiHorario); // Define a velocidade máxima do motor 1
                //Setpoint1 *= -1; // Inverte a direção do motor 1
            }
            if(motorSpeeds[1] >= 0) {
                Setpoint2 = map(motorSpeeds[1], 0, 100, 0, contadorGiroMaximoMotor2Horario); // Define a velocidade máxima do motor 2
            }else{
                Setpoint2 = map(motorSpeeds[1], 0, -100, 0, contadorGiroMaximoMotor2AntiHorario); // Define a velocidade máxima do motor 2
                //Setpoint2 *= -1; // Inverte a direção do motor 2
            }

            //caso a velocidade seja zero, eu já atualizo o contador do encoder aqui, pois o pid pode nao ser executado (e lá é atualizado o encoder)
            //só atualizo a posiçao do encoder pra travar no primeiro pedido de velocidade zero
            //essa parte precisa ser feita sempre, e antes de guardar a posição do hold: assim ele trava onde o motor
            //está agora, e não onde estava na última conta do PID (até 25 ms atrás, o que puxava o motor de volta)
            if(motorSpeeds[0] == 0){
                contadorAbsoluto1 += leEZeraEncoder(&encoderCount1); // Atualiza o contador absoluto e reseta o encoder 1
            }
            if(motorSpeeds[0] == 0 && !velocidadeAntigaZeroMotor1){
                contadorHold1 = contadorAbsoluto1; // Atualiza o contador de hold do motor 1
            }
            if(motorSpeeds[1] == 0){
                contadorAbsoluto2 += leEZeraEncoder(&encoderCount2); // Atualiza o contador absoluto e reseta o encoder 2
            }
            if(motorSpeeds[1] == 0 && !velocidadeAntigaZeroMotor2){
                contadorHold2 = contadorAbsoluto2; // Atualiza o contador de hold do motor 2
            }
            
            if(!encoder1Ativo){
                setMotorSpeed(0, motorSpeeds[0]);
            }
            if(!encoder2Ativo){
                setMotorSpeed(1, motorSpeeds[1]);
            }
            for (int i = 2; i < 4; i++) {
                motorSpeeds[i] = Serial.read(); // Convert to range -100 to 100
            }
            if(modo4x4) { // se for, troco o que li pelo valor de 0 e 1
                motorSpeeds[2] = motorSpeeds[0];
                motorSpeeds[3] = motorSpeeds[1];
            }
            setMotorSpeed(2, motorSpeeds[2]);
            setMotorSpeed(3, motorSpeeds[3]);
            //imprimo os valores e motorSpeeds
            // serialDebug.print("Motor 1: ");
            // serialDebug.print(motorSpeeds[0]); // Imprime a velocidade do motor 1
            // serialDebug.print(" ");
            // serialDebug.print("Motor 2: ");
            // serialDebug.print(motorSpeeds[1]); // Imprime a velocidade do motor 2
            // serialDebug.println(" ");

            giroComandoMotor1 = Serial.read() << 8 | Serial.read(); // Lê os dois bytes do motor 1
            giroComandoMotor2 = Serial.read() << 8 | Serial.read(); // Lê os dois bytes do motor 2
            /*serialDebug.print(giroComandoMotor1); // Imprime o valor do motor 1
            serialDebug.print(" ");
            serialDebug.println(giroComandoMotor2); // Imprime o valor do motor 2
            */
            int8_t modoFreioAntigo = modoFreioMotor1;
            // Lê o modo de freio (qualquer valor diferente de travado vale como break)
            modoFreioMotor1 = (Serial.read() == MODO_FREIO_TRAVADO) ? MODO_FREIO_TRAVADO : MODO_FREIO_BREAK;
            modoFreioMotor2 = modoFreioMotor1; // os dois motores usam o mesmo modo de freio
            if(modoFreioMotor1 != modoFreioAntigo){
                // O modo de freio mudou com o motor parado: trava onde ele está agora. Antes, parar em break e
                // depois ligar o travado fazia o motor voltar para onde tinha recebido o comando de parar.
                if(motorSpeeds[0] == 0){
                    contadorHold1 = contadorAbsoluto1;
                }
                if(motorSpeeds[1] == 0){
                    contadorHold2 = contadorAbsoluto2;
                }
            }
            if(giroComandoMotor1 != 0){
                if(Setpoint1 >= 0){
                    contadorAbsolutoDesejadoMotor1 = contadorAbsoluto1 + giroComandoMotor1 + leEncoder(&encoderCount1); // Atualiza o contador absoluto do motor 1
                }else{
                    contadorAbsolutoDesejadoMotor1 = contadorAbsoluto1 - giroComandoMotor1 + leEncoder(&encoderCount1); // Atualiza o contador absoluto do motor 1
                }
                comandoGirarPorAnguloMotor1 = true; // Ativa o comando de girar por ângulo
            }
            if(giroComandoMotor2 != 0){
                if(Setpoint2 >= 0){
                    contadorAbsolutoDesejadoMotor2 = contadorAbsoluto2 + giroComandoMotor2 + leEncoder(&encoderCount2); // Atualiza o contador absoluto do motor 2
                }else{
                    contadorAbsolutoDesejadoMotor2 = contadorAbsoluto2 - giroComandoMotor2 + leEncoder(&encoderCount2); // Atualiza o contador absoluto do motor 2
                }
                comandoGirarPorAnguloMotor2 = true; // Ativa o comando de girar por ângulo
            }

            //toda vez que tiver uma velocidade zero, eu desativo a função de girar até chegar em um angulo
            if(motorSpeeds[0] == 0){
                comandoGirarPorAnguloMotor1 = false; // Desativa o comando de girar por ângulo
            }
            if(motorSpeeds[1] == 0){
                comandoGirarPorAnguloMotor2 = false; // Desativa o comando de girar por ângulo
            }

            //leio e descarto
            while(Serial.available() != 0) {
                Serial.read();
            }

            //já altero o valor do estado do motores assim que ele recebe mensagem com velocidade nova, para nao ter delay de resposta
            if(motorSpeeds[0] > 0) {
                estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                estadoMotores |= 0b00000001; // Motor 1 horário
            }else if(motorSpeeds[0] < 0) {
                    estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00000010; // Motor 1 anti-horário
            }else{
                estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
            }
            if(motorSpeeds[1] > 0) {
                estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                estadoMotores |= 0b00000100; // Motor 2 horário
            }else if(motorSpeeds[1] < 0) {
                    estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00001000; // Motor 2 anti-horário
            }else{
                estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
            }

            Serial.write(ENVIA_MOTORES); // Send back a response
            //envio de volta os valores dos motores 1 e 2
            Serial.write((contadorAbsoluto1 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write(contadorAbsoluto1 & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write((contadorAbsoluto2 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(contadorAbsoluto2 & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(estadoMotores);
            // serialDebug.println("\n");
            
            // serialDebug.print(" M1: ");
            // serialDebug.print(motorSpeeds[0]); // Imprime a velocidade do motor 1
            // serialDebug.print(" M2: ");
            // serialDebug.print(motorSpeeds[1]); // Imprime a velocidade do motor 2
            // serialDebug.print(" gC1: ");
            // serialDebug.print(giroComandoMotor1); // Imprime o valor do motor 1
            // serialDebug.print(" gC2: ");
            // serialDebug.println(giroComandoMotor2); // Imprime o valor do motor 2
            //Serial.write((abs(Output1)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            //Serial.write((abs(Output2)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            
            digitalWrite(LED, LOW);
        }else if(Serial.peek() == ENVIA_MOTORES_POTENCIA || Serial.peek() == ENVIA_MOTORES_4X4_POTENCIA) { //funcao para nao usar encoder
            lastReceiveTime = millis();
            uint8_t tipoEnvio = Serial.read(); 
            if(tipoEnvio == ENVIA_MOTORES_4X4_POTENCIA){
                modo4x4 = true;
            }else{
                modo4x4 = false;
            }
            motorSpeeds[0] = Serial.read(); // Convert to range -100 to 100;
            motorSpeeds[1] = Serial.read(); // Convert to range -100 to 100;
            //no modo potencia eu desativo os encoders, para nao usar o pid, MAS, continuo contando os encoders
            if(motorSpeeds[0] == 0) {
                encoder1Ativo = true;
                Setpoint1 = 0;
            }else{
                encoder1Ativo = false;
            }
        
            if(motorSpeeds[1] == 0) {
                encoder2Ativo = true;
                Setpoint2 = 0;
            }else{
                encoder2Ativo = false;
            }

            setMotorSpeed(0, motorSpeeds[0]);
            setMotorSpeed(1, motorSpeeds[1]);
            for (int i = 2; i < 4; i++) {
                motorSpeeds[i] = Serial.read(); // Convert to range -100 to 100
            }
            if(modo4x4) { // se for, troco o que li pelo valor de 0 e 1
                motorSpeeds[2] = motorSpeeds[0];
                motorSpeeds[3] = motorSpeeds[1];
            }
            setMotorSpeed(2, motorSpeeds[2]);
            setMotorSpeed(3, motorSpeeds[3]);
            //serialDebug.print(motorSpeeds[2]);
            //serialDebug.print(" ");
            //serialDebug.println(motorSpeeds[3]);
            //ignoro a função de girar por um angulo definido
            giroComandoMotor1 = Serial.read() << 8 | Serial.read(); // Lê os dois bytes do motor 1
            giroComandoMotor2 = Serial.read() << 8 | Serial.read(); // Lê os dois bytes do motor 2
            giroComandoMotor1 = giroComandoMotor2 = 0; // Desativa o comando de girar por ângulo

            // Lê o modo de freio (qualquer valor diferente de travado vale como break)
            modoFreioMotor1 = (Serial.read() == MODO_FREIO_TRAVADO) ? MODO_FREIO_TRAVADO : MODO_FREIO_BREAK;
            modoFreioMotor2 = modoFreioMotor1; // os dois motores usam o mesmo modo de freio

            comandoGirarPorAnguloMotor1 = false; // Desativa o comando de girar por ângulo
            comandoGirarPorAnguloMotor2 = false; // Desativa o comando de girar por ângulo

            contadorAbsoluto1 += leEZeraEncoder(&encoderCount1); // acumula e reseta o contador do encoder 1
            contadorAbsoluto2 += leEZeraEncoder(&encoderCount2); // acumula e reseta o contador do encoder 2

            //coloco o contador absoluto desejado igual ao contador absoluto atual
            contadorAbsolutoDesejadoMotor1 = contadorAbsoluto1; 
            contadorAbsolutoDesejadoMotor2 = contadorAbsoluto2;
            contadorHold1 = contadorAbsoluto1; // Atualiza o contador de hold do motor 1
            contadorHold2 = contadorAbsoluto2; // Atualiza o contador de hold do motor 2
            //já altero o valor do estado do motores assim que ele recebe mensagem com velocidade nova, para nao ter delay de resposta
            if(motorSpeeds[0] > 0) {
                estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                estadoMotores |= 0b00000001; // Motor 1 horário
            }else if(motorSpeeds[0] < 0) {
                    estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00000010; // Motor 1 anti-horário
            }else{
                estadoMotores &= 0b11111100; // Limpo os dados antes de alterar
            }
            if(motorSpeeds[1] > 0) {
                estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                estadoMotores |= 0b00000100; // Motor 2 horário
            }else if(motorSpeeds[1] < 0) {
                    estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
                    estadoMotores |= 0b00001000; // Motor 2 anti-horário
            }else{
                estadoMotores &= 0b11110011; // Limpo os dados antes de alterar
            }
            
            //leio e descarto
            while(Serial.available() != 0) {
                Serial.read();
            }

            Serial.write(ENVIA_MOTORES); // envio a resposta ENVIA_MOTORES mesmo, nao tem problema
            
            //envio de volta os valores dos motores 1 e 2
            Serial.write((contadorAbsoluto1 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write(contadorAbsoluto1 & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write((contadorAbsoluto2 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(contadorAbsoluto2 & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(estadoMotores);
            
            
            // serialDebug.print(" M1: ");
            // serialDebug.print(motorSpeeds[0]); // Imprime a velocidade do motor 1
            // serialDebug.print(" M2: ");
            // serialDebug.print(motorSpeeds[1]); // Imprime a velocidade do motor 2
            // serialDebug.print(" gC1: ");
            // serialDebug.print(giroComandoMotor1); // Imprime o valor do motor 1
            // serialDebug.print(" gC2: ");
            // serialDebug.println(giroComandoMotor2); // Imprime o valor do motor 2
            //Serial.write((abs(Output1)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            //Serial.write((abs(Output2)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            digitalWrite(LED, LOW);
        }else if(Serial.peek() == ATUALIZA_MOTORES) {
            lastReceiveTime = millis();
            Serial.read(); //descarto o byte de sincronia
            
            //leio e descarto todos os bytes que sobraram
            while(Serial.available() != 0) {
                Serial.read();
            }

            Serial.write(ATUALIZA_MOTORES); // Send back a response
            //envio de volta os valores dos motores 1 e 2
            Serial.write((contadorAbsoluto1 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 1
            Serial.write((contadorAbsoluto1 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write(contadorAbsoluto1 & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write((contadorAbsoluto2 >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 16) & 0xFF); // Envia o byte do meio do contador do motor 2
            Serial.write((contadorAbsoluto2 >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(contadorAbsoluto2 & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(estadoMotores);
            //serialDebug.println(estadoMotores, BIN); // Imprime o estado dos motores em binário
            //Serial.write((abs(Output1)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            //Serial.write((abs(Output2)) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            digitalWrite(LED, LOW);
        }else if (Serial.peek() == ENVIA_PID) {
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            // Espera receber 6 inteiros multiplicados por 100 (3 para cada PID: kp, ki, kd)
            uint16_t temp = (Serial.read() << 8) | (Serial.read());
            double kp = temp / 100.0; // Converte para double
            temp = (Serial.read() << 8) | (Serial.read());
            double ki = temp / 100.0; // Converte para double
            temp= (Serial.read() << 8) | (Serial.read());
            double kd = temp / 100.0; // Converte para double

            myPID1.SetTunings(kp, ki, kd);
            myPID2.SetTunings(kp, ki, kd);
            salvaPIDnaEEPROM(kp,ki,kd);

            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            Serial.write(ENVIA_PID); // Confirmação
            // serialDebug.print("PID atualizado: ");
            // serialDebug.print("kp: ");
            // serialDebug.println(kp);
            // serialDebug.print("ki: ");
            // serialDebug.println(ki);
            // serialDebug.print("kd: ");
            // serialDebug.println(kd);
            digitalWrite(LED, LOW);
        }else if (Serial.peek() == LED_RGB_ALL){
            lastReceiveTime = millis();
            Serial.read();  // descarta o byte de sincronia
            uint8_t r = Serial.read(); // lê o valor de vermelho
            uint8_t g = Serial.read(); // lê o valor de verde
            uint8_t b = Serial.read(); // lê o valor de azul
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(LED_RGB_ALL); // Confirmação
            leds.setTodos(r,g,b);
            leds.atualiza();
        }else if (Serial.peek() == LED_RGB_ONE){
            lastReceiveTime = millis();
            Serial.read();  // descarta o byte de sincronia
            uint8_t r = Serial.read(); // lê o valor de vermelho
            uint8_t g = Serial.read(); // lê o valor de verde
            uint8_t b = Serial.read(); // lê o valor de azul
            uint8_t index = Serial.read(); // lê o índice do LED
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(LED_RGB_ONE); // Confirmação
            leds.setLED(index, r, g, b);
            leds.atualiza();
        }else if (Serial.peek() == LED_RGB_ALL_PORTA4){
            lastReceiveTime = millis();
            Serial.read();  // descarta o byte de sincronia
            uint8_t r = Serial.read(); // lê o valor de vermelho
            uint8_t g = Serial.read(); // lê o valor de verde
            uint8_t b = Serial.read(); // lê o valor de azul
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(LED_RGB_ALL_PORTA4); // Confirmação
            ativaPorta4ComoLed();
            ledsPorta4.setTodos(r,g,b);
            ledsPorta4.atualiza();
        }else if (Serial.peek() == LED_RGB_ONE_PORTA4){
            lastReceiveTime = millis();
            Serial.read();  // descarta o byte de sincronia
            uint8_t r = Serial.read(); // lê o valor de vermelho
            uint8_t g = Serial.read(); // lê o valor de verde
            uint8_t b = Serial.read(); // lê o valor de azul
            uint8_t index = Serial.read(); // lê o índice do LED
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(LED_RGB_ONE_PORTA4); // Confirmação
            ativaPorta4ComoLed();
            ledsPorta4.setLED(index, r, g, b);
            ledsPorta4.atualiza();
        }else if(Serial.peek() == OBTEM_CALIBRACAO_MOTORES){
            lastReceiveTime = millis();
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(OBTEM_CALIBRACAO_MOTORES); // Send back a response
            //envio de volta os valores da calibraçãodos motores 1 e 2
            Serial.write((contadorGiroMaximoMotor1Horario >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 1
            Serial.write((contadorGiroMaximoMotor1Horario >> 16) & 0xFF); // Envia o byte do meio do contador do motor 1
            Serial.write((contadorGiroMaximoMotor1Horario >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write(contadorGiroMaximoMotor1Horario & 0xFF); // Envia o byte menos significativo do contador do motor 1
            Serial.write((contadorGiroMaximoMotor2Horario >> 24) & 0xFF); // Envia o byte mais significativo do contador do motor 2
            Serial.write((contadorGiroMaximoMotor2Horario >> 16) & 0xFF); // Envia o byte do meio do contador do motor 2
            Serial.write((contadorGiroMaximoMotor2Horario >> 8) & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(contadorGiroMaximoMotor2Horario & 0xFF); // Envia o byte menos significativo do contador do motor 2
            Serial.write(estadoCalibracao()); // calibrado, encoder invertido e resultado da última calibração
        }else if(Serial.peek() == CALIBRA_MOTORES){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            //a calibração é feita toda vez que recebe esse comando, entao aqui eu so reseto os contadores e deixo o loop cuidar do resto
            contadorGiroMaximoMotor1Horario = 0;
            contadorGiroMaximoMotor1AntiHorario = 0;
            contadorGiroMaximoMotor2Horario = 0;
            contadorGiroMaximoMotor2AntiHorario = 0;
             // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            Serial.write(CALIBRA_MOTORES); // Confirmação
            calibrarVelocidadeGiroMaximaMotores();
        }else if(Serial.peek() == ATIVA_VENTOINHA){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            uint8_t pwmVentoinha = Serial.read(); // lê o valor do PWM da ventoinha (0-255)
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            if(modoTimer2 == TIMER2_LIVRE){
                reservaTimer2(TIMER2_VENTOINHA);
                configuraTimer2PWMVentoinha();
            }
            if(modoTimer2 == TIMER2_VENTOINHA){ // ignora se o Timer2 já é do buzzer
                setVentoinhaPWM(pwmVentoinha);
            }

            Serial.write(ATIVA_VENTOINHA); // Confirmação
            digitalWrite(LED, LOW);
        }else if(Serial.peek() == TOCA_BUZZER){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            uint16_t frequencia = Serial.read() << 8;  // Hz
            frequencia |= Serial.read();
            uint16_t duracao = Serial.read() << 8;     // ms (0 para o som)
            duracao |= Serial.read();
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            uint8_t status = BUZZER_RECUSADO;
            if(frequencia == 0 || duracao == 0){ // parar não reserva o Timer2
                if(modoTimer2 == TIMER2_BUZZER) buzzerPara();
                status = BUZZER_OK;
            }else if(reservaBuzzer()){ // ignora se o Timer2 já é da ventoinha
                buzzerTom(frequencia, duracao);
                status = BUZZER_OK;
            }
            respondeBuzzer(TOCA_BUZZER, status);
        }else if(Serial.peek() == TOCA_SOM){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            uint8_t numeroSom = Serial.read();  // 1 a QUANTIDADE_SONS_BUZZER (0 para o som)
            uint8_t repeticoes = Serial.read(); // repetições depois da primeira (255 = até mandar parar)
            uint8_t velocidade = Serial.read(); // % do andamento original (0 = 100%)
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            uint8_t status = BUZZER_RECUSADO;
            if(numeroSom > QUANTIDADE_SONS_BUZZER){
                status = BUZZER_SOM_INVALIDO;
            }else if(numeroSom == 0){ // parar não reserva o Timer2
                if(modoTimer2 == TIMER2_BUZZER) buzzerPara();
                status = BUZZER_OK;
            }else if(reservaBuzzer()){
                buzzerTocaSom(numeroSom, repeticoes, velocidade);
                status = BUZZER_OK;
            }
            respondeBuzzer(TOCA_SOM, status);
        }else if(Serial.peek() == CONSULTA_BUZZER){
            lastReceiveTime = millis();
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();
            respondeBuzzer(CONSULTA_BUZZER, buzzerTocando() ? 1 : 0);
        }else if(Serial.peek() == CONFIGURA_BUZZER){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            uint8_t nivel = Serial.read(); // 0 = buzzer liga em LOW, 1 = liga em HIGH, outro valor = só consulta
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            if(nivel == 0 || nivel == 1){
                EEPROM.update(ENDERECO_EEPROM_BUZZER_NIVEL, nivel == 1 ? 1 : 0); // só grava se mudou
                buzzerConfiguraNivel(nivel == 1, modoTimer2 == TIMER2_BUZZER);
            }
            respondeBuzzer(CONFIGURA_BUZZER, buzzerAtivoEmHigh ? 1 : 0);
        }else if(Serial.peek() == CONFIGURA_PWM_MAXIMO){
            lastReceiveTime = millis();
            Serial.read(); // descarta o byte de sincronia
            uint8_t valor = Serial.read(); // 1 a 255 = novo PWM máximo; 0 = só consulta
            // Limpa o buffer
            while (Serial.available() != 0) Serial.read();

            if(valor != 0){
                EEPROM.update(ENDERECO_EEPROM_PWM_MAXIMO, valor); // só grava se mudou
                aplicaPwmMaximo(valor);
            }
            Serial.write(CONFIGURA_PWM_MAXIMO);
            Serial.write(pwmMaximo);
            Serial.write((uint8_t)0);
        }else{
            //while(Serial.available() != 0){
            //leio e descarto (uma apenas)
            Serial.read();
        }
        digitalWrite(LED, LOW);
    }
}