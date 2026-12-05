// Parte do mariolaZeroFirmware. Required Notice: Copyright (c) 2025-2026 Julio Vendramini - Titãs da Robótica, Ifes Campus Colatina (https://github.com/juliovendramini/MariolaZero)
// Licença: PolyForm Noncommercial 1.0.0 (arquivo LICENSE desta pasta)
// Estrutura para um LED individual WS2812B
#include "Servo.h" // servoEsperaJanelaLivre: o envio desliga as interrupções

struct LED_RGB {
    uint8_t green;
    uint8_t red;
    uint8_t blue;
    LED_RGB* next;
    
    LED_RGB() : red(0), green(0), blue(0), next(nullptr) {}
    LED_RGB(uint8_t r, uint8_t g, uint8_t b) : red(r), green(g), blue(b), next(nullptr) {}
};

class LEDStrip {
private:
    LED_RGB* leds;
    uint8_t numLeds;
    uint8_t pino;
    bool inicializado;
    uint8_t brilho; // 0 a 100
    char descricaoPorta[6];
    // Tabelas de pinos para ATmega328P (Arduino Nano/Uno)
    //static const uint8_t pinBit[];
    //static const uint8_t pinAddr[];
    
    
    // Função assembly para pino 11 (PORTB bit 3)
    void writeDataPin11(LED_RGB* colors) {
        unsigned int count = numLeds;
        while(count--) {
            asm volatile(
                "ld __tmp_reg__, %a[ptr]\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+1\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+2\n"
                "rcall send_led_strip_byte%=\n"
                "rjmp led_strip_asm_end%=\n"
                "send_led_strip_byte%=:\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "ret\n"
                "send_led_strip_bit%=:\n"
                "sbi 0x05, 3\n" "rol __tmp_reg__\n" "nop\n" "nop\n"
                "brcs .+2\n" "cbi 0x05, 3\n"
                "nop\n" "nop\n" "nop\n" "nop\n" "nop\n"
                "brcc .+2\n" "cbi 0x05, 3\n" "ret\n"
                "led_strip_asm_end%=:" 
                : 
                : [ptr] "z" (colors)
            );
            colors = colors->next;
        }
    }
    
    // Função assembly para pino 12 (PORTB bit 4)
    void writeDataPin12(LED_RGB* colors) {
        unsigned int count = numLeds;
        while(count--) {
            asm volatile(
                "ld __tmp_reg__, %a[ptr]\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+1\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+2\n"
                "rcall send_led_strip_byte%=\n"
                "rjmp led_strip_asm_end%=\n"
                "send_led_strip_byte%=:\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "ret\n"
                "send_led_strip_bit%=:\n"
                "sbi 0x05, 4\n" "rol __tmp_reg__\n" "nop\n" "nop\n"
                "brcs .+2\n" "cbi 0x05, 4\n"
                "nop\n" "nop\n" "nop\n" "nop\n" "nop\n"
                "brcc .+2\n" "cbi 0x05, 4\n" "ret\n"
                "led_strip_asm_end%=:" 
                : 
                : [ptr] "z" (colors)
            );
            colors = colors->next;
        }
    }

    // Função assembly para pino 17 / A3 (PORTC bit 3) - porta servo/led 4
    void writeDataPin17(LED_RGB* colors) {
        unsigned int count = numLeds;
        while(count--) {
            asm volatile(
                "ld __tmp_reg__, %a[ptr]\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+1\n"
                "rcall send_led_strip_byte%=\n"
                "ldd __tmp_reg__, %a[ptr]+2\n"
                "rcall send_led_strip_byte%=\n"
                "rjmp led_strip_asm_end%=\n"
                "send_led_strip_byte%=:\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "rcall send_led_strip_bit%=\n" "rcall send_led_strip_bit%=\n"
                "ret\n"
                "send_led_strip_bit%=:\n"
                "sbi 0x08, 3\n" "rol __tmp_reg__\n" "nop\n" "nop\n"
                "brcs .+2\n" "cbi 0x08, 3\n"
                "nop\n" "nop\n" "nop\n" "nop\n" "nop\n"
                "brcc .+2\n" "cbi 0x08, 3\n" "ret\n"
                "led_strip_asm_end%=:"
                :
                : [ptr] "z" (colors)
            );
            colors = colors->next;
        }
    }

    // Envia os dados para os LEDs via assembly otimizado
    void writeData() {
        if(!inicializado) return;
        
        // Aplica brilho (0-100%) em um buffer temporário antes de enviar
        LED_RGB buffer[10];
        if(numLeds > 10) return; // segurança

        uint8_t brilhoLocal = brilho;
        for(uint8_t i = 0; i < numLeds; i++) {
            uint8_t r = leds[i].red;
            uint8_t g = leds[i].green;
            uint8_t b = leds[i].blue;

            if(brilhoLocal == 0) {
                r = g = b = 0;
            } else if(brilhoLocal < 100) {
                r = (uint16_t)r * brilhoLocal / 100;
                g = (uint16_t)g * brilhoLocal / 100;
                b = (uint16_t)b * brilhoLocal / 100;
            }

            buffer[i].red = r;
            buffer[i].green = g;
            buffer[i].blue = b;
            buffer[i].next = &buffer[(i + 1) % numLeds];
        }

        LED_RGB* colors = buffer;

        pinMode(pino, OUTPUT);
        digitalWrite(pino, LOW);
        delayMicroseconds(20); //o tempo ta 4x mais devagar nesse projeto // Reset time (>50µs LOW)

        // O envio fica ~35 us por LED com as interrupções desligadas: espera os pulsos dos servos
        // terminarem, senão um pulso que estivesse no meio sairia mais largo (espasmo no servo)
        servoEsperaJanelaLivre(numLeds * 35 + 30);
        cli(); // Desabilita interrupções
        
        // Switch case para as 4 portas LED (pinos 10, 11, 12, 13)
        switch(pino) {
            case 11: writeDataPin11(colors); break; // PORTA_LED_3
            case 12: writeDataPin12(colors); break; // PORTA_LED_2
            case 17: writeDataPin17(colors); break; // porta servo/led 4
        }
        
        sei(); // Re-habilita interrupções
        delayMicroseconds(20); //o tempo ta 4x mais devagar nesse projeto // Reset time (>50µs LOW)
    }

public:
    LEDStrip(uint8_t pino = 12) {
        leds = nullptr;
        numLeds=10;
        this->pino=pino;
        inicializado=false;
        brilho = 100;
    }
    
    ~LEDStrip() {
        if(leds != nullptr) {
            delete[] leds;
        }
    }
    
    // Inicializa a fita de LEDs em uma porta de servo/led específica
    void inicializa() {
        // Aloca memória para os LEDs (apenas na primeira vez)
        if(leds == nullptr) leds = new LED_RGB[numLeds];
        
        // Cria lista circular encadeada
        for(uint8_t i = 0; i < numLeds; i++) {
            leds[i].next = &leds[(i + 1) % numLeds];
        }
        
        inicializado = true;
        // Apaga todos os LEDs
        limpar();
        atualiza();
    }
    
    bool estaInicializado() {
        return inicializado;
    }

    // Define a cor de um LED específico (índice começa em 0)
    void setLED(uint8_t indice, uint8_t r, uint8_t g, uint8_t b) {
        if(!inicializado || indice >= numLeds) return;
       
        leds[indice].red = r;
        leds[indice].green = g;
        leds[indice].blue = b;
    }
    
    // Define a cor de todos os LEDs
    void setTodos(uint8_t r, uint8_t g, uint8_t b) {
        if(!inicializado) return;
        
        for(uint8_t i = 0; i < numLeds; i++) {
            leds[i].red = r;
            leds[i].green = g;
            leds[i].blue = b;
        }
    }

    // Define o brilho global de todos os LEDs (0 a 100%)
    // brilho = 0  -> apaga (0%)
    // brilho = 100 -> brilho máximo das cores definidas
    void setBrilho(uint8_t brilho) {
        if(brilho > 100) brilho = 100;
        this->brilho = brilho;
    }
    
    // Apaga todos os LEDs (preto)
    void limpar() {
        setTodos(0, 0, 0);
    }
    
    // Atualiza a fita de LEDs (envia os dados)
    void atualiza() {
        writeData();
    }
    
    // Define LED usando HSV (Hue, Saturation, Value)
    void setLEDHSV(uint8_t indice, uint8_t h, uint8_t s, uint8_t v) {
        if(!inicializado || indice >= numLeds) return;
        
        uint8_t r, g, b;
        hsvToRgb(h, s, v, r, g, b);
        setLED(indice, r, g, b);
    }
    
private:
    // Função seno de 8 bits (0-255)
    uint8_t sin8(uint8_t x) {
        static const uint8_t sinTable[64] PROGMEM = {
            128, 140, 152, 164, 176, 187, 198, 208, 218, 227, 235, 243, 249, 254, 
            255, 254, 249, 243, 235, 227, 218, 208, 198, 187, 176, 164, 152, 140,
            128, 115, 103, 91, 79, 68, 57, 47, 37, 28, 20, 12, 6, 1,
            0, 1, 6, 12, 20, 28, 37, 47, 57, 68, 79, 91, 103, 115,
            128, 140, 152, 164, 176, 187, 198, 208
        };
        return pgm_read_byte(&sinTable[x >> 2]);
    }
    
    // Converte HSV para RGB
    void hsvToRgb(uint8_t h, uint8_t s, uint8_t v, uint8_t &r, uint8_t &g, uint8_t &b) {
        if(s == 0) {
            r = g = b = v;
            return;
        }
        
        uint8_t region = h / 43;
        uint8_t remainder = (h - (region * 43)) * 6;
        
        uint8_t p = (v * (255 - s)) >> 8;
        uint8_t q = (v * (255 - ((s * remainder) >> 8))) >> 8;
        uint8_t t = (v * (255 - ((s * (255 - remainder)) >> 8))) >> 8;
        
        switch(region) {
            case 0: r = v; g = t; b = p; break;
            case 1: r = q; g = v; b = p; break;
            case 2: r = p; g = v; b = t; break;
            case 3: r = p; g = q; b = v; break;
            case 4: r = t; g = p; b = v; break;
            default: r = v; g = p; b = q; break;
        }
    }
};