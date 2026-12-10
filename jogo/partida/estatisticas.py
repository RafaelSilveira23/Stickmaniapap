# -*- coding: utf-8 -*-
"""
estatisticas.py - números de cada jogador, mapa dos remates e o melhor em campo.

As estatísticas das equipas (remates, defesas, posse e faltas) já existiam (game.estatisticas_jogo).
Este módulo junta:
  • por jogador: golos, remates, passes certos e bolas recuperadas. Vê-se quem tem a bola em cada
    frame (como na carreira de jogador): passa de um jogador para um colega = passe certo; de um
    adversário para ele = bola recuperada;
  • o mapa dos remates: o sítio do ringue de onde saiu cada remate e se deu golo;
  • o MELHOR EM CAMPO: uma nota feita com golos, remates, passes e recuperações (+ um pouco a quem
    ganhou), como nos jornais desportivos.
O ecrã do fim do jogo tem um separador ESTATÍSTICAS que mostra tudo isto (menu.EcraFimJogo).
"""
GOLO_PERTO_S = 5.0
POSSE_MIN = 0.25            # segundos com a bola para contar como posse (passe certo ou recuperação)          # um golo conta para o último remate da equipa feito há menos disto
PESOS = {"golos": 3.0, "remates": 0.6, "passes": 0.25, "recuperacoes": 0.7}


def _jogador_de_campo(j) -> bool:
    return hasattr(j, "equipa") and hasattr(j, "nome") and j.__class__.__name__ != "Goalkeeper"


class EstatisticasMixin:

    def _est_reiniciar(self):
        self.est_jogadores = {}          # (equipa, nome) -> {"golos", "remates", "passes", "recuperacoes"}
        self.remates_mapa = []           # [equipa, x, y, tempo, golo?]
        self._est_dono_ant = None
        self._est_seg = None
        self._est_t = 0.0

    def _est(self, j) -> dict:
        chave = (j.equipa, j.nome)
        if chave not in self.est_jogadores:
            self.est_jogadores[chave] = {"golos": 0, "remates": 0, "passes": 0, "recuperacoes": 0,
                                         "numero": getattr(j, "numero", 0)}
        return self.est_jogadores[chave]

    # ------------------------------------------------------------------ #
    # Contar                                                               #
    # ------------------------------------------------------------------ #

    def _est_seguir(self, dt: float):
        """
        A cada frame com o jogo a andar: quem tem a bola agora. Uma posse só conta se durar pelo menos
        POSSE_MIN segundos: numa disputa a bola salta de um stick para o outro várias vezes num segundo,
        e isso não são recuperações. Quando uma posse acaba, olha-se para quem a tinha antes:
          colega -> ele      = passe certo do colega
          adversário -> ele  = bola recuperada
        O guarda-redes não entra nas contas (nem passa nem recupera).
        """
        if not hasattr(self, "est_jogadores"):
            self._est_reiniciar()
        self._est_t += dt
        dono = self.bola.dono
        if dono is self._est_dono_ant:
            return
        self._est_dono_ant = dono
        if dono is not None and not _jogador_de_campo(dono):
            self._est_seg = (None, None, self._est_t)     # o guarda-redes ficou com ela: a jogada acabou
            return
        seg = getattr(self, "_est_seg", None)            # (dono real anterior, dono atual, desde quando)
        if seg is not None and seg[1] is not None and self._est_t - seg[2] >= POSSE_MIN:
            ant, atual = seg[0], seg[1]
            if ant is not None and ant is not atual:
                if ant.equipa == atual.equipa:
                    self._est(ant)["passes"] += 1
                else:
                    self._est(atual)["recuperacoes"] += 1
            real = atual
        else:
            real = seg[0] if seg is not None else None   # posse curta demais: fica o dono anterior
        if dono is not None:
            self._est_seg = (real, dono, self._est_t)
        else:
            self._est_seg = (real, None, self._est_t)

    def _est_remate(self, j, x: float = None, y: float = None):
        """Um remate de j (no sítio onde ele está, ou em x, y)."""
        if j is None or not hasattr(j, "equipa"):
            return
        if not hasattr(self, "est_jogadores"):
            self._est_reiniciar()
        self._est(j)["remates"] += 1
        self._est_seg = (None, None, self._est_t)         # um remate acaba a jogada (o ressalto não é passe)
        self.remates_mapa.append([j.equipa, float(j.pos_x if x is None else x),
                                  float(j.pos_y if y is None else y), self._est_t, False])

    def _est_golo(self, equipa: str, marcador):
        if not hasattr(self, "est_jogadores"):
            self._est_reiniciar()
        if marcador is not None and hasattr(marcador, "nome"):
            self._est(marcador)["golos"] += 1
        # O golo é do último remate desta equipa (se foi há pouco); senão marca-se onde está quem marcou
        for r in reversed(self.remates_mapa):
            if r[0] == equipa and not r[4] and self._est_t - r[3] <= GOLO_PERTO_S:
                r[4] = True
                return
        if marcador is not None and hasattr(marcador, "pos_x"):
            self.remates_mapa.append([equipa, float(marcador.pos_x), float(marcador.pos_y), self._est_t, True])

    # ------------------------------------------------------------------ #
    # Resultados                                                           #
    # ------------------------------------------------------------------ #

    def remates_a_baliza(self, equipa: str) -> int:
        """Golos da equipa + defesas que o guarda-redes adversário fez."""
        outra = "vermelho" if equipa == "azul" else "azul"
        golos = self.golos_azul if equipa == "azul" else self.golos_vermelho
        return golos + self.stats_jogo[outra]["defesas"]

    def melhor_em_campo(self):
        """(nome, equipa, nota de 0 a 10, estatísticas) ou None se ninguém fez nada."""
        if not getattr(self, "est_jogadores", None):
            return None
        venceu = ("azul" if self.golos_azul > self.golos_vermelho else
                  "vermelho" if self.golos_vermelho > self.golos_azul else None)
        melhor = None
        for (equipa, nome), st in self.est_jogadores.items():
            pontos = sum(PESOS[k] * st[k] for k in PESOS) + (1.0 if equipa == venceu else 0.0)
            if melhor is None or pontos > melhor[0]:
                melhor = (pontos, nome, equipa, st)
        if melhor is None or melhor[0] <= 0:
            return None
        nota = min(10.0, 6.0 + melhor[0] * 0.45)
        return melhor[1], melhor[2], round(nota, 1), melhor[3]

    def jogadores_da_equipa(self, equipa: str, n: int = 4) -> list:
        """Os n jogadores da equipa com mais acontecimentos: [(nome, estatísticas)]."""
        lista = [(nome, st) for (eq, nome), st in getattr(self, "est_jogadores", {}).items() if eq == equipa]
        lista.sort(key=lambda t: -sum(PESOS[k] * t[1][k] for k in PESOS))
        return lista[:n]


def desenhar_mapa_remates(s, game, rect, cor_casa, cor_fora):
    """Mini ringue visto de cima, com um ponto por remate (cheio e com aro = golo)."""
    import pygame
    from componentes import texto
    pygame.draw.rect(s, (14, 24, 44), rect, border_radius=18)
    pygame.draw.rect(s, (90, 120, 180), rect, 2, border_radius=18)
    pygame.draw.line(s, (70, 95, 150), (rect.centerx, rect.top + 4), (rect.centerx, rect.bottom - 4), 2)
    pygame.draw.circle(s, (70, 95, 150), rect.center, round(rect.height * 0.16), 2)
    r = game.rink.rect
    esq, dir_ = game.rink.linha_golo_esq_x, game.rink.linha_golo_dir_x
    # Balizas e áreas
    for gx in (esq, dir_):
        bx = rect.left + (gx - r.left) / r.width * rect.width
        area_w = rect.width * 0.12
        area = pygame.Rect(0, 0, area_w, rect.height * 0.5)
        area.center = (bx + (area_w / 2 if gx == esq else -area_w / 2), rect.centery)
        pygame.draw.rect(s, (70, 95, 150), area, 2)
        pygame.draw.line(s, (230, 80, 80), (bx, rect.centery - 10), (bx, rect.centery + 10), 4)

    def ponto(x, y):
        return (round(rect.left + (x - r.left) / r.width * rect.width),
                round(rect.top + (y - r.top) / r.height * rect.height))

    golos = 0
    for equipa, x, y, _t, golo in getattr(game, "remates_mapa", []):
        p = ponto(x, y)
        cor = cor_casa if equipa == "azul" else cor_fora
        if golo:
            golos += 1
            pygame.draw.circle(s, (255, 255, 255), p, 9)
            pygame.draw.circle(s, cor, p, 7)
            pygame.draw.circle(s, (60, 220, 120), p, 11, 2)
        else:
            pygame.draw.circle(s, (10, 14, 26), p, 6)
            pygame.draw.circle(s, cor, p, 5)
    n = len(getattr(game, "remates_mapa", []))
    texto(s, f"MAPA DOS REMATES  •  {n} remates  •  {golos} golos (aro verde)", 11, (170, 190, 230),
          (rect.centerx, rect.bottom + 14), negrito=False)
    # Para que lado ataca cada equipa
    texto(s, "◄ ataca", 10, cor_casa, (rect.left + 34, rect.top - 10), negrito=False)
    texto(s, "ataca ►", 10, cor_fora, (rect.right - 34, rect.top - 10), negrito=False)
