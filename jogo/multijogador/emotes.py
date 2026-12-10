# -*- coding: utf-8 -*-
"""
emotes.py - emotes rápidos no jogo online.

As teclas 1, 2, 3 e 4 mandam uma de quatro mensagens fixas ao adversário: «Boa!», «Uff!», «Que golo!»
e «GG». Aparecem num balão por baixo do nome da equipa de quem a mandou, no marcador, nos dois
computadores, durante DURACAO_S segundos. No máximo uma a cada INTERVALO_S segundos, para não
encher o ecrã. Não há texto escrito à mão: só estas quatro, para ser seguro para toda a gente.
A tecla 0 esconde (ou volta a mostrar) os emotes do adversário; a escolha fica nas definições.
A mensagem vai dentro das mensagens «jogo» que o servidor passa sem ler, por isso o servidor não muda.
"""
import pygame

from componentes import fonte
from sons import som

EMOTES = ("Boa!", "Uff!", "Que golo!", "GG")
TECLAS = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
          pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2, pygame.K_KP4: 3}
DURACAO_S = 2.0
INTERVALO_S = 3.0


class EmotesMixin:

    def _emotes_reiniciar(self):
        self._emotes = {}                  # equipa -> [índice do emote, tempo que falta]
        self._emote_espera = 0.0

    def _minha_equipa_online(self) -> str:
        return "azul" if self.online == "anfitriao" else "vermelho"

    def _emote_tecla(self, key) -> bool:
        """Teclas 1-4 (mandar) e 0 (esconder os do adversário). True se tratou a tecla."""
        if key in (pygame.K_0, pygame.K_KP0):
            self.esconder_emotes = not getattr(self, "esconder_emotes", False)
            self._msg_texto = ("Emotes do adversário escondidos (0 para mostrar)" if self.esconder_emotes
                               else "Emotes do adversário visíveis")
            self._msg_timer, self._msg_equipa = 1.6, self._minha_equipa_online()
            self._gravar_definicoes()
            return True
        if key not in TECLAS:
            return False
        if not hasattr(self, "_emotes"):
            self._emotes_reiniciar()
        if self._emote_espera > 0:
            return True
        i = TECLAS[key]
        self._emote_espera = INTERVALO_S
        self._emotes[self._minha_equipa_online()] = [i, DURACAO_S]
        if self.ligacao is not None:
            self.ligacao.enviar({"t": "emote", "i": i})
        som.ui("mover")
        return True

    def _emote_receber(self, msg: dict):
        i = msg.get("i")
        if not isinstance(i, int) or not 0 <= i < len(EMOTES) or getattr(self, "esconder_emotes", False):
            return
        if not hasattr(self, "_emotes"):
            self._emotes_reiniciar()
        outra = "vermelho" if self._minha_equipa_online() == "azul" else "azul"
        self._emotes[outra] = [i, DURACAO_S]
        som.ui("mover")

    def _emotes_update(self, dt: float):
        if not hasattr(self, "_emotes"):
            self._emotes_reiniciar()
        self._emote_espera = max(0.0, self._emote_espera - dt)
        for equipa in list(self._emotes):
            self._emotes[equipa][1] -= dt
            if self._emotes[equipa][1] <= 0:
                del self._emotes[equipa]

    def _emotes_desenhar(self, screen):
        if not self.online or not getattr(self, "_emotes", None):
            return
        hud = self.hud
        x0 = (screen.get_width() - hud.PLACAR_W) // 2
        y = hud.PLACAR_Y + hud.PLACAR_H + 6
        for equipa, (i, t) in self._emotes.items():
            cx = x0 + hud.LADO_W // 2 if equipa == "azul" else x0 + hud.PLACAR_W - hud.LADO_W // 2
            alfa = min(1.0, t / 0.3, (DURACAO_S - t) / 0.15 + 0.3)
            img = fonte(17).render(EMOTES[i], True, (20, 24, 40))
            caixa = pygame.Rect(0, 0, img.get_width() + 30, 34)
            caixa.midtop = (cx, y + round(6 * (1 - min(1.0, (DURACAO_S - t) / 0.15))))
            balao = pygame.Surface((caixa.width, caixa.height + 8), pygame.SRCALPHA)
            pygame.draw.rect(balao, (255, 255, 255, round(240 * alfa)), (0, 8, caixa.width, caixa.height),
                             border_radius=16)
            pygame.draw.polygon(balao, (255, 255, 255, round(240 * alfa)),
                                [(caixa.width // 2 - 7, 9), (caixa.width // 2 + 7, 9), (caixa.width // 2, 0)])
            screen.blit(balao, (caixa.left, caixa.top - 8))
            img.set_alpha(round(255 * alfa))
            screen.blit(img, img.get_rect(center=caixa.center))
