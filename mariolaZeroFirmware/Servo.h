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

/* 
  A servo is activated by creating an instance of the Servo class passing 
  the desired pin to the attach() method.
  The servos are pulsed in the background using the value most recently 
  written using the write() method.

  Note that analogWrite of PWM on pins associated with the timer are 
  disabled when the first servo is attached.
  Timers are seized as needed in groups of 12 servos - 24 servos use two 
  timers, 48 servos will use four.
  The sequence used to seize timers is defined in timers.h

  The methods are:

    Servo - Class for manipulating servo motors connected to Arduino pins.

    attach(pin )  - Attaches a servo motor to an I/O pin.
    attach(pin, min, max  ) - Attaches to a pin setting min and max values in microseconds
    default min is 544, max is 2400  
 
    write()     - Sets the servo angle in degrees.  (invalid angle that is valid as pulse in microseconds is treated as microseconds)
    writeMicroseconds() - Sets the servo pulse width in microseconds 
    read()      - Gets the last written servo pulse width as an angle between 0 and 180. 
    readMicroseconds()   - Gets the last written servo pulse width in microseconds. (was read_us() in first release)
    attached()  - Returns true if there is a servo attached. 
    detach()    - Stops an attached servos from pulsing its I/O pin. 
 */

#ifndef Servo_h
#define Servo_h

#include <inttypes.h>

/* 
 Biblioteca usando o timer3 (16 bits, só existe no ATmega328PB) para controle de servos.
 Adaptada da classe original de servos do timer1, porém muito modificada.
 Até 15/11/2026 usava o timer2; ele ficou livre para o buzzer e a ventoinha.
 1 tick = 0,5 us (prescaler 8 a 16 MHz)
 */

#define Servo_VERSION           2     // software version of this library

#define MIN_PULSE_WIDTH       544     // the shortest pulse sent to a servo  
#define MAX_PULSE_WIDTH      2400     // the longest pulse sent to a servo 
#define DEFAULT_PULSE_WIDTH  1500     // default pulse width when servo is attached

#define SERVOS_PER_TIMER       4     // the maximum number of servos controlled by one timer 
#define MAX_SERVOS   SERVOS_PER_TIMER  

#define INVALID_SERVO         255     // flag indicating an invalid servo index

typedef struct  {
  uint8_t nbr        :6 ;             // a pin number from 0 to 63
  uint8_t isActive   :1 ;             // true if this channel is enabled, pin not pulsed if false 
} ServoPin_t   ;  

typedef struct {
  ServoPin_t Pin;
  volatile uint16_t ticks;            // largura do pulso em ticks do timer3
  // Cached register pointers for fast access
  volatile uint8_t *portOut;          // PORT register (PORTx)
  uint8_t pinMask;                    // bit mask for the pin
  uint8_t estadoPino;              //0 - desligado, 1 - ligado
} servo_t;

class Servo
{
public:
  Servo();
  uint8_t attach(uint8_t pin);           // attach the given pin to the next free channel, sets pinMode, returns channel number or 0 if failure
  uint8_t attach(uint8_t pin, int min, int max); // as above but also sets min and max values for writes. 
  void detach();
  void write(int value);          
  void writeTicks(uint16_t value);
  int read();                        // returns current pulse width as an angle between 0 and 180 degrees
  bool attached();                   // return true if this servo is attached, otherwise false 
private:
   uint8_t servoIndex;               // index into the channel data for this servo
   uint16_t min;                      // valor guardado em ticks do timer3
   uint16_t max;                      // valor guardado em ticks do timer3
};



#define SERVO_PRESCALER 8
#define SERVO_US_PARA_TICKS(us) ((uint16_t)((uint32_t)(us) * (F_CPU / 1000000UL) / SERVO_PRESCALER))
#define SERVO_PERIODO_TICKS SERVO_US_PARA_TICKS(20000) // ciclo de 20 ms

// Espera os pulsos dos servos terminarem e sobrar pelo menos 'duracaoUs' até o próximo ciclo de 20 ms.
// Chame logo antes de um trecho que desliga as interrupções por muito tempo (fita de LEDs, serial por
// software): assim o cli() cai na espera do ciclo e não estica nenhum pulso (o servo daria um espasmo).
// Volta na hora se nenhum servo estiver ativo. Espera no máximo ~25 ms.
void servoEsperaJanelaLivre(uint16_t duracaoUs);

#define MODO_SERVO_FINALIZADO 0
#define MODO_SERVO_ATIVO 1
static volatile uint8_t modoCicloServo = 0; // 1 - ativado, 0 - esperando o clico acabar


#endif
