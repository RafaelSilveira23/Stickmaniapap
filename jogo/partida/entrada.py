# -*- coding: utf-8 -*-
"""
entrada.py - entrada das equipas antes do apito inicial, como numa transmissão de televisão.

  1. ENTRAR (ENTRAR_S): os jogadores de campo entram em fila pela porta do banco (a meio da tabela
     de cima) e vão para o meio do ringue, cada equipa do seu lado da linha do meio;
  2. ALINHADOS (ALINHAR_S): ficam virados para a bancada, aparece uma faixa com os dois emblemas e o
     nome da competição, e o público aplaude mais alto;
  3. POSIÇÕES (POSICOES_S): cada um vai para o seu lugar e começa a bola de saída, como sempre.
Qualquer tecla, botão ou clique salta a entrada. Não há entrada no jogo online, no modo teste nem
no tutorial (lá o jogo tem de começar logo). Para os testes automáticos: STICKMANIA_SEM_ENTRADA=1.
"""
import math
import os

import pygame

from componentes import texto, fonte
from sons import som

ENTRAR_S, ALINHAR_S, POSICOES_S = 1.8, 1.6, 1.0
ESPACO_FILA = 58                 # distância entre os jogadores alinhados (px)


class EntradaMixin:

    def _entrada_iniciar(self):
        """Chamado no primeiro frame de cada partida (depois de se saber se é online, teste...)."""
        self._entrada = None
        if (self.online or self.modo_teste or getattr(self, "_desempate", None) is not None
                or os.environ.get("STICKMANIA_SEM_ENTRADA") == "1"):        # testes automáticos
            return
        r = self.rink.rect
        porta = (float(r.centerx), float(r.top + 24))
        jogadores = []
        for equipa, grupo, lado in (("azul", self.equipa_azul, -1), ("vermelho", self.equipa_vermelha, 1)):
            for k, j in enumerate(grupo):
                linha = (r.centerx + lado * (60 + k * ESPACO_FILA), float(r.centery + 40))
                jogadores.append({"j": j, "fim": (j.pos_x, j.pos_y), "linha": linha,
                                  "atraso": k * 0.18 + (0.08 if equipa == "vermelho" else 0.0)})
                j.pos_x, j.pos_y = porta
        self._entrada = {"t": 0.0, "jogadores": jogadores, "porta": porta}
        som.tocar("publico_uh", 0.7)
        self._msg_timer = 0.0

    def _entrada_ativa(self) -> bool:
        return getattr(self, "_entrada", None) is not None

    def _entrada_saltar(self):
        """Acaba já: todos nos seus lugares."""
        e = self._entrada
        if e is None:
            return
        for d in e["jogadores"]:
            j = d["j"]
            j.pos_x, j.pos_y = d["fim"]
            j.rect.center = (round(j.pos_x), round(j.pos_y))
        self._entrada = None

    def _entrada_evento(self, event) -> bool:
        if not self._entrada_ativa() or event.type == pygame.QUIT:
            return False
        if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) and self._entrada["t"] > 0.2:
            self._entrada_saltar()
        return event.type in (pygame.KEYDOWN, pygame.KEYUP, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)

    def _entrada_update(self, dt: float):
        e = self._entrada
        e["t"] += dt
        t = e["t"]
        total = ENTRAR_S + ALINHAR_S + POSICOES_S
        if t >= total:
            self._entrada_saltar()
            return
        self._msg_timer = 0.0
        if abs(t - ENTRAR_S) < dt:
            som.tocar("publico_uh", 1.0)          # aplauso quando ficam alinhados
        for d in e["jogadores"]:
            j = d["j"]
            if t < ENTRAR_S:
                k = max(0.0, min(1.0, (t - d["atraso"]) / max(0.3, ENTRAR_S - d["atraso"])))
                a, b = e["porta"], d["linha"]
            elif t < ENTRAR_S + ALINHAR_S:
                k, a, b = 1.0, d["linha"], d["linha"]
            else:
                k = min(1.0, (t - ENTRAR_S - ALINHAR_S) / POSICOES_S)
                a, b = d["linha"], d["fim"]
            k = 1 - (1 - k) ** 2                     # abranda ao chegar
            x = a[0] + (b[0] - a[0]) * k
            y = a[1] + (b[1] - a[1]) * k
            a_andar = math.hypot(x - j.pos_x, y - j.pos_y) > 0.3
            if a_andar:
                j._virado_esq = x < j.pos_x
            elif ENTRAR_S <= t < ENTRAR_S + ALINHAR_S:
                j._virado_esq = j.equipa == "vermelho"    # alinhados, virados um para o outro
            j.pos_x, j.pos_y = x, y
            j.rect.center = (round(x), round(y))
            j._anim.estado = "correr" if a_andar else "parado"
            j._anim.update(dt)
            j._compor_imagem()

    def _entrada_desenhar(self, screen):
        e = getattr(self, "_entrada", None)
        if e is None:
            return
        t = e["t"]
        if t < ENTRAR_S * 0.6:
            return
        alfa = min(1.0, (t - ENTRAR_S * 0.6) / 0.4)
        from team import obter_info_equipa, carregar_logo_equipa
        info_c, info_f = obter_info_equipa(self.equipa_casa_id), obter_info_equipa(self.equipa_fora_id)
        if self.modo_jogador:
            comp = "CARREIRA DE JOGADOR"
        elif getattr(self, "eliminatoria", False):
            comp = "TAÇA EUROPEIA"
        elif self.modo_carreira:
            comp = "CAMPEONATO"
        elif self.dois_jogadores:
            comp = "JOGO A DOIS"
        else:
            comp = "JOGO RÁPIDO"
        caixa = pygame.Rect(0, 0, 640, 92)
        caixa.midtop = (screen.get_width() // 2, self.rink.rect.top + 40)
        faixa = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(faixa, (8, 12, 28, round(225 * alfa)), faixa.get_rect(), border_radius=18)
        pygame.draw.rect(faixa, (255, 205, 70, round(255 * alfa)), faixa.get_rect(), 2, border_radius=18)
        screen.blit(faixa, caixa)
        for eq, x in ((self.equipa_casa_id, caixa.left + 52), (self.equipa_fora_id, caixa.right - 52)):
            logo = carregar_logo_equipa(eq, (60, 60))
            if logo:
                logo.set_alpha(round(255 * alfa))
                screen.blit(logo, logo.get_rect(center=(x, caixa.centery)))
        img = fonte(24).render(f"{info_c['nome']}  vs  {info_f['nome']}", True, (255, 255, 255))
        img.set_alpha(round(255 * alfa))
        screen.blit(img, img.get_rect(center=(caixa.centerx, caixa.centery - 12)))
        texto(screen, comp, 13, (255, 215, 90), (caixa.centerx, caixa.centery + 20))
        texto(screen, "qualquer tecla para saltar", 11, (170, 185, 220), (caixa.centerx, caixa.bottom + 12),
              negrito=False)
