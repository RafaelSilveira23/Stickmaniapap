# -*- coding: utf-8 -*-
"""
intervalo.py - ecrã do INTERVALO, entre a 1.ª e a 2.ª parte.

O jogo pára e aparece um resumo: o resultado, os golos (minuto e quem marcou), os remates de cada
equipa e a energia dos teus jogadores (as barras do cansaço, substituicoes.py). Por baixo:
  • TROCAR JOGADOR (tecla B): sai o teu jogador mais cansado e entra um do banco;
  • MUDAR TÁTICA (tecla Q): equilibrado, pressão alta ou defender (taticas.py);
  • CONTINUAR (ENTER, ESPAÇO ou ESC), ou passa sozinho ao fim de ESPERA_S segundos.
Não aparece no jogo online (o outro jogador está à espera) nem no modo teste.
"""
import pygame

from settings import WIDTH
from componentes import texto, painel_vidro, COR_TEXTO, COR_TEXTO_SUAVE, COR_DESTAQUE
from team import obter_info_equipa, carregar_logo_equipa

ESPERA_S = 20.0


class IntervaloMixin:

    def _intervalo_abrir(self):
        if self.online or self.modo_teste:
            self._intervalo = None
            return
        self._intervalo = {"t": 0.0}
        self._msg_timer = 0.0                     # as faixas de mensagem ficariam por cima do resumo
        self._falta_timer = 0.0

    def _intervalo_ativo(self) -> bool:
        return getattr(self, "_intervalo", None) is not None

    def _intervalo_fechar(self):
        self._intervalo = None

    def _intervalo_botoes(self):
        caixa = self._intervalo_caixa()
        nomes = (("trocar", "TROCAR JOGADOR  (B)"), ("tatica", "MUDAR TÁTICA  (Q)"), ("continuar", "CONTINUAR  (ENTER)"))
        bw, gap = 240, 14
        x0 = caixa.centerx - (3 * bw + 2 * gap) // 2
        return [(acao, nome, pygame.Rect(x0 + k * (bw + gap), caixa.bottom - 66, bw, 46))
                for k, (acao, nome) in enumerate(nomes)]

    @staticmethod
    def _intervalo_caixa():
        return pygame.Rect(WIDTH // 2 - 430, 70, 860, 520)

    def _intervalo_acao(self, acao: str):
        if acao == "trocar":
            self._sub_manual()
        elif acao == "tatica":
            self._tatica_tecla("azul")
        elif acao == "continuar":
            self._intervalo_fechar()

    def _intervalo_evento(self, event) -> bool:
        """Enquanto o intervalo está aberto, trata as teclas e cliques (True = tratado)."""
        if not self._intervalo_ativo() or event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
                self._intervalo_acao("continuar")
            elif event.key == pygame.K_b:
                self._intervalo_acao("trocar")
            elif event.key == pygame.K_q:
                self._intervalo_acao("tatica")
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for acao, _n, r in self._intervalo_botoes():
                if r.collidepoint(event.pos):
                    self._intervalo_acao(acao)
            return True
        return event.type in (pygame.KEYUP, pygame.MOUSEBUTTONUP)

    def _intervalo_update(self, dt: float):
        self._intervalo["t"] += dt
        self._msg_timer = 0.0
        self._falta_timer = 0.0
        if self._intervalo["t"] >= ESPERA_S:
            self._intervalo_fechar()

    def _intervalo_desenhar(self):
        if not self._intervalo_ativo():
            return
        s = self.screen
        sombra = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 160))
        s.blit(sombra, (0, 0))
        caixa = self._intervalo_caixa()
        painel_vidro(s, caixa, 22, 236, (90, 130, 210))
        texto(s, "INTERVALO", 34, COR_TEXTO, (caixa.centerx, caixa.top + 38), sombra=True)
        info_c, info_f = obter_info_equipa(self.equipa_casa_id), obter_info_equipa(self.equipa_fora_id)
        # Resultado
        for eq_id, x in ((self.equipa_casa_id, caixa.centerx - 150), (self.equipa_fora_id, caixa.centerx + 150)):
            logo = carregar_logo_equipa(eq_id, (54, 54))
            if logo:
                s.blit(logo, logo.get_rect(center=(x, caixa.top + 96)))
        texto(s, f"{self.golos_azul}  -  {self.golos_vermelho}", 40, (255, 255, 255), (caixa.centerx, caixa.top + 96),
              sombra=True)
        texto(s, info_c["nome"], 15, COR_TEXTO_SUAVE, (caixa.centerx - 150, caixa.top + 136))
        texto(s, info_f["nome"], 15, COR_TEXTO_SUAVE, (caixa.centerx + 150, caixa.top + 136))
        # Golos de cada equipa
        for equipa, x in (("azul", caixa.centerx - 150), ("vermelho", caixa.centerx + 150)):
            golos = [m for m in getattr(self, "marcadores", []) if m["equipa"] == equipa]
            for k, m in enumerate(golos[:4]):
                texto(s, f"{m['minuto']}'  {m['nome'] or 'Golo'}", 13, (220, 230, 250), (x, caixa.top + 160 + k * 18),
                      negrito=False)
        # Remates
        st = self.stats_jogo
        y = caixa.top + 250
        texto(s, "REMATES", 12, COR_DESTAQUE, (caixa.centerx, y))
        texto(s, f"{st['azul']['remates']}", 20, COR_TEXTO, (caixa.centerx - 150, y))
        texto(s, f"{st['vermelho']['remates']}", 20, COR_TEXTO, (caixa.centerx + 150, y))
        # Energia dos teus jogadores
        y = caixa.top + 290
        texto(s, "A ENERGIA DA TUA EQUIPA", 12, COR_DESTAQUE, (caixa.centerx, y))
        try:
            from substituicoes import cor_energia
        except ImportError:
            cor_energia = None
        jogadores = list(self.equipa_azul)
        for k, j in enumerate(jogadores[:4]):
            col, lin = k % 2, k // 2
            x = caixa.left + 90 + col * 380
            yy = y + 30 + lin * 34
            texto(s, f"{j.numero}  {j.nome}", 14, COR_TEXTO, (x, yy), ancora="midleft", negrito=False)
            barra = pygame.Rect(x + 190, yy - 5, 130, 10)
            pygame.draw.rect(s, (22, 30, 56), barra, border_radius=5)
            e = max(0.0, min(1.0, getattr(j, "energia", 1.0)))
            cor = cor_energia(e) if cor_energia else (80, 200, 120)
            pygame.draw.rect(s, cor, (barra.left, barra.top, max(3, round(barra.width * e)), barra.height),
                             border_radius=5)
            texto(s, f"{round(e * 100)}%", 12, COR_TEXTO_SUAVE, (barra.right + 26, yy), negrito=False)
        tatica = getattr(self, "tatica", {}).get("azul", "equilibrado")
        nome_t = {"equilibrado": "EQUILIBRADO", "pressao": "PRESSÃO ALTA", "defender": "DEFENDER"}.get(tatica, tatica)
        texto(s, f"Tática: {nome_t}", 13, (190, 210, 245), (caixa.centerx, caixa.bottom - 92), negrito=False)
        mpos = pygame.mouse.get_pos()
        for acao, nome, r in self._intervalo_botoes():
            por_cima = r.collidepoint(mpos)
            cor = (40, 190, 100) if acao == "continuar" else ((60, 110, 220) if por_cima else (30, 46, 90))
            pygame.draw.rect(s, cor, r, border_radius=12)
            pygame.draw.rect(s, (140, 180, 255), r, 2, border_radius=12)
            texto(s, nome, 15, (255, 255, 255), r.center)
        falta = max(0, int(ESPERA_S - self._intervalo["t"]))
        texto(s, f"A 2.ª parte começa sozinha daqui a {falta} s", 11, COR_TEXTO_SUAVE,
              (caixa.centerx, caixa.bottom - 12), negrito=False)
