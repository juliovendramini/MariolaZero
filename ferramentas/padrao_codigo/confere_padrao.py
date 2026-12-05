"""Confere se os programas Python de uma pasta seguem o padrão de código das equipes.

As regras estão em curso/padrao-de-codigo.md (cada uma tem um código, como N1 ou C2).
Só usa a biblioteca padrão do Python (3.8 ou mais novo): roda em qualquer PC, inclusive no do
laboratório. Pode ser copiado para a pasta do projeto (ele não confere a si mesmo).

Uso (no terminal):
    python confere_padrao.py PASTA                 confere todos os .py da pasta (menos libs/)
    python confere_padrao.py PASTA main.py robo.py  só esses arquivos (caminhos dentro da PASTA)
    python confere_padrao.py PASTA --so-erros       não mostra os avisos
    python confere_padrao.py PASTA --resumo         só a contagem por arquivo e por regra
    python confere_padrao.py PASTA --json           saída para outro programa (o monitor dos commits)
    python confere_padrao.py PASTA --incluir-libs   confere também a pasta libs/

Sai com código 1 se houver ERRO (dá para usar num gancho de commit do git) e 0 se não houver.

Para aceitar uma exceção numa linha, ponha no fim dela o comentário "# padrao: ok" (ou
"# padrao: ok N1" para aceitar só uma regra) e explique no comentário por que é exceção.
"""

import ast
import io
import json
import os
import re
import sys
import tokenize

# ------------------------------------------------------------------ limites das regras
TAMANHO_MAXIMO_FUNCAO = 50      # linhas (sem contar a docstring); acima disso: aviso F1
TAMANHO_MINIMO_DOCSTRING = 10   # caracteres; menos que isso não explica nada
TAMANHO_MINIMO_NOME = 3         # letras; nomes menores só os da lista abaixo
NOMES_CURTOS_ACEITOS = {'i', 'j', 'k', 'n', 'x', 'y', 'z', 'dx', 'dy', 'e', '_', 'ok', 'id', 'kp', 'ki', 'kd',
                        'r', 'g', 'b', 've', 'vd', 'ir'}
# números que podem aparecer soltos no código (todos os outros viram constante)
NUMEROS_ACEITOS = {0, 1, -1, 2}
# expoentes aceitos em x ** n (quadrado, cubo, raiz quadrada)
EXPOENTES_ACEITOS = {2, 3, 0.5}
# pastas que nunca são conferidas
PASTAS_IGNORADAS = {'__pycache__', '.git', '.vscode', '.idea', 'venv', '.venv', 'node_modules'}
PASTA_LIBS = 'libs'             # as libs do Mariola (em qualquer nível): não são da equipe; só com --incluir-libs

ESTE_ARQUIVO = os.path.basename(__file__)
ENDERECO_REGRAS = 'https://github.com/juliovendramini/MariolaZero/blob/main/curso/padrao-de-codigo.md'

ERRO = 'ERRO'
AVISO = 'aviso'

# título curto de cada regra (o texto completo está no curso/padrao-de-codigo.md)
REGRAS = {
    'C1': 'arquivo sem comentário no começo',
    'C2': 'função sem docstring',
    'C3': 'classe sem docstring',
    'C4': 'docstring não fala de um parâmetro',
    'N1': 'número solto no código',
    'N2': 'constante com nome em minúsculas',
    'N3': 'constante mudando durante o programa',
    'N4': 'nome fora do padrão (snake_case / PascalCase)',
    'N5': 'nome curto demais',
    'N6': 'constante criada dentro de função',
    'E1': 'except sem tipo',
    'E2': 'erro escondido (except com só pass)',
    'I1': 'import com *',
    'G1': 'variável global',
    'F1': 'função comprida demais',
    'F2': 'valor padrão mutável',
    'M1': 'código comentado',
    'S1': 'arquivo não compila',
}

TAMANHO_MAXIMO_TRECHO = 60      # caracteres de código mostrados numa mensagem

RE_MAIUSCULA = re.compile(r'^_?[A-Z][A-Z0-9_]*$')
RE_SNAKE = re.compile(r'^_{0,2}[a-z][a-z0-9_]*$')
RE_PASCAL = re.compile(r'^_?[A-Z][A-Za-z0-9]*$')
RE_ACEITA = re.compile(r'#\s*padrao:\s*ok\b([A-Z0-9 ,]*)', re.I)


def encurta(texto):
    """Corta o texto em TAMANHO_MAXIMO_TRECHO caracteres (com ... no fim), para caber na mensagem."""
    if len(texto) <= TAMANHO_MAXIMO_TRECHO:
        return texto
    return texto[:TAMANHO_MAXIMO_TRECHO - len('...')] + '...'


def eh_constante(nome):
    """Diz se o nome está escrito como constante (MAIÚSCULAS_COM_SUBLINHADO)."""
    return bool(RE_MAIUSCULA.match(nome)) and any(c.isalpha() for c in nome)


def valor_numerico(no):
    """Devolve o número de um nó (5, -3.2...) ou None se o nó não for um número escrito no código."""
    if isinstance(no, ast.Constant) and type(no.value) in (int, float):
        return no.value
    if isinstance(no, ast.UnaryOp) and isinstance(no.op, (ast.USub, ast.UAdd)):
        v = valor_numerico(no.operand)
        if v is not None:
            return -v if isinstance(no.op, ast.USub) else v
    return None


def eh_literal(no):
    """Diz se o nó é um valor fixo escrito no código: número, texto, ou tupla/lista só disso."""
    if isinstance(no, ast.Constant):
        return type(no.value) in (int, float, str)
    if valor_numerico(no) is not None:
        return True
    if isinstance(no, (ast.Tuple, ast.List)):
        return bool(no.elts) and all(eh_literal(e) for e in no.elts)
    return False


def nomes_alvo(alvo):
    """Lista os nomes simples de um alvo de atribuição (a, ou a, b = ...)."""
    if isinstance(alvo, ast.Name):
        return [alvo.id]
    if isinstance(alvo, (ast.Tuple, ast.List)):
        r = []
        for e in alvo.elts:
            r += nomes_alvo(e)
        return r
    return []


class Conferencia(ast.NodeVisitor):
    """Percorre a árvore de um arquivo .py e anota o que foge do padrão."""

    def __init__(self, arquivo, texto):
        self.arquivo = arquivo
        self.linhas = texto.splitlines()
        self.problemas = []
        self.pilha = []                 # funções e classes em que estamos (o nó de cada uma)
        self.nomes_avisados = set()     # nome curto/fora do padrão: avisa uma vez por arquivo
        self.livres = set()             # nós de número que podem ficar soltos (índices, padrões...)
        self.numeros_por_linha = {}     # linha -> números soltos (para avisar uma vez por linha)
        self.atribuidos_no_modulo = {}  # nome -> quantas vezes recebe valor fora de funções

    # ---------------------------------------------------------------- utilidades
    def anota(self, no_ou_linha, regra, nivel, texto):
        """Guarda um problema, a menos que a linha tenha o comentário de exceção."""
        linha = no_ou_linha if isinstance(no_ou_linha, int) else no_ou_linha.lineno
        codigo = self.linhas[linha - 1] if 0 < linha <= len(self.linhas) else ''
        m = RE_ACEITA.search(codigo)
        if m:
            so = set(re.findall(r'[A-Z]\d', m.group(1).upper()))
            if not so or regra in so:
                return
        self.problemas.append({'arquivo': self.arquivo, 'linha': linha, 'regra': regra,
                               'nivel': nivel, 'texto': texto})

    def dentro_de_funcao(self):
        """Diz se o ponto atual está dentro de uma função (ou método)."""
        return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in self.pilha)

    def trecho(self, no):
        """O código de um nó, encurtado, para mostrar na mensagem."""
        try:
            t = ast.get_source_segment('\n'.join(self.linhas), no) or ''
        except Exception:
            t = ''
        t = ' '.join(t.split())
        return encurta(t)

    def confere_nome(self, no, nome, tipo):
        """N4 e N5: confere o jeito de escrever um nome de função, variável ou classe."""
        if nome in self.nomes_avisados or (nome.startswith('__') and nome.endswith('__')):
            return
        certo = RE_PASCAL.match(nome) if tipo == 'classe' else (RE_SNAKE.match(nome) or eh_constante(nome))
        if not certo:
            self.nomes_avisados.add(nome)
            jeito = 'PascalCase (ex.: SensorChao)' if tipo == 'classe' else 'snake_case (ex.: tem_parede_frente)'
            self.anota(no, 'N4', AVISO, f'{tipo} "{nome}" fora do padrão: escreva em {jeito}')
        elif len(nome.strip('_')) < TAMANHO_MINIMO_NOME and nome not in NOMES_CURTOS_ACEITOS and tipo != 'classe':
            self.nomes_avisados.add(nome)
            self.anota(no, 'N5', AVISO, f'{tipo} "{nome}": nome curto demais, diga o que ela guarda')

    # ---------------------------------------------------------------- arquivo
    def visit_Module(self, no):
        """C1, e prepara a contagem das atribuições feitas fora de funções."""
        tem_doc = bool(ast.get_docstring(no))
        if not tem_doc and self.linhas and no.body:
            # vale também um bloco de comentários (#) antes do primeiro comando
            primeiro = no.body[0].lineno
            tem_doc = any(l.strip().startswith('#') and not l.strip().startswith(('#!', '# -*-'))
                          for l in self.linhas[:primeiro - 1])
        if not tem_doc and no.body:
            self.anota(1, 'C1', ERRO, 'o arquivo não começa com um comentário dizendo o que ele faz')
        self.conta_atribuicoes_do_modulo(no.body)
        self.generic_visit(no)

    def conta_atribuicoes_do_modulo(self, corpo):
        """Conta quantas vezes cada nome do 'corpo' do arquivo recebe valor (fora de funções e classes,
        if/for/while incluídos). Um nome mudado por "global" dentro de uma função conta como mudado."""
        for filho in ast.walk(ast.Module(body=corpo, type_ignores=[])):
            if isinstance(filho, ast.Global):
                for n in filho.names:
                    self.atribuidos_no_modulo[n] = self.atribuidos_no_modulo.get(n, 0) + 2
        for cmd in corpo:
            if isinstance(cmd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for filho in ast.walk(cmd):
                if isinstance(filho, ast.Assign):
                    alvos = [n for a in filho.targets for n in nomes_alvo(a)]
                elif isinstance(filho, (ast.AugAssign, ast.AnnAssign, ast.For)):
                    alvos = nomes_alvo(filho.target)
                    if isinstance(filho, ast.AugAssign):
                        alvos = alvos * 2          # x += 1 já é uma mudança
                else:
                    continue
                for n in alvos:
                    self.atribuidos_no_modulo[n] = self.atribuidos_no_modulo.get(n, 0) + 1

    # ---------------------------------------------------------------- funções e classes
    def visit_FunctionDef(self, no):
        """C2, C4, F1, F2, N4/N5 do nome e dos parâmetros."""
        doc = ast.get_docstring(no)
        classe = self.pilha[-1] if self.pilha and isinstance(self.pilha[-1], ast.ClassDef) else None
        especial = no.name.startswith('__') and no.name.endswith('__')
        dispensada = especial and (no.name != '__init__' or (classe is not None and ast.get_docstring(classe)))
        if not dispensada:
            if not doc or len(doc.strip()) < TAMANHO_MINIMO_DOCSTRING:
                self.anota(no, 'C2', ERRO, f'a função {no.name}() não tem docstring explicando o que faz '
                           '(um texto entre """ logo abaixo do def)')
            else:
                params = [a.arg for a in no.args.posonlyargs + no.args.args + no.args.kwonlyargs
                          if a.arg not in ('self', 'cls')]
                faltam = [p for p in params if not re.search(r'\b' + re.escape(p) + r'\b', doc)]
                if faltam:
                    self.anota(no, 'C4', AVISO, f'a docstring de {no.name}() não fala de: {", ".join(faltam)} '
                               '(o que é e em que unidade)')
        self.confere_nome(no, no.name, 'função')
        for a in no.args.posonlyargs + no.args.args + no.args.kwonlyargs:
            if a.arg not in ('self', 'cls'):
                self.confere_nome(a, a.arg, 'parâmetro')
        # valores padrão: o nome do parâmetro já diz o que o número é (aceitos); mutáveis não
        for padrao in no.args.defaults + [d for d in no.args.kw_defaults if d is not None]:
            for filho in ast.walk(padrao):
                self.livres.add(id(filho))
            if isinstance(padrao, (ast.List, ast.Dict, ast.Set)):
                self.anota(padrao, 'F2', ERRO, f'{no.name}(): valor padrão {self.trecho(padrao)} é mutável '
                           '(é o mesmo objeto em todas as chamadas); use None e crie dentro da função')
        corpo = no.body[1:] if doc else no.body
        if corpo:
            tamanho = no.end_lineno - corpo[0].lineno + 1
            if tamanho > TAMANHO_MAXIMO_FUNCAO:
                self.anota(no, 'F1', AVISO, f'a função {no.name}() tem {tamanho} linhas (máximo '
                           f'{TAMANHO_MAXIMO_FUNCAO}): divida em funções menores, cada uma fazendo uma coisa')
        self.pilha.append(no)
        self.generic_visit(no)
        self.pilha.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, no):
        """C3 e N4 do nome da classe."""
        doc = ast.get_docstring(no)
        if not doc or len(doc.strip()) < TAMANHO_MINIMO_DOCSTRING:
            self.anota(no, 'C3', ERRO, f'a classe {no.name} não tem docstring explicando o que ela representa')
        self.confere_nome(no, no.name, 'classe')
        self.pilha.append(no)
        self.generic_visit(no)
        self.pilha.pop()

    # ---------------------------------------------------------------- atribuições
    def visit_Assign(self, no):
        """N2, N3, N6 e os nomes das variáveis."""
        self.confere_atribuicao(no, [n for a in no.targets for n in nomes_alvo(a)], no.targets, no.value)
        self.generic_visit(no)

    def visit_AnnAssign(self, no):
        """O mesmo que visit_Assign, para x: int = 5."""
        self.confere_atribuicao(no, nomes_alvo(no.target), [no.target], no.value)
        self.generic_visit(no)

    def visit_AugAssign(self, no):
        """N3: CONSTANTE += 1 é uma constante mudando."""
        for n in nomes_alvo(no.target):
            if eh_constante(n):
                self.anota(no, 'N3', ERRO, f'{n} muda de valor ({self.trecho(no)}): se muda, não é constante; '
                           'use uma variável em minúsculas')
        if isinstance(no.target, ast.Attribute) and eh_constante(no.target.attr):
            self.anota(no, 'N3', ERRO, f'{no.target.attr} muda de valor ({self.trecho(no)})')
        self.generic_visit(no)

    def confere_atribuicao(self, no, nomes, alvos, valor):
        """Regras de nome e de constante numa atribuição (nomes = os nomes simples que recebem valor)."""
        na_funcao = self.dentro_de_funcao()
        na_classe = bool(self.pilha) and isinstance(self.pilha[-1], ast.ClassDef)
        if not na_funcao and nomes and all(eh_constante(n) for n in nomes) and valor is not None:
            # constante no topo do arquivo ou da classe: aqui os números são bem-vindos
            for filho in ast.walk(valor):
                self.livres.add(id(filho))
            if not na_classe:
                for n in nomes:
                    if self.atribuidos_no_modulo.get(n, 0) > 1:
                        self.anota(no, 'N3', ERRO, f'{n} recebe valor mais de uma vez no arquivo: '
                                   'constante tem um valor só')
            return
        for n in nomes:
            if na_funcao and eh_constante(n):
                funcao = [p for p in self.pilha if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef))][-1]
                globais = {g for c in ast.walk(funcao) if isinstance(c, ast.Global) for g in c.names}
                if n in globais:
                    self.anota(no, 'N3', ERRO, f'{n} muda de valor dentro de {funcao.name}(): se muda, não é '
                               'constante; guarde num atributo do objeto (self.algo)')
                else:
                    self.anota(no, 'N6', AVISO, f'constante {n} criada dentro de {funcao.name}(): suba para o '
                               'topo do arquivo (ou para o constantes.py)')
                    for filho in ast.walk(valor):
                        self.livres.add(id(filho))
            elif not na_funcao and not na_classe and not eh_constante(n) and valor is not None \
                    and eh_literal(valor) and self.atribuidos_no_modulo.get(n, 0) <= 1 and n != '_':
                maiusculo = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', n).upper()
                self.anota(no, 'N2', ERRO, f'"{n} = {self.trecho(valor)}" é um valor fixo: escreva o nome em '
                           f'MAIÚSCULAS ({maiusculo})')
                for filho in ast.walk(valor):
                    self.livres.add(id(filho))
            elif not eh_constante(n):
                self.confere_nome(no, n, 'variável')
        for alvo in alvos:
            if isinstance(alvo, ast.Attribute) and eh_constante(alvo.attr):
                dono = alvo.value
                no_init = na_funcao and self.pilha[-1].name == '__init__' \
                    and isinstance(dono, ast.Name) and dono.id == 'self'
                if not no_init:
                    self.anota(no, 'N3', ERRO, f'{self.trecho(alvo)} muda de valor: constante tem um valor só '
                               '(se precisa mudar, use um nome em minúsculas)')

    # ---------------------------------------------------------------- números
    def visit_Subscript(self, no):
        """Índice simples (lista[3], resultado[-1]) pode ser número; fatias (img[10:240]) não."""
        indice = no.slice.value if isinstance(no.slice, ast.Index) else no.slice   # Python 3.8
        if valor_numerico(indice) is not None:
            for filho in ast.walk(indice):
                self.livres.add(id(filho))
        self.generic_visit(no)

    def visit_BinOp(self, no):
        """x ** 2 e '-' * 40 podem ficar como estão."""
        if isinstance(no.op, ast.Pow) and valor_numerico(no.right) in EXPOENTES_ACEITOS:
            for filho in ast.walk(no.right):
                self.livres.add(id(filho))
        if isinstance(no.op, ast.Mult):
            for a, b in ((no.left, no.right), (no.right, no.left)):
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and valor_numerico(b) is not None:
                    for filho in ast.walk(b):
                        self.livres.add(id(filho))
        self.generic_visit(no)

    def visit_Call(self, no):
        """round(x, 2): o número de casas pode ficar."""
        if isinstance(no.func, ast.Name) and no.func.id == 'round' and len(no.args) == 2:
            for filho in ast.walk(no.args[1]):
                self.livres.add(id(filho))
        self.generic_visit(no)

    def visit_UnaryOp(self, no):
        """-5 é um número só (não 5 com um sinal)."""
        v = valor_numerico(no)
        if v is not None:
            self.confere_numero(no, v)
            return
        self.generic_visit(no)

    def visit_Constant(self, no):
        """N1: número solto."""
        v = valor_numerico(no)
        if v is not None:
            self.confere_numero(no, v)

    def confere_numero(self, no, valor):
        """Anota o número se ele não for aceito naquele lugar (uma mensagem por linha)."""
        if id(no) in self.livres or valor in NUMEROS_ACEITOS:
            return
        # como está escrito no código (0x8B, 1e3...), não como o Python guarda (139, 1000.0)
        self.numeros_por_linha.setdefault(no.lineno, []).append(self.trecho(no) or str(valor))

    # ---------------------------------------------------------------- outros
    def visit_ExceptHandler(self, no):
        """E1 e E2: except sem tipo e except que só tem pass."""
        """E1 e E2."""
        if no.type is None or (isinstance(no.type, ast.Name) and no.type.id == 'BaseException'):
            self.anota(no, 'E1', ERRO, '"except:" sem tipo pega até o Ctrl+C (o programa não para): '
                       'use "except Exception:" ou o erro certo (OSError, ValueError...)')
        if len(no.body) == 1 and isinstance(no.body[0], ast.Pass):
            self.anota(no, 'E2', AVISO, 'except com só "pass" esconde o erro: pelo menos dê um print do erro')
        self.generic_visit(no)

    def visit_ImportFrom(self, no):
        """I1: from modulo import *."""
        """I1."""
        if any(a.name == '*' for a in no.names):
            self.anota(no, 'I1', ERRO, f'"from {no.module} import *": importe só o que usa '
                       '(não dá para saber de onde veio cada nome)')
        self.generic_visit(no)

    def visit_Global(self, no):
        """G1: uso de global."""
        """G1."""
        self.anota(no, 'G1', AVISO, f'"global {", ".join(no.names)}": guarde o valor num objeto (self.algo) '
                   'em vez de numa variável global')
        self.generic_visit(no)

    def fecha_numeros(self):
        """Transforma os números soltos guardados em mensagens (uma por linha)."""
        for linha, valores in sorted(self.numeros_por_linha.items()):
            nums = ', '.join(dict.fromkeys(str(v) for v in valores))
            codigo = ' '.join(self.linhas[linha - 1].split()) if linha <= len(self.linhas) else ''
            codigo = encurta(codigo)
            plural = 'números soltos' if len(valores) > 1 else 'número solto'
            self.anota(linha, 'N1', ERRO, f'{plural} {nums} em "{codigo}": vire constante em MAIÚSCULAS '
                       'no topo do arquivo')


def comentario_eh_codigo(conteudo):
    """Diz se o texto de um comentário (sem o #) é um comando Python: print(...), x = 3, import ..."""
    if conteudo.startswith(('!', '-*-')):
        return False
    try:
        arvore = ast.parse(conteudo)
    except SyntaxError:
        return False
    if len(arvore.body) != 1:
        return False
    cmd = arvore.body[0]
    eh_comando = isinstance(cmd, (ast.Assign, ast.AugAssign, ast.Import, ast.ImportFrom, ast.Return,
                                  ast.Raise, ast.Delete, ast.Global, ast.Break, ast.Continue)) \
        or (isinstance(cmd, ast.Expr) and isinstance(cmd.value, (ast.Call, ast.Await)))
    return eh_comando and ('(' in conteudo or '=' in conteudo
                           or conteudo.startswith(('import', 'from', 'return')))


def codigo_comentado(arquivo, texto):
    """M1: blocos de linhas comentadas que são só código Python.

    Um bloco de comentário que mistura explicação e um exemplo de código (como em
    "# para andar um ladrilho:" / "#     robo.andar_mm(300)") é documentação, não código morto.
    """
    problemas = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(texto).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return problemas
    linhas = texto.splitlines()
    # blocos de linhas seguidas que são só comentário: [primeira, última, [é código?...]]
    blocos = []
    for t in tokens:
        if t.type != tokenize.COMMENT or linhas[t.start[0] - 1][:t.start[1]].strip():
            continue                    # comentário no fim de uma linha de código: não conta
        conteudo = t.string.lstrip('#').strip()
        if RE_ACEITA.search(t.string):
            continue
        linha = t.start[0]
        if blocos and linha - blocos[-1][1] == 1:
            blocos[-1][1] = linha
        else:
            blocos.append([linha, linha, []])
        if conteudo:
            blocos[-1][2].append(comentario_eh_codigo(conteudo))
    for ini, fim, eh_codigo in blocos:
        if eh_codigo and all(eh_codigo):
            onde = f'linha {ini}' if ini == fim else f'linhas {ini} a {fim}'
            problemas.append({'arquivo': arquivo, 'linha': ini, 'regra': 'M1', 'nivel': AVISO,
                              'texto': f'código comentado ({onde}): apague; o git guarda a versão antiga'})
    return problemas


def confere_arquivo(caminho, nome):
    """Confere um arquivo .py e devolve a lista de problemas (cada um um dicionário)."""
    with open(caminho, 'rb') as f:
        bruto = f.read()
    texto = bruto.decode('utf-8-sig', errors='replace')
    try:
        arvore = ast.parse(texto, filename=nome)
    except SyntaxError as erro:
        return [{'arquivo': nome, 'linha': erro.lineno or 1, 'regra': 'S1', 'nivel': ERRO,
                 'texto': f'o arquivo não compila: {erro.msg}'}]
    c = Conferencia(nome, texto)
    c.visit(arvore)
    c.fecha_numeros()
    return sorted(c.problemas + codigo_comentado(nome, texto), key=lambda p: (p['linha'], p['regra']))


def lista_arquivos(pasta, incluir_libs):
    """Todos os .py da pasta e das subpastas, menos as pastas ignoradas (caminhos com /)."""
    achados = []
    for raiz, pastas, arquivos in os.walk(pasta):
        rel = os.path.relpath(raiz, pasta).replace('\\', '/')
        pastas[:] = sorted(p for p in pastas if p not in PASTAS_IGNORADAS and (incluir_libs or p != PASTA_LIBS))
        for a in sorted(arquivos):
            if a.endswith('.py') and a != ESTE_ARQUIVO:     # o aluno pode copiar este arquivo para o projeto
                achados.append(a if rel == '.' else f'{rel}/{a}')
    return achados


def confere_pasta(pasta, so=None, incluir_libs=False):
    """Confere a pasta (ou só os arquivos da lista 'so') e devolve (arquivos conferidos, problemas)."""
    nomes = [n.replace('\\', '/') for n in so] if so else lista_arquivos(pasta, incluir_libs)
    nomes = [n for n in nomes if n.endswith('.py') and os.path.isfile(os.path.join(pasta, n))]
    problemas = []
    for n in nomes:
        problemas += confere_arquivo(os.path.join(pasta, n), n)
    return nomes, problemas


def resumo(nomes, problemas):
    """Texto com a contagem de erros e avisos por arquivo e por regra."""
    linhas = []
    for n in nomes:
        dele = [p for p in problemas if p['arquivo'] == n]
        if not dele:
            linhas.append(f'  {n}: tudo certo')
            continue
        regras = {}
        for p in dele:
            regras[p['regra']] = regras.get(p['regra'], 0) + 1
        e = sum(1 for p in dele if p['nivel'] == ERRO)
        linhas.append(f'  {n}: {e} erro(s), {len(dele) - e} aviso(s) — '
                      + ', '.join(f'{r} {q}' for r, q in sorted(regras.items())))
    return '\n'.join(linhas)


def main():
    """Lê as opções da linha de comando, confere e mostra o resultado."""
    if hasattr(sys.stdout, 'reconfigure'):          # não existe quando a saída não é texto
        sys.stdout.reconfigure(errors='replace')
    args = sys.argv[1:]
    opcoes = {a for a in args if a.startswith('--')}
    resto = [a for a in args if not a.startswith('--')]
    if not resto or '--ajuda' in opcoes or '--help' in opcoes:
        print(__doc__)
        return 0
    pasta, so = resto[0], resto[1:]
    if not os.path.isdir(pasta):
        print(f'Pasta não encontrada: {pasta}')
        return 2
    nomes, problemas = confere_pasta(pasta, so, '--incluir-libs' in opcoes)
    if '--so-erros' in opcoes:
        problemas = [p for p in problemas if p['nivel'] == ERRO]
    erros = sum(1 for p in problemas if p['nivel'] == ERRO)
    avisos = len(problemas) - erros
    if '--json' in opcoes:
        print(json.dumps({'arquivos': nomes, 'erros': erros, 'avisos': avisos, 'problemas': problemas},
                         ensure_ascii=False, indent=1))
        return 1 if erros else 0
    print(f'Padrão de código: {len(nomes)} arquivo(s) conferido(s) em {os.path.abspath(pasta)}')
    if '--resumo' in opcoes:
        print(resumo(nomes, problemas))
    else:
        atual = None
        for p in problemas:
            if p['arquivo'] != atual:
                atual = p['arquivo']
                print(f'\n{atual}')
            print(f'  {p["nivel"]:5} linha {p["linha"]:<4} [{p["regra"]}] {p["texto"]}')
    print(f'\nResultado: {erros} erro(s), {avisos} aviso(s).'
          + (' Tudo dentro do padrão!' if not problemas else f' As regras: {ENDERECO_REGRAS}'))
    return 1 if erros else 0


if __name__ == '__main__':
    sys.exit(main())
