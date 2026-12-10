# -*- coding: utf-8 -*-
"""
treino_livre.py - MODO TESTE -> TREINO LIVRE.

Só o teu jogador, a bola e os dois guarda-redes, sem relógio e sem faltas. Ao contrário dos outros
treinos, depois de um remate a bola não volta sozinha para um sítio novo: continuas a jogar de onde
estás.
  • R  põe a bola nos teus pés (onde estiveres);
  • T  muda o guarda-redes adversário: PARADO (não se mexe), NORMAL ou DIFÍCIL;
  • no canto há um contador de remates, golos, percentagem e a velocidade do último remate em km/h.
"""
import pygame

from componentes import texto

MODOS_GR = ("normal", "dificil", "parado")
NOME_GR = {"parado": "PARADO", "normal": "NORMAL", "dificil": "DIFÍCIL"}
LARGURA_RINGUE_M = 40.0          # um ringue de hóquei em patins tem cerca de 40 m de comprimento


class TreinoLivreMixin:

    def _livre_ativo(self) -> bool:
        return self.modo_teste and getattr(self, "teste_variante", "") == "livre"

    def _livre_iniciar(self):
        self._livre_gr = "normal"
        self.teste["ultimo_kmh"] = None
        self._livre_aplicar_gr()

    def _livre_kmh(self, velocidade_px: float) -> int:
        """Velocidade da bola em px/s -> km/h (o ringue do jogo tem a largura de um ringue a sério)."""
        metros_por_px = LARGURA_RINGUE_M / max(1, self.rink.rect.width)
        return round(velocidade_px * metros_por_px * 3.6)

    def _livre_bola_nos_pes(self):
        j = self.jogador_humano
        self._teste_espera = 0.0
        self.bola.repor((j.pos_x, j.pos_y))
        self.bola.definir_dono(j)
        j.tem_bola = True
        self.bola.seguir_jogador(j)

    def _livre_mudar_gr(self):
        self._livre_gr = MODOS_GR[(MODOS_GR.index(self._livre_gr) + 1) % len(MODOS_GR)]
        self._livre_aplicar_gr()
        self._msg_texto = f"GUARDA-REDES: {NOME_GR[self._livre_gr]}"
        self._msg_timer, self._msg_equipa = 1.4, "vermelho"

    def _livre_aplicar_gr(self):
        gr = self.gr_vermelho
        if self._livre_gr == "parado":
            gr.definir_dificuldade("facil")
            gr.speed, gr.p_estirada, gr.reacao, gr.antecipacao, gr.saida = 0, 0.0, 9.0, 0.0, 0
            gr.pos_y = float(self.rink.rect.centery)
        else:
            gr.definir_dificuldade(self._livre_gr)

    def _livre_update(self, dt: float):
        """Depois de uma stickada a bola fica onde ficou; ao fim de um bocadinho volta aos teus pés
        só se entrou na baliza (golo) ou se o guarda-redes a agarrou."""
        if self._teste_espera > 0:
            self._teste_espera -= dt
            if self._teste_espera <= 0:
                dono = self.bola.dono
                if dono is None or dono is self.gr_vermelho or dono is getattr(self, "gr_azul", None):
                    self._livre_bola_nos_pes()

    def _livre_desenhar(self, screen):
        if not self._livre_ativo():
            return
        t = self.teste
        pct = round(100 * t["golos"] / t["remates"]) if t["remates"] else 0
        kmh = t.get("ultimo_kmh")
        linhas = [("TREINO LIVRE", (255, 215, 90)),
                  (f"Golos {t['golos']} de {t['remates']}  •  {pct} %", (235, 242, 255)),
                  (f"Último remate: {kmh} km/h" if kmh else "Último remate: —", (190, 215, 255)),
                  (f"Guarda-redes: {NOME_GR[self._livre_gr]}  (T)", (190, 215, 255)),
                  ("R  bola nos pés", (150, 170, 215))]
        caixa = pygame.Rect(24, 90, 250, 22 + 21 * len(linhas))
        fundo = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(fundo, (8, 14, 30, 210), fundo.get_rect(), border_radius=12)
        screen.blit(fundo, caixa)
        pygame.draw.rect(screen, (90, 120, 190), caixa, 1, border_radius=12)
        for k, (txt, cor) in enumerate(linhas):
            texto(screen, txt, 15 if k == 0 else 13, cor, (caixa.left + 14, caixa.top + 20 + k * 21),
                  ancora="midleft", negrito=k == 0)
