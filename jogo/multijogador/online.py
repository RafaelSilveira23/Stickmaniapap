# -*- coding: utf-8 -*-
"""online.py - modo online (dois jogadores em computadores diferentes).

Os dois jogos encontram-se através do servidor do jogo (rede.py / servidor/servidor.py):
  - JOGO ALEATÓRIO: o servidor junta duas pessoas que estejam à procura;
  - SALA PRIVADA: um cria a sala e recebe um código de 4 letras; o amigo entra com esse código;
  - DESAFIO: um desafia o outro pela alcunha da conta (conta.py).
Quem criou a sala (ou estava há mais tempo na fila, ou desafiou) é o anfitrião.
Depois de emparelhados, os dois vão ao ecrã das equipas e CADA UM ESCOLHE A SUA (o anfitrião a da
casa, o convidado a de fora), vendo a do outro em direto (mensagens "eq"). O jogo começa quando os
dois carregam em ESTOU PRONTO.

Como funciona (modelo "anfitrião com autoridade"):
  - O ANFITRIÃO corre o jogo inteiro (física, IA, golos, faltas), como num jogo normal.
    Ele controla a equipa da casa; um jogador da equipa de fora é controlado à distância.
  - O CONVIDADO não simula nada: envia as teclas que carrega (mover, passe, remate, trocar)
    e recebe, 30 vezes por segundo, o "estado" do jogo (onde está cada jogador, a bola,
    o resultado, os sons e os efeitos). Depois desenha esse estado com o código de sempre.
  - Entre dois estados o convidado continua o movimento de cada jogador com a velocidade
    que recebeu e corrige aos poucos (suavização), para não se ver aos saltos.
  - O jogador do PRÓPRIO convidado não espera pela rede (previsão): mexe-se logo com as teclas
    dele e vai sendo corrigido aos poucos pela posição que o anfitrião envia. Sem isto, cada
    tecla só se via ao fim de uma ida e volta ao servidor (0,2 a 0,4 s) e o jogador parecia
    "preso". Para corrigir bem, cada envio de teclas leva um número; o anfitrião devolve o último
    número que recebeu, o que dá o tempo de ida e volta (RTT). A posição do anfitrião é comparada
    com a posição que o convidado tinha há RTT segundos.
  - Remate na primeira pessoa (stickada), como no jogo normal: quem tem a bola carrega em X e os
    DOIS jogos abrem o ecrã do remate. Quem remata aponta e escolhe a força; o outro vê o mesmo
    ecrã em direto (espectador). Enquanto isso o jogo pára nos dois. Quem remata decide o
    resultado e envia-o; o anfitrião aplica-o no jogo 2D e avisa o convidado.

Assim os dois veem sempre o mesmo jogo (só existe uma simulação: a do anfitrião).

Se a internet falhar a meio da partida, o jogo não acaba logo:
  - de segundo a segundo cada jogo manda um "eco" ao servidor, que responde logo. Se passarem
    SEM_SERVIDOR_S segundos sem chegar nada do servidor, foi a NOSSA ligação que caiu: o jogo pára,
    mostra «A LIGAÇÃO CAIU» e tenta ligar outra vez de 2 em 2 segundos, com a chave secreta que o
    servidor deu ao emparelhar (rede.py). O servidor põe-nos outra vez no mesmo jogo;
  - se o servidor avisa que o OUTRO caiu ("caiu"), ou se não chega nada dele há SEM_ADVERSARIO_S
    segundos, o jogo pára e mostra «À ESPERA DO ADVERSÁRIO» até ele voltar.
O anfitrião tem o jogo todo guardado, por isso, quando a ligação volta, os estados que ele envia
30 vezes por segundo põem os dois outra vez iguais.
O Game herda desta classe (class Game(OnlineMixin)).
"""
import math
import random
import time
from collections import deque

import pygame

from passe_forte import PASSE_NORMAL

from settings import *
from ai import AgentIA
from ball import REMATE_FORCA, SPIN_RATE
from carreira import FORCA_EQUIPAS
from menu import MenuPausa, EcraFimJogo
from online_menu import EcraOnline, botoes_convite, desenhar_convite
from rede import Servidor, VERSAO
from remate_pov import MEIA_BOCA, RematePOV, decisao_para_rede, decisao_da_rede
from sons import som
import comando
from revanche import RevancheMixin
from emotes import EmotesMixin

ESTADOS_POR_SEGUNDO = 30
SEM_SERVIDOR_S = 5.0            # sem nada do servidor durante este tempo: a nossa ligação caiu
SEM_ADVERSARIO_S = 3.0          # sem nada do outro jogador: está com problemas na ligação
VOLTAR_A_LIGAR_S = 40.0         # quanto tempo se tenta voltar a ligar antes de desistir
ESPERAR_ADVERSARIO_S = 55.0     # (o servidor desiste aos 45 s e avisa; isto é só uma segurança)
DIFICULDADE_ONLINE = "normal"   # colegas e guarda-redes das duas equipas jogam ao mesmo nível


class OnlineMixin(RevancheMixin, EmotesMixin):

    def _online_iniciar(self, definicoes: dict):
        self.online = None               # None, "anfitriao" ou "convidado"
        self._servidor = None            # rede.Servidor (enquanto se está no ecrã JOGAR ONLINE ou a jogar)
        self.ligacao = None              # rede.Ligacao ao outro jogador, depois de emparelhados
        self._online_modo = None         # "aleatorio" ou "privado"
        self.ecra_online = None
        self.jogador_remoto = None       # anfitrião: o jogador da equipa de fora que o convidado controla
        self._input_remoto = (0, 0, False)
        self._acoes_remotas = []
        self._rede_t = 0.0
        self._rede_eventos_bola = []
        self._rede_x = []                # acontecimentos especiais (golo) para o convidado
        self._lista_rede = []            # convidado: jogadores pela ordem das mensagens
        self._input_enviado = None
        self._input_t = 0.0
        self._input_seq_remoto = 0       # anfitrião: número do último envio de teclas recebido
        # Convidado: previsão do próprio jogador
        self._seq_input = 0              # número do próximo envio de teclas
        self._envios = {}                # número -> instante em que foi enviado
        self._ultimo_ack = 0
        self._rtt = 0.15                 # tempo de ida e volta estimado (s)
        self._hist_pred = deque()        # (instante, x, y) do jogador previsto
        self._erro_pred = [0.0, 0.0]     # correção que falta aplicar aos poucos
        self._pred_jogador = None
        # Remate na primeira pessoa: quem remata ("anfitriao" ou "convidado") e envios
        self._online_mira = False        # (a mira do jogo normal nunca abre no online)
        self._pov_quem = None
        self._pov_t = self._pov_env_t = 0.0
        self._pov_enviado = False
        # Voltar a ligar
        self._retoma = None              # a nossa ligação caiu: {"inicio", "chave", "srv", "prox", "tent", "adv"}
        self._adv_espera_desde = None    # a ligação do outro caiu: desde quando se espera por ele
        self._rede_rx = 0.0              # quando chegou a última mensagem do outro jogador
        self._eco_t = 0.0

    # ================================================================== #
    # Ecrã "Jogar online"                                               #
    # ================================================================== #

    def abrir_online(self, erro: str = ""):
        self._online_largar_jogo()
        self.pausado = False
        self.jogo_ativo = False
        self.fim_jogo = False
        self.estado = "online"
        self.ecra_online = EcraOnline(self.screen, arena=self.rink._surf, servidor=self._online_servidor(),
                                      erro=erro)

    def _online_servidor(self) -> Servidor:
        """A ligação ao servidor do jogo (abre outra se ainda não há ou se caiu)."""
        if self._servidor is None or self._servidor.estado == "erro":
            if self._servidor is not None:
                self._servidor.fechar()
            self._servidor = Servidor(token=self.conta.token if self.conta.ligada else None, presenca=True)
            if self.ecra_online is not None:
                self.ecra_online.servidor = self._servidor
        return self._servidor

    # ------------------------------------------------------------------ desafios (convites)
    def _online_presenca(self, dt: float):
        """
        Com a conta aberta, o jogo fica ligado ao servidor nos menus, para os desafios dos amigos
        chegarem mesmo fora do ecrã JOGAR ONLINE (o convite aparece no menu principal).
        """
        if not self.conta.ligada or self.online or self.estado in ("jogo", "menu_selecao"):
            return
        self._presenca_t = getattr(self, "_presenca_t", 99.0) + dt
        srv = self._servidor
        if srv is None or (srv.estado == "erro" and self._presenca_t > 15.0):
            self._presenca_t = 0.0
            self._online_servidor()

    def _online_convite_ativo(self) -> bool:
        srv = self._servidor
        return (self.estado == "menu_principal" and srv is not None and bool(srv.convites)
                and self.conta.ligada and not self._convite_ativo())

    def _online_responder_convite(self, nome: str, aceita: bool):
        srv = self._online_servidor()
        srv._enviar({"t": "aceitar" if aceita else "recusar", "de": nome})
        if nome in srv.convites:
            srv.convites.remove(nome)
        if aceita:
            if self.estado != "online":
                self.abrir_online()
            self.ecra_online.mudar_fase("a_ligar")

    def _online_convite_evento(self, event) -> bool:
        """Convite no menu principal: ENTER/ACEITAR aceita, ESC/RECUSAR recusa. True se tratou o evento."""
        if not self._online_convite_ativo():
            return False
        nome = self._servidor.convites[0]
        sim, nao = botoes_convite()
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                som.ui("confirmar")
                self._online_responder_convite(nome, True)
            elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                som.ui("voltar")
                self._online_responder_convite(nome, False)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if sim.collidepoint(event.pos):
                self._online_responder_convite(nome, True)
            elif nao.collidepoint(event.pos):
                self._online_responder_convite(nome, False)
            return True
        return event.type != pygame.QUIT

    def _online_desenhar_convite_menu(self):
        if self._online_convite_ativo():
            desenhar_convite(self.screen, self._servidor.convites[0])

    def _online_eventos_ecra(self):
        ecra = self.ecra_online
        for event in pygame.event.get():
            acao = ecra.handle_event(event)
            self._som_acao(acao)
            if acao in ("aleatorio", "criar"):
                srv = self._online_servidor()
                if acao == "aleatorio":
                    srv.procurar()
                    ecra.mudar_fase("procurar")
                else:
                    srv.criar_sala()
                    ecra.mudar_fase("criar")
                ecra.erro = ""
            elif acao == "entrar":
                ecra.erro = ""
                ecra.mudar_fase("entrar")
            elif acao == "desafiar":
                ecra.erro = ""
                if not self.conta.ligada:
                    ecra.erro = "Para desafiar um amigo, entra primeiro na tua conta (no menu principal)."
                else:
                    ecra.mudar_fase("desafiar")
            elif isinstance(acao, tuple) and acao[0] == "desafiar_ok":
                nome = acao[1].strip()
                if len(nome) < 3:
                    ecra.erro = "Escreve a alcunha do teu amigo."
                    continue
                self._desafio_pid = self._online_servidor().pedir("desafiar", alcunha=nome)
                ecra.desafiado = nome
                ecra.erro = ""
                ecra.mudar_fase("desafio")
            elif isinstance(acao, tuple) and acao[0] in ("aceitar", "recusar"):
                self._online_responder_convite(acao[1], acao[0] == "aceitar")
            elif isinstance(acao, tuple) and acao[0] == "ligar":
                codigo = acao[1]
                if len(codigo) != 4:
                    ecra.erro = "O código tem 4 letras."
                    continue
                self._online_servidor().entrar_sala(codigo)
                ecra.erro = ""
                ecra.mudar_fase("a_ligar")
            elif acao == "cancelar":
                if self._servidor is not None:
                    self._servidor.cancelar()
                ecra.mudar_fase("inicio")
            elif acao == "voltar":
                self.ir_para_menu_principal()
                return
            elif acao == "sair":
                self._online_fechar_rede()
                self.running = False

    # ================================================================== #
    # Ligação: chamado no início de cada frame                            #
    # ================================================================== #

    def _online_tick(self, dt: float):
        self._rev_tick(dt)                         # o pedido de revanche do outro caduca (revanche.py)
        self._emotes_update(dt)                    # balões dos emotes (emotes.py)
        if self.ligacao is None:
            if self._servidor is not None and self.estado == "online":
                self._online_esperar_adversario()
            return
        if self._retoma is not None:
            self._online_retoma_tick()           # a nossa ligação caiu: a tentar voltar
            return
        # Primeiro as mensagens que já chegaram (a última pode ser o "adeus" do outro jogador)
        ligacao = self.ligacao
        msgs = ligacao.mensagens()
        if msgs:
            self._rede_rx = time.perf_counter()
        for msg in msgs:
            self._online_mensagem(msg)
            if self.ligacao is not ligacao:      # a ligação acabou a meio (ex.: "adeus")
                return
        if not ligacao.ativa:
            srv = self._servidor
            if self._online_em_jogo() and srv is not None and srv.estado == "erro" and srv.chave:
                self._online_comecar_retoma()    # foi a nossa internet: tenta voltar ao jogo
                return
            self._online_terminar(ligacao.erro or "O outro jogador saiu do jogo.")
            return
        if self._online_em_jogo():
            self._online_vigiar(dt)
            if self._retoma is not None or self.ligacao is not ligacao:
                return
        if self.fim_jogo and not self._resultado_enviado and self._servidor is not None:
            # Fim do jogo: os dois jogos enviam o resultado; se for igual, conta para o ranking
            self._servidor._enviar({"t": "resultado", "casa": self.golos_azul, "fora": self.golos_vermelho})
            self._resultado_enviado = True
            self._cq_fim_online(self.golos_azul, self.golos_vermelho)   # conquistas (vitória online)
        if self.estado == "jogo" and self.remate_pov is not None:
            self._online_pov_tick(dt)
        if self.online == "anfitriao" and self.estado == "jogo":
            self._online_enviar_estado(dt)
        if self.estado == "menu_selecao" and getattr(self.menu, "online_lado", None):
            # No ecrã das equipas, a escolha é repetida de segundo a segundo (para o outro a ver
            # mesmo que tenha aberto o ecrã depois)
            self._eq_t = getattr(self, "_eq_t", 0.0) + dt
            if self._eq_t > 1.0:
                self._eq_t = 0.0
                self._online_enviar_eq()

    def _online_esperar_adversario(self):
        """No ecrã JOGAR ONLINE: vê se o servidor já encontrou adversário (ou se deu erro)."""
        srv, ecra = self._servidor, self.ecra_online
        pid = getattr(self, "_desafio_pid", None)
        if pid is not None:
            r = srv.resposta(pid)
            if r is not None:
                self._desafio_pid = None
                if not r.get("ok") and ecra.fase == "desafio":
                    ecra.erro = r.get("erro", "")
                    ecra.mudar_fase("inicio")
        if srv.aviso_desafio:                        # ex.: «X recusou o desafio»
            ecra.erro, srv.aviso_desafio = srv.aviso_desafio, ""
            if ecra.fase in ("desafio", "a_ligar"):
                ecra.mudar_fase("inicio")
        if srv.aviso:                                # ex.: não existe sala com esse código
            ecra.erro, srv.aviso = srv.aviso, ""
            ecra.mudar_fase("entrar")
            return
        if srv.estado == "erro":
            if ecra.fase != "inicio":
                ecra.erro = srv.erro
                ecra.mudar_fase("inicio")
            return
        par = srv.tomar_emparelhamento()
        if par is None:
            return
        papel, self._online_modo = par
        self.online, self.ligacao = papel, srv.ligacao
        self.ligacao.enviar({"t": "ola", "versao": VERSAO})
        som.ui("confirmar")
        if papel == "convidado":
            ecra.modo = self._online_modo
            ecra.mudar_fase("espera")                # o anfitrião abre já o ecrã das equipas
        else:
            self._online_abrir_sala()                # cada um escolhe a sua equipa

    def _online_mensagem(self, msg: dict):
        t = msg.get("t")
        if t == "eq":
            # O adversário mudou de equipa ou ficou pronto (no ecrã das equipas)
            self._eq_adv = (msg.get("id"), bool(msg.get("p")))
            if self.estado == "menu_selecao" and getattr(self.menu, "online_lado", None):
                self.menu.por_adversario(*self._eq_adv)
                if self.online == "anfitriao":
                    self._online_talvez_comecar()
            return
        if t == "revanche":
            self._rev_receber()                    # o adversário quer a revanche (revanche.py)
            return
        if t == "emote":
            self._emote_receber(msg)               # «Boa!», «GG»... (emotes.py)
            return
        if t == "ola":
            if msg.get("versao") != VERSAO:
                self._online_terminar("O outro jogador tem outra versão do jogo. Atualizem os dois.")
        elif t == "adeus":
            self._online_terminar("O outro jogador saiu do jogo.")
        elif self.online == "anfitriao":
            if t == "in":
                n = msg.get("n", 0)
                if n >= self._input_seq_remoto:          # ignora teclas antigas que cheguem atrasadas
                    dx, dy, sp = msg["d"]
                    self._input_remoto = (max(-1, min(1, dx)), max(-1, min(1, dy)), bool(sp))
                    self._input_seq_remoto = n
            elif t == "acao" and msg.get("a") == "pov":
                self._online_abrir_pov("convidado")       # o convidado quer rematar (stickada)
            elif t == "acao" and msg.get("a") in ("passe", "trocar", "finta", "roleta"):
                f = msg.get("f")
                f = max(300.0, min(700.0, float(f))) if isinstance(f, (int, float)) else None
                self._acoes_remotas.append((msg["a"], None, f))
            elif t == "pov" and self._pov_espectador():
                self.remate_pov.definir_mira(msg["u"], msg["h"], msg["f"], msg["c"], msg.get("p"))
            elif t == "pov_remate" and self._pov_espectador():
                self.remate_pov.comecar_animacao(decisao_da_rede(msg["d"]))
            elif t == "pov_cancelar" and self.remate_pov is not None:
                self.remate_pov.terminado, self.remate_pov.resultado = True, None
        else:
            if t == "inicio":
                self.iniciar_partida(msg["casa"], msg["fora"])
                self._rev_reiniciar()
                self._online_preparar_convidado()
            elif t == "sala":
                # O anfitrião abriu o ecrã das equipas: o convidado escolhe a dele
                self._online_abrir_escolha("fora")
            elif t == "e" and self.estado == "jogo":
                self._online_aplicar_estado(msg)
            elif t == "pov_ini" and self.estado == "jogo":
                self._online_abrir_pov_convidado(msg)
            elif t == "pov" and self._pov_espectador():
                self.remate_pov.definir_mira(msg["u"], msg["h"], msg["f"], msg["c"], msg.get("p"))
            elif t == "pov_remate" and self._pov_espectador():
                self.remate_pov.comecar_animacao(decisao_da_rede(msg["d"]))
            elif t == "pov_fim":
                self.remate_pov = None                    # o anfitrião já aplicou o remate

    # ================================================================== #
    # Voltar a ligar                                                      #
    # ================================================================== #

    def _online_em_jogo(self) -> bool:
        return bool(self.online) and self.estado == "jogo" and not self.fim_jogo

    def _online_parado(self) -> bool:
        """O jogo está parado à espera da ligação (a nossa ou a do outro)."""
        return self._online_em_jogo() and (self._retoma is not None or self._adv_espera_desde is not None)

    def _online_vigiar(self, dt: float):
        """Durante a partida: vê se a nossa ligação e a do outro jogador estão vivas."""
        srv, agora = self._servidor, time.perf_counter()
        self._eco_t += dt
        if self._eco_t >= 1.0:
            self._eco_t = 0.0
            srv.eco()
        if agora - srv.t_rx > SEM_SERVIDOR_S:
            self._online_comecar_retoma()
            return
        if not self._rede_rx:
            self._rede_rx = agora
        # Na stickada o outro pode passar uns segundos sem enviar nada: aí só conta o aviso do servidor
        calado = self.remate_pov is None and agora - self._rede_rx > SEM_ADVERSARIO_S
        if self.ligacao.adversario_caiu or calado:
            if self._adv_espera_desde is None:
                self._adv_espera_desde = agora
            elif agora - self._adv_espera_desde > ESPERAR_ADVERSARIO_S:
                self._online_terminar("O outro jogador perdeu a ligação e não voltou.")
        elif self._adv_espera_desde is not None:
            self._adv_espera_desde = None
            self._msg_texto, self._msg_timer, self._msg_equipa = "O ADVERSÁRIO VOLTOU", 2.0, "azul"

    def _online_comecar_retoma(self):
        """A nossa ligação caiu a meio do jogo: fecha-a (sem dizer adeus) e começa a tentar voltar."""
        velho = self._servidor
        agora = time.perf_counter()
        self._retoma = {"inicio": agora, "chave": velho.chave, "srv": None, "prox": agora, "tent": 0,
                        "adv": velho.adversario}
        self._adv_espera_desde = None
        velho.fechar(despedir=False)
        velho.estado, velho.erro = "erro", "Perdeu-se a ligação ao servidor do jogo."
        self._cancelar_mira()

    def _online_retoma_tick(self):
        r, agora = self._retoma, time.perf_counter()
        if agora - r["inicio"] > VOLTAR_A_LIGAR_S:
            self._online_terminar("A ligação à internet caiu e não voltou a tempo.")
            return
        s = r["srv"]
        if s is None:
            if agora >= r["prox"]:
                r["tent"] += 1
                r["srv"] = Servidor(token=self.conta.token if self.conta.ligada else None, retomar=r["chave"],
                                    presenca=True)
            return
        if s.retomado:
            # Voltámos ao mesmo jogo: o anfitrião continua a simulação e o convidado volta a recebê-la
            self._servidor, self.ligacao = s, s.ligacao
            s.adversario = r["adv"]
            self._retoma = None
            self._rede_rx = self._eco_t = 0.0
            self._input_enviado = None
            self._msg_texto, self._msg_timer, self._msg_equipa = "LIGAÇÃO RECUPERADA", 2.0, "azul"
            som.ui("confirmar")
            return
        if s.retomado is False:
            s.fechar(despedir=False)
            r["srv"] = None
            self._online_terminar("Voltaste a ligar, mas o jogo já tinha acabado.")
            return
        a_ligar_ha_muito = s.estado == "a_ligar" and agora - s.t_inicio > 6
        if s.estado == "erro" or a_ligar_ha_muito:
            s.fechar(despedir=False)
            r["srv"], r["prox"] = None, agora + 2.0      # tenta outra vez daqui a 2 segundos

    def _online_desenhar_espera(self, s):
        if not self._online_parado():
            return
        from componentes import texto
        sombra = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 150))
        s.blit(sombra, (0, 0))
        caixa = pygame.Rect(0, 0, 600, 170)
        caixa.center = (s.get_width() // 2, s.get_height() // 2 - 40)
        pygame.draw.rect(s, (12, 20, 44), caixa, border_radius=16)
        agora = time.perf_counter()
        pontos = "." * (1 + int(agora * 2.5) % 3)
        if self._retoma is not None:
            r = self._retoma
            falta = max(0, int(VOLTAR_A_LIGAR_S - (agora - r["inicio"])))
            cor, titulo = (255, 170, 70), "A LIGAÇÃO CAIU"
            linha1 = "A voltar a ligar" + pontos
            linha2 = f"Tentativa {max(1, r['tent'])}  •  desistimos daqui a {falta} s"
        else:
            cor, titulo = (120, 200, 255), "À ESPERA DO ADVERSÁRIO"
            linha1 = "A ligação do outro jogador falhou. O jogo está parado" + pontos
            linha2 = "Esperamos até 45 s  •  ESC para abandonar"
        pygame.draw.rect(s, cor, caixa, 2, border_radius=16)
        texto(s, titulo, 30, cor, (caixa.centerx, caixa.top + 44), sombra=True)
        texto(s, linha1, 16, (225, 233, 252), (caixa.centerx, caixa.top + 94), negrito=False)
        texto(s, linha2, 13, (150, 170, 215), (caixa.centerx, caixa.top + 126), negrito=False)

    def _online_titulo(self) -> str:
        adv = self._servidor.adversario if self._servidor is not None else None
        return f"JOGO ONLINE vs {adv}  •  " if adv else "JOGO ONLINE  •  "

    def _online_largar_jogo(self):
        """Sai do jogo com o outro jogador (despedindo-se dele), mas fica ligado ao servidor."""
        if self._retoma is not None:
            if self._retoma["srv"] is not None:
                self._retoma["srv"].fechar()             # se já tinha voltado ao jogo, despede-se
            self._retoma = None
        self._adv_espera_desde = None
        self._rede_rx = 0.0
        if self.ligacao is not None:
            self.ligacao.terminar()              # envia "adeus" ao outro jogador
        if self._servidor is not None:
            self._servidor.ligacao = None
        self.ligacao = None
        self.online = None
        self._online_modo = None
        self.jogador_remoto = None
        self.remate_pov = None
        som.gravacao = None

    def _online_fechar_rede(self):
        """Sai do modo online: larga o jogo e fecha a ligação ao servidor."""
        self._online_largar_jogo()
        if self._servidor is not None:
            self._servidor.fechar()
            self._servidor = None

    def _online_sair(self):
        """O próprio jogador saiu (pausa → abandonar, ou no fim do jogo)."""
        self.abrir_online()

    def _online_terminar(self, erro: str):
        """A ligação acabou do outro lado: volta ao ecrã online com a explicação."""
        self.abrir_online(erro)

    # ================================================================== #
    # ANFITRIÃO                                                           #
    # ================================================================== #

    def _online_abrir_sala(self):
        """Anfitrião: abre o ecrã das equipas e avisa o convidado para abrir o dele."""
        if self.ligacao is not None:
            self.ligacao.enviar({"t": "sala"})
        self._online_abrir_escolha("casa")

    def _online_abrir_escolha(self, lado: str):
        """Ecrã das equipas do jogo online: cada um escolhe a sua (lado "casa" ou "fora")."""
        self.abrir_selecao_equipas()
        m = self.menu
        m.online_lado = lado
        m.pronto = m.adv_pronto = False
        m.adv_nome = self._servidor.adversario if self._servidor is not None else None
        adv = getattr(self, "_eq_adv", None)
        self._eq_adv = None
        if adv is not None and adv[0]:
            m.por_adversario(adv[0], False)
        self._eq_t = 0.0
        self._online_enviar_eq()

    def _online_enviar_eq(self):
        if self.ligacao is not None and getattr(self.menu, "online_lado", None):
            self.ligacao.enviar({"t": "eq", "id": self.menu.minha_equipa(), "p": int(self.menu.pronto)})

    def _online_talvez_comecar(self):
        """Anfitrião: os dois prontos e com equipas diferentes → começa o jogo."""
        m = self.menu
        casa, fora = m.get_equipas()
        if m.pronto and m.adv_pronto and casa != fora:
            self._online_comecar(casa, fora)

    def _online_eventos_escolha(self, res):
        """Teclas e cliques no ecrã das equipas do jogo online."""
        if res in ("mudou", "pronto"):
            if res == "pronto":
                self.menu.pronto = not self.menu.pronto
            self._online_enviar_eq()
            if self.online == "anfitriao":
                self._online_talvez_comecar()
        elif res == "voltar":
            self.abrir_online()                   # sai do jogo online
        elif res == "sair":
            self._online_fechar_rede()
            self.running = False

    def _online_comecar(self, casa_id: str, fora_id: str):
        self.iniciar_partida(casa_id, fora_id)
        self._rev_reiniciar()
        self.modo_carreira = False
        # As duas equipas iguais: colegas e guarda-redes no mesmo nível
        for a in self.agentes_vermelhos:
            a.definir_dificuldade(DIFICULDADE_ONLINE)
        self.gr_vermelho.definir_dificuldade(DIFICULDADE_ONLINE)
        # O convidado controla o primeiro jogador da equipa de fora
        remoto = list(self.equipa_vermelha)[0]
        self.agentes_vermelhos = [a for a in self.agentes_vermelhos if a.jogador is not remoto]
        remoto.humano = remoto.remoto = remoto.selecionado = True
        self.jogador_remoto = remoto
        self._input_remoto = (0, 0, False)
        self._input_seq_remoto = 0
        self._acoes_remotas = []
        self._online_mira = False
        som.gravacao = []
        self._rede_eventos_bola = []
        self._rede_x = []
        self._rede_t = 1.0                       # envia o primeiro estado logo
        self._msg_texto = self._online_titulo() + self._msg_texto
        self.ligacao.enviar({"t": "inicio", "casa": casa_id, "fora": fora_id})

    def _online_controlar_remoto(self):
        """Aplica ao jogador da equipa de fora os comandos que chegaram do convidado."""
        j = self.jogador_remoto
        if j is None:
            return
        dx, dy, sprint = self._input_remoto
        j.aplicar_controlo(dx, dy, sprint)
        for a, _d, _f in self._acoes_remotas:
            if a == "passe":
                self._acao_passe(self.jogador_remoto, _f)        # _f = força do passe forte (ou None)
            elif a == "trocar":
                self._trocar_remoto_proximo()
            elif a == "finta":
                self._pedir_finta(self.jogador_remoto, dx, dy)
            elif a == "roleta":
                self._pedir_finta(self.jogador_remoto, dx, dy, "roleta")
        self._acoes_remotas.clear()
        self._auto_selecionar_remoto()

    def _trocar_remoto(self, novo):
        """O controlo do convidado passa para outro jogador da equipa de fora (o antigo volta à IA)."""
        antigo = self.jogador_remoto
        if novo is antigo or antigo is None:
            return
        antigo.humano = antigo.remoto = antigo.selecionado = False
        antigo.set_target(0.0, 0.0)
        papel = getattr(antigo, "papel", "avancado")
        pos_base = getattr(antigo, "pos_tatica", self._pos_tatica_verm(papel, (antigo.pos_x, antigo.pos_y)))
        agente = AgentIA(antigo, papel, "vermelho", pos_base, self.rink.baliza_esq, self.rink.baliza_dir,
                         dificuldade=DIFICULDADE_ONLINE, gr_adversario=self.gr_azul)
        agente.definir_forca(FORCA_EQUIPAS.get(self.equipa_fora_id, 79))
        self.agentes_vermelhos = [a for a in self.agentes_vermelhos if a.jogador is not novo] + [agente]
        novo.humano = novo.remoto = novo.selecionado = True
        self.jogador_remoto = novo

    def _trocar_remoto_proximo(self):
        r = self.jogador_remoto
        outros = [j for j in self.equipa_vermelha if j is not r]
        if outros:
            b = self.bola
            self._trocar_remoto(min(outros, key=lambda j: math.hypot(j.pos_x - b.pos_x, j.pos_y - b.pos_y)))

    def _auto_selecionar_remoto(self):
        """Igual ao _auto_selecionar da equipa da casa, mas para o jogador do convidado."""
        b, r = self.bola, self.jogador_remoto
        if b.dono is not None:
            if b.dono in self.equipa_vermelha and b.dono is not r:
                self._trocar_remoto(b.dono)
            return
        if r.tem_bola or b.vel.length() > 220:
            return
        melhor, melhor_d = r, math.hypot(r.pos_x - b.pos_x, r.pos_y - b.pos_y)
        for j in self.equipa_vermelha:
            if j is not r:
                d = math.hypot(j.pos_x - b.pos_x, j.pos_y - b.pos_y)
                if d < melhor_d - 80:
                    melhor, melhor_d = j, d
        if melhor is not r:
            self._trocar_remoto(melhor)

    def _remate_rapido(self, j):
        """
        Online não há o ecrã do remate na primeira pessoa (pararia o jogo do outro jogador).
        O remate vai direto à baliza: para cima ou para baixo conforme a seta que se está a carregar.
        """
        if not self.jogo_ativo or not j.tem_bola:
            return
        r = self.rink
        gx = r.linha_golo_esq_x if j.equipa == "azul" else r.linha_golo_dir_x
        cy = r.rect.centery
        mira = max(-1.0, min(1.0, j.vetor_direcao.y))
        alvo_y = cy + mira * MEIA_BOCA * 0.8 + random.uniform(-12, 12)
        v = pygame.math.Vector2(gx - j.pos_x, alvo_y - j.pos_y)
        if v.length_squared() == 0:
            return
        forca = REMATE_FORCA * random.uniform(0.82, 1.0)
        j.fazer_remate_com_forca(self.bola, v.normalize(), forca)

    def _online_enviar_estado(self, dt: float):
        self._rede_t += dt
        if self._rede_t < 1.0 / ESTADOS_POR_SEGUNDO:
            return
        self._rede_t = 0.0
        lista = list(self.equipa_azul) + list(self.equipa_vermelha)
        indice = {p: i for i, p in enumerate(lista)}
        b = self.bola

        def r(v):
            return round(float(v), 1)

        msg = {
            "t": "e",
            "j": [[r(p.pos_x), r(p.pos_y), r(p.vel_x), r(p.vel_y), round(p.vetor_direcao.x, 2),
                   round(p.vetor_direcao.y, 2), p._estado_action or "", round(p._action_timer, 2),
                   int(p.tem_bola), int(p.selecionado), int(p._sprint_ativo)] for p in lista],
            "g": [[r(g.pos_y), r(g.vel_y), round(g._defender_timer, 2)] for g in (self.gr_azul, self.gr_vermelho)],
            # (campo extra: x do GR e estirada; um jogo mais antigo ignora-o)
            "gx": [[r(g.pos_x), (g._mergulho["lado"] if g._mergulho else 0), round(g._no_chao, 2), g._lado_chao]
                   for g in (self.gr_azul, self.gr_vermelho)],
            "b": [r(b.pos_x), r(b.pos_y), r(b.vel.x), r(b.vel.y), indice.get(b.dono, -1)],
            "p": [self.golos_azul, self.golos_vermelho, self.faltas_azul, self.faltas_vermelho,
                  r(self.tempo_restante), self.parte],
            "m": [self._msg_texto, r(self._msg_timer), getattr(self, "_msg_equipa", "azul")],
            "f": [int(self._falta_ativa), r(self._falta_timer), self._falta_tipo, self._msg_falta,
                  self._msg_falta_sub],
            "s": list(som.gravacao or []),
            "ev": [[t, r(f), r(x), r(y)] for t, f, x, y in self._rede_eventos_bola],
            "x": list(self._rede_x),
            "fim": int(self.fim_jogo),
            "n": self._input_seq_remoto,         # último envio de teclas do convidado (para o RTT)
            # Estatísticas da partida (remates, defesas e segundos de posse de cada equipa)
            "st": [[e["remates"], e["defesas"], round(e["posse"], 1)]
                   for e in (self.stats_jogo["azul"], self.stats_jogo["vermelho"])],
        }
        if self.fim_jogo:
            msg["mc"] = self.marcadores
        self.ligacao.enviar(msg)
        if som.gravacao is not None:
            som.gravacao.clear()
        self._rede_eventos_bola.clear()
        self._rede_x.clear()

    # ================================================================== #
    # CONVIDADO                                                           #
    # ================================================================== #

    def _online_preparar_convidado(self):
        self.modo_carreira = False
        self.agentes_azul, self.agentes_vermelhos = [], []
        self._lista_rede = list(self.equipa_azul) + list(self.equipa_vermelha)
        for p in self._lista_rede:
            p.humano = p.selecionado = False
            p._rede = None
        self.jogador_humano = list(self.equipa_vermelha)[0]
        self.jogador_humano.selecionado = True
        self.bola._rede = None
        self._input_enviado = None
        self._input_t = 0.0
        # (o número dos envios de teclas nunca volta a 0: assim o anfitrião nunca o confunde
        # com um envio antigo de outro jogo)
        self._envios.clear()
        self._hist_pred.clear()
        self._erro_pred = [0.0, 0.0]
        self._pred_jogador = None
        self._online_mira = False
        self._msg_texto = self._online_titulo() + self._msg_texto

    def _online_aplicar_estado(self, msg: dict):
        agora = time.perf_counter()
        # Tempo de ida e volta: o anfitrião devolve o número do último envio de teclas que recebeu
        n = msg.get("n", 0)
        if n > self._ultimo_ack and n in self._envios:
            amostra = agora - self._envios[n]
            self._rtt = max(0.02, min(1.0, self._rtt * 0.8 + amostra * 0.2))
            self._ultimo_ack = n
        for p, d in zip(self._lista_rede, msg["j"]):
            x, y, vx, vy, dx, dy, acao, t_acao, tb, sel, sp = d
            if sel and p.equipa == "vermelho":
                self.jogador_humano = p
            if p._rede is None:                      # primeiro estado: põe logo no sítio
                p.pos_x, p.pos_y = x, y
            p._rede = (x, y, vx, vy, agora)
            p.tem_bola, p.selecionado = bool(tb), bool(sel)
            if acao and p._estado_action != acao:
                p._comecar_acao(acao, t_acao)
            if p is self.jogador_humano:
                self._corrigir_previsao(p, x, y, agora)
                continue                             # o próprio jogador mexe-se com as teclas locais
            p.vel_x, p.vel_y = vx, vy
            p._target_vx, p._target_vy = vx, vy
            p._sprint_ativo = bool(sp)
            if dx or dy:
                p.vetor_direcao.update(dx, dy)
        for g, (y, vy, t_def) in zip((self.gr_azul, self.gr_vermelho), msg["g"]):
            g._rede_y, g.vel_y, g._defender_timer = y, vy, t_def
        for g, (x, mergulho, chao, lado_chao) in zip((self.gr_azul, self.gr_vermelho), msg.get("gx", [])):
            g._rede_x = x
            g._mergulho = {"t": 0.0, "lado": mergulho} if mergulho else None
            g._no_chao, g._lado_chao = chao, lado_chao
        bx, by, bvx, bvy, dono = msg["b"]
        b = self.bola
        b.vel.update(bvx, bvy)
        b.dono = self._lista_rede[dono] if 0 <= dono < len(self._lista_rede) else None
        if b._rede is None:
            b.pos_x, b.pos_y = bx, by
        b._rede = (bx, by, agora)
        if b.dono is not None and b.dono._rede is not None:
            b._offset_dono = (bx - b.dono._rede[0], by - b.dono._rede[1])

        (self.golos_azul, self.golos_vermelho, self.faltas_azul, self.faltas_vermelho,
         self.tempo_restante, self.parte) = msg["p"]
        self._msg_texto, self._msg_timer, self._msg_equipa = msg["m"]
        for eq, valores in zip(("azul", "vermelho"), msg.get("st") or []):
            self.stats_jogo[eq] = dict(zip(("remates", "defesas", "posse"), valores))
        falta_ativa, self._falta_timer, self._falta_tipo, self._msg_falta, self._msg_falta_sub = msg["f"]
        self._falta_ativa = bool(falta_ativa)

        # Sons e efeitos do que aconteceu desde o último estado
        for nome, volume, x in msg["s"]:
            som.tocar(nome, volume, x)
        cam = self.rink.camera
        for tipo, forca, x, y in msg["ev"]:
            sx, sy = cam.projetar(x, y)
            self._efeitos_bola(tipo, forca, sx, sy)
        for ev in msg["x"]:
            if ev[0] == "golo":
                self._festa_golo(ev[1], ev[2])
                som.cantico_golo(self.equipa_casa_id if ev[1] == "azul" else self.equipa_fora_id)

        if msg.get("fim") and not self.fim_jogo:
            self.marcadores = msg.get("mc", [])
            self.pausado = False
            self.jogo_ativo = False
            self.fim_jogo = True
            self.ecra_fim = EcraFimJogo(self.screen, online="convidado")

    # Erro a partir do qual o jogador previsto salta logo para a posição do anfitrião
    # (reposição depois de um golo, falta, choque forte)
    _SALTO_PREVISAO = 110

    def _corrigir_previsao(self, p, x: float, y: float, agora: float):
        """
        Compara a posição que o anfitrião enviou com a posição que o jogador previsto tinha há
        RTT segundos (é essa que o anfitrião já conhece) e guarda a diferença para a corrigir aos poucos.
        """
        if p is not self._pred_jogador:
            # Passou a controlar outro jogador: começa no sítio que o anfitrião diz
            self._pred_jogador = p
            self._hist_pred.clear()
            self._erro_pred = [0.0, 0.0]
            p.pos_x, p.pos_y = x, y
            return
        alvo = agora - self._rtt
        hx, hy = p.pos_x, p.pos_y
        for t, px, py in self._hist_pred:            # posição prevista mais perto desse instante
            hx, hy = px, py
            if t >= alvo:
                break
        self._erro_pred = [x - hx, y - hy]
        if math.hypot(*self._erro_pred) > self._SALTO_PREVISAO:
            p.pos_x += self._erro_pred[0]
            p.pos_y += self._erro_pred[1]
            self._erro_pred = [0.0, 0.0]
            self._hist_pred.clear()

    def _teclas_movimento(self):
        """(dx, dy, sprint) das teclas que se estão a carregar (0 se o jogo está parado)."""
        if self.pausado or self.fim_jogo:
            return 0, 0, False
        k = comando.teclas()             # teclado + comando
        dx = int(k[pygame.K_RIGHT] or k[pygame.K_d]) - int(k[pygame.K_LEFT] or k[pygame.K_a])
        dy = int(k[pygame.K_DOWN] or k[pygame.K_s]) - int(k[pygame.K_UP] or k[pygame.K_w])
        return dx, dy, bool(k[pygame.K_LSHIFT] or k[pygame.K_RSHIFT])

    def _mover_previsto(self, p, dt: float, agora: float):
        """O jogador do convidado: anda logo com as teclas e é corrigido aos poucos pelo anfitrião."""
        if self._falta_ativa:
            # Numa falta o anfitrião põe os jogadores no sítio: segue-o sem prever
            x, y = p._rede[0], p._rede[1]
            p.vel_x = p.vel_y = 0.0
            p.pos_x += (x - p.pos_x) * min(1.0, dt * 10)
            p.pos_y += (y - p.pos_y) * min(1.0, dt * 10)
            self._hist_pred.clear()
            self._erro_pred = [0.0, 0.0]
        else:
            p.aplicar_controlo(*self._teclas_movimento())
            p._aplicar_inercia(dt)
            p._mover(dt, self.rink.rect, self.rink)
            # Correção aos poucos (cerca de 1/6 de segundo), para não se notar
            k = min(1.0, dt * 6)
            cx, cy = self._erro_pred[0] * k, self._erro_pred[1] * k
            p.pos_x += cx
            p.pos_y += cy
            self._erro_pred[0] -= cx
            self._erro_pred[1] -= cy
            if cx or cy:
                # O caminho guardado também é corrigido: senão, no estado seguinte, a mesma
                # diferença voltava a ser contada e o jogador passava do sítio certo
                self._hist_pred = deque((t, x + cx, y + cy) for t, x, y in self._hist_pred)
            self._hist_pred.append((agora, p.pos_x, p.pos_y))
            while self._hist_pred and self._hist_pred[0][0] < agora - 1.5:
                self._hist_pred.popleft()
        p.rect.center = (round(p.pos_x), round(p.pos_y))
        p._atualizar_animacao(dt)

    def _update_convidado(self, dt: float):
        if self.remate_pov is not None:
            pov = self.remate_pov
            pov.update(dt)
            if pov.terminado and not pov.espectador:
                if pov.resultado is None:
                    self.ligacao.enviar({"t": "pov_cancelar"})    # cancelou com ESC
                self.remate_pov = None
            return
        if self.pausado:
            self.menu_pausa.update(dt)
        if self.fim_jogo:
            self.ecra_fim.update(dt)
        self.efeitos.tempo(dt)                 # só para as partículas e textos andarem
        self._online_enviar_input(dt)
        self._online_suavizar(dt)
        self._efeitos_posse()
        if self._msg_timer > 0:
            self._msg_timer -= dt

    def _online_enviar_input(self, dt: float):
        dx, dy, sprint = estado = self._teclas_movimento()
        self._input_t += dt
        # Envia logo que muda e, de 0,1 em 0,1 s, outra vez (para o caso de se perder alguma
        # coisa e para medir o tempo de ida e volta)
        if estado != self._input_enviado or self._input_t > 0.1:
            self._seq_input += 1
            agora = time.perf_counter()
            self._envios[self._seq_input] = agora
            if len(self._envios) > 60:                    # esquece os envios antigos
                for n in [n for n, t in self._envios.items() if t < agora - 2.0]:
                    del self._envios[n]
            self.ligacao.enviar({"t": "in", "d": [dx, dy, int(sprint)], "n": self._seq_input})
            self._input_enviado, self._input_t = estado, 0.0

    def _online_suavizar(self, dt: float):
        """Põe cada jogador e a bola no sítio, a partir do último estado recebido, sem saltos."""
        agora = time.perf_counter()
        k = min(1.0, dt * 14)
        for p in self._lista_rede:
            if p._rede is None:
                continue
            if p is self.jogador_humano and p is self._pred_jogador:
                self._mover_previsto(p, dt, agora)
                continue
            x, y, vx, vy, t0 = p._rede
            adiantar = min(agora - t0, 0.12)          # continua o movimento entre dois estados
            tx, ty = x + vx * adiantar, y + vy * adiantar
            if math.hypot(tx - p.pos_x, ty - p.pos_y) > 120:
                p.pos_x, p.pos_y = tx, ty               # muito longe (ex.: reposição): salta
            else:
                p.pos_x += (tx - p.pos_x) * k
                p.pos_y += (ty - p.pos_y) * k
            p.rect.center = (round(p.pos_x), round(p.pos_y))
            p._atualizar_animacao(dt)
        for g in (self.gr_azul, self.gr_vermelho):
            if hasattr(g, "_rede_y"):
                g.pos_y += (g._rede_y - g.pos_y) * k
                if hasattr(g, "_rede_x"):
                    g.pos_x += (g._rede_x - g.pos_x) * k
                g._atualizar_animacao(dt, self.bola)
        b = self.bola
        if b._rede is None:
            return
        bx, by, t0 = b._rede
        if b.dono is not None:
            ox, oy = getattr(b, "_offset_dono", (0.0, 0.0))
            b.pos_x, b.pos_y = b.dono.pos_x + ox, b.dono.pos_y + oy
        else:
            adiantar = min(agora - t0, 0.12)
            tx, ty = bx + b.vel.x * adiantar, by + b.vel.y * adiantar
            if math.hypot(tx - b.pos_x, ty - b.pos_y) > 90:
                b.pos_x, b.pos_y = tx, ty
            else:
                kb = min(1.0, dt * 22)
                b.pos_x += (tx - b.pos_x) * kb
                b.pos_y += (ty - b.pos_y) * kb
            b._angulo = (b._angulo + b.vel.length() * dt * SPIN_RATE) % 360.0
            b.image = pygame.transform.rotate(b._imagem_base, b._angulo)
        b.rect = b.image.get_rect(center=(round(b.pos_x), round(b.pos_y)))

    # ================================================================== #
    # Teclas durante um jogo online (anfitrião e convidado)              #
    # ================================================================== #

    # ------------------------------------------------------------------ #
    # Remate na primeira pessoa (stickada) no jogo online                 #
    # ------------------------------------------------------------------ #

    def _pov_espectador(self) -> bool:
        return self.remate_pov is not None and self.remate_pov.espectador

    def _online_pedir_remate(self):
        """X com a bola: o anfitrião abre logo a stickada; o convidado pede-a ao anfitrião."""
        j = self.jogador_humano
        if self.remate_pov is not None or j is None or not j.tem_bola or self.pausado or self.fim_jogo:
            return
        if self.online == "convidado":
            self.ligacao.enviar({"t": "acao", "a": "pov"})
        else:
            self._online_abrir_pov("anfitriao")

    def _online_criar_pov(self, j, quem: str, espectador: bool, vel=None):
        """Ecrã do remate: a equipa da casa ataca a baliza da esquerda e a de fora a da direita."""
        casa = quem == "anfitriao"
        return RematePOV(self.screen, self.rink, j, self.gr_vermelho if casa else self.gr_azul, DIFICULDADE_ONLINE,
                         limite_tempo=None if espectador else 5.0, cor_linhas=self.rink.cor_linhas,
                         defensores=list(self.equipa_vermelha if casa else self.equipa_azul),
                         velocidade=vel if vel is not None else (j.vel_x, j.vel_y), placar=self._placar_pov(),
                         baliza="esq" if casa else "dir", espectador=espectador)

    def _online_abrir_pov(self, quem: str):
        """Anfitrião: abre a stickada (de quem remata) e avisa o convidado. O jogo pára nos dois."""
        if self.remate_pov is not None or not self.jogo_ativo or self.fim_jogo:
            return
        j = self.jogador_humano if quem == "anfitriao" else self.jogador_remoto
        if j is None or not j.tem_bola:
            return
        r = self.rink
        frente = (j.pos_x - r.linha_golo_esq_x) if quem == "anfitriao" else (r.linha_golo_dir_x - j.pos_x)
        if frente < 30:
            self._remate_rapido(j)              # atrás da linha de golo não se vê a baliza
            return
        self.remate_pov = self._online_criar_pov(j, quem, espectador=quem != "anfitriao")
        self._pov_quem, self._pov_t, self._pov_env_t, self._pov_enviado = quem, 0.0, 0.0, False
        self._input_remoto = (0, 0, False)
        som.gravacao = None                     # os sons da stickada tocam nos dois ecrãs: não se enviam
        lista = list(self.equipa_azul) + list(self.equipa_vermelha)
        self.ligacao.enviar({"t": "pov_ini", "quem": quem, "j": lista.index(j),
                             "p": [round(j.pos_x, 1), round(j.pos_y, 1)], "v": [round(j.vel_x, 1), round(j.vel_y, 1)]})

    def _online_abrir_pov_convidado(self, msg: dict):
        """Convidado: abre a stickada - a dele (se é ele que remata) ou a do anfitrião, a ver."""
        i = msg.get("j", -1)
        if not 0 <= i < len(self._lista_rede):
            return
        j = self._lista_rede[i]
        j.pos_x, j.pos_y = msg["p"]
        quem = msg["quem"]
        self.remate_pov = self._online_criar_pov(j, quem, espectador=quem != "convidado", vel=tuple(msg["v"]))
        self._pov_quem, self._pov_t, self._pov_env_t, self._pov_enviado = quem, 0.0, 0.0, False

    def _online_pov_tick(self, dt: float):
        """Quem remata envia a mira (20 vezes por segundo) e, ao rematar, a decisão."""
        pov = self.remate_pov
        self._pov_t += dt
        if pov.espectador:
            # Segurança: se a decisão nunca chegar (ligação má), o anfitrião desiste do remate
            if self.online == "anfitriao" and pov._decisao is None and self._pov_t > 12:
                pov.terminado, pov.resultado = True, None
            return
        if pov.estado == "mirar":
            self._pov_env_t += dt
            if self._pov_env_t >= 0.05:
                self._pov_env_t = 0.0
                self.ligacao.enviar({"t": "pov", "u": round(pov.u, 1), "h": round(pov.h, 1),
                                     "f": round(pov.forca, 3), "c": int(pov.a_carregar),
                                     "p": [round(pov.pos[0], 1), round(pov.pos[1], 1)]})
        elif pov._decisao is not None and not self._pov_enviado:
            self._pov_enviado = True
            self.ligacao.enviar({"t": "pov_remate", "d": decisao_para_rede(pov._decisao)})

    def _online_fechar_pov(self):
        """Anfitrião: a stickada acabou - aplica o resultado no jogo 2D e avisa o convidado."""
        pov = self.remate_pov
        if self._pov_quem == "convidado":
            self._aplicar_remate(pov.resultado, self.jogador_remoto, "dir")
        else:
            self._aplicar_remate(pov.resultado, self.jogador_humano, "esq")
        self.remate_pov = None
        som.gravacao = []
        if self.ligacao is not None:
            self.ligacao.enviar({"t": "pov_fim"})

    def _online_acao(self, acao: str, forca: float = None):
        if acao == "remate":
            self._online_pedir_remate()
        elif self.online == "convidado":
            msg = {"t": "acao", "a": acao}
            if forca is not None:
                msg["f"] = round(forca)                  # passe forte (passe_forte.py)
            self.ligacao.enviar(msg)
        elif acao == "passe":
            self._acao_passe(forca=forca)
        elif acao == "trocar":
            self._selecionar_jogador_proximo()
        elif acao == "finta":
            self._pedir_finta_humano()
        elif acao == "roleta":
            self._pedir_finta_humano("roleta")

    def _online_eventos_jogo(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._online_fechar_rede()
                self.running = False
                return
            if self.remate_pov is not None:
                self.remate_pov.handle_event(event)      # (o espectador ignora as teclas)
                continue
            if self.pausado:
                acao = self.menu_pausa.handle_event(event)
                self._som_acao(acao)
                if acao == "continuar":
                    self.pausado = False
                elif acao == "menu":
                    self._online_sair()
                    return
                elif acao == "sair":
                    self._online_fechar_rede()
                    self.running = False
                    return
                continue
            if self.fim_jogo:
                acao = self.ecra_fim.handle_event(event)
                self._som_acao(acao)
                if acao == "menu":
                    self._online_sair()
                    return
                if acao == "sair":
                    self._online_fechar_rede()
                    self.running = False
                    return
                if acao == "revanche":
                    self._rev_pedir()                    # os dois têm de carregar (revanche.py)
                    if not self.fim_jogo:
                        return                           # já começou o jogo novo
                    continue
                if self.online == "anfitriao" and acao == "equipas":
                    self._online_abrir_sala()
                    return
                continue
            if event.type == pygame.KEYDOWN:
                k = event.key
                if k in (pygame.K_ESCAPE, pygame.K_p, pygame.K_m):
                    self.pausado = True
                    self.menu_pausa = MenuPausa(self.screen, modo_online=True)
                elif k == pygame.K_F3:
                    self.show_debug = not self.show_debug
                elif self._emote_tecla(k):
                    pass                                 # teclas 1-4 e 0: emotes (emotes.py)
                elif k == pygame.K_z:
                    self._passe_premir(sem_bola=True)    # o passe sai ao largar (passe forte se mantiver)
                elif k == pygame.K_x:
                    self._online_pedir_remate()          # stickada (remate na primeira pessoa)
                elif k == pygame.K_v:
                    self._online_acao("finta")
                elif k == pygame.K_f:
                    self._online_acao("roleta")
                elif k in (pygame.K_TAB, pygame.K_c, pygame.K_SPACE):
                    self._online_acao("trocar")
            elif event.type == pygame.KEYUP and event.key == pygame.K_z:
                forca = self._passe_largar()             # passe forte se manteve a tecla (passe_forte.py)
                if forca is not None:
                    self._online_acao("passe", forca if forca > PASSE_NORMAL + 1 else None)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if event.pos[0] >= WIDTH - 56 and event.pos[1] <= 56:
                    self.pausado = True
                    self.menu_pausa = MenuPausa(self.screen, modo_online=True)
                    continue
                for chave, btn in self.hud.btn_rects.items():
                    if btn["rect"].collidepoint(event.pos):
                        self._online_acao({"passe": "passe", "remate": "remate"}.get(chave, "trocar"))
                        break
