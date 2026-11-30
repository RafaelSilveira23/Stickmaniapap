# -*- coding: utf-8 -*-
"""
desempate.py - prolongamento e desempate por penáltis nos jogos a eliminar (Taça Europeia).

Como no hóquei em patins:
  • se o jogo acaba empatado, há prolongamento: duas partes curtas (PARTE_PROLONGAMENTO), com bola
    de saída em cada uma; os golos contam como os outros;
  • se continuar empatado, há desempate por penáltis: 5 para cada lado, alternados, e depois um a
    um até uma equipa marcar e a outra falhar. Acaba logo que uma equipa já não pode ser apanhada.

Os penáltis da tua equipa batem-se no ecrã do remate na primeira pessoa (como os penáltis do jogo).
Os do adversário veem-se no ringue: o rematador corre para a bola, remata e o teu guarda-redes
atira-se. A dois jogadores, o jogador 2 bate os da equipa dele. Os golos dos penáltis não contam
para o resultado: ficam à parte (self.penaltis_resultado) e vão assim para a carreira.
"""
import math
import random

import pygame

from remate_pov import RematePOV, MEIA_BOCA
from sons import som

PARTE_PROLONGAMENTO = 90.0       # segundos de cada parte do prolongamento
SERIE = 5                        # penáltis de cada equipa antes da morte súbita
DIST_MARCA = 95                  # a marca de penálti fica a esta distância da linha de golo
PREPARAR_IA = 1.3                # segundos que o rematador do computador espera antes de rematar
VOO_BOLA = 0.32                  # segundos da bola até à baliza
MOSTRAR_RESULTADO = 1.5          # segundos com o «GOLO!» / «DEFENDEU!» no ecrã


class DesempateMixin:

    def _desempate_reiniciar(self):
        self.eliminatoria = False             # jogo a eliminar (a carreira liga isto depois de iniciar_partida)
        self.prolongamento = False            # houve prolongamento
        self.penaltis_resultado = None        # (azul, vermelho) se houve penáltis
        self._desempate = None

    def nome_parte(self) -> str:
        """Texto por baixo do relógio."""
        if self._desempate is not None:
            return "PENÁLTIS"
        if self.parte >= 3:
            return f"PROLONG. {self.parte - 2}"
        return f"{self.parte}.ª PARTE"

    # ------------------------------------------------------------------ #
    # Fim de cada parte                                                    #
    # ------------------------------------------------------------------ #

    def _desempate_fim_de_parte(self) -> bool:
        """
        Chamado no fim da 2.ª parte e das partes do prolongamento. Devolve True se o jogo continua
        (prolongamento ou penáltis) e False se acabou.
        """
        if not self.eliminatoria or self.golos_azul != self.golos_vermelho or self.modo_teste:
            return False
        if self.parte in (2, 3):
            self.parte += 1
            self.prolongamento = True
            self.tempo_restante = PARTE_PROLONGAMENTO
            self._msg_texto = "PROLONGAMENTO" if self.parte == 3 else "PROLONGAMENTO  —  2.ª parte"
            self._msg_timer, self._msg_equipa = 3.0, "azul"
            som.tocar("apito_longo")
            self._repor_posicoes(saida="azul" if self.parte == 3 else "vermelho")
            return True
        self._comecar_penaltis()
        return True

    # ------------------------------------------------------------------ #
    # Penáltis                                                             #
    # ------------------------------------------------------------------ #

    def _comecar_penaltis(self):
        self._cancelar_mira()
        self._bola_parada = None
        self._saida_pendente = False
        primeiro = random.choice(("azul", "vermelho"))          # moeda ao ar
        self._desempate = {"azul": [], "vermelho": [], "vez": primeiro, "fase": "entrada", "t": 0.0,
                           "rematador": None, "voo": None, "texto": None,
                           "ordem": {"azul": 0, "vermelho": 0}}
        nome = self._nome_equipa(primeiro)
        self._msg_texto = f"PENÁLTIS  •  começa o {nome}"
        self._msg_timer, self._msg_equipa = 2.4, primeiro
        som.tocar("apito_final", 0.7)

    def _desempate_rematador(self, equipa: str):
        """Quem bate: vão rodando todos os jogadores de campo (na carreira de jogador, bates tu sempre)."""
        grupo = list(self.equipa_azul if equipa == "azul" else self.equipa_vermelha)
        if equipa == "azul" and (self.modo_jogador or not grupo):
            return self.jogador_humano
        if equipa == "vermelho" and self.dois_jogadores and getattr(self, "jogador_remoto", None) is not None:
            return self.jogador_remoto
        # Do melhor rematador para o pior
        grupo.sort(key=lambda j: -getattr(j, "stat_remate", 75))
        k = self._desempate["ordem"][equipa]
        self._desempate["ordem"][equipa] += 1
        return grupo[k % len(grupo)]

    def _desempate_preparar(self):
        """Põe quem bate na marca de penálti, com a bola, e os outros longe."""
        d = self._desempate
        equipa = d["vez"]
        j = self._desempate_rematador(equipa)
        d["rematador"] = j
        r = self.rink
        cy = r.rect.centery
        mx = r.linha_golo_esq_x + DIST_MARCA if equipa == "azul" else r.linha_golo_dir_x - DIST_MARCA
        # Os outros esperam no meio-campo, cada equipa numa fila de um lado da linha do meio
        k = {"azul": 0, "vermelho": 0}
        for o in self.todos_jogadores:
            o.vel_x = o.vel_y = 0.0
            o.set_target(0.0, 0.0)
            o.tem_bola = False
            if o is j:
                continue
            lado = 1 if o.equipa == "azul" else -1
            o.pos_x = float(r.rect.centerx + lado * 40)
            o.pos_y = float(cy - 55 + k[o.equipa] * 52)
            k[o.equipa] += 1
            o.rect.center = (round(o.pos_x), round(o.pos_y))
        j.pos_x, j.pos_y = float(mx + (-30 if equipa == "azul" else 30)), float(cy)
        j.rect.center = (round(j.pos_x), round(j.pos_y))
        alvo_x = r.linha_golo_esq_x if equipa == "azul" else r.linha_golo_dir_x
        j.vetor_direcao = pygame.math.Vector2(alvo_x - j.pos_x, 0).normalize()
        j._olhar_para(j.vetor_direcao)
        self.bola.repor((mx, cy))
        self.bola.definir_dono(j)
        j.tem_bola = True
        self.bola.seguir_jogador(j)
        self.gr_azul.repor()
        self.gr_vermelho.repor()

    def _desempate_update(self, dt: float):
        """Corre em vez do jogo normal enquanto há penáltis."""
        d = self._desempate
        d["t"] += dt
        if self._msg_timer > 0:
            self._msg_timer -= dt
        equipa = d["vez"]
        if d["fase"] == "entrada":
            if d["t"] > 1.6:
                self._desempate_preparar()
                d["fase"], d["t"] = "preparar", 0.0
            return
        if d["fase"] == "preparar":
            j = d["rematador"]
            humano_azul = equipa == "azul"
            humano_j2 = equipa == "vermelho" and self.dois_jogadores
            if (humano_azul or humano_j2) and d["t"] > 0.7:
                self._desempate_abrir_remate(j, equipa)
                d["fase"] = "remate"
            elif not (humano_azul or humano_j2) and d["t"] > PREPARAR_IA:
                self._desempate_remate_ia(j)
                d["fase"], d["t"] = "voo", 0.0
            return
        if d["fase"] == "voo":
            self._desempate_animar_voo(dt)
            if d["t"] >= VOO_BOLA:
                self._desempate_registar(equipa, d["voo"]["resultado"])
            return
        if d["fase"] == "resultado":
            self._desempate_animar_voo(dt, parado=True)
            if d["t"] >= MOSTRAR_RESULTADO:
                self._desempate_seguinte()

    def _desempate_abrir_remate(self, j, equipa: str):
        """O teu penálti (ou o do jogador 2): ecrã do remate na primeira pessoa."""
        if equipa == "azul":
            if j is not self.jogador_humano:
                self._trocar_humano(j)
            gr = self.gr_vermelho
        else:
            gr = self.gr_azul
        self._cj_contar("remates") if equipa == "azul" else None
        self.remate_pov = RematePOV(self.screen, self.rink, j, gr, self.dificuldade, limite_tempo=6.0,
                                    cor_linhas=self.rink.cor_linhas, defensores=[], velocidade=(0.0, 0.0),
                                    placar=self._placar_pov())

    def _desempate_fim_remate(self):
        """O remate na primeira pessoa acabou: conta o penálti (não mexe no resultado do jogo)."""
        res = self.remate_pov.resultado
        self.remate_pov = None
        d = self._desempate
        if res is None:                       # ESC: volta a abrir o remate (não se perde o penálti)
            d["fase"], d["t"] = "preparar", 0.0
            return
        resultado = res["resultado"]
        # Mostra o fim do remate no ringue: a bola na rede ou nas mãos do guarda-redes
        equipa = d["vez"]
        r = self.rink
        cy = r.rect.centery
        gx, o = (r.linha_golo_esq_x, -1) if equipa == "azul" else (r.linha_golo_dir_x, 1)
        u = res.get("u", 0.0)
        if resultado == "golo":
            fim = (gx + o * 16, cy + max(-28, min(28, u)))
        elif resultado == "defesa":
            fim = (gx - o * 26, cy + res.get("u_gr", 0.0))
        else:
            fim = (gx - o * 6, cy + (1 if u >= 0 else -1) * (MEIA_BOCA + 14))
        self.bola.libertar(pygame.math.Vector2(0, 0), dono_anterior=d["rematador"])
        d["rematador"].tem_bola = False
        self.bola.pos_x, self.bola.pos_y = fim
        self.bola.vel.update(0, 0)
        d["voo"] = {"resultado": resultado, "ini": fim, "fim": fim, "gr_y": cy + res.get("u_gr", 0.0)}
        self._desempate_registar(equipa, resultado)

    def _desempate_remate_ia(self, j):
        """Penálti do computador: decide-se como nos penáltis do jogo (faltas.py) e anima-se no ringue."""
        p_golo = 0.50 + (getattr(j, "stat_remate", 80) - 80) / 200
        p_golo += {"facil": -0.08, "normal": 0.0, "dificil": 0.07}.get(self.dificuldade, 0.0)
        sorte = random.random()
        if sorte < p_golo:
            resultado = "golo"
        elif sorte < p_golo + 0.09:
            resultado = random.choice(("poste", "fora"))
        else:
            resultado = "defesa"
        r = self.rink
        cy = r.rect.centery
        equipa = self._desempate["vez"]
        gx, o = (r.linha_golo_dir_x, 1) if equipa == "vermelho" else (r.linha_golo_esq_x, -1)
        lado = random.choice((-1, 1))
        u = lado * random.uniform(0.35, 0.85) * MEIA_BOCA
        if resultado == "golo":
            fim, gr_y = (gx + o * 16, cy + u), cy - u * 0.6       # o guarda-redes atira-se para o lado errado
        elif resultado == "defesa":
            fim, gr_y = (gx - o * 26, cy + u * 0.8), cy + u * 0.8
        elif resultado == "poste":
            fim, gr_y = (gx - o * 6, cy + lado * (MEIA_BOCA + 4)), cy - u * 0.4
        else:
            fim, gr_y = (gx + o * 4, cy + lado * (MEIA_BOCA + 30)), cy
        self.bola.libertar(pygame.math.Vector2(0, 0), dono_anterior=j)
        j.tem_bola = False
        j._comecar_acao("remate", 0.30)
        self._desempate["voo"] = {"resultado": resultado, "ini": (self.bola.pos_x, self.bola.pos_y),
                                  "fim": fim, "gr_y": gr_y}
        som.tocar("remate", 1.0)

    def _desempate_animar_voo(self, dt: float, parado: bool = False):
        """A bola a voar até à baliza e o guarda-redes a atirar-se."""
        d = self._desempate
        v = d.get("voo")
        if v is None:
            return
        k = 1.0 if parado else min(1.0, d["t"] / VOO_BOLA)
        (x0, y0), (x1, y1) = v["ini"], v["fim"]
        self.bola.pos_x, self.bola.pos_y = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        self.bola.vel.update(0, 0)
        if hasattr(self.bola, "rect"):
            self.bola.rect.center = (round(self.bola.pos_x), round(self.bola.pos_y))
        gr = self.gr_azul if d["vez"] == "vermelho" else self.gr_vermelho
        gr.pos_y += (v["gr_y"] - gr.pos_y) * min(1.0, dt * 14)

    def _desempate_registar(self, equipa: str, resultado: str):
        """Conta o penálti, mostra o resultado e toca o som."""
        d = self._desempate
        marcou = resultado == "golo"
        d[equipa].append(marcou)
        d["fase"], d["t"] = "resultado", 0.0
        nome = d["rematador"].nome if d["rematador"] is not None else ""
        if marcou:
            d["texto"] = ("GOLO!", (120, 230, 120))
            som.tocar("golo", 0.45)
        else:
            d["texto"] = ({"defesa": "DEFENDEU!", "poste": "AO POSTE!"}.get(resultado, "FALHOU!"), (255, 120, 90))
            som.tocar("poste" if resultado == "poste" else "defesa", 0.8)
            som.tocar("publico_uh", 0.7)
        d["nome"] = nome                      # o resultado aparece grande no ringue (_desenhar_desempate)

    def _desempate_vencedor(self):
        """'azul' ou 'vermelho' se o desempate já está decidido; None se continua."""
        d = self._desempate
        a, v = d["azul"], d["vermelho"]
        ga, gv = sum(a), sum(v)
        if len(a) <= SERIE and len(v) <= SERIE:
            # Durante os 5: acaba logo que uma equipa já não pode ser apanhada
            if ga > gv + (SERIE - len(v)):
                return "azul"
            if gv > ga + (SERIE - len(a)):
                return "vermelho"
            if len(a) == SERIE and len(v) == SERIE and ga != gv:
                return "azul" if ga > gv else "vermelho"
            return None
        # Morte súbita: depois de cada par de penáltis
        if len(a) == len(v) and ga != gv:
            return "azul" if ga > gv else "vermelho"
        return None

    def _desempate_seguinte(self):
        d = self._desempate
        vencedor = self._desempate_vencedor()
        if vencedor is not None:
            self.penaltis_resultado = (sum(d["azul"]), sum(d["vermelho"]))
            self._desempate = None
            self._msg_texto = f"{self._nome_equipa(vencedor).upper()} GANHA NOS PENÁLTIS!"
            self._msg_timer, self._msg_equipa = 2.5, vencedor
            self._terminar_jogo()
            return
        d["vez"] = "vermelho" if d["vez"] == "azul" else "azul"
        d["fase"], d["t"], d["voo"] = "entrada", 1.0, None

    # ------------------------------------------------------------------ #
    # Desenho                                                              #
    # ------------------------------------------------------------------ #

    def _desenhar_desempate(self, screen):
        """Quadro dos penáltis por baixo do marcador: uma bolinha por penálti (verde = golo)."""
        d = self._desempate
        res = self.penaltis_resultado
        if d is None and res is None:
            return
        if d is None:
            return
        from componentes import texto
        from team import obter_info_equipa
        n = max(SERIE, len(d["azul"]), len(d["vermelho"]))
        larg = 250 + n * 2 * 22
        caixa = pygame.Rect(0, 0, larg, 40)
        caixa.midtop = (screen.get_width() // 2, 70)
        fundo = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(fundo, (10, 16, 34, 230), fundo.get_rect(), border_radius=20)
        pygame.draw.rect(fundo, (245, 205, 55, 255), fundo.get_rect(), 2, border_radius=20)
        screen.blit(fundo, caixa)
        sig_a = obter_info_equipa(self.equipa_casa_id)["sigla"]
        sig_v = obter_info_equipa(self.equipa_fora_id)["sigla"]
        cx, cy = caixa.centerx, caixa.centery
        texto(screen, f"{sum(d['azul'])} - {sum(d['vermelho'])}", 18, (255, 225, 90), (cx, cy))
        texto(screen, sig_a, 14, (230, 238, 255), (caixa.left + 30, cy))
        texto(screen, sig_v, 14, (230, 238, 255), (caixa.right - 30, cy))
        for equipa, sinal, x0 in (("azul", -1, cx - 40), ("vermelho", 1, cx + 40)):
            lista = d[equipa]
            for i in range(n):
                x = x0 + sinal * (i * 22 + 4)
                if i < len(lista):
                    cor = (90, 215, 110) if lista[i] else (230, 80, 70)
                    pygame.draw.circle(screen, cor, (x, cy), 8)
                    if not lista[i]:
                        pygame.draw.line(screen, (255, 255, 255), (x - 4, cy - 4), (x + 4, cy + 4), 2)
                        pygame.draw.line(screen, (255, 255, 255), (x - 4, cy + 4), (x + 4, cy - 4), 2)
                else:
                    pygame.draw.circle(screen, (70, 85, 120), (x, cy), 8, 2)
        # Resultado grande do penálti que acabou de ser batido
        if d["fase"] == "resultado" and d.get("texto"):
            txt, cor = d["texto"]
            y = self.rink.rect.top + 70
            texto(screen, txt, 48, cor, (cx, y), sombra=True)
            texto(screen, d.get("nome", ""), 18, (235, 240, 255), (cx, y + 38), sombra=True)
