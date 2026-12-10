# -*- coding: utf-8 -*-
"""
passe_forte.py - dois tipos de passe com a mesma tecla.

• Carregar e largar logo a tecla do passe (Z, ou a escolhida nas definições; A no comando) = passe
  normal, como sempre.
• Manter a tecla carrega uma barrinha por cima do jogador (até CARGA_MAX_S segundos). Ao largar sai um
  passe forte: mais rápido e para colegas mais longe, mas mais difícil de dominar por quem o recebe
  (ball.PASSE_FORTE_FORCA e ball._dominar). Se se mantiver a tecla muito tempo, o passe sai sozinho.
• No jogo online o convidado manda a força junto com o passe; a IA também faz passes fortes quando
  o colega está longe (ai.py).
"""
import pygame

from ball import PASSE_FORCA, PASSE_FORTE_FORCA

PASSE_NORMAL = PASSE_FORCA
TOQUE_S = 0.15            # até aqui é um toque: passe normal
CARGA_MAX_S = 0.6         # carga completa (passe mais forte)
LARGAR_SOZINHO_S = 1.0    # a tecla presa há mais do que isto: o passe sai sozinho


def forca_da_carga(carga: float) -> float:
    """Segundos com a tecla premida -> força do passe."""
    if carga < TOQUE_S:
        return PASSE_NORMAL
    k = min(1.0, (carga - TOQUE_S) / (CARGA_MAX_S - TOQUE_S))
    return PASSE_NORMAL + 0.55 * (PASSE_FORTE_FORCA - PASSE_NORMAL) + k * 0.45 * (PASSE_FORTE_FORCA - PASSE_NORMAL)


class PasseForteMixin:

    def _passe_reiniciar(self):
        self._passe_carga = None          # segundos com a tecla premida (None = não está a carregar)
        self._passe_quem = None

    def _passe_premir(self, jogador=None, sem_bola: bool = False) -> bool:
        """Tecla do passe premida. True se começou a carregar (o passe sai ao largar)."""
        j = jogador or self.jogador_humano
        if not sem_bola and (j is None or not j.tem_bola or not self.jogo_ativo):
            return False
        self._passe_carga, self._passe_quem = 0.0, j
        return True

    def _passe_largar(self):
        """Tecla do passe largada: devolve a força do passe (ou None se não estava a carregar)."""
        carga = getattr(self, "_passe_carga", None)
        self._passe_carga = None
        if carga is None:
            return None
        return forca_da_carga(carga)

    def _passe_update(self, dt: float):
        if getattr(self, "_passe_carga", None) is None:
            return
        j = self._passe_quem
        if j is not None and (not j.tem_bola or not self.jogo_ativo):
            self._passe_carga = None          # perdeu a bola enquanto carregava
            return
        self._passe_carga += dt
        if self._passe_carga >= LARGAR_SOZINHO_S and j is not None:
            forca = self._passe_largar()
            self._acao_passe(j, forca)

    def _desenhar_carga_passe(self, screen):
        """Barrinha por cima do jogador enquanto se mantém a tecla do passe."""
        carga = getattr(self, "_passe_carga", None)
        j = getattr(self, "_passe_quem", None)
        if carga is None or j is None or carga < 0.08:
            return
        cam = self.rink.camera
        sx, sy = cam.projetar(j.pos_x, j.pos_y)
        k = cam.escala(j.pos_y)
        w = round(46 * k)
        x, y = round(sx - w / 2), round(sy - 78 * k)
        cheio = min(1.0, carga / CARGA_MAX_S)
        pygame.draw.rect(screen, (10, 14, 24), (x - 2, y - 2, w + 4, 9), border_radius=4)
        cor = (90, 170, 255) if carga < TOQUE_S else ((255, 200, 60) if cheio < 1 else (255, 120, 60))
        pygame.draw.rect(screen, cor, (x, y, max(2, round(w * cheio)), 5), border_radius=3)
