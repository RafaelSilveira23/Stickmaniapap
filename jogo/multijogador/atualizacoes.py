# -*- coding: utf-8 -*-
"""
atualizacoes.py - avisa quando há uma versão nova do StickMania.

Quem instalou o jogo não sabia quando saía uma versão nova, e no jogo online ficava de fora («versão
errada»). Agora, quando o jogo abre, vai ver qual é a última versão:
  • lê o ficheiro jogo/settings.py do repositório no GitHub (só o texto, uns poucos KB) e tira de lá o
    VERSAO_JOGO. Assim não há nada para atualizar à mão: quando se envia uma versão nova para o GitHub,
    o aviso aparece sozinho em quem tem a antiga;
  • isto é feito num thread à parte (em segundo plano): o jogo abre logo e, sem internet, simplesmente
    não aparece nada;
  • não se envia nada sobre quem joga: é um pedido normal a um ficheiro público.
Se houver uma versão maior do que a nossa, o menu principal mostra um cartão no canto de baixo, à
esquerda. Clicar (ou a tecla U) abre o site na parte «Como instalar»; o × fecha o aviso e essa versão
não volta a ser avisada (fica gravado nas definições).

Para não fazer o pedido (por exemplo nos testes): variável de ambiente STICKMANIA_SEM_ATUALIZACOES=1.
"""
import math
import os
import re
import threading
import urllib.request
import webbrowser

import pygame

from settings import VERSAO_JOGO, WIDTH, HEIGHT
from componentes import texto, fonte

URL_VERSAO = "https://raw.githubusercontent.com/RafaelSilveira23/Stickmaniapap/main/jogo/settings.py"
URL_SITE = "https://rafaelsilveira23.github.io/Stickmaniapap/#instalar"
TEMPO_LIMITE = 6              # segundos à espera da resposta (é num thread, o jogo não fica parado)
VERDE = (60, 200, 120)


def numero_versao(v) -> int:
    """'51' -> 51 (o que não for número conta como 0)."""
    m = re.match(r"\s*(\d+)", str(v))
    return int(m.group(1)) if m else 0


def ler_versao(texto_settings: str):
    """Tira o VERSAO_JOGO do texto do settings.py (ou None se não estiver lá)."""
    m = re.search(r'^VERSAO_JOGO\s*=\s*["\'](\d+)["\']', texto_settings, re.MULTILINE)
    return m.group(1) if m else None


class VerificarVersao:
    """Vai ver a última versão num thread à parte. Depois: .nova = "52" (há uma nova) ou None."""

    def __init__(self, atual: str = VERSAO_JOGO, url: str = URL_VERSAO):
        self.atual = atual
        self.url = url
        self.nova = None
        self.terminado = False
        if os.environ.get("STICKMANIA_SEM_ATUALIZACOES") == "1":
            self.terminado = True
            return
        threading.Thread(target=self._trabalhar, daemon=True).start()

    def _trabalhar(self):
        try:
            pedido = urllib.request.Request(self.url, headers={"User-Agent": "StickMania"})
            with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as r:
                ultima = ler_versao(r.read(200_000).decode("utf-8", "replace"))
            if ultima and numero_versao(ultima) > numero_versao(self.atual):
                self.nova = ultima
        except Exception:
            pass                       # sem internet, GitHub em baixo...: não se avisa nada
        finally:
            self.terminado = True


class AtualizacaoMixin:
    """O cartão «versão nova» no menu principal (usado pelo Game)."""

    def _atualizacao_iniciar(self, definicoes: dict):
        self._versao_ignorada = str(definicoes.get("versao_ignorada", ""))
        self._atualizacao = VerificarVersao()
        self._atual_aberto_t = 0.0        # mostra «abriu no browser» uns segundos depois de clicar
        self._atual_aparecer = 0.0        # o cartão entra a deslizar

    def _atualizacao_visivel(self) -> bool:
        a = getattr(self, "_atualizacao", None)
        return a is not None and a.nova is not None and a.nova != self._versao_ignorada

    def _atualizacao_rects(self):
        caixa = pygame.Rect(0, 0, 380, 66)
        caixa.bottomleft = (30 - round(440 * (1 - self._atual_aparecer) ** 3), HEIGHT - 32)
        fechar = pygame.Rect(0, 0, 26, 26)
        fechar.center = (caixa.right - 16, caixa.top + 16)
        return caixa, fechar

    def _atualizacao_abrir_site(self):
        try:
            webbrowser.open(URL_SITE)
        except Exception:
            pass
        self._atual_aberto_t = 6.0

    def _atualizacao_evento(self, event) -> bool:
        """No menu principal: clique no cartão, no × ou tecla U. True se tratou o evento."""
        if not self._atualizacao_visivel():
            return False
        caixa, fechar = self._atualizacao_rects()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if fechar.collidepoint(event.pos):
                self._versao_ignorada = self._atualizacao.nova
                self._gravar_definicoes()
                return True
            if caixa.collidepoint(event.pos):
                self._atualizacao_abrir_site()
                return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_u:
            self._atualizacao_abrir_site()
            return True
        return False

    def _atualizacao_desenhar(self, dt: float = 1 / 60):
        if not self._atualizacao_visivel():
            return
        self._atual_aparecer = min(1.0, self._atual_aparecer + dt * 2.5)
        self._atual_aberto_t = max(0.0, self._atual_aberto_t - dt)
        s = self.screen
        caixa, fechar = self._atualizacao_rects()
        mpos = pygame.mouse.get_pos()
        por_cima = caixa.collidepoint(mpos) and not fechar.collidepoint(mpos)
        pulso = (math.sin(pygame.time.get_ticks() / 400) + 1) / 2
        fundo = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(fundo, (14, 46, 32, 235) if por_cima else (10, 24, 40, 235), fundo.get_rect(),
                         border_radius=14)
        s.blit(fundo, caixa)
        cor_borda = tuple(round(c * (0.6 + 0.4 * pulso)) for c in VERDE)
        pygame.draw.rect(s, cor_borda, caixa, 2, border_radius=14)
        # Ícone: seta para baixo numa bola verde
        c = (caixa.left + 34, caixa.centery)
        pygame.draw.circle(s, VERDE, c, 20)
        pygame.draw.line(s, (255, 255, 255), (c[0], c[1] - 10), (c[0], c[1] + 5), 3)
        pygame.draw.polygon(s, (255, 255, 255), [(c[0] - 7, c[1]), (c[0] + 7, c[1]), (c[0], c[1] + 9)])
        pygame.draw.line(s, (255, 255, 255), (c[0] - 9, c[1] + 12), (c[0] + 9, c[1] + 12), 2)
        nova = self._atualizacao.nova
        texto(s, f"VERSÃO {nova} DISPONÍVEL", 17, (255, 255, 255), (caixa.left + 66, caixa.top + 22),
              ancora="midleft")
        if self._atual_aberto_t > 0:
            linha = "Abriu no browser: instala por cima (não perdes nada)"
        else:
            linha = f"Tens a {VERSAO_JOGO}  •  clica ou carrega em U para descarregar"
        texto(s, linha, 12, (170, 220, 190), (caixa.left + 66, caixa.top + 45), ancora="midleft", negrito=False)
        # × para fechar
        pygame.draw.circle(s, (60, 30, 40) if fechar.collidepoint(mpos) else (24, 34, 58), fechar.center, 11)
        for d in (-1, 1):
            pygame.draw.line(s, (200, 210, 235), (fechar.centerx - 4, fechar.centery - 4 * d),
                             (fechar.centerx + 4, fechar.centery + 4 * d), 2)
