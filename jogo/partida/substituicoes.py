# -*- coding: utf-8 -*-
"""
substituicoes.py - cansaço e substituições (como no hóquei a sério).

• Cada jogador de campo tem energia (0 a 1, ver player.py): o sprint gasta muito, andar gasta pouco
  e abrandar recupera. Cansado anda mais devagar e, sem energia, já não sprinta.
• Cada equipa tem dois suplentes no banco (team.obter_banco), que recuperam depressa.
• As substituições são "volantes", como no hóquei em patins: fazem-se com o jogo a andar.
    - tecla B (ou o gatilho esquerdo do comando): sai o teu jogador mais cansado e entra o suplente
      mais fresco;
    - o treinador do computador troca sozinho os jogadores da equipa dele que estão esgotados;
    - no intervalo todos descansam e as duas equipas fazem as trocas que fizerem falta.
• Numa troca o boneco em campo é o mesmo: mudam o nome, o número, os atributos e a energia, e ele
  entra pela porta do banco. Assim a IA, o controlo, os cartões e a repetição continuam a funcionar.
• Desligado no jogo online, no modo teste e no tutorial.
"""
import math

import pygame

from team import obter_banco
from sons import som
import teclado

STATS_SUPLENTE = (78, 74, 80, 72)     # velocidade, remate, passe, defesa (um pouco abaixo dos titulares)
RECUPERA_BANCO = 0.06                 # energia por segundo de jogo, sentado no banco
DESCANSO_INTERVALO = 0.35             # energia que todos recuperam no intervalo
LIMITE_IA = 0.40                      # o treinador do computador troca quem tem menos do que isto
ESPERA_IA = 15.0                      # segundos entre duas trocas da mesma equipa (computador)
AVISO_CANSADO = 0.35                  # mostra o aviso «carrega em B» quando um jogador teu tem menos


class SubstituicoesMixin:

    def _subs_reiniciar(self):
        """Início de cada partida: energia cheia e o banco de cada equipa (depois de _criar_equipas)."""
        self._subs_ativas = not self.online and not self.modo_teste
        self._banco = {}
        for equipa, equipa_id in (("azul", self.equipa_casa_id), ("vermelho", self.equipa_fora_id)):
            self._banco[equipa] = [
                {"nome": nome, "numero": num, "energia": 1.0,
                 "stats": STATS_SUPLENTE}
                for nome, num in obter_banco(equipa_id)]
        self._sub_espera = {"azul": 0.0, "vermelho": 0.0}
        self._sub_verificar = 0.0
        self._sub_aviso_t = 20.0          # o primeiro aviso só pode aparecer passado algum tempo
        self.trocas = {"azul": 0, "vermelho": 0}
        self._subs_ligar(self._subs_ativas)

    def _subs_ligar(self, ativo: bool):
        """Liga (ou desliga) o cansaço em todos os jogadores de campo."""
        for j in self.todos_jogadores:
            j.cansaco_ativo = ativo
            j.energia = 1.0

    # ------------------------------------------------------------------ #
    # A cada frame (só com o relógio a andar)                              #
    # ------------------------------------------------------------------ #

    def _subs_update(self, dt: float):
        if not getattr(self, "_subs_ativas", False):
            return
        if self.modo_teste or self.online:
            # O treino, o tutorial e o online ligam-se depois de iniciar_partida: sem cansaço
            self._subs_ativas = False
            self._subs_ligar(False)
            return
        for banco in self._banco.values():
            for s in banco:
                s["energia"] = min(1.0, s["energia"] + RECUPERA_BANCO * dt)
        for equipa in self._sub_espera:
            self._sub_espera[equipa] = max(0.0, self._sub_espera[equipa] - dt)
        self._sub_aviso_t = max(0.0, self._sub_aviso_t - dt)

        self._sub_verificar -= dt
        if self._sub_verificar > 0:
            return
        self._sub_verificar = 1.0
        # O computador troca os jogadores esgotados da equipa dele (e, na carreira de jogador,
        # os teus colegas: quem decide é o treinador)
        equipas = ["vermelho"]
        if self.modo_jogador:
            equipas.append("azul")
        for equipa in equipas:
            if self._sub_espera[equipa] > 0:
                continue
            sai = self._sub_mais_cansado(equipa)
            entra = self._sub_mais_fresco(equipa)
            if sai is not None and entra is not None and sai.energia < LIMITE_IA and entra["energia"] > 0.7:
                self._substituir(sai, entra)
                self._sub_espera[equipa] = ESPERA_IA
        # Aviso para o jogador: tem alguém esgotado e um suplente fresco
        if not self.modo_jogador and self._sub_aviso_t <= 0:
            sai = self._sub_mais_cansado("azul")
            entra = self._sub_mais_fresco("azul")
            if sai is not None and entra is not None and sai.energia < AVISO_CANSADO and entra["energia"] > 0.7:
                self._msg_texto = f"{sai.nome.upper()} ESTÁ CANSADO  •  carrega em {teclado.nome('substituir')} para o trocar"
                self._msg_timer, self._msg_equipa = 2.6, "azul"
                self._sub_aviso_t = 30.0

    # ------------------------------------------------------------------ #
    # Escolher quem sai e quem entra                                       #
    # ------------------------------------------------------------------ #

    def _sub_pode_sair(self, j) -> bool:
        if j.tem_bola or self.bola.dono is j:
            return False                                   # não se troca quem tem a bola
        if self.modo_jogador and j is getattr(self, "_cj_jogador", None):
            return False                                   # o teu jogador da carreira nunca sai
        if self.dois_jogadores and j is getattr(self, "jogador_remoto", None):
            return False
        bp = self._bola_parada
        if bp is not None and bp.get("marcador") is j:
            return False                                   # vai bater a bola parada
        return True

    def _sub_mais_cansado(self, equipa: str):
        grupo = self.equipa_azul if equipa == "azul" else self.equipa_vermelha
        candidatos = [j for j in grupo if self._sub_pode_sair(j)]
        return min(candidatos, key=lambda j: j.energia) if candidatos else None

    def _sub_mais_fresco(self, equipa: str):
        banco = self._banco.get(equipa) or []
        return max(banco, key=lambda s: s["energia"]) if banco else None

    # ------------------------------------------------------------------ #
    # A troca                                                              #
    # ------------------------------------------------------------------ #

    def _substituir(self, j, ficha: dict, avisar: bool = True):
        """O jogador j vai para o banco e entra o da ficha (no mesmo boneco, pela porta do banco)."""
        saiu = j.nome
        stats_j = (j.stat_velocidade, j.stat_remate, j.stat_passe, j.stat_defesa)
        j.nome, ficha["nome"] = ficha["nome"], j.nome
        j.numero, ficha["numero"] = ficha["numero"], j.numero
        j.energia, ficha["energia"] = ficha["energia"], j.energia
        (j.stat_velocidade, j.stat_remate, j.stat_passe, j.stat_defesa), ficha["stats"] = ficha["stats"], stats_j
        # Entra pela porta do banco (a meio da tabela de cima, do lado do meio-campo da equipa)
        r = self.rink.rect
        j.pos_x = float(r.centerx + (70 if j.equipa == "azul" else -70))
        j.pos_y = float(r.top + 28)
        j.vel_x = j.vel_y = 0.0
        j.set_target(0.0, 0.0)
        j.rect.center = (round(j.pos_x), round(j.pos_y))
        self.trocas[j.equipa] = self.trocas.get(j.equipa, 0) + 1
        if avisar:
            self._msg_texto = f"SUBSTITUIÇÃO  •  sai {saiu}, entra {j.nome}"
            self._msg_timer, self._msg_equipa = 2.2, j.equipa
            som.ui("confirmar")

    def _sub_manual(self):
        """Tecla B: sai o teu jogador mais cansado e entra o suplente mais fresco."""
        if not getattr(self, "_subs_ativas", False) or not self.jogo_ativo or self.fim_jogo:
            return
        if self.modo_jogador:
            self._msg_texto, self._msg_timer, self._msg_equipa = "Quem faz as trocas é o treinador", 1.6, "azul"
            return
        if self._sub_espera["azul"] > 0:
            return
        sai = self._sub_mais_cansado("azul")
        entra = self._sub_mais_fresco("azul")
        if sai is None or entra is None:
            return
        if entra["energia"] < sai.energia + 0.1:
            self._msg_texto, self._msg_timer, self._msg_equipa = "Ninguém precisa de descansar", 1.4, "azul"
            return
        self._substituir(sai, entra)
        self._sub_espera["azul"] = 2.0

    def _subs_intervalo(self):
        """Intervalo: todos descansam um pouco e as duas equipas trocam quem está mais cansado."""
        if not getattr(self, "_subs_ativas", False):
            return
        for j in list(self.equipa_azul) + list(self.equipa_vermelha):
            j.energia = min(1.0, j.energia + DESCANSO_INTERVALO)
        for banco in self._banco.values():
            for s in banco:
                s["energia"] = 1.0
        nomes = []
        for equipa in ("azul", "vermelho"):
            for _ in range(len(self._banco[equipa])):
                sai = self._sub_mais_cansado(equipa)
                entra = self._sub_mais_fresco(equipa)
                if sai is None or entra is None or sai.energia > 0.85 or entra["energia"] < sai.energia + 0.15:
                    break
                self._substituir(sai, entra, avisar=False)
                nomes.append(sai.nome)
        if nomes:
            self._msg_texto = "Intervalo  —  2.ª Parte  •  entram " + ", ".join(nomes)

    # ------------------------------------------------------------------ #
    # Desenho                                                              #
    # ------------------------------------------------------------------ #

    def _desenhar_energia(self, screen):
        """Barrinha de energia debaixo dos teus jogadores, quando já estão cansados."""
        if not getattr(self, "_subs_ativas", False):
            return
        cam = self.rink.camera
        for j in self.equipa_azul:
            if j.energia > 0.75:
                continue
            sx, sy = cam.projetar(j.pos_x, j.pos_y)
            k = cam.escala(j.pos_y)
            w = round(34 * k)
            x, y = round(sx - w / 2), round(sy + 10 * k)
            pygame.draw.rect(screen, (10, 14, 24), (x - 1, y - 1, w + 2, 6), border_radius=3)
            cor = cor_energia(j.energia)
            pygame.draw.rect(screen, cor, (x, y, max(1, round(w * j.energia)), 4), border_radius=2)
            self._daltonico_numero_energia(screen, j, x + w + 4, y)          # daltonico.py


def cor_energia(e: float):
    """Verde (fresco) -> amarelo -> vermelho (esgotado)."""
    if e > 0.5:
        k = (e - 0.5) / 0.5
        return (int(240 - 170 * k), int(200 + 20 * k), 70)
    k = e / 0.5
    return (235, int(70 + 130 * k), 60)
