# -*- coding: utf-8 -*-
"""
golos_menu.py - galeria «GOLOS GUARDADOS» (botão redondo com o «play», por baixo da taça das
conquistas, no menu principal).

• Na repetição de um golo carrega-se em G para o guardar (repeticao.py e golos_guardados.py).
• A galeria mostra os golos guardados em cartões com uma imagem pequena, o resultado, quem marcou e
  quando. ENTER ou clique: vê o golo; DELETE (duas vezes) ou o × do cartão: apaga.
• A ver um golo: o lance passa outra vez com a mesma repetição do jogo (câmara lenta antes do golo)
  e repete-se sozinho. ← →  golo anterior / seguinte,  ESPAÇO  pausa,  ESC  volta à galeria.
"""
import math
import os
import time

import pygame

from settings import WIDTH, HEIGHT, HUD_BAIXO_Y
from componentes import texto, fonte, ListaBotoes, painel_vidro, COR_TEXTO, COR_TEXTO_SUAVE, COR_DESTAQUE
from graficos import icone, gradiente_radial, luz
from cores import misturar
from menu import BotaoMenu, _fundo_arena
from team import carregar_logo_equipa
import golos_guardados
from repeticao import REP_LENTO, REP_LENTO_ANTES

VERDE = (60, 200, 120)
COLUNAS, LINHAS_VISIVEIS = 4, 2
CARTAO_W, CARTAO_H, ESPACO = 260, 214, 20
ESPERA_REPETIR = 1.2          # a ver um golo: pausa no fim antes de passar outra vez


def _texto_cortado(txt: str, tamanho: int, largura: int, negrito: bool = True) -> str:
    f = fonte(tamanho, negrito)
    if f.size(txt)[0] <= largura:
        return txt
    while txt and f.size(txt + "…")[0] > largura:
        txt = txt[:-1]
    return txt + "…"


def _descricao(meta: dict) -> tuple[str, str, str]:
    """(resultado, quem marcou, modo e data) para os cartões e para o ecrã do golo."""
    resultado = f"{meta.get('nome_casa', '?')}  {meta.get('golos_casa', 0)} - {meta.get('golos_fora', 0)}  {meta.get('nome_fora', '?')}"
    quem = meta.get("marcador") or "Golo"
    if meta.get("marcador"):
        quem = f"Golo de {quem}"
    if meta.get("minuto"):
        quem += f"  •  {meta['minuto']}'"
    data = time.strftime("%d/%m/%Y", time.localtime(meta.get("data", 0))) if meta.get("data") else ""
    return resultado, quem, "  •  ".join(t for t in (meta.get("modo", ""), data) if t)


class EcraGolos:
    def __init__(self, screen: pygame.Surface, golos: list, arena=None):
        self.screen = screen
        self.golos = golos
        self.arena = arena
        self.t = 0.0
        self.foco = 0
        self.linha0 = 0                       # primeira linha de cartões à vista
        self.apagar_pedido = None             # (índice, tempo): carrega outra vez para apagar
        self.aviso, self._aviso_t = "", 0.0
        total_w = COLUNAS * CARTAO_W + (COLUNAS - 1) * ESPACO
        self.x0 = (WIDTH - total_w) // 2
        self.y0 = 138
        self.lista = ListaBotoes([BotaoMenu((WIDTH // 2 - 140, HEIGHT - 70, 280, 50), "VOLTAR", "", "voltar",
                                            (60, 170, 110), "casa", seta=False, tamanho=18)])
        self.lista.foco = 0
        self._logos = {}

    # ------------------------------------------------------------------ #
    def avisar(self, txt: str):
        self.aviso, self._aviso_t = txt, 3.0

    def _rect(self, i: int):
        lin, col = divmod(i, COLUNAS)
        lin -= self.linha0
        if not 0 <= lin < LINHAS_VISIVEIS:
            return None
        return pygame.Rect(self.x0 + col * (CARTAO_W + ESPACO), self.y0 + lin * (CARTAO_H + ESPACO),
                           CARTAO_W, CARTAO_H)

    def _rect_apagar(self, r: pygame.Rect) -> pygame.Rect:
        b = pygame.Rect(0, 0, 28, 28)
        b.topright = (r.right - 8, r.top + 8)
        return b

    def _mostrar(self, i: int):
        """Põe o cartão i à vista (desce ou sobe as linhas)."""
        lin = i // COLUNAS
        if lin < self.linha0:
            self.linha0 = lin
        elif lin >= self.linha0 + LINHAS_VISIVEIS:
            self.linha0 = lin - LINHAS_VISIVEIS + 1

    def _pedir_apagar(self, i: int):
        agora = time.time()
        if self.apagar_pedido and self.apagar_pedido[0] == i and agora - self.apagar_pedido[1] < 3.0:
            self.apagar_pedido = None
            return ("apagar", i)
        self.apagar_pedido = (i, agora)
        self.avisar("Carrega outra vez para apagar este golo")
        return "mover"

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            return "sair"
        n = len(self.golos)
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return "voltar"
            if n == 0:
                return self.lista.handle_event(event)
            passos = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1,
                      pygame.K_UP: -COLUNAS, pygame.K_w: -COLUNAS, pygame.K_DOWN: COLUNAS, pygame.K_s: COLUNAS}
            if k in passos:
                self.foco = max(0, min(n - 1, self.foco + passos[k]))
                self._mostrar(self.foco)
                self.apagar_pedido = None
                return "mover"
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return ("ver", self.foco)
            if k in (pygame.K_DELETE, pygame.K_x):
                return self._pedir_apagar(self.foco)
        if event.type == pygame.MOUSEWHEEL and n:
            ultima = max(0, (n - 1) // COLUNAS - LINHAS_VISIVEIS + 1)
            self.linha0 = max(0, min(ultima, self.linha0 - event.y))
            return None
        if event.type == pygame.MOUSEMOTION:
            for i in range(n):
                r = self._rect(i)
                if r is not None and r.collidepoint(event.pos):
                    self.foco = i
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i in range(n):
                r = self._rect(i)
                if r is not None and r.collidepoint(event.pos):
                    self.foco = i
                    if self._rect_apagar(r).collidepoint(event.pos):
                        return self._pedir_apagar(i)
                    return ("ver", i)
        return self.lista.handle_event(event)

    def update(self, dt: float):
        self.t += dt
        self._aviso_t = max(0.0, self._aviso_t - dt)
        for i, b in enumerate(self.lista.botoes):
            b.animar(dt, i == self.lista.foco)

    # ------------------------------------------------------------------ #
    def _logo(self, equipa_id, tam=26):
        if equipa_id not in self._logos:
            try:
                self._logos[equipa_id] = carregar_logo_equipa(equipa_id, (tam, tam))
            except Exception:
                self._logos[equipa_id] = None
        return self._logos[equipa_id]

    def _cartao(self, s, i: int, r: pygame.Rect):
        g = self.golos[i]
        meta = g["meta"]
        focado = i == self.foco
        fundo = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(fundo, (60, 200, 120, 34) if focado else (255, 255, 255, 10), fundo.get_rect(),
                         border_radius=12)
        s.blit(fundo, r)
        # Imagem pequena
        img_r = pygame.Rect(r.left + 6, r.top + 6, r.width - 12, round((r.width - 12) * 9 / 16))
        if g.get("miniatura") is not None:
            mini = g["miniatura"]
            if mini.get_size() != img_r.size:
                mini = pygame.transform.smoothscale(mini, img_r.size)
                g["miniatura"] = mini
            s.blit(mini, img_r)
        else:
            pygame.draw.rect(s, (24, 34, 62), img_r, border_radius=8)
        if focado:
            # «play» por cima da imagem
            c = img_r.center
            pygame.draw.circle(s, (0, 0, 0), (c[0] + 1, c[1] + 2), 24)
            pygame.draw.circle(s, VERDE, c, 24)
            ic = icone("jogar", 26, (255, 255, 255))
            s.blit(ic, ic.get_rect(center=(c[0] + 2, c[1])))
        pygame.draw.rect(s, VERDE if focado else (60, 72, 105), r, 2 if focado else 1, border_radius=12)
        # Textos
        resultado, quem, modo = _descricao(meta)
        y = img_r.bottom + 16
        lx = r.left + 12
        for eq in (meta.get("casa"), meta.get("fora")):
            logo = self._logo(eq)
            if logo is not None:
                s.blit(logo, logo.get_rect(midleft=(lx, y)))
            lx += 26
        txt = f"{meta.get('golos_casa', 0)} - {meta.get('golos_fora', 0)}"
        texto(s, txt, 17, (255, 255, 255), (r.left + 70, y), ancora="midleft")
        texto(s, _texto_cortado(meta.get("parte", ""), 11, 110, False), 11, COR_TEXTO_SUAVE,
              (r.right - 12, y), ancora="midright", negrito=False)
        texto(s, _texto_cortado(quem, 13, r.width - 24), 13, (230, 238, 255), (r.left + 12, y + 22),
              ancora="midleft")
        texto(s, _texto_cortado(modo, 11, r.width - 24, False), 11, COR_TEXTO_SUAVE, (r.left + 12, y + 40),
              ancora="midleft", negrito=False)
        # Apagar (o × aparece no cartão com o foco)
        if focado:
            b = self._rect_apagar(r)
            pedido = self.apagar_pedido is not None and self.apagar_pedido[0] == i
            pygame.draw.circle(s, (0, 0, 0), (b.centerx + 1, b.centery + 2), 14)
            pygame.draw.circle(s, (220, 60, 60) if pedido else (40, 48, 76), b.center, 14)
            pygame.draw.circle(s, (255, 255, 255), b.center, 14, 1)
            for d in (-1, 1):
                pygame.draw.line(s, (255, 255, 255), (b.centerx - 5, b.centery - 5 * d),
                                 (b.centerx + 5, b.centery + 5 * d), 2)

    def draw(self):
        s = self.screen
        s.blit(_fundo_arena(self.arena), (0, 0))
        brilho = luz(900, 500, VERDE, 30)
        s.blit(brilho, brilho.get_rect(center=(WIDTH // 2, 330)), special_flags=pygame.BLEND_RGB_ADD)
        ic = icone("jogar", 34, VERDE)
        s.blit(ic, ic.get_rect(center=(WIDTH // 2, 38)))
        texto(s, "GOLOS GUARDADOS", 34, COR_TEXTO, (WIDTH // 2, 84), sombra=True)
        n = len(self.golos)
        sub = (f"{n} de {golos_guardados.MAX_GOLOS} golos  •  na repetição de um golo carrega em G para o guardar"
               if n else "")
        texto(s, sub, 13, COR_TEXTO_SUAVE, (WIDTH // 2, 112), negrito=False)
        if n == 0:
            caixa = pygame.Rect(WIDTH // 2 - 330, 230, 660, 200)
            painel_vidro(s, caixa, 20, 220, (60, 130, 95))
            ic = icone("jogar", 54, (90, 110, 150))
            s.blit(ic, ic.get_rect(center=(caixa.centerx, caixa.top + 58)))
            texto(s, "Ainda não guardaste nenhum golo", 20, COR_TEXTO, (caixa.centerx, caixa.top + 116))
            texto(s, "Depois de marcares, durante a repetição do golo, carrega em G.", 14, COR_TEXTO_SUAVE,
                  (caixa.centerx, caixa.top + 148), negrito=False)
        else:
            for i in range(n):
                r = self._rect(i)
                if r is not None:
                    self._cartao(s, i, r)
            # Há mais cartões para cima / para baixo
            linhas = (n - 1) // COLUNAS + 1
            if self.linha0 > 0:
                texto(s, "▲", 16, COR_TEXTO_SUAVE, (WIDTH // 2, self.y0 - 12))
            if self.linha0 + LINHAS_VISIVEIS < linhas:
                texto(s, "▼  mais golos", 13, COR_TEXTO_SUAVE,
                      (WIDTH // 2, self.y0 + LINHAS_VISIVEIS * (CARTAO_H + ESPACO) - 8), negrito=False)
        if self._aviso_t > 0:
            img = fonte(14).render(self.aviso, True, (255, 215, 90))
            img.set_alpha(int(255 * min(1.0, self._aviso_t / 0.4)))
            s.blit(img, img.get_rect(center=(WIDTH // 2, HEIGHT - 92)))
        self.lista.draw(s)
        texto(s, "setas  escolher     ENTER  ver     DELETE  apagar     ESC  voltar", 12, (120, 145, 195),
              (WIDTH // 2, HEIGHT - 12), negrito=False)


class BotaoGolos:
    """Botão redondo com um «play», por baixo da taça das conquistas. Mostra quantos golos há guardados."""

    def __init__(self, centro=(WIDTH - 50, 184), raio: int = 28):
        self.centro = centro
        self.raio = raio
        self.rect = pygame.Rect(0, 0, raio * 2, raio * 2)
        self.rect.center = centro
        self.acao = "golos"
        self.k = 0.0
        self._n, self._n_t = 0, -10.0

    def por_cima(self, pos) -> bool:
        return math.dist(pos, self.centro) <= self.raio + 4

    def animar(self, dt: float, focado: bool):
        self.k += ((1.0 if focado else 0.0) - self.k) * min(1.0, dt * 12)

    def _contar(self) -> int:
        agora = time.time()
        if agora - self._n_t > 2.0:                 # contar os ficheiros não é preciso a cada frame
            self._n_t = agora
            try:
                self._n = sum(f.endswith(".zip") for f in os.listdir(golos_guardados.PASTA_GOLOS))
            except OSError:
                self._n = 0
        return self._n

    def draw(self, surf, _mpos=None, focado: bool = False):
        k = self.k
        cx, cy = self.centro
        if k > 0.02:
            halo = gradiente_radial(self.raio * 4, self.raio * 4, VERDE, int(110 * k))
            surf.blit(halo, halo.get_rect(center=self.centro))
        pygame.draw.circle(surf, (0, 0, 0), (cx + 2, cy + 4), self.raio)
        pygame.draw.circle(surf, misturar((18, 28, 56), (30, 120, 70), k), self.centro, self.raio)
        pygame.draw.circle(surf, misturar((90, 150, 115), (170, 255, 200), k), self.centro, self.raio, 2)
        ic = icone("jogar", 26, misturar((150, 230, 180), (255, 255, 255), k))
        surf.blit(ic, ic.get_rect(center=(cx + 2, cy)))
        n = self._contar()
        if n:
            b = (cx + self.raio - 6, cy - self.raio + 6)
            pygame.draw.circle(surf, (40, 160, 90), b, 11)
            pygame.draw.circle(surf, (255, 255, 255), b, 11, 1)
            texto(surf, str(n), 12, (255, 255, 255), b)
        if k > 0.05:
            img = fonte(14).render("GOLOS GUARDADOS", True, (255, 255, 255))
            caixa = pygame.Rect(0, 0, img.get_width() + 24, 30)
            caixa.midright = (cx - self.raio - 10 + round(10 * (1 - k)), cy)
            etiqueta = pygame.Surface(caixa.size, pygame.SRCALPHA)
            pygame.draw.rect(etiqueta, (16, 52, 34, 230), etiqueta.get_rect(), border_radius=15)
            pygame.draw.rect(etiqueta, (90, 200, 130, 255), etiqueta.get_rect(), 1, border_radius=15)
            etiqueta.set_alpha(int(255 * k))
            surf.blit(etiqueta, caixa)
            img.set_alpha(int(255 * k))
            surf.blit(img, img.get_rect(center=caixa.center))


class GolosMixin:
    """Estados do Game: "golos" (a galeria) e "golo_ver" (a ver um golo)."""

    def abrir_golos(self, foco: int = 0):
        self.ecra_golos = EcraGolos(self.screen, golos_guardados.listar(), arena=self.rink._surf)
        if self.ecra_golos.golos:
            self.ecra_golos.foco = max(0, min(foco, len(self.ecra_golos.golos) - 1))
            self.ecra_golos._mostrar(self.ecra_golos.foco)
        self._golo_ver = None
        self.estado = "golos"

    def _golo_abrir(self, i: int):
        golos = self.ecra_golos.golos
        if not 0 <= i < len(golos):
            return
        try:
            lance, t_golo, meta = golos_guardados.carregar(golos[i]["ficheiro"])
        except Exception:
            self.ecra_golos.avisar("Este golo não abre (o ficheiro está estragado)")
            return
        if not lance:
            return
        casa = meta.get("casa")
        try:
            self.rink.definir_equipa_casa(casa)          # o ringue do jogo em que foi o golo
        except Exception:
            pass
        tempos, t = [], 0.0
        for dt, _f in lance:
            t += dt
            tempos.append(t)
        self._golo_ver = {"lance": lance, "tempos": tempos, "t": 0.0, "fim": t, "idade": 0.0,
                          "lento_desde": t_golo - REP_LENTO_ANTES, "meta": meta, "i": i,
                          "pausa": False, "espera": 0.0}
        self.ecra_golos.foco = i
        self.estado = "golo_ver"

    def _golos_eventos(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if self.estado == "golo_ver":
                self._golo_ver_evento(event)
                continue
            acao = self.ecra_golos.handle_event(event)
            self._som_acao(acao)
            if acao == "voltar":
                self.estado = "menu_principal"
            elif acao == "sair":
                self.running = False
            elif isinstance(acao, tuple) and acao[0] == "ver":
                self._golo_abrir(acao[1])
            elif isinstance(acao, tuple) and acao[0] == "apagar":
                g = self.ecra_golos.golos[acao[1]]
                golos_guardados.apagar(g["ficheiro"])
                self.abrir_golos(foco=acao[1])
                self.ecra_golos.avisar("Golo apagado")

    def _golo_ver_evento(self, event):
        r = self._golo_ver
        if event.type == pygame.KEYDOWN:
            k = event.key
            n = len(self.ecra_golos.golos)
            if k in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self._som_acao("voltar")
                self.estado = "golos"
            elif k in (pygame.K_SPACE, pygame.K_p):
                r["pausa"] = not r["pausa"]
            elif k in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d) and n > 1:
                passo = 1 if k in (pygame.K_RIGHT, pygame.K_d) else -1
                self._som_acao("mover")
                self._golo_abrir((r["i"] + passo) % n)
            elif k in (pygame.K_r, pygame.K_HOME):
                r["t"], r["espera"] = 0.0, 0.0
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.estado = "golos"

    def _golos_update(self, dt: float):
        if self.estado == "golos" or self._golo_ver is None:
            self.ecra_golos.update(dt)
            return
        r = self._golo_ver
        r["idade"] += dt
        if r["pausa"]:
            return
        if r["t"] >= r["fim"]:
            r["espera"] += dt
            if r["espera"] >= ESPERA_REPETIR:            # passa outra vez
                r["t"], r["espera"] = 0.0, 0.0
            return
        r["t"] = min(r["fim"], r["t"] + dt * (REP_LENTO if r["t"] >= r["lento_desde"] else 1.0))

    def _golos_draw(self):
        if self.estado == "golos" or self._golo_ver is None:
            self.ecra_golos.draw()
            return
        r = self._golo_ver
        s = self.screen
        self._rep_desenhar(r, galeria=True)
        meta = r["meta"]
        resultado, quem, modo = _descricao(meta)
        # Faixa de cima: o resultado
        faixa = pygame.Surface((WIDTH, 64), pygame.SRCALPHA)
        faixa.fill((6, 10, 22, 215))
        s.blit(faixa, (0, 0))
        texto(s, resultado, 24, (255, 255, 255), (WIDTH // 2, 24), sombra=True)
        texto(s, f"{meta.get('parte', '')}  •  {modo}", 12, COR_TEXTO_SUAVE, (WIDTH // 2, 50), negrito=False)
        # Painel de baixo: quem marcou, a barra do tempo e as teclas
        painel = pygame.Rect(0, HUD_BAIXO_Y, WIDTH, HEIGHT - HUD_BAIXO_Y)
        pygame.draw.rect(s, (8, 12, 26), painel)
        pygame.draw.line(s, (40, 65, 120), painel.topleft, painel.topright, 2)
        texto(s, quem, 26, (255, 255, 255), (WIDTH // 2, painel.top + 40), sombra=True)
        barra = pygame.Rect(WIDTH // 2 - 300, painel.top + 78, 600, 8)
        pygame.draw.rect(s, (30, 40, 70), barra, border_radius=4)
        cheia = barra.copy()
        cheia.width = round(barra.width * min(1.0, r["t"] / max(0.01, r["fim"])))
        pygame.draw.rect(s, VERDE, cheia, border_radius=4)
        golo_x = barra.left + round(barra.width * min(1.0, (r["lento_desde"] + REP_LENTO_ANTES) / max(0.01, r["fim"])))
        pygame.draw.line(s, (255, 215, 90), (golo_x, barra.top - 5), (golo_x, barra.bottom + 4), 2)
        estado = "PAUSA" if r["pausa"] else ("CÂMARA LENTA" if r["t"] >= r["lento_desde"] else "")
        if estado:
            texto(s, estado, 14, (255, 215, 120), (barra.right, barra.top - 14), ancora="midright")
        n = len(self.ecra_golos.golos)
        texto(s, f"Golo {r['i'] + 1} de {n}", 13, COR_TEXTO_SUAVE, (barra.left, barra.top - 14), ancora="midleft",
              negrito=False)
        dica = "ESPAÇO  pausa     R  do início     ESC  voltar à galeria"
        if n > 1:
            dica = "← →  golo anterior / seguinte     " + dica
        texto(s, dica, 13, (150, 170, 215), (WIDTH // 2, painel.top + 120), negrito=False)
        # Etiqueta «REPLAY», como na repetição do jogo
        caixa = pygame.Rect(28, 84, 196, 36)
        pygame.draw.rect(s, (10, 14, 24), caixa.inflate(6, 6), border_radius=10)
        pygame.draw.rect(s, (30, 150, 85), caixa, border_radius=8)
        if int(r["idade"] * 2) % 2 == 0 and not r["pausa"]:
            pygame.draw.circle(s, (255, 255, 255), (caixa.left + 20, caixa.centery), 6)
        texto(s, "GOLO GUARDADO", 17, (255, 255, 255), (caixa.centerx + 12, caixa.centery))
