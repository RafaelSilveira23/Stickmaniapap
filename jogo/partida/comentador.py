# -*- coding: utf-8 -*-
"""
comentador.py - comentários por texto durante o jogo, como um comentador de televisão.

Em cada lance importante (golo, golo na recarga, grande defesa, bola ao poste, finta, roleta, livre
direto, penálti e cartões) escolhe-se ao acaso uma frase da lista desse lance, com os nomes
verdadeiros dos jogadores e dos clubes, e mostra-se numa faixa no fundo do ringue.
  • no máximo uma frase a cada INTERVALO_S segundos (um golo passa sempre à frente);
  • a mesma frase nunca sai duas vezes seguidas;
  • liga-se e desliga-se nas Definições («Comentários»); não há comentários no modo teste.
"""
import random

import pygame

from componentes import fonte

INTERVALO_S = 4.0
DURACAO_S = 3.2

FRASES = {
    "golo": ["GOOOLO de {jogador}! O pavilhão vem abaixo!", "{jogador} não perdoa: golo do {clube}!",
             "Que golo de {jogador}!", "Golo! {jogador} faz explodir a bancada do {clube}!",
             "Bola lá dentro! {jogador} marca para o {clube}."],
    "golo_recarga": ["Golo na recarga! {jogador} estava no sítio certo.", "À segunda foi de vez: {jogador} marca!",
                     "O guarda-redes defendeu, mas {jogador} encostou na recarga!"],
    "defesa": ["Grande defesa do guarda-redes do {clube}!", "Que reflexos! O guarda-redes do {clube} diz não.",
               "Defesa enorme! Era golo certo.", "O guarda-redes do {clube} fecha a baliza!"],
    "poste": ["Ao poste!", "Uiii... a bola bate no ferro!", "O poste salva o {clube}!",
              "Tão perto! A bola beija o poste e sai."],
    "finta": ["Que finta de {jogador}!", "{jogador} deixa o defesa sentado!", "Que classe de {jogador}!"],
    "roleta": ["Que roleta de {jogador}!", "{jogador} dá a volta ao defesa com uma roleta!",
               "Roleta de luxo de {jogador}!"],
    "livre_direto": ["Livre direto para o {clube}!", "Falta grave: o {clube} tem um livre direto.",
                     "Oportunidade de ouro para o {clube}: livre direto!"],
    "penalti": ["Penálti para o {clube}!", "O árbitro aponta para a marca: penálti para o {clube}!"],
    "amarelo": ["Cartão amarelo para {jogador}.", "{jogador} vê o amarelo: primeiro aviso."],
    "azul": ["Cartão azul! {jogador} vai para fora.", "Azul para {jogador}: o {clube} fica com menos um."],
    "vermelho": ["Vermelho direto para {jogador}!", "Expulso! {jogador} deixa o {clube} com menos um."],
}


class ComentadorMixin:

    def _com_reiniciar(self):
        self._com_texto = ""
        self._com_t = 0.0                 # quanto tempo a frase atual ainda fica no ecrã
        self._com_espera = 1.0            # quanto falta até se poder dizer outra
        self._com_ultima = {}             # tipo de lance -> última frase dita (para não repetir)

    def _com_ativo(self) -> bool:
        return getattr(self, "comentarios", True) and not self.modo_teste

    def _com_dizer(self, tipo: str, jogador=None, equipa: str = None, forcar: bool = False):
        """Um lance aconteceu: escolhe uma frase (se já passou tempo suficiente desde a última)."""
        if not self._com_ativo() or tipo not in FRASES:
            return
        if not hasattr(self, "_com_t"):
            self._com_reiniciar()
        if self._com_espera > 0 and not forcar:
            return
        equipa = equipa or getattr(jogador, "equipa", None) or "azul"
        try:
            from team import obter_info_equipa
            clube = obter_info_equipa(self.equipa_casa_id if equipa == "azul" else self.equipa_fora_id)["nome"]
        except Exception:
            clube = "equipa"
        nome = getattr(jogador, "nome", None) or "ele"
        opcoes = [f for f in FRASES[tipo] if f != self._com_ultima.get(tipo)] or FRASES[tipo]
        frase = random.choice(opcoes)
        self._com_ultima[tipo] = frase
        self._com_texto = frase.format(jogador=nome, clube=clube)
        self._com_t, self._com_espera = DURACAO_S, INTERVALO_S

    def _com_update(self, dt: float):
        if not hasattr(self, "_com_t"):
            self._com_reiniciar()
        self._com_t = max(0.0, self._com_t - dt)
        self._com_espera = max(0.0, self._com_espera - dt)

    def _com_desenhar(self, screen):
        if not self._com_ativo() or getattr(self, "_com_t", 0) <= 0 or not self._com_texto:
            return
        if self._bola_parada is not None or self.remate_pov is not None:
            return                                   # o painel do livre usa o mesmo sítio
        alfa = min(1.0, self._com_t / 0.4, (DURACAO_S - self._com_t) / 0.25 + 0.2)
        img = fonte(16).render(self._com_texto, True, (255, 255, 255))
        caixa = pygame.Rect(0, 0, img.get_width() + 70, 34)
        caixa.midbottom = (screen.get_width() // 2, self.rink.rect.bottom - 6)
        faixa = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(faixa, (8, 12, 28, round(215 * alfa)), faixa.get_rect(), border_radius=17)
        pygame.draw.rect(faixa, (255, 205, 70, round(255 * alfa)), faixa.get_rect(), 2, border_radius=17)
        screen.blit(faixa, caixa)
        mic = pygame.Rect(0, 0, 10, 16)
        mic.center = (caixa.left + 26, caixa.centery - 2)
        pygame.draw.rect(screen, (255, 205, 70), mic, border_radius=5)
        pygame.draw.line(screen, (255, 205, 70), (mic.centerx, mic.bottom), (mic.centerx, mic.bottom + 5), 2)
        img.set_alpha(round(255 * alfa))
        screen.blit(img, img.get_rect(midleft=(caixa.left + 44, caixa.centery)))
