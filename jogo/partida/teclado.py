# -*- coding: utf-8 -*-
"""
teclado.py - escolher as teclas do jogo (Definições -> Controlos).

Esquemas:
  • Clássico: WASD ou setas para mexer e as ações em Z, X, C, V, F, SHIFT (bom com as setas,
    porque a mão esquerda fica nas letras de baixo);
  • WASD + mão direita: a mão esquerda mexe (WASD, SHIFT ou ESPAÇO para o sprint) e a direita faz as
    ações em J, K, L, I, O (como nos jogos de PC, sem ter de largar o WASD para passar ou rematar);
  • À medida: cada ação na tecla que quiseres (escolhe-se nas definições).
Mexer é sempre com WASD ou com as setas.

Como funciona: tal como o comando (comando.py), as teclas escolhidas são "traduzidas" para as teclas
que o jogo já usa (Z = passe, X = remate, ...). Assim o jogo, o remate na primeira pessoa, o tutorial
e o online não precisam de mudar. Só se traduz durante a partida (não nos menus) e não no jogo a dois
no mesmo PC, onde cada jogador tem as teclas fixas (dois_jogadores.py).
"""
import pygame

ACOES = ("sprint", "trocar", "passe", "remate", "finta", "roleta", "substituir", "tatica")
NOMES = {"sprint": "Sprint (correr mais rápido)", "trocar": "Trocar de jogador",
         "passe": "Passe", "remate": "Remate na primeira pessoa", "finta": "Finta",
         "roleta": "Roleta", "substituir": "Substituição", "tatica": "Mudar a tática"}

NOME_CURTO = {"sprint": "Sprint", "trocar": "Trocar", "passe": "Passe", "remate": "Remate", "finta": "Finta",
              "roleta": "Roleta", "substituir": "Substituição", "tatica": "Tática"}

# A tecla que o jogo "entende" para cada ação
CANONICA = {"sprint": pygame.K_LSHIFT, "trocar": pygame.K_c, "passe": pygame.K_z, "remate": pygame.K_x,
            "finta": pygame.K_v, "roleta": pygame.K_f, "substituir": pygame.K_b, "tatica": pygame.K_q}
# Teclas que o jogo pergunta se estão premidas -> ação (para o teclas() do comando.py)
_PREMIDA = {pygame.K_LSHIFT: "sprint", pygame.K_RSHIFT: "sprint", pygame.K_c: "trocar",
            pygame.K_SPACE: "trocar", pygame.K_TAB: "trocar", pygame.K_z: "passe", pygame.K_x: "remate",
            pygame.K_v: "finta", pygame.K_f: "roleta", pygame.K_b: "substituir", pygame.K_q: "tatica"}

ESQUEMAS = {
    "classico": {"sprint": (pygame.K_LSHIFT, pygame.K_RSHIFT), "trocar": (pygame.K_c, pygame.K_TAB, pygame.K_SPACE),
                 "passe": (pygame.K_z,), "remate": (pygame.K_x,), "finta": (pygame.K_v,),
                 "roleta": (pygame.K_f,), "substituir": (pygame.K_b,), "tatica": (pygame.K_q,)},
    "mao_direita": {"sprint": (pygame.K_LSHIFT, pygame.K_SPACE), "trocar": (pygame.K_l,),
                    "passe": (pygame.K_j,), "remate": (pygame.K_k,), "finta": (pygame.K_i,),
                    "roleta": (pygame.K_o,), "substituir": (pygame.K_b,), "tatica": (pygame.K_q,)},
}
ORDEM_ESQUEMAS = ("classico", "mao_direita", "medida")
NOME_ESQUEMA = {"classico": "CLÁSSICO", "mao_direita": "WASD + J K L", "medida": "À MEDIDA"}

MOVIMENTO = (pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d,
             pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT)
# Teclas que não se podem escolher: mexer, pausa, confirmar/voltar, G (guardar o golo) e as teclas F
RESERVADAS = set(MOVIMENTO) | {pygame.K_ESCAPE, pygame.K_p, pygame.K_m, pygame.K_RETURN, pygame.K_KP_ENTER,
                                pygame.K_BACKSPACE, pygame.K_g, pygame.K_LMETA, pygame.K_RMETA, pygame.K_CAPSLOCK} | \
    {getattr(pygame, f"K_F{i}") for i in range(1, 16)}

_NOMES_TECLAS = {pygame.K_LSHIFT: "SHIFT", pygame.K_RSHIFT: "SHIFT DIR.", pygame.K_SPACE: "ESPAÇO",
                 pygame.K_LCTRL: "CTRL", pygame.K_RCTRL: "CTRL DIR.", pygame.K_LALT: "ALT",
                 pygame.K_RALT: "ALT GR", pygame.K_TAB: "TAB", pygame.K_COMMA: "VÍRGULA",
                 pygame.K_PERIOD: "PONTO", pygame.K_MINUS: "HÍFEN", pygame.K_DELETE: "DELETE",
                 pygame.K_INSERT: "INSERT", pygame.K_HOME: "HOME", pygame.K_END: "END",
                 pygame.K_PAGEUP: "PG UP", pygame.K_PAGEDOWN: "PG DOWN"}

esquema = "classico"
teclas = {a: tuple(t) for a, t in ESQUEMAS["classico"].items()}   # ação -> teclas (a 1.ª é a que aparece)
_fisica = {}          # tecla carregada -> ação
_suspenso = False     # jogo a dois no mesmo PC: o jogador 1 usa sempre as teclas clássicas


def _refazer():
    global _fisica
    _fisica = {k: a for a, ks in teclas.items() for k in ks}


_refazer()


# ---------------------------------------------------------------------- #
# Escolher e gravar                                                        #
# ---------------------------------------------------------------------- #

def escolher_esquema(nome: str):
    """Clássico ou mão direita: põe as teclas desse esquema. À medida: fica com as atuais."""
    global esquema, teclas
    if nome in ESQUEMAS:
        teclas = {a: tuple(t) for a, t in ESQUEMAS[nome].items()}
    esquema = nome if nome in ORDEM_ESQUEMAS else "classico"
    _refazer()


def mudar_tecla(acao: str, tecla: int) -> str | None:
    """Põe a ação nesta tecla. Se outra ação a usava, as duas trocam. Devolve um aviso ou None."""
    global esquema
    if tecla in RESERVADAS:
        return "Essa tecla não pode ser usada (mexer, pausa, menus ou guardar golos)"
    antes = teclas[acao]
    aviso = None
    outra = _fisica.get(tecla)
    if outra is not None and outra != acao:
        resto = tuple(k for k in teclas[outra] if k != tecla)
        teclas[outra] = resto or antes[:1]
        aviso = f"{NOME_CURTO[outra]} passou para {nome_tecla(teclas[outra][0])}"
    teclas[acao] = (tecla,)
    esquema = "medida"
    _refazer()
    return aviso


def para_gravar() -> dict:
    return {"esquema": esquema, "teclas": {a: list(ks) for a, ks in teclas.items()}}


def carregar(dados):
    """Lê o que está no definicoes.json (se vier estragado, fica o clássico)."""
    if not isinstance(dados, dict):
        escolher_esquema("classico")
        return
    nome = dados.get("esquema", "classico")
    if nome == "medida":
        global esquema, teclas
        novas = {}
        for a in ACOES:
            ks = dados.get("teclas", {}).get(a) if isinstance(dados.get("teclas"), dict) else None
            ks = tuple(int(k) for k in ks if isinstance(k, int) and k not in RESERVADAS) if isinstance(ks, list) else ()
            novas[a] = ks or ESQUEMAS["classico"][a]
        usadas = [k for ks in novas.values() for k in ks]
        if len(usadas) != len(set(usadas)):          # duas ações na mesma tecla: volta ao clássico
            escolher_esquema("classico")
            return
        teclas, esquema = novas, "medida"
        _refazer()
    else:
        escolher_esquema(nome)


# ---------------------------------------------------------------------- #
# Tradução (durante a partida)                                             #
# ---------------------------------------------------------------------- #

def suspender(ativo: bool):
    """No jogo a dois as teclas escolhidas não contam (o jogador 2 usa as setas e as da direita)."""
    global _suspenso
    _suspenso = bool(ativo)


def traduzir(evento):
    """Evento de tecla do teclado -> evento com a tecla que o jogo entende (ou None para o ignorar)."""
    if _suspenso or evento.type not in (pygame.KEYDOWN, pygame.KEYUP) or getattr(evento, "comando", False):
        return evento
    acao = _fisica.get(evento.key)
    if acao is not None:
        canonica = CANONICA[acao]
        if canonica == evento.key:
            return evento
        return pygame.event.Event(evento.type, key=canonica, mod=getattr(evento, "mod", 0),
                                  unicode="", scancode=0)
    if evento.key in _PREMIDA:
        return None              # tecla de uma ação que agora está noutra tecla
    return evento


def premida(base, tecla: int):
    """Para o comando.teclas(): a tecla 'tecla' (das que o jogo usa) conta como premida?
    Devolve None se não é uma tecla de ação (aí conta o teclado normal)."""
    acao = _PREMIDA.get(tecla)
    if acao is None or _suspenso:
        return None
    return any(base[k] for k in teclas[acao])


# ---------------------------------------------------------------------- #
# Nomes para mostrar no ecrã                                               #
# ---------------------------------------------------------------------- #

def nome_tecla(k: int) -> str:
    if k in _NOMES_TECLAS:
        return _NOMES_TECLAS[k]
    try:
        n = pygame.key.name(k)
    except Exception:
        n = ""
    return (n or "?").upper()


def nome(acao: str, todas: bool = False) -> str:
    """'Z' ou, com todas=True, 'C / TAB / ESPAÇO'."""
    ks = (ESQUEMAS["classico"] if _suspenso else teclas).get(acao, ())
    nomes = []
    for k in (ks if todas else ks[:1]):
        n = nome_tecla(k)
        if n == "SHIFT DIR." and "SHIFT" in nomes:
            continue
        nomes.append(n)
    return "  /  ".join(nomes) or "?"


def formatar(txt: str) -> str:
    """Troca {passe}, {remate}, ... pelo nome da tecla escolhida."""
    try:
        return txt.format(**{a: nome(a) for a in ACOES})
    except (KeyError, IndexError, ValueError):
        return txt
