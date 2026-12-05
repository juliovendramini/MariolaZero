/*
  Servo - biblioteca de servos, adaptada da biblioteca Servo do Arduino.
  Copyright (c) 2009 Michael Margolis. All right reserved.
  Modificada em 2026 por Julio Vendramini para o mariolaZeroFirmware: só o ATmega328PB, pelo Timer3
  (16 bits, 0,5 us por passo), servoEsperaJanelaLivre() e detach() que espera o pulso terminar.

  This library is free software; you can redistribute it and/or
  modify it under the terms of the GNU Lesser General Public
  License as published by the Free Software Foundation; either
  version 2.1 of the License, or (at your option) any later version.

  This library is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
  Lesser General Public License for more details.

  You should have received a copy of the GNU Lesser General Public
  License along with this library (arquivo LICENCA-LGPL-2.1.txt desta pasta).
*/

#include <avr/interrupt.h>
#include <Arduino.h>

#include "Servo.h"


static volatile servo_t servos[MAX_SERVOS];                          // static array of servo structures
#define SERVO(_Canal)  (servos[_Canal])                    // acesso direto por canal

uint8_t ServoCount = 0;                                     // the total number of attached servos
// convenience macros - Timer3 apenas

#define SERVO_MIN this->min   // minimum value in ticks for this servo
#define SERVO_MAX this->max  // maximum value in ticks for this servo

/************ static functions common to all instances ***********************/
//O ciclo é de 20 ms no timer3 (16 bits, 1 tick = 0,5 us), em duas partes:
//MODO_SERVO_ATIVO (~2,5 ms no máximo): todos os pulsos começam juntos no início do ciclo e cada um é baixado na
//comparação seguinte. Não é recomendável desativar interrupções em nenhum lugar do código nessa parte.
//MODO_SERVO_FINALIZADO: esperando o fim dos 20 ms para começar outro ciclo.
//Com 16 bits o ciclo inteiro cabe no contador (vai até ~32 ms), então não precisa mais trocar o prescaler.
static inline void handle_interrupts()
{
  uint8_t Canal;
  if(modoCicloServo == MODO_SERVO_FINALIZADO){//o ciclo acabou, vou começar um novo
    TCNT3 = 0;
    uint16_t menorPulso = 0xFFFF;
    //para todos os canais: coloco os servos como ativos
    for(Canal = 0; Canal < ServoCount; Canal++){
      if(SERVO(Canal).Pin.isActive == true){ // check if activated
        *SERVO(Canal).portOut |= SERVO(Canal).pinMask; // pulse this Canal HIGH - direct register access
        SERVO(Canal).estadoPino = 1;
        if(menorPulso > SERVO(Canal).ticks){
          menorPulso = SERVO(Canal).ticks;
        }
      }
    }
    if(menorPulso == 0xFFFF){ // nenhum servo ativo: só espero o próximo ciclo
      OCR3A = SERVO_PERIODO_TICKS;
      return;
    }
    modoCicloServo = MODO_SERVO_ATIVO ;//modoCicloServo ativado
    OCR3A = menorPulso;
    return;
  }
  //MODO_SERVO_ATIVO: baixo os pulsos que já deram o tempo e programo a comparação do próximo.
  //Se o próximo estiver a poucos ticks (ou já passou por atraso da interrupção), trato aqui mesmo:
  //a comparação só aconteceria depois de o contador dar a volta.
  uint16_t proximo;
  do {
    uint16_t agora = TCNT3;
    proximo = 0xFFFF;
    for(Canal = 0; Canal < ServoCount; Canal++){
      if(SERVO(Canal).Pin.isActive == true && SERVO(Canal).estadoPino == 1){ // check if activated
        if(agora >= SERVO(Canal).ticks){
          *SERVO(Canal).portOut &= ~SERVO(Canal).pinMask; // pulse this Canal LOW - direct register access
          SERVO(Canal).estadoPino = 0;
        }else if(proximo > SERVO(Canal).ticks){//ainda está ativo
          proximo = SERVO(Canal).ticks;
        }
      }
    }
  } while(proximo != 0xFFFF && proximo <= TCNT3 + 8);
  if(proximo == 0xFFFF){//todos os pulsos terminaram
    modoCicloServo = MODO_SERVO_FINALIZADO; //mudo para o modoCicloServo de espera do próximo ciclo (longo)
    OCR3A = SERVO_PERIODO_TICKS;
    return;
  }
  OCR3A = proximo; //o pulso já tem o valor todos desde zero
}

ISR(TIMER3_COMPA_vect)
{
  handle_interrupts();
}

static void initISR()
{
  modoCicloServo = MODO_SERVO_FINALIZADO;
  TCCR3A = 0;             // normal counting mode, OC3A/OC3B desconectados (os pinos são controlados pela ISR)
  TCCR3B = _BV(CS31);     // prescaler 8: 1 tick = 0,5 us a 16 MHz
  TCNT3 = 0;              // clear the timer count
  OCR3A = SERVO_US_PARA_TICKS(100); // o primeiro ciclo começa logo
  TIFR3 = _BV(OCF3A);     // clear any pending interrupts
  TIMSK3 = _BV(OCIE3A);   // enable the output compare interrupt
}

static void finISR()
{
  TIMSK3 &= ~_BV(OCIE3A);  // disable timer3 output compare A interrupt
  TCCR3B = 0;              // para o timer3
}

static boolean isTimerActive()
{
  // returns true if any servo is active
  for(uint8_t Canal=0; Canal < SERVOS_PER_TIMER; Canal++) {
    if(SERVO(Canal).Pin.isActive == true)
      return true;
  }
  return false;
}

/****************** end of static functions ******************************/

// Na parte MODO_SERVO_FINALIZADO o OCR3A é o começo do próximo ciclo: a folga é OCR3A - TCNT3.
// A margem cobre o atraso desta verificação até o cli() de quem chamou.
void servoEsperaJanelaLivre(uint16_t duracaoUs)
{
  int32_t precisa = (int32_t)SERVO_US_PARA_TICKS(duracaoUs) + SERVO_US_PARA_TICKS(30);
  for(uint16_t espera = 0; espera < 2500; espera++){ // 2500 x 10 us = 25 ms: mais que um ciclo inteiro
    uint8_t oldSREG = SREG;
    cli();
    bool livre = !(TIMSK3 & _BV(OCIE3A)) ||           // nenhum servo ativo
                 (modoCicloServo == MODO_SERVO_FINALIZADO && (int32_t)OCR3A - (int32_t)TCNT3 > precisa);
    SREG = oldSREG;
    if(livre) return;
    delayMicroseconds(10);
  }
}

Servo::Servo()
{
  if( ServoCount < MAX_SERVOS) {
    this->servoIndex = ServoCount++;                    // assign a servo index to this instance
    servos[this->servoIndex].ticks = SERVO_US_PARA_TICKS(DEFAULT_PULSE_WIDTH);
  }
  else {
    this->servoIndex = INVALID_SERVO ;  // too many servos
  }
}

uint8_t Servo::attach(uint8_t pin)
{
  return this->attach(pin, MIN_PULSE_WIDTH, MAX_PULSE_WIDTH);
}

uint8_t Servo::attach(uint8_t pin, int min, int max)
{
  if(this->servoIndex < MAX_SERVOS ) {
    pinMode( pin, OUTPUT) ;                                   // set servo pin to output
    servos[this->servoIndex].Pin.nbr = pin;
    
    // Cache register pointers for fast ISR access (read once, use many times)
    uint8_t port = digitalPinToPort(pin);
    servos[this->servoIndex].portOut = portOutputRegister(port);
    servos[this->servoIndex].pinMask = digitalPinToBitMask(pin);
    
    this->min  = SERVO_US_PARA_TICKS(min); //resolution of min/max is 0,5 us
    this->max  = SERVO_US_PARA_TICKS(max);
    // initialize Timer3 if it has not already been initialized
    if(isTimerActive() == false)
      initISR();
    servos[this->servoIndex].Pin.isActive = true;  // this must be set after the check for isTimerActive
  }
  return this->servoIndex ;
}

void Servo::detach()
{
  // A interrupção só baixa o pino de servo ativo. Desligando no meio do pulso o pino ficava em HIGH, e o
  // primeiro pulso depois do próximo attach() saía com a largura errada (o servo dava um tranco).
  // Por isso espera o pulso em andamento terminar (no máximo ~2,5 ms) antes de desativar.
  if(this->servoIndex >= MAX_SERVOS) return;
  uint8_t oldSREG = SREG;
  for(uint16_t espera = 0; ; espera++){
    cli();
    if(servos[this->servoIndex].Pin.isActive == false || servos[this->servoIndex].estadoPino == 0){
      break; // fora do pulso (sai com as interrupções desligadas, para a interrupção não começar outro)
    }
    if(espera >= 400){ // 400 x 10 us = 4 ms: o pulso não terminou (não deveria acontecer), baixa o pino na mão
      *servos[this->servoIndex].portOut &= ~servos[this->servoIndex].pinMask;
      servos[this->servoIndex].estadoPino = 0;
      break;
    }
    SREG = oldSREG;
    delayMicroseconds(10);
  }
  servos[this->servoIndex].Pin.isActive = false;
  SREG = oldSREG;
  if(isTimerActive() == false) {
    finISR();
  }
}

void Servo::write(int value) //somente angulo
{
  if(value < 0) value = 0;
  if(value > 180) value = 180;
  value = map(value, 0, 180, this->min,  this->max); //mapeando para ticks
  this->writeTicks(value);
}

void Servo::writeTicks(uint16_t value)
{
  // calculate and store the values for the given Canal
  byte Canal = this->servoIndex;
  if( (Canal < MAX_SERVOS) )   // ensure Canal is valid
  {
    if( value < SERVO_MIN )          // ensure pulse width is valid
      value = SERVO_MIN;
    else if( value > SERVO_MAX )
      value = SERVO_MAX;


    uint8_t oldSREG = SREG;
    cli(); // ticks tem 16 bits: a ISR não pode ler no meio da escrita
    servos[Canal].ticks = value;
    SREG = oldSREG;
  }
}

int Servo::read() // return the value as degrees
{
  uint8_t oldSREG = SREG;
  cli();
  uint16_t ticks = servos[this->servoIndex].ticks;
  SREG = oldSREG;
  return  map(ticks, SERVO_MIN, SERVO_MAX, 0, 180);
}

bool Servo::attached()
{
  return servos[this->servoIndex].Pin.isActive;
}
