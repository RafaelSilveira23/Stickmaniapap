# -*- coding: utf-8 -*-
"""
daltonico.py - modo para daltónicos (Definições -> «Modo para daltónicos»).

Quem é daltónico tem dificuldade em distinguir certas cores; o caso mais comum é o vermelho do verde
(por exemplo SL Benfica contra Sporting CP). Com o modo ligado:
  • as equipas jogam de AZUL (casa) e LARANJA (visitante), em vez das cores dos clubes: azul e laranja
    distinguem-se bem nos três tipos mais comuns de daltonismo (cores.definir_equipamentos);
  • cada jogador de campo tem um símbolo nos pés: CÍRCULO para a equipa da casa e TRIÂNGULO para a
    visitante, por isso as equipas distinguem-se mesmo sem cores;
  • as barrinhas de energia mostram também a percentagem em número.
"""
import pygame

from componentes import fonte

COR_CASA = (30, 110, 235)
COR_FORA = (245, 140, 20)


def kits_daltonicos():
    casa = {"principal": COR_CASA, "secundaria": (245, 245, 245), "padrao": "liso", "alternativo": False}
    fora = {"principal": COR_FORA, "secundaria": (25, 25, 35), "padrao": "liso", "alternativo": False}
    return casa, fora


class DaltonicoMixin:

    def _daltonico_desenhar(self, screen):
        """Símbolo nos pés de cada jogador de campo (círculo = casa, triângulo = visitante)."""
        if not getattr(self, "daltonico", False):
            return
        cam = self.rink.camera
        for j in self.todos_jogadores:
            sx, sy = cam.projetar(j.pos_x, j.pos_y)
            k = cam.escala(j.pos_y)
            cx, cy, r = round(sx - 20 * k), round(sy + 2 * k), max(4, round(6 * k))
            if j.equipa == "azul":
                pygame.draw.circle(screen, (10, 14, 24), (cx, cy), r + 2)
                pygame.draw.circle(screen, (255, 255, 255), (cx, cy), r)
            else:
                pontos = [(cx, cy - r - 1), (cx - r - 1, cy + r), (cx + r + 1, cy + r)]
                pygame.draw.polygon(screen, (10, 14, 24), [(x, y + 2) for x, y in pontos])
                pygame.draw.polygon(screen, (255, 255, 255), pontos)
                pygame.draw.polygon(screen, (10, 14, 24), pontos, 1)

    def _daltonico_numero_energia(self, screen, j, x: int, y: int):
        """Percentagem ao lado das barrinhas de energia (substituicoes._desenhar_energia)."""
        if getattr(self, "daltonico", False):
            img = fonte(11).render(f"{round(j.energia * 100)}", True, (255, 255, 255))
            screen.blit(img, (x, y - 4))
