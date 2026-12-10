# -*- coding: utf-8 -*-
"""
revanche.py - REVANCHE no fim de um jogo online.

Antes só o anfitrião podia recomeçar, sem perguntar nada ao outro. Agora:
  • no fim do jogo os dois veem o botão REVANCHE (ou a tecla R);
  • quem carrega manda a mensagem {"t": "revanche"} ao outro, que vê «O adversário quer a revanche»
    durante ESPERA_S segundos;
  • quando os dois carregaram, o anfitrião começa outro jogo com os clubes trocados (quem jogou com
    a equipa da casa passa a jogar com a de fora, e o contrário).
A mensagem vai dentro das mensagens «jogo» que o servidor passa de um jogo para o outro sem as ler,
por isso o servidor não precisa de mudar. Se o outro sair, o fim do jogo continua como antes.
"""
import pygame

from sons import som

ESPERA_S = 20.0


class RevancheMixin:

    def _rev_reiniciar(self):
        self._rev_eu = False             # eu já carreguei em REVANCHE
        self._rev_ele = False            # o adversário já carregou
        self._rev_t = 0.0                # quanto tempo falta para o pedido do adversário caducar

    def _rev_pedir(self):
        """Carreguei em REVANCHE."""
        if not getattr(self, "fim_jogo", False) or not self.online or getattr(self, "_rev_eu", False):
            return
        self._rev_eu = True
        if self.ligacao is not None:
            self.ligacao.enviar({"t": "revanche"})
        som.ui("confirmar")
        self._rev_talvez_comecar()

    def _rev_receber(self):
        """O adversário carregou em REVANCHE."""
        if not getattr(self, "fim_jogo", False):
            return
        self._rev_ele, self._rev_t = True, ESPERA_S
        som.ui("mover")
        self._rev_talvez_comecar()

    def _rev_talvez_comecar(self):
        if self.online == "anfitriao" and self._rev_eu and self._rev_ele:
            casa, fora = self.equipa_fora_id, self.equipa_casa_id      # clubes trocados
            self._online_comecar(casa, fora)

    def _rev_tick(self, dt: float):
        if getattr(self, "_rev_ele", False) and not self._rev_eu:
            self._rev_t -= dt
            if self._rev_t <= 0:
                self._rev_ele = False                # o pedido caducou

    def rev_texto(self):
        """Linha para o ecrã do fim do jogo (ou None)."""
        if not getattr(self, "fim_jogo", False):
            return None
        eu, ele = getattr(self, "_rev_eu", False), getattr(self, "_rev_ele", False)
        if ele and not eu:
            return f"O ADVERSÁRIO QUER A REVANCHE!  •  carrega em REVANCHE  ({max(0, int(self._rev_t))} s)"
        if eu and not ele:
            pontos = "." * (1 + int(pygame.time.get_ticks() / 500) % 3)
            return f"À espera que o adversário aceite a revanche{pontos}"
        if eu and ele:
            return "REVANCHE ACEITE!  •  a trocar os clubes..."
        return None
