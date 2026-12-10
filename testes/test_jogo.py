# -*- coding: utf-8 -*-
"""Testes do jogo no ringue: bola de saída, passe forte, estatísticas, intervalo e penáltis."""
import pygame

from ajuda import novo_jogo, correr, tecla


def test_bola_de_saida_para_o_jogo():
    g = novo_jogo()
    g.iniciar_partida("fc_porto", "benfica")
    t0 = g.tempo_restante
    correr(g, 120)
    assert g._bola_parada is not None and g._bola_parada.get("saida")
    assert g.tempo_restante == t0                      # o relógio não anda antes de se jogar a bola
    g._acao_passe()
    correr(g, 60)
    assert g._bola_parada is None and g.tempo_restante < t0


def test_passe_toque_e_passe_forte():
    import ball
    saidas = []                                        # velocidade com que a bola sai do stick
    original = ball.Ball.libertar

    def libertar(self, velocidade, dono_anterior=None, passe=False):
        saidas.append(velocidade.length())
        original(self, velocidade, dono_anterior, passe)
    ball.Ball.libertar = libertar
    try:
        _passe_toque_e_forte(saidas)
    finally:
        ball.Ball.libertar = original


def _passe_toque_e_forte(saidas):
    g = novo_jogo()
    g.iniciar_partida("fc_porto", "benfica")
    correr(g, 5)
    tecla(pygame.K_z); correr(g, 2); tecla(pygame.K_z, pygame.KEYUP); correr(g, 1)
    assert 390 <= saidas[-1] <= 410 and g.bola.foi_passe                  # toque: passe normal
    correr(g, 40)
    h = g.jogador_humano
    for p in g.equipa_vermelha:
        p.pos_x, p.pos_y = g.rink.rect.left + 120, g.rink.rect.top + 60
    g._bola_parada = None
    g.bola.dono = h; h.tem_bola = True
    h.pos_x, h.pos_y = g.rink.rect.right - 250, g.rink.rect.centery
    correr(g, 2)
    tecla(pygame.K_z); correr(g, 40); tecla(pygame.K_z, pygame.KEYUP); correr(g, 1)
    assert saidas[-1] > 560                                               # manter: passe forte


def test_estatisticas_somam_certo():
    g = novo_jogo()
    g.iniciar_partida("fc_porto", "benfica")
    correr(g, 5)
    g._acao_passe()
    correr(g, 60 * 90)
    golos = sum(st["golos"] for st in g.est_jogadores.values())
    assert golos == g.golos_azul + g.golos_vermelho
    remates = g.stats_jogo["azul"]["remates"] + g.stats_jogo["vermelho"]["remates"]
    assert sum(st["remates"] for st in g.est_jogadores.values()) == remates
    assert len(g.remates_mapa) >= remates


def test_intervalo_para_o_relogio():
    g = novo_jogo()
    g.iniciar_partida("fc_porto", "benfica")
    correr(g, 5)
    g._acao_passe()
    correr(g, 30)
    g.tempo_restante = 0.01
    correr(g, 3)
    assert g._intervalo_ativo() and g.parte == 2
    t0 = g.tempo_restante
    correr(g, 60)
    assert g.tempo_restante == t0
    tecla(pygame.K_RETURN); correr(g, 3)
    assert not g._intervalo_ativo()
    assert g._bola_parada is not None and g._bola_parada.get("saida")


def test_penaltis_decidem_a_eliminatoria():
    import random
    random.seed(1)
    g = novo_jogo()
    g.repeticao_golos = False
    g.iniciar_partida("fc_porto", "benfica")
    g.eliminatoria = True
    g.efeitos.ativo = False
    correr(g, 5)
    g._acao_passe()
    g.parte, g.tempo_restante, g.golos_azul, g.golos_vermelho = 2, 0.5, 2, 2
    correr(g, 60)
    assert g.nome_parte().startswith("PROLONG")
    g._bola_parada = None; g.tempo_restante = 0.5; correr(g, 60)
    g._bola_parada = None; g.tempo_restante = 0.5; g.golos_azul = g.golos_vermelho = 2; correr(g, 60)
    assert g._desempate is not None                    # empatado no fim do prolongamento: penáltis
    frames = 0
    while not g.fim_jogo and frames < 60 * 200:
        if g.remate_pov is not None:
            g.remate_pov.terminado = True
            g.remate_pov.resultado = {"resultado": random.choice(("golo", "golo", "defesa")), "u": 10.0, "u_gr": -5.0}
        correr(g, 1)
        frames += 1
    assert g.fim_jogo and g.penaltis_resultado is not None
    assert g.penaltis_resultado[0] != g.penaltis_resultado[1]
    assert (g.golos_azul, g.golos_vermelho) == (2, 2)  # os penáltis não contam no resultado
