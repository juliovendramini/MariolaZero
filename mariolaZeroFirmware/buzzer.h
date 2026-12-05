// Parte do mariolaZeroFirmware. Required Notice: Copyright (c) 2025-2026 Julio Vendramini - Titãs da Robótica, Ifes Campus Colatina (https://github.com/juliovendramini/MariolaZero)
// Licença: PolyForm Noncommercial 1.0.0 (arquivo LICENSE desta pasta)
// Buzzer no pino 11 (PB3 / OC2A) usando o Timer2, sem bloquear o restante do código.
//
// Como funciona:
// - O Timer2 em CTC inverte o OC2A por hardware a cada comparação: a frequência sai sem código no meio
//   (nem o cli() da fita de LEDs atrapalha o tom).
// - A interrupção COMPB (OCR2B = OCR2A, ocorre uma vez por meio período) só conta a duração do trecho
//   atual. Quando ele acaba, ela carrega o próximo trecho, que já foi calculado antes pelo loop().
//   Assim a interrupção é curta e não atrasa os encoders.
// - buzzerServico(), chamado a cada volta do loop(), lê as notas da flash e prepara o próximo trecho
//   (nota, pausa ou passo de uma varredura). Se o loop atrasar demais, o som só pausa e volta sozinho.
// (usa o COMPB porque, até 15/11/2026, a lib Servo usava a ISR do COMPA; hoje os servos estão no Timer3)

#define BUZZER_ALEATORIO 1 // freqFim = BUZZER_ALEATORIO: tom aleatório entre freq e freq + 2000 Hz
#define BUZZER_REPETE_SEMPRE 255
#define BUZZER_PAUSA_REPETICAO 250 // ms de silêncio entre repetições das melodias

struct NotaBuzzer {
    uint16_t freq;    // Hz (0 = pausa)
    uint16_t freqFim; // 0 = tom fixo; > 1 = varredura de freq até freqFim; BUZZER_ALEATORIO = tom aleatório
    uint16_t dur;     // ms
};

struct SomBuzzer {
    const NotaBuzzer* notas;
    uint8_t quantidade;
    uint8_t articulado; // 1 = melodia: separa um pouco as notas e faz pausa entre repetições
};

// ---------------------------------------------------------------- notas (Hz)
#define DO5 523
#define DOS5 554
#define RE5 587
#define RES5 622
#define MI5 659
#define FA5 698
#define FAS5 740
#define SOL5 784
#define SOLS5 831
#define LA5 880
#define LAS5 932
#define SI5 988
#define DO6 1047
#define DOS6 1109
#define RE6 1175
#define RES6 1245
#define MI6 1319
#define FA6 1397
#define FAS6 1480
#define SOL6 1568
#define LA6 1760
#define SI6 1976
#define DO7 2093

#define T(f, d) {f, 0, d}                  // tom
#define P(d) {0, 0, d}                     // pausa
#define V(f0, f1, d) {f0, f1, d}           // varredura
#define A(f, d) {f, BUZZER_ALEATORIO, d}   // tom aleatório

// ---------------------------------------------------------------- sons de sinalização
const NotaBuzzer somBipe[] PROGMEM = { T(2000, 120) };
const NotaBuzzer somBipeDuplo[] PROGMEM = { T(2000, 80), P(80), T(2000, 80) };
const NotaBuzzer somSucesso[] PROGMEM = { T(DO6, 100), T(MI6, 100), T(SOL6, 100), T(DO7, 350) };
const NotaBuzzer somErro[] PROGMEM = { T(500, 200), P(60), T(300, 450) };
const NotaBuzzer somAlerta[] PROGMEM = { T(2600, 70), P(70), T(2600, 70), P(70), T(2600, 70), P(70) };
const NotaBuzzer somLigando[] PROGMEM = { T(DO5, 90), T(MI5, 90), T(SOL5, 90), T(DO6, 90), T(MI6, 90), T(SOL6, 250) };
const NotaBuzzer somDesligando[] PROGMEM = { T(SOL6, 90), T(MI6, 90), T(DO6, 90), T(SOL5, 90), T(MI5, 90), T(DO5, 250) };
const NotaBuzzer somLargada[] PROGMEM = { T(880, 250), P(750), T(880, 250), P(750), T(880, 250), P(750), T(1760, 800) };
const NotaBuzzer somRe[] PROGMEM = { T(1000, 500), P(500) };
const NotaBuzzer somSireneDoisTons[] PROGMEM = { T(950, 450), T(700, 450) };
const NotaBuzzer somSirene[] PROGMEM = { V(600, 1400, 700), V(1400, 600, 700) };
const NotaBuzzer somMoeda[] PROGMEM = { T(RE6, 70), T(LA6, 300) };
const NotaBuzzer somPowerUp[] PROGMEM = { V(400, 2000, 400) };
const NotaBuzzer somLaser[] PROGMEM = { V(3000, 300, 180) };
const NotaBuzzer somBateriaFraca[] PROGMEM = { V(1000, 800, 300), P(80), V(800, 600, 300), P(80), V(600, 300, 600) };
const NotaBuzzer somRobo[] PROGMEM = {
    A(400, 70), P(30), A(400, 50), A(400, 90), P(40), A(400, 60), A(400, 60), P(30),
    A(400, 120), P(50), A(400, 50), A(400, 80)
};

// ---------------------------------------------------------------- melodias (domínio público)
const NotaBuzzer melEscala[] PROGMEM = {
    T(DO5, 300), T(RE5, 300), T(MI5, 300), T(FA5, 300), T(SOL5, 300), T(LA5, 300), T(SI5, 300), T(DO6, 600)
};

const NotaBuzzer melParabens[] PROGMEM = {
    T(SOL5, 300), T(SOL5, 100), T(LA5, 400), T(SOL5, 400), T(DO6, 400), T(SI5, 800),
    T(SOL5, 300), T(SOL5, 100), T(LA5, 400), T(SOL5, 400), T(RE6, 400), T(DO6, 800),
    T(SOL5, 300), T(SOL5, 100), T(SOL6, 400), T(MI6, 400), T(DO6, 400), T(SI5, 400), T(LA5, 800),
    T(FA6, 300), T(FA6, 100), T(MI6, 400), T(DO6, 400), T(RE6, 400), T(DO6, 800)
};

const NotaBuzzer melBrilhaEstrelinha[] PROGMEM = {
    T(DO5, 400), T(DO5, 400), T(SOL5, 400), T(SOL5, 400), T(LA5, 400), T(LA5, 400), T(SOL5, 800),
    T(FA5, 400), T(FA5, 400), T(MI5, 400), T(MI5, 400), T(RE5, 400), T(RE5, 400), T(DO5, 800),
    T(SOL5, 400), T(SOL5, 400), T(FA5, 400), T(FA5, 400), T(MI5, 400), T(MI5, 400), T(RE5, 800),
    T(SOL5, 400), T(SOL5, 400), T(FA5, 400), T(FA5, 400), T(MI5, 400), T(MI5, 400), T(RE5, 800),
    T(DO5, 400), T(DO5, 400), T(SOL5, 400), T(SOL5, 400), T(LA5, 400), T(LA5, 400), T(SOL5, 800),
    T(FA5, 400), T(FA5, 400), T(MI5, 400), T(MI5, 400), T(RE5, 400), T(RE5, 400), T(DO5, 800)
};

const NotaBuzzer melOdeAlegria[] PROGMEM = {
    T(MI5, 400), T(MI5, 400), T(FA5, 400), T(SOL5, 400), T(SOL5, 400), T(FA5, 400), T(MI5, 400), T(RE5, 400),
    T(DO5, 400), T(DO5, 400), T(RE5, 400), T(MI5, 400), T(MI5, 600), T(RE5, 200), T(RE5, 800),
    T(MI5, 400), T(MI5, 400), T(FA5, 400), T(SOL5, 400), T(SOL5, 400), T(FA5, 400), T(MI5, 400), T(RE5, 400),
    T(DO5, 400), T(DO5, 400), T(RE5, 400), T(MI5, 400), T(RE5, 600), T(DO5, 200), T(DO5, 800)
};

const NotaBuzzer melJingleBells[] PROGMEM = {
    T(MI5, 300), T(MI5, 300), T(MI5, 600), T(MI5, 300), T(MI5, 300), T(MI5, 600),
    T(MI5, 300), T(SOL5, 300), T(DO5, 450), T(RE5, 150), T(MI5, 1200),
    T(FA5, 300), T(FA5, 300), T(FA5, 450), T(FA5, 150), T(FA5, 300), T(MI5, 300), T(MI5, 300), T(MI5, 150), T(MI5, 150),
    T(MI5, 300), T(RE5, 300), T(RE5, 300), T(MI5, 300), T(RE5, 600), T(SOL5, 600),
    T(MI5, 300), T(MI5, 300), T(MI5, 600), T(MI5, 300), T(MI5, 300), T(MI5, 600),
    T(MI5, 300), T(SOL5, 300), T(DO5, 450), T(RE5, 150), T(MI5, 1200),
    T(FA5, 300), T(FA5, 300), T(FA5, 450), T(FA5, 150), T(FA5, 300), T(MI5, 300), T(MI5, 300), T(MI5, 150), T(MI5, 150),
    T(SOL5, 300), T(SOL5, 300), T(FA5, 300), T(RE5, 300), T(DO5, 1200)
};

const NotaBuzzer melFurElise[] PROGMEM = {
    T(MI6, 150), T(RES6, 150), T(MI6, 150), T(RES6, 150), T(MI6, 150), T(SI5, 150), T(RE6, 150), T(DO6, 150), T(LA5, 450),
    T(DO5, 150), T(MI5, 150), T(LA5, 150), T(SI5, 450),
    T(MI5, 150), T(SOLS5, 150), T(SI5, 150), T(DO6, 450),
    T(MI5, 150), T(MI6, 150), T(RES6, 150), T(MI6, 150), T(RES6, 150), T(MI6, 150), T(SI5, 150), T(RE6, 150), T(DO6, 150), T(LA5, 450),
    T(DO5, 150), T(MI5, 150), T(LA5, 150), T(SI5, 450),
    T(MI5, 150), T(DO6, 150), T(SI5, 150), T(LA5, 900)
};

// trecho do Gran Vals (Francisco Tárrega), o toque clássico de celular
const NotaBuzzer melGranVals[] PROGMEM = {
    T(MI6, 140), T(RE6, 140), T(FAS5, 280), T(SOLS5, 280),
    T(DOS6, 140), T(SI5, 140), T(RE5, 280), T(MI5, 280),
    T(SI5, 140), T(LA5, 140), T(DOS5, 280), T(MI5, 280),
    T(LA5, 840)
};

#undef T
#undef P
#undef V
#undef A

#define QTD(x) (sizeof(x) / sizeof(NotaBuzzer))

// A ordem desta tabela é o número do som no comando TOCA_SOM (começa em 1)
const SomBuzzer sonsBuzzer[] PROGMEM = {
    {somBipe, QTD(somBipe), 0},                         // 1
    {somBipeDuplo, QTD(somBipeDuplo), 0},               // 2
    {somSucesso, QTD(somSucesso), 1},                   // 3
    {somErro, QTD(somErro), 0},                         // 4
    {somAlerta, QTD(somAlerta), 0},                     // 5
    {somLigando, QTD(somLigando), 1},                   // 6
    {somDesligando, QTD(somDesligando), 1},             // 7
    {somLargada, QTD(somLargada), 0},                   // 8
    {somRe, QTD(somRe), 0},                             // 9
    {somSireneDoisTons, QTD(somSireneDoisTons), 0},     // 10
    {somSirene, QTD(somSirene), 0},                     // 11
    {somMoeda, QTD(somMoeda), 0},                       // 12
    {somPowerUp, QTD(somPowerUp), 0},                   // 13
    {somLaser, QTD(somLaser), 0},                       // 14
    {somBateriaFraca, QTD(somBateriaFraca), 0},         // 15
    {somRobo, QTD(somRobo), 0},                         // 16
    {melEscala, QTD(melEscala), 1},                     // 17
    {melParabens, QTD(melParabens), 1},                 // 18
    {melBrilhaEstrelinha, QTD(melBrilhaEstrelinha), 1}, // 19
    {melOdeAlegria, QTD(melOdeAlegria), 1},             // 20
    {melJingleBells, QTD(melJingleBells), 1},           // 21
    {melFurElise, QTD(melFurElise), 1},                 // 22
    {melGranVals, QTD(melGranVals), 1},                 // 23
};
#define QUANTIDADE_SONS_BUZZER (sizeof(sonsBuzzer) / sizeof(SomBuzzer))

#undef QTD

// ---------------------------------------------------------------- hardware (Timer2)

// Um trecho já convertido para os registradores do Timer2
struct SegmentoBuzzer {
    uint8_t tccr2a;
    uint8_t tccr2b;
    uint8_t ocr;
    uint32_t meios; // quantos meios períodos (interrupções) o trecho dura
};

SegmentoBuzzer buzzerProximo;              // preenchido pelo loop, consumido pela ISR
volatile bool buzzerProximoPronto = false;
volatile bool buzzerTimerRodando = false;
volatile uint32_t buzzerMeiosPeriodos = 0;

// Nível que liga o buzzer. Em silêncio o pino fica no nível contrário (buzzer ativo em LOW: repouso em HIGH).
// Durante um tom o pino só alterna, então funciona dos dois jeitos. Carregado da EEPROM no setup().
volatile bool buzzerAtivoEmHigh = false;

static inline void buzzerPinoRepouso() {
    if (buzzerAtivoEmHigh) PORTB &= ~_BV(PORTB3);
    else PORTB |= _BV(PORTB3);
}

static inline void buzzerDesligaTimer() {
    TIMSK2 &= ~_BV(OCIE2B);
    TCCR2A = 0; // desconecta o OC2A do pino: ele volta para o valor do PORTB
    TCCR2B = 0;
    buzzerPinoRepouso();
    buzzerTimerRodando = false;
}

// chamado com as interrupções desligadas
static inline void buzzerCarregaSegmento(const SegmentoBuzzer& s) {
    TCCR2B = 0;
    TCCR2A = s.tccr2a;
    OCR2A = s.ocr;
    OCR2B = s.ocr; // COMPB no topo: uma interrupção por meio período
    TCNT2 = 0;
    if (!(s.tccr2a & _BV(COM2A0))) buzzerPinoRepouso(); // pausa: pino desconectado, em repouso
    buzzerMeiosPeriodos = s.meios;
    TCCR2B = s.tccr2b;
}

ISR(TIMER2_COMPB_vect) {
    if (--buzzerMeiosPeriodos != 0) return;
    if (buzzerProximoPronto) {
        buzzerCarregaSegmento(buzzerProximo);
        buzzerProximoPronto = false;
    } else {
        buzzerDesligaTimer();
    }
}

// Converte frequência (0 = pausa) e duração em ms para os registradores do Timer2
static void buzzerCalculaSegmento(uint16_t frequencia, uint32_t duracao, SegmentoBuzzer& s) {
    if (duracao == 0) duracao = 1;
    if (frequencia == 0) {
        // pausa: timer contando a 2 kHz (prescaler 64, OCR 124) com o pino desconectado
        s.tccr2a = _BV(WGM21);
        s.tccr2b = _BV(CS22);
        s.ocr = 124;
        s.meios = duracao * 2;
        return;
    }
    if (frequencia < 31) frequencia = 31;
    if (frequencia > 20000) frequencia = 20000;

    // escolhe o menor prescaler do Timer2 em que o OCR2A cabe em 8 bits
    static const uint16_t prescalers[] = {1, 8, 32, 64, 128, 256, 1024};
    uint8_t cs;
    uint32_t ocr = 0;
    for (cs = 0; cs < 7; cs++) {
        ocr = F_CPU / (2UL * prescalers[cs] * frequencia);
        if (ocr >= 1 && ocr <= 256) break;
    }
    if (cs == 7) { cs = 6; ocr = 256; }

    // meios períodos por segundo reais (já com o arredondamento do OCR) * duração
    uint32_t meiosPorSegundo = F_CPU / ((uint32_t)prescalers[cs] * ocr);
    s.meios = meiosPorSegundo * duracao / 1000;
    if (s.meios == 0) s.meios = 1;
    s.tccr2a = _BV(COM2A0) | _BV(WGM21); // CTC, inverte OC2A a cada comparação
    s.tccr2b = cs + 1;                   // CS22:0 -> 1=/1, 2=/8, 3=/32, 4=/64, 5=/128, 6=/256, 7=/1024
    s.ocr = ocr - 1;
}

// ---------------------------------------------------------------- sequenciador (roda no loop)

bool buzzerSequenciaAtiva = false;
uint8_t buzzerSomAtual = 0;          // 0 = tom avulso (buzzerTomAvulso)
const NotaBuzzer* buzzerNotas = nullptr;
uint8_t buzzerQuantidade = 0;
uint8_t buzzerIndice = 0;
bool buzzerArticulado = false;
uint8_t buzzerRepeticoes = 0;        // repetições que ainda faltam (BUZZER_REPETE_SEMPRE = infinito)
uint8_t buzzerVelocidade = 100;      // % do andamento original
uint16_t buzzerPausaPendente = 0;    // ms de silêncio antes da próxima nota
NotaBuzzer buzzerTomAvulso;
uint16_t buzzerAleatorio = 0xACE1;

// varredura em andamento
uint16_t buzzerVarIni = 0, buzzerVarFim = 0;
uint16_t buzzerVarPassos = 0, buzzerVarPasso = 0;
uint32_t buzzerVarDurPasso = 0;
#define BUZZER_PASSO_VARREDURA_MS 10

static uint16_t buzzerSorteia() {
    uint16_t x = buzzerAleatorio;
    x ^= x << 7;
    x ^= x >> 9;
    x ^= x << 8;
    buzzerAleatorio = x;
    return x;
}

// Gera o próximo trecho da sequência. Retorna false quando ela acabou.
static bool buzzerGeraSegmento(SegmentoBuzzer& s) {
    while (true) {
        if (buzzerPausaPendente) {
            buzzerCalculaSegmento(0, buzzerPausaPendente, s);
            buzzerPausaPendente = 0;
            return true;
        }
        if (buzzerVarPasso < buzzerVarPassos) {
            int32_t diferenca = (int32_t)buzzerVarFim - (int32_t)buzzerVarIni;
            uint16_t f = buzzerVarIni + diferenca * buzzerVarPasso / buzzerVarPassos;
            buzzerVarPasso++;
            buzzerCalculaSegmento(f, buzzerVarDurPasso, s);
            return true;
        }
        if (buzzerIndice >= buzzerQuantidade) {
            if (buzzerRepeticoes == 0) return false;
            if (buzzerRepeticoes != BUZZER_REPETE_SEMPRE) buzzerRepeticoes--;
            buzzerIndice = 0;
            if (buzzerArticulado) buzzerPausaPendente = BUZZER_PAUSA_REPETICAO;
            continue;
        }

        NotaBuzzer n;
        if (buzzerSomAtual == 0) {
            n = buzzerTomAvulso;
        } else {
            memcpy_P(&n, &buzzerNotas[buzzerIndice], sizeof(NotaBuzzer));
        }
        buzzerIndice++;

        uint32_t dur = (uint32_t)n.dur * 100 / buzzerVelocidade;
        if (dur == 0) dur = 1;

        if (n.freq == 0) {
            buzzerCalculaSegmento(0, dur, s);
            return true;
        }
        if (n.freqFim == BUZZER_ALEATORIO) {
            buzzerCalculaSegmento(n.freq + buzzerSorteia() % 2000, dur, s);
            return true;
        }
        if (n.freqFim > 1) {
            buzzerVarIni = n.freq;
            buzzerVarFim = n.freqFim;
            buzzerVarPassos = dur / BUZZER_PASSO_VARREDURA_MS;
            if (buzzerVarPassos == 0) buzzerVarPassos = 1;
            buzzerVarDurPasso = dur / buzzerVarPassos;
            buzzerVarPasso = 0;
            continue;
        }
        if (buzzerArticulado && dur > 40) {
            // separa as notas (senão duas notas iguais seguidas viram uma só)
            uint16_t intervalo = dur / 8;
            if (intervalo > 40) intervalo = 40;
            buzzerPausaPendente = intervalo;
            dur -= intervalo;
        }
        buzzerCalculaSegmento(n.freq, dur, s);
        return true;
    }
}

// Chamar a cada volta do loop(): prepara o próximo trecho enquanto o atual toca
void buzzerServico() {
    if (!buzzerSequenciaAtiva) return;
    SegmentoBuzzer s;
    if (buzzerTimerRodando) {
        if (buzzerProximoPronto) return;
        if (!buzzerGeraSegmento(s)) {
            buzzerSequenciaAtiva = false; // a ISR desliga o timer quando o último trecho acabar
            return;
        }
        uint8_t sreg = SREG;
        cli();
        buzzerProximo = s;
        buzzerProximoPronto = true;
        SREG = sreg;
        return;
    }
    // timer parado: começo da sequência, ou o loop atrasou e o trecho anterior já acabou
    uint8_t sreg = SREG;
    cli();
    bool temPendente = buzzerProximoPronto;
    if (temPendente) {
        s = buzzerProximo;
        buzzerProximoPronto = false;
    }
    SREG = sreg;
    if (!temPendente && !buzzerGeraSegmento(s)) {
        buzzerSequenciaAtiva = false;
        return;
    }
    DDRB |= _BV(DDB3);
    sreg = SREG;
    cli();
    buzzerCarregaSegmento(s);
    TIFR2 = _BV(OCF2B);
    TIMSK2 |= _BV(OCIE2B);
    buzzerTimerRodando = true;
    SREG = sreg;
}

void buzzerPara() {
    uint8_t sreg = SREG;
    cli();
    buzzerDesligaTimer();
    buzzerProximoPronto = false;
    SREG = sreg;
    buzzerSequenciaAtiva = false;
    buzzerPausaPendente = 0;
    buzzerVarPassos = 0;
    buzzerVarPasso = 0;
}

bool buzzerTocando() {
    return buzzerSequenciaAtiva || buzzerTimerRodando;
}

// Coloca o pino 11 como saída, em silêncio. Chamar quando o Timer2 passar a ser do buzzer.
void buzzerPreparaPino() {
    uint8_t sreg = SREG;
    cli();
    buzzerPinoRepouso();
    DDRB |= _BV(DDB3);
    SREG = sreg;
}

// Muda o nível que liga o buzzer (true = HIGH, false = LOW). Se estiver em silêncio, já aplica no pino.
void buzzerConfiguraNivel(bool ativoEmHigh, bool pinoEhDoBuzzer) {
    buzzerAtivoEmHigh = ativoEmHigh;
    if (pinoEhDoBuzzer && !buzzerTimerRodando) buzzerPreparaPino();
}

static void buzzerIniciaSequencia(uint8_t repeticoes, uint8_t velocidade) {
    buzzerIndice = 0;
    buzzerRepeticoes = repeticoes;
    buzzerVelocidade = velocidade == 0 ? 100 : velocidade;
    buzzerAleatorio ^= TCNT0; // muda a sequência aleatória a cada vez
    if (buzzerAleatorio == 0) buzzerAleatorio = 0xACE1;
    buzzerSequenciaAtiva = true;
    buzzerServico(); // começa a tocar já
}

// Toca o som 'numero' (1 a QUANTIDADE_SONS_BUZZER). 0 para o som.
// repeticoes: quantas vezes repete depois da primeira (BUZZER_REPETE_SEMPRE = até mandar parar)
// velocidade: % do andamento original (100 = normal, 200 = duas vezes mais rápido, 50 = metade)
bool buzzerTocaSom(uint8_t numero, uint8_t repeticoes, uint8_t velocidade) {
    buzzerPara();
    if (numero == 0) return true;
    if (numero > QUANTIDADE_SONS_BUZZER) return false;
    buzzerSomAtual = numero;
    buzzerNotas = (const NotaBuzzer*)pgm_read_word(&sonsBuzzer[numero - 1].notas);
    buzzerQuantidade = pgm_read_byte(&sonsBuzzer[numero - 1].quantidade);
    buzzerArticulado = pgm_read_byte(&sonsBuzzer[numero - 1].articulado);
    buzzerIniciaSequencia(repeticoes, velocidade);
    return true;
}

// Toca um tom de 'frequencia' Hz por 'duracao' ms sem bloquear. Frequência 0 ou duração 0 param o som.
void buzzerTom(uint16_t frequencia, uint16_t duracao) {
    buzzerPara();
    if (frequencia == 0 || duracao == 0) return;
    buzzerTomAvulso.freq = frequencia;
    buzzerTomAvulso.freqFim = 0;
    buzzerTomAvulso.dur = duracao;
    buzzerSomAtual = 0;
    buzzerQuantidade = 1;
    buzzerArticulado = false;
    buzzerIniciaSequencia(0, 100);
}
