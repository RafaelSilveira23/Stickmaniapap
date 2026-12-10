# -*- coding: utf-8 -*-
"""ajuda.py - o que os testes precisam: o jogo sem janela, sem som, sem internet e sem gravar nada."""
import os
import sys
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"          # sem janela
os.environ["SDL_AUDIODRIVER"] = "dummy"          # sem som
os.environ["STICKMANIA_SEM_ATUALIZACOES"] = "1"  # não vai ao GitHub ver a versão
os.environ["STICKMANIA_SEM_ENTRADA"] = "1"       # sem a entrada das equipas (o jogo começa logo)

PASTA_JOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jogo")
if PASTA_JOGO not in sys.path:
    sys.path.insert(0, PASTA_JOGO)
import caminhos  # noqa: E402,F401  (junta as subpastas do jogo ao sys.path)

PASTA_TEMP = tempfile.mkdtemp(prefix="stickmania_testes_")


def novo_jogo():
    """Um Game pronto a usar, que não grava definições, contas nem nuvem."""
    import pygame
    import game as G
    import comando
    g = G.Game()
    g.conta.gravar = lambda *a, **k: None
    g._nuvem_tick = lambda dt: None
    g._online_presenca = lambda dt: None
    g._gravar_definicoes = lambda: None
    g._DURACAO_TRANSICAO = 0
    comando._comandos = []
    _ = pygame
    return g


def correr(g, frames: int, dt: float = 1 / 60):
    for _ in range(frames):
        g.handle_events()
        g.update(dt)


def tecla(k, tipo=None):
    import pygame
    pygame.event.post(pygame.event.Event(tipo or pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0))
