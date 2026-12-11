"""monta_pdf.py: gera o PDF das Regras da Robótica 2027 (curso/padrao-de-codigo.md) para mandar aos alunos.

Monta um HTML de impressão (A4) com um resumo das regras numa página e o texto das regras, e imprime
em PDF pelo Edge sem janela. Precisa de `markdown` e `pygments` (pip). Uso, da raiz do repositório:

    python ferramentas/padrao_codigo/monta_pdf.py

Grava regras-robotica-2027.html e regras-robotica-2027.pdf nesta pasta.
"""
import datetime
import os
import re
import subprocess
import sys

import markdown
from pygments.formatters import HtmlFormatter

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIGEM = os.path.join(AQUI, '..', '..', 'curso', 'padrao-de-codigo.md')
SAIDA_HTML = os.path.join(AQUI, 'regras-robotica-2027.html')
SAIDA_PDF = os.path.join(AQUI, 'regras-robotica-2027.pdf')
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
TEMPO_MAXIMO_EDGE_S = 120

# código, nível e frase curta de cada regra (ERRO/aviso são os do confere_padrao.py; equipe = parte 1)
RESUMO = [
    ('Como a equipe trabalha', [
        ('P1', 'equipe', 'O robô usa o brick Mariola'),
        ('P2', 'equipe', 'Repositório no GitHub com o código do robô (e README.md)'),
        ('P3', 'equipe', 'Grupo no Telegram com o professor e o bot'),
        ('P4', 'equipe', 'Projeto no Onshape; STEP em cad/robo.step, com a cor de cada tipo de peça (com LEGO: fotos)'),
    ]),
    ('Comentários', [
        ('C1', 'ERRO', 'Todo arquivo começa dizendo o que ele faz'),
        ('C2', 'ERRO', 'Toda função tem docstring'),
        ('C3', 'ERRO', 'Toda classe tem docstring'),
        ('C4', 'aviso', 'A docstring explica cada parâmetro, com a unidade'),
    ]),
    ('Números e constantes', [
        ('N1', 'ERRO', 'Nenhum número solto: vira constante em MAIÚSCULAS'),
        ('N2', 'ERRO', 'Valor fixo tem o nome em MAIÚSCULAS'),
        ('N3', 'ERRO', 'Constante não muda durante o programa'),
        ('N6', 'aviso', 'Constante não nasce dentro de função'),
    ]),
    ('Nomes', [
        ('N4', 'aviso', 'snake_case, PascalCase nas classes, MAIÚSCULAS nas constantes'),
        ('N5', 'aviso', 'O nome diz o que guarda (nada de a, temp, v2)'),
    ]),
    ('Funções', [
        ('F1', 'aviso', 'No máximo 50 linhas'),
        ('F2', 'ERRO', 'Lista ou dicionário não é valor padrão de parâmetro'),
    ]),
    ('Erros', [
        ('E1', 'ERRO', 'Nada de except: sem tipo (pega até o Ctrl+C)'),
        ('E2', 'aviso', 'Erro não fica escondido com pass'),
    ]),
    ('Organização', [
        ('I1', 'ERRO', 'Nada de from modulo import *'),
        ('G1', 'aviso', 'Evite global'),
        ('M1', 'aviso', 'Nada de código comentado'),
        ('S1', 'ERRO', 'O arquivo compila'),
    ]),
    ('Conferidas pelo Claude no commit', [
        ('R1', '', 'Toda espera tem tempo máximo'),
        ('R2', '', 'Laço de controle sem print a cada volta'),
        ('R3', '', 'Só o robo.py importa as libs do Mariola'),
        ('R4', '', 'Caminho de arquivo a partir da pasta do programa'),
        ('R5', '', 'O main.py do commit é o de competição'),
        ('R6', '', 'Commit limpo (mensagem clara, sem __pycache__)'),
    ]),
]

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm;
        @bottom-center { content: counter(page) " / " counter(pages); font: 9pt 'Segoe UI', sans-serif;
                         color: #777; }
        @bottom-left { content: "Regras da Robótica 2027"; font: 9pt 'Segoe UI', sans-serif;
                       color: #777; } }
@page :first { @bottom-left { content: none; } }
* { box-sizing: border-box; }
body { font: 10.5pt/1.5 'Segoe UI', Arial, sans-serif; color: #1d1d1f; margin: 0; }
.capa { border-bottom: 3px solid #1f6feb; padding-bottom: 8mm; margin-bottom: 6mm; }
.capa .equipe { font-size: 10pt; letter-spacing: .08em; text-transform: uppercase; color: #1f6feb;
                font-weight: 600; }
.capa h1 { font-size: 26pt; margin: 2mm 0 1mm; border: 0; }
.capa .data { color: #666; }
h1 { font-size: 18pt; }
h2 { font-size: 15pt; color: #1f6feb; border-bottom: 1px solid #c9d7f0; padding-bottom: 1mm;
     margin: 8mm 0 3mm; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 5mm 0 1.5mm; break-after: avoid; }
h3 .codigo { display: inline-block; min-width: 9mm; padding: 0 1.5mm; margin-right: 1.5mm;
             border-radius: 3px; background: #1f6feb; color: #fff; font-size: 10pt; text-align: center; }
h3 .codigo.aviso { background: #d29922; }
h3 .codigo.equipe { background: #1a7f37; }
p { margin: 1.5mm 0; }
ul { margin: 1.5mm 0; padding-left: 6mm; }
li { margin: .6mm 0; }
code { font-family: Consolas, 'Cascadia Mono', monospace; font-size: 9.5pt; background: #f2f4f7;
       padding: 0 .8mm; border-radius: 2px; }
pre { background: #f6f8fa; border: 1px solid #dde3ea; border-left: 3px solid #1f6feb; border-radius: 4px;
      padding: 2.5mm 3mm; font-size: 9pt; line-height: 1.4; overflow: hidden; white-space: pre-wrap;
      break-inside: avoid; margin: 2mm 0; }
pre code { background: none; padding: 0; font-size: 9pt; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0; font-size: 9.5pt; break-inside: avoid; }
th, td { border: 1px solid #dde3ea; padding: 1.2mm 2mm; text-align: left; vertical-align: top; }
th { background: #eef3fb; }
hr { border: 0; border-top: 1px solid #dde3ea; margin: 6mm 0; }
.nivel { font-size: 9.5pt; }
.resumo { break-after: page; }
.resumo h2 { margin-top: 2mm; }
.resumo table { font-size: 9pt; line-height: 1.35; }
.resumo th, .resumo td { padding: .2mm 2mm; }
.resumo td.grupo { background: #f6f8fa; font-weight: 600; color: #1f6feb; }
.resumo td.cod { width: 12mm; font-weight: 700; text-align: center; }
.resumo td.niv { width: 16mm; text-align: center; }
.tag { display: inline-block; padding: 0 2mm; border-radius: 3px; font-size: 8.5pt; font-weight: 600; }
.tag.ERRO { background: #ffe1e0; color: #b42318; }
.tag.aviso { background: #fff3cd; color: #8a5a00; }
.tag.claude { background: #e8e1ff; color: #5b3cc4; }
.tag.equipe { background: #dafbe1; color: #1a7f37; }
.legenda { font-size: 9.5pt; color: #444; margin-top: 3mm; }
.analise { margin-top: 4mm; border: 1px dashed #9db4dd; border-radius: 4px; padding: 2.5mm 3.5mm;
           font-size: 9.5pt; background: #fbfcff; }
"""


def ajusta_markdown(texto):
    """Põe linha em branco antes de lista, bloco de código e tabela que vêm colados num parágrafo.

    O GitHub aceita isso sem a linha em branco; o pacote markdown do Python, não.
    texto: o Markdown inteiro. Devolve o Markdown ajustado.
    """
    linhas = texto.split('\n')
    saida = []
    dentro_codigo = False
    for linha in linhas:
        comeca_bloco = linha.startswith(('* ', '```', '|'))
        anterior = saida[-1] if saida else ''
        anterior_texto = anterior.strip() and not anterior.startswith(('* ', '  ', '|', '#', '```'))
        if comeca_bloco and not dentro_codigo and anterior_texto:
            saida.append('')
        if linha.startswith('```'):
            dentro_codigo = not dentro_codigo
        saida.append(linha)
    return '\n'.join(saida)


def marca_codigos(html):
    """Troca o "C1." do começo de cada h3 por uma etiqueta colorida (azul = ERRO, amarela = aviso,
    verde = equipe).

    html: o HTML do corpo. Devolve o HTML com as etiquetas.
    """
    niveis = {cod: niv for _, regras in RESUMO for cod, niv, _ in regras}

    def troca(achado):
        """Monta o h3 com a etiqueta do código achado."""
        cod, resto = achado.group(1), achado.group(2)
        classe = {'aviso': 'codigo aviso', 'equipe': 'codigo equipe'}.get(niveis.get(cod), 'codigo')
        return f'<h3><span class="{classe}">{cod}</span>{resto}</h3>'
    return re.sub(r'<h3>([CNFEIGMSP]\d)\. (.*?)</h3>', troca, html)


def tabela_resumo():
    """Devolve o HTML da página de resumo: todas as regras numa tabela."""
    linhas = []
    for grupo, regras in RESUMO:
        linhas.append(f'<tr><td class="grupo" colspan="3">{grupo}</td></tr>')
        for cod, niv, frase in regras:
            tag = f'<span class="tag {niv}">{niv}</span>' if niv else '<span class="tag claude">Claude</span>'
            linhas.append(f'<tr><td class="cod">{cod}</td><td class="niv">{tag}</td><td>{frase}</td></tr>')
    return ('<section class="resumo"><h2>As regras em uma página</h2>'
            '<table><tr><th>código</th><th>nível</th><th>regra</th></tr>' + ''.join(linhas) + '</table>'
            '<p class="legenda"><span class="tag equipe">equipe</span> vale desde o começo do ano, para a equipe inteira. '
            '<span class="tag ERRO">ERRO</span> arrume antes de levar o código para o robô '
            'de competição. <span class="tag aviso">aviso</span> arrume quando mexer naquela parte. '
            '<span class="tag claude">Claude</span> o verificador não confere: o Claude confere lendo o commit.'
            '</p><div class="analise"><b>Para analisar:</b> leia as regras pensando no código e no robô da sua equipe. '
            'Para cada regra, pense: ela ajuda ou atrapalha o nosso jeito de trabalhar? Falta alguma? '
            'Alguma está exigente demais? Anote o código da regra e a sua opinião para a conversa com a '
            'equipe.</div></section>')


def monta_html():
    """Lê o padrao-de-codigo.md e grava o HTML de impressão; devolve o caminho dele."""
    texto = open(ORIGEM, encoding='utf-8').read()
    titulo, corpo = texto.split('\n', 1)
    corpo_html = markdown.markdown(ajusta_markdown(corpo), extensions=['fenced_code', 'tables', 'codehilite'],
                                   extension_configs={'codehilite': {'guess_lang': False, 'css_class': 'hl'}})
    corpo_html = marca_codigos(corpo_html)
    estilo_codigo = HtmlFormatter(style='friendly').get_style_defs('.hl')
    data = datetime.date.today().strftime('%d/%m/%Y')
    capa = (f'<div class="capa"><div class="equipe">Titãs da Robótica · Ifes Colatina</div>'
            f'<h1>{titulo.lstrip("# ").strip()}</h1><div class="data">Versão de {data} · '
            f'curso/padrao-de-codigo.md</div></div>')
    # a introdução (até o primeiro ---) fica na capa, antes do resumo
    intro, resto = corpo_html.split('<hr />', 1)
    html = (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            f'<title>Regras da Robótica 2027</title><style>{CSS}{estilo_codigo}</style></head><body>'
            f'{capa}{intro}{tabela_resumo()}{resto}</body></html>')
    open(SAIDA_HTML, 'w', encoding='utf-8').write(html)
    return SAIDA_HTML


def imprime_pdf(caminho_html):
    """Imprime o HTML em PDF pelo Edge sem janela (caminho_html: o arquivo gerado por monta_html)."""
    url = 'file:///' + os.path.abspath(caminho_html).replace('\\', '/')
    subprocess.run([EDGE, '--headless', '--disable-gpu', '--no-pdf-header-footer',
                    f'--print-to-pdf={SAIDA_PDF}', url], capture_output=True, timeout=TEMPO_MAXIMO_EDGE_S)


def main():
    """Gera o HTML e o PDF e mostra onde ficaram."""
    sys.stdout.reconfigure(encoding='utf-8')
    imprime_pdf(monta_html())
    print(SAIDA_HTML)
    print(SAIDA_PDF if os.path.exists(SAIDA_PDF) else 'o PDF não saiu (o Edge está no caminho do EDGE?)')


if __name__ == '__main__':
    main()
