# -*- coding: utf-8 -*-
"""
taticas.py - táticas durante o jogo: pressão alta, equilibrado e defender.

• Tecla Q (ou o botão RB do comando): muda a tática da tua equipa, por esta ordem:
  equilibrado -> pressão alta -> defender -> equilibrado...
• O que cada tática faz aos jogadores do computador está em ai.py (TATICAS):
    - pressão alta: a formação sobe, dois jogadores vão a quem tem a bola e o terceiro marca um
      adversário (recupera-se a bola mais à frente, mas cansa mais e deixa espaço atrás);
    - equilibrado: como sempre;
    - defender: a formação recua e fecha o meio; só se pressiona no nosso meio-campo e o defesa
      não sobe no ataque.
• O treinador do computador muda a tática dele conforme o resultado: a perder, arrisca na pressão
  alta; a ganhar perto do fim, fecha-se a defender. Na carreira de jogador é também o treinador
  que escolhe a tática da tua equipa. No jogo a dois, o jogador 2 muda a dele com a tecla L.
"""
import sys

from ai import TATICAS, ORDEM_TATICAS
from sons import som

PERDER_ARRISCA_S = 240        # a perder por um golo, passa à pressão alta quando faltam menos de 4 min
GANHAR_FECHA_S = 150          # a ganhar, fecha-se a defender quando faltam menos de 2,5 min


class TaticasMixin:

    def _taticas_reiniciar(self):
        self.tatica = {"azul": "equilibrado", "vermelho": "equilibrado"}
        self._tatica_pensar = 1.0
        self._taticas_aplicar()

    def _taticas_aplicar(self):
        """Passa a tática de cada equipa aos seus jogadores do computador."""
        for equipa, agentes in (("azul", self.agentes_azul), ("vermelho", self.agentes_vermelhos)):
            t = self.tatica.get(equipa, "equilibrado")
            for a in agentes:
                a.tatica = t

    def _nome_equipa(self, equipa: str) -> str:
        from team import obter_info_equipa
        return obter_info_equipa(self.equipa_casa_id if equipa == "azul" else self.equipa_fora_id)["nome"]

    def _mudar_tatica(self, equipa: str, nova: str = None, quem: str = None):
        """Muda a tática (para a seguinte, se 'nova' não for dada) e avisa no ecrã."""
        atual = self.tatica.get(equipa, "equilibrado")
        if nova is None:
            nova = ORDEM_TATICAS[(ORDEM_TATICAS.index(atual) + 1) % len(ORDEM_TATICAS)]
        if nova == atual:
            return
        self.tatica[equipa] = nova
        self._taticas_aplicar()
        nome = TATICAS[nova]["nome"]
        if quem == "treinador":
            self._msg_texto = f"{self._nome_equipa(equipa).upper()} PASSA A {nome}"
        else:
            self._msg_texto = f"TÁTICA: {nome}"
        self._msg_timer, self._msg_equipa = 1.8, equipa
        som.ui("confirmar")

    def _tatica_tecla(self, equipa: str = "azul"):
        """Tecla Q (jogador 1) ou L (jogador 2)."""
        if not self.jogo_ativo or self.fim_jogo or self.modo_teste:
            return
        if equipa == "azul" and self.modo_jogador:
            self._msg_texto, self._msg_timer, self._msg_equipa = "Quem escolhe a tática é o treinador", 1.6, "azul"
            return
        self._mudar_tatica(equipa)

    # ------------------------------------------------------------------ #
    # O treinador do computador                                            #
    # ------------------------------------------------------------------ #

    def _taticas_update(self, dt: float):
        self._taticas_aplicar()                  # (há agentes novos quando se troca de jogador)
        if self.modo_teste:
            return
        self._tatica_pensar -= dt
        if self._tatica_pensar > 0:
            return
        self._tatica_pensar = 1.0
        equipas = []
        if not self.dois_jogadores:
            equipas.append("vermelho")           # a dois, quem escolhe é o jogador 2
        if self.modo_jogador:
            equipas.append("azul")
        for equipa in equipas:
            nova = self._tatica_treinador(equipa)
            if nova != self.tatica[equipa]:
                self._mudar_tatica(equipa, nova, quem="treinador")

    def _tatica_treinador(self, equipa: str) -> str:
        """A perder arrisca; a ganhar perto do fim defende; senão, equilibrado."""
        nossos = self.golos_azul if equipa == "azul" else self.golos_vermelho
        deles = self.golos_vermelho if equipa == "azul" else self.golos_azul
        diferenca = nossos - deles
        duracao = getattr(sys.modules.get(type(self).__module__), "DURACAO_PARTE", 300)
        falta = max(0.0, self.tempo_restante) + (duracao if self.parte == 1 else 0)
        if diferenca <= -2 or (diferenca < 0 and falta < PERDER_ARRISCA_S):
            return "pressao"
        if diferenca > 0 and falta < GANHAR_FECHA_S:
            return "defender"
        return "equilibrado"
