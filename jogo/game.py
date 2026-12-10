# -*- coding: utf-8 -*-
"""game.py - game loop com IA real, posicionamento tático, mini-mapa e cartão de jogador."""
import json
import math
import time
import caminhos  # noqa: F401  (junta as subpastas ao sys.path; tem de ser o primeiro)
import os

# Nitidez em ecrãs com zoom do Windows (125 %, 150 %, 200 %...): o jogo trata ele da resolução,
# em vez de o Windows esticar a janela já ampliada, e o pygame amplia a imagem com suavização
# (por omissão copiava os pixels, o que deixava as letras em blocos). Tem de vir antes de abrir a janela.
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "1")

import pygame
import fontes
import teclado                   # teclas escolhidas nas definições
from settings import *
from rink import Rink, CAM_TOPO, CAM_BASE
from player import Player
from ball import Ball
from ai import AgentIA
from goalkeeper import Goalkeeper
from ui import HUDController
from team import EQUIPAS_LISTA, obter_info_equipa, obter_plantel
from menu import MenuPrincipal, EcraControlos, TeamSelectMenu, MenuPausa, EcraFimJogo, EcraEscolhaTeste
from cores import definir_equipamentos, misturar, cor_texto_sobre
from componentes import COR_DESTAQUE
from graficos import sombra_suave, vinheta
from sons import som
from efeitos import Efeitos, contornar
from remate_pov import RematePOV, MEIA_BOCA
import random
from carreira import Campeonato, CAMINHO_BD, PASTA_SAVES, FORCA_EQUIPAS, EUROPA
from carreira_menu import EcraCarreiraEscolha, EcraCampeonato
from carreira_jogador import CarreiraJogador, CAMINHO_BD_JOGADOR, atributos as atributos_jogador, calcular_nota
from carreira_jogador_menu import EcraCriarJogador, EcraCarreiraJogador
from online import OnlineMixin
from faltas import FaltasMixin
from fintas import FintasMixin
from dois_jogadores import DoisJogadoresMixin
from repeticao import RepeticaoMixin
from tutorial import TutorialMixin
from conta import ContaMixin
from conta_menu import BotaoConta
from conquistas import ConquistasMixin
from conquistas_menu import EcraConquistas, BotaoConquistas
from sonho_menu import SonhoMixin
from carregamento import EcraCarregamento
from golos_menu import GolosMixin, BotaoGolos
from atualizacoes import AtualizacaoMixin
from estatisticas import EstatisticasMixin
from passe_forte import PasseForteMixin, PASSE_NORMAL
from treino_livre import TreinoLivreMixin
from comentador import ComentadorMixin
from intervalo import IntervaloMixin
from entrada import EntradaMixin
from daltonico import DaltonicoMixin
import cores
import dificuldade_auto                  # dificuldade AUTO (tem de vir antes dos menus a usarem)
from substituicoes import SubstituicoesMixin
from taticas import TaticasMixin
from desempate import DesempateMixin
import comando

DURACAO_PARTE = 60 * 5   # 5 minutos por parte
DIFICULDADE_EQUIPA_HUMANA = "normal"   # nível dos colegas e do GR do jogador humano
RAIO_GR_CORPO = 30                       # distância mínima entre um jogador e um guarda-redes

# Formação em losango com 4 jogadores de campo (como no hóquei em patins real):
# (distância à linha do meio, desvio vertical, atributos (velocidade, remate, passe, defesa)).
# A ordem é a mesma de team.POSICOES_FORMACAO: avançado, médio, médio, defesa.
FORMACAO = [
    (70,    0, (87, 86, 75, 57)),     # avançado (o jogador humano começa aqui)
    (210, -95, (81, 79, 86, 72)),     # médio
    (210,  95, (80, 77, 88, 74)),     # médio
    (350,   0, (75, 65, 76, 88)),     # defesa
]
CAMINHO_DEFINICOES = os.path.join(PASTA_SAVES, "definicoes.json")

# Gráficos do pavilhão
ALTURA_REFLEXO = 0.45      # o reflexo no piso tem esta fração da altura do jogador
ALPHA_REFLEXO  = 125       # transparência do reflexo junto aos patins (0-255); vai a 0 mais abaixo
FORCA_VINHETA  = 95        # quanto escurecem as bordas do ecrã
DURACAO_FESTA  = 5.0       # segundos de festa do público depois de um golo
_cache_mascaras = {}


def _mascara_reflexo(largura: int, altura: int, forca: float = 1.0) -> pygame.Surface:
    """
    Máscara para multiplicar pelo reflexo: cor da madeira (o reflexo fica quente e mais escuro) e
    transparência que diminui de cima para baixo.
    """
    chave = (largura, altura, forca)
    if chave not in _cache_mascaras:
        if len(_cache_mascaras) > 400:
            _cache_mascaras.clear()
        coluna = pygame.Surface((1, altura), pygame.SRCALPHA)
        for y in range(altura):
            t = y / max(1, altura - 1)
            coluna.set_at((0, y), (245, 230, 205, int(ALPHA_REFLEXO * forca * (1 - t) ** 1.3)))
        _cache_mascaras[chave] = pygame.transform.scale(coluna, (largura, altura))
    return _cache_mascaras[chave]


class Game(OnlineMixin, FaltasMixin, FintasMixin, DoisJogadoresMixin, RepeticaoMixin, TutorialMixin,
           ContaMixin, ConquistasMixin, SonhoMixin, SubstituicoesMixin, TaticasMixin,
           DesempateMixin, GolosMixin, AtualizacaoMixin, EstatisticasMixin, PasseForteMixin,
           TreinoLivreMixin, ComentadorMixin, IntervaloMixin, EntradaMixin, DaltonicoMixin):
    def __init__(self):
        pygame.init()
        definicoes = self._ler_definicoes()
        self.ecra_inteiro = bool(definicoes.get("ecra_inteiro", False))
        self.estilo_arcade = bool(definicoes.get("estilo_arcade", True))
        self.repeticao_golos = bool(definicoes.get("repeticao_golos", True))   # repeticao.py
        self.tutorial_visto = bool(definicoes.get("tutorial_visto", False))    # tutorial.py
        self.comentarios = bool(definicoes.get("comentarios", True))          # comentador.py
        self.esconder_emotes = bool(definicoes.get("esconder_emotes", False))  # emotes.py
        self.daltonico = bool(definicoes.get("daltonico", False))              # daltonico.py
        cores.DALTONICO = self.daltonico
        self._convite_tutorial = not self.tutorial_visto   # convite no menu principal na 1.ª vez
        # Tipo de passe: "z" (tecla Z, o jogo escolhe o colega) ou "clique" (clicar no colega)
        self.tipo_passe = "clique" if definicoes.get("tipo_passe") == "clique" else "z"
        teclado.carregar(definicoes.get("teclado"))   # teclas escolhidas (teclado.py)
        self._atualizacao_iniciar(definicoes)          # há uma versão nova? (atualizacoes.py, em segundo plano)
        dificuldade_auto.carregar(definicoes.get("auto", {}))   # nível da dificuldade AUTO
        self._auto_mudanca = None
        self.screen = self._criar_janela()
        pygame.display.set_caption(TITLE)
        # Ecrã de carregamento: aparece logo e a barra avança a cada parte (carregamento.py)
        self._carga = EcraCarregamento(self.screen)
        self._carga.passo(0.05, "A abrir o pavilhão")
        self._carga.passo(0.12, "A afinar os apitos e a bancada")

        # Som (se não houver placa de som, o jogo continua sem som)
        som.iniciar()
        som.definir_volumes(self._ler_volume(definicoes, "vol_efeitos", 0.8),
                            self._ler_volume(definicoes, "vol_publico", 0.5))
        self._nivel_publico = None
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.font_num = fontes.SysFont("Arial", 12, bold=True)
        self.font_big = fontes.SysFont("Arial", 44, bold=True)
        self.font_med = fontes.SysFont("Arial", 26, bold=True)

        self.equipa_casa_id = "fc_porto"
        self.equipa_fora_id = "riba_dave"
        self.dificuldade    = "normal"

        self._carga.passo(0.35, "A pintar o ringue")
        self.rink = Rink(equipa_casa=self.equipa_casa_id)
        self.hud  = HUDController()
        self._carga.passo(0.55, "A chamar os jogadores")

        # ── Criar jogadores e agentes IA ─────────────────────────────────
        self._criar_equipas()

        # ── Bola ─────────────────────────────────────────────────────────
        cx = RINK_X + RINK_W // 2
        cy = RINK_Y + RINK_H // 2
        self.bola = Ball((cx, cy))
        self.sprites_bola = pygame.sprite.GroupSingle(self.bola)

        # Jogador humano começa com a bola
        self.bola.definir_dono(self.jogador_humano)
        self.jogador_humano.tem_bola = True
        self.bola.seguir_jogador(self.jogador_humano)

        # ── Estado do jogo e Menu de Seleção ─────────────────────────────
        # Estados: "menu_principal", "controlos", "menu_selecao", "carreira_escolha",
        #          "carreira" (ecrã do campeonato) ou "jogo"
        self.estado         = "menu_principal"
        self._carga.passo(0.7, "A carregar a conta e as conquistas")
        self._conta_iniciar()               # conta do jogador e progresso na nuvem (conta.py)
        self._cq_iniciar()                  # conquistas (conquistas.py)
        self._sonho_iniciar()               # modo Equipa de Sonho (sonho_menu.py)
        self._carga.passo(0.85, "A preparar os menus")
        self.menu_principal = MenuPrincipal(self.screen, self.equipa_casa_id, self.equipa_fora_id,
                                            arena=self.rink._surf)
        self.menu_principal.lista.botoes.append(BotaoConta(self.conta))
        self.menu_principal.lista.botoes.append(BotaoConquistas(self.conquistas))
        self.menu_principal.lista.botoes.append(BotaoGolos())                    # golos guardados (golos_menu.py)
        self.menu           = TeamSelectMenu(self.screen, self.equipa_casa_id, self.equipa_fora_id)
        self.ecra_controlos = EcraControlos(self.screen)
        self.ecra_controlos.vol_efeitos = som.vol_efeitos
        self.ecra_controlos.vol_publico = som.vol_publico
        self.menu_pausa     = MenuPausa(self.screen)
        self.ecra_fim       = EcraFimJogo(self.screen)
        self._origem_controlos = "menu_principal"   # para onde volta o ecrã de controlos
        self.pausado        = False

        # ── Modo carreira ────────────────────────────────────────────────
        self.caminho_carreira = CAMINHO_BD
        self.carreira        = None    # Campeonato (aberto só quando se entra no modo carreira)
        self.modo_carreira   = False   # True durante um jogo do campeonato
        self.ecra_carreira   = None
        self.ecra_campeonato = None
        self._jornada_carreira = None

        # ── Carreira de jogador: nos jogos só se controla o próprio jogador ──
        self.caminho_carreira_jogador = CAMINHO_BD_JOGADOR
        self.carreira_jog    = None      # CarreiraJogador (aberta só quando é precisa)
        self.modo_jogador    = False     # True durante um jogo da carreira de jogador
        self.ecra_cj         = None
        self.ecra_cj_criar   = None
        self._cj_jogador     = None      # o Player que é o jogador da carreira
        self.stats_jogador   = {}
        self.stats_jogo      = self._stats_a_zero()   # remates, defesas e posse de cada equipa
        self._cj_dono_ant    = None
        self._cj_assist      = None      # (colega que recebeu o meu passe, instante)
        self._cj_t           = 0.0
        self._cj_pedido_cd   = 0.0

        self.golos_azul     = 0
        self.golos_vermelho = 0
        self.marcadores     = []
        self.efeitos        = Efeitos()      # estilo arcade (liga/desliga nas Definições)
        self.efeitos.ativo  = self.estilo_arcade
        self._reposicao_pendente = None      # depois de um golo, a festa dura um pouco antes de repor
        self._saida_pendente = False         # bola de saída a preparar (início, intervalo, depois de um golo)
        self.remate_pov     = None           # ecrã do remate na primeira pessoa (quando está aberto)
        self.modo_teste     = False          # MODO TESTE: treinar contra o guarda-redes
        self.teste_variante = "sozinho"      # "sozinho", "colega" ou "adversario"
        self._teste_arranque = 0.0
        self.teste          = {"remates": 0, "golos": 0, "defesas": 0, "fora": 0}
        self._teste_espera  = 0.0
        self._teste_livre   = 0.0
        self._dono_anterior = None
        self.parte          = 1
        self.tempo_restante = float(DURACAO_PARTE)
        self.jogo_ativo     = False
        self.fim_jogo       = False
        self._msg_texto     = ""
        self._msg_timer     = 0.0

        # ── Sistema de Faltas e Disciplina ─────────────────────────────
        self.faltas_azul     = 0
        self.faltas_vermelho = 0
        self._falta_ativa    = False
        self._falta_timer    = 0.0
        self._falta_cooldown = 0.0
        self._msg_falta      = ""
        self._msg_falta_sub  = ""
        self._falta_tipo     = "livre"     # "livre", "livre_direto", "penalti"
        self._faltas_reiniciar()           # bolas paradas e cartões (faltas.py)
        self._fintas_reiniciar()           # fintas (fintas.py)
        self._dois_reiniciar()             # dois jogadores no mesmo PC (dois_jogadores.py)
        self._rep_reiniciar()              # repetição dos golos (repeticao.py)
        self._escolha_2j = False           # última escolha no ecrã das equipas

        # ── Dificuldade da IA ──────────────────────────────────────────
        self.dificuldade     = "normal"    # "facil", "normal", "dificil"

        # ── Sistema de Mira de Remate ────────────────────────────────────
        self._mira_ativa        = False      # True quando está em modo de mira
        self._mira_forca        = 0.0       # 0.0 a 1.0 — posição atual da barra
        self._mira_forca_dir    = 1.0       # direção da oscilação (+1 ou -1)
        self._mira_vel          = 1.2       # velocidade de oscilação da barra (ciclos/s)
        self._mira_direcao      = pygame.math.Vector2(1, 0)  # direção apontada
        self._mira_confirmada   = False

        # ── Jogo online (ver online.py) ─────────────────────────────────
        self._online_iniciar(definicoes)

        self.running    = True
        self.show_debug = False

    # ================================================================== #
    # Criação das equipas com posições táticas e atributos                #
    # ================================================================== #

    def _criar_equipas(self):
        cx = RINK_X + RINK_W // 2
        cy = RINK_Y + RINK_H // 2
        r  = self.rink

        # Equipamentos: cores de cada equipa (a visitante usa o alternativo se as cores chocarem)
        self.kit_casa, self.kit_fora = definir_equipamentos(self.equipa_casa_id, self.equipa_fora_id)

        bal_prop_azul = r.baliza_dir
        bal_adv_azul  = r.baliza_esq
        bal_prop_verm = r.baliza_esq
        bal_adv_verm  = r.baliza_dir

        # ── As duas equipas: 4 jogadores de campo com os nomes do plantel de cada clube ──
        # A equipa azul (a do jogador) fica do lado direito e a vermelha do esquerdo.
        self.equipa_azul       = pygame.sprite.Group()
        self.equipa_vermelha   = pygame.sprite.Group()
        self.agentes_azul      = []
        self.agentes_vermelhos = []
        self.jogador_humano    = None
        self.jogador_humano2   = None

        for equipa, lado, equipa_id, kit in (("azul", 1, self.equipa_casa_id, self.kit_casa),
                                             ("vermelho", -1, self.equipa_fora_id, self.kit_fora)):
            plantel = obter_plantel(equipa_id)["jogadores"]
            for i, ((dx, dy, stats), (nome, papel, num)) in enumerate(zip(FORMACAO, plantel)):
                pos = (cx + lado * dx, cy + dy)
                humano = equipa == "azul" and i == 0
                p = Player(equipa, pos, numero=num, nome=nome, humano=humano, teclas="wasd",
                           kit=kit)
                p.equipa_id       = equipa_id
                p.papel           = papel
                p.stat_velocidade = stats[0]
                p.stat_remate     = stats[1]
                p.stat_passe      = stats[2]
                p.stat_defesa     = stats[3]
                if equipa == "azul":
                    pos_base = self._pos_tatica_azul(papel, pos)
                    p.pos_tatica = pos_base
                    self.equipa_azul.add(p)
                    if humano:
                        self.jogador_humano = p
                        p.selecionado = True
                    else:
                        self.agentes_azul.append(AgentIA(p, papel, "azul", pos_base,
                                                         bal_prop_azul, bal_adv_azul,
                                                         dificuldade=DIFICULDADE_EQUIPA_HUMANA))
                else:
                    pos_base = self._pos_tatica_verm(papel, pos)
                    p.pos_tatica = pos_base
                    self.equipa_vermelha.add(p)
                    self.agentes_vermelhos.append(AgentIA(p, papel, "vermelho", pos_base,
                                                          bal_prop_verm, bal_adv_verm,
                                                          dificuldade=self.dificuldade))

        self.todos_jogadores = pygame.sprite.Group(
            *self.equipa_azul, *self.equipa_vermelha
        )

        # ── Guarda-redes (posicionados sobre as linhas de golo) ──────────
        self.gr_azul = Goalkeeper(
            equipa="azul", lado="dir",
            baliza_rect=r.zona_gr_dir,
            pos_x_fixo=r.linha_golo_dir_x - 4,
            dificuldade=DIFICULDADE_EQUIPA_HUMANA
        )
        self.gr_vermelho = Goalkeeper(
            equipa="vermelho", lado="esq",
            baliza_rect=r.zona_gr_esq,
            pos_x_fixo=r.linha_golo_esq_x + 4,
            dificuldade=self.dificuldade
        )
        self.gr_azul.kit     = self.kit_casa
        self.gr_vermelho.kit = self.kit_fora
        self.gr_azul.nome     = obter_plantel(self.equipa_casa_id)["guarda_redes"]
        self.gr_vermelho.nome = obter_plantel(self.equipa_fora_id)["guarda_redes"]
        self.grupo_gr = pygame.sprite.Group(self.gr_azul, self.gr_vermelho)
        # A IA precisa de saber onde está o GR adversário para rematar para o outro canto
        # A força de cada clube (a mesma do modo carreira) também conta um pouco no jogo
        for a in self.agentes_azul:
            a.gr_adversario = self.gr_vermelho
            a.definir_forca(FORCA_EQUIPAS.get(self.equipa_casa_id, 79))
        for a in self.agentes_vermelhos:
            a.gr_adversario = self.gr_azul
            a.definir_forca(FORCA_EQUIPAS.get(self.equipa_fora_id, 79))

    def _pos_tatica_azul(self, papel: str, pos_inicial: tuple) -> tuple:
        cx = RINK_X + RINK_W // 2
        if papel == "avancado":
            return (cx + 90, pos_inicial[1])
        elif papel == "medio":
            return (cx + 220, pos_inicial[1])
        else:
            return (cx + 360, pos_inicial[1])

    def _pos_tatica_verm(self, papel: str, pos_inicial: tuple) -> tuple:
        cx = RINK_X + RINK_W // 2
        if papel == "avancado":
            return (cx - 90, pos_inicial[1])
        elif papel == "medio":
            return (cx - 220, pos_inicial[1])
        else:
            return (cx - 360, pos_inicial[1])

    # ================================================================== #
    # Game Loop                                                            #
    # ================================================================== #

    def run(self):
        self._fim_carregamento()
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()

    # ================================================================== #
    # Eventos                                                              #
    # ================================================================== #

    # ------------------------------------------------------------------ #
    # Janela e definições                                                  #
    # ------------------------------------------------------------------ #

    def _fim_carregamento(self):
        """Espera que o jogador carregue numa tecla e o menu aparece com um fade por cima do ecrã de carregamento."""
        carga, self._carga = self._carga, None
        if carga is None:
            return
        ultima = carga.esperar(self.clock)
        if ultima is None:
            self.running = False                  # fechou a janela durante o carregamento
            return
        som.tocar("apito_curto", 0.5)
        self.menu_principal.t = 0.0               # os botões do menu entram a deslizar
        self._chave_anterior = self._chave_ecra()
        self._fade = (ultima, pygame.time.get_ticks() / 1000, 0.6)

    def _criar_janela(self) -> pygame.Surface:
        """
        Janela de 1280x720. Com SCALED o jogo pode ir para ecrã inteiro (a imagem é
        ampliada mantendo a proporção) e com vsync o desenho fica sincronizado com o
        monitor (sem "rasgos" na imagem). Se o computador não suportar, usa a janela simples.
        """
        # Ícone da janela: o emblema dos sticks cruzados
        try:
            from graficos import CAMINHO_EMBLEMA
            pygame.display.set_icon(pygame.transform.smoothscale(pygame.image.load(CAMINHO_EMBLEMA), (64, 64)))
        except (pygame.error, OSError, ImportError):
            pass
        flags = pygame.SCALED | (pygame.FULLSCREEN if self.ecra_inteiro else 0)
        for tentativa in ({"vsync": 1}, {}):
            try:
                return pygame.display.set_mode((WIDTH, HEIGHT), flags, **tentativa)
            except pygame.error:
                pass
        self.ecra_inteiro = False
        return pygame.display.set_mode((WIDTH, HEIGHT))

    @staticmethod
    def _ler_definicoes() -> dict:
        try:
            with open(CAMINHO_DEFINICOES, encoding="utf-8") as f:
                dados = json.load(f)
            return dados if isinstance(dados, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _ler_volume(definicoes: dict, chave: str, omissao: float) -> float:
        try:
            return max(0.0, min(1.0, float(definicoes.get(chave, omissao))))
        except (TypeError, ValueError):
            return omissao

    def _gravar_definicoes(self):
        try:
            os.makedirs(os.path.dirname(CAMINHO_DEFINICOES), exist_ok=True)
            with open(CAMINHO_DEFINICOES, "w", encoding="utf-8") as f:
                json.dump({"ecra_inteiro": self.ecra_inteiro, "estilo_arcade": self.estilo_arcade,
                           "repeticao_golos": self.repeticao_golos, "tutorial_visto": self.tutorial_visto,
                           "tipo_passe": self.tipo_passe, "vol_efeitos": som.vol_efeitos, "vol_publico": som.vol_publico,
                           "teclado": teclado.para_gravar(),
                           "versao_ignorada": getattr(self, "_versao_ignorada", ""),
                           "auto": dificuldade_auto.para_gravar(),
                           "comentarios": self.comentarios,
                           "esconder_emotes": getattr(self, "esconder_emotes", False),
                           "daltonico": getattr(self, "daltonico", False)}, f)
        except OSError:
            pass          # não conseguir gravar não impede de jogar

    def alternar_ecra_inteiro(self):
        try:
            pygame.display.toggle_fullscreen()
            self.ecra_inteiro = not self.ecra_inteiro
            self._gravar_definicoes()
        except pygame.error:
            pass

    def _som_acao(self, acao):
        """Som dos menus: 'confirmar' nas escolhas, 'voltar' ao sair de um ecrã."""
        if not acao or acao in ("sair", "volume_efeitos", "volume_publico"):
            return
        if isinstance(acao, tuple):
            acao = acao[0]
        if acao == "mover":
            som.ui("mover")
        elif acao in ("voltar", "menu", "desistir"):
            som.ui("voltar")
        else:
            som.ui("confirmar")

    def jogo_grande(self) -> bool:
        """Taça Europeia ou uma das 3 últimas jornadas do campeonato (modo carreira)."""
        if getattr(self, "eliminatoria", False):
            return True
        camp = getattr(self, "carreira", None)
        if self.modo_carreira and camp is not None and not self.modo_jogador:
            try:
                return camp.jornada_atual > camp.total_jornadas - 3
            except Exception:
                return False
        return False

    def _pavilhao_aplicar(self):
        """Bancada cheia, com bandeiras, e público mais alto nos jogos grandes (rink.definir_lotacao)."""
        from rink import LOTACAO_NORMAL, LOTACAO_GRANDE
        self._grande = self.jogo_grande() and not self.modo_teste
        self.rink.definir_lotacao(LOTACAO_GRANDE if self._grande else LOTACAO_NORMAL)
        self._nivel_publico = None                 # volta a calcular o som do público

    def _atualizar_publico(self):
        """Barulho de fundo do pavilhão: forte no jogo (mais num jogo grande), baixo na pausa e nos menus."""
        if self.estado == "jogo" and not self.pausado and not self.fim_jogo:
            nivel = 1.0 if getattr(self, "_grande", False) else 0.8
        elif self.estado in ("jogo", "controlos") and (self.pausado or self.fim_jogo):
            nivel = 0.45 if self.fim_jogo else 0.3
        else:
            nivel = 0.3
        if nivel != self._nivel_publico:
            self._nivel_publico = nivel
            som.publico(nivel)
        som.patins(self._ritmo_patins() if nivel >= 0.8 else 0.0)

    def _ritmo_patins(self) -> float:
        """0 a 1: quão depressa andam os jogadores (para o som das rodas no parquet)."""
        if (not self.jogo_ativo or self.remate_pov is not None or self._repeticao is not None
                or self._bola_parada is not None):
            return 0.0
        jogadores = list(self.todos_jogadores)
        if not jogadores:
            return 0.0
        media = sum(math.hypot(j.vel_x, j.vel_y) for j in jogadores) / len(jogadores)
        return min(1.0, media / 170.0)

    # ------------------------------------------------------------------ #
    # Estatísticas da partida (pausa e fim do jogo)                        #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _stats_a_zero() -> dict:
        return {eq: {"remates": 0, "defesas": 0, "posse": 0.0} for eq in ("azul", "vermelho")}

    def _contar_evento(self, tipo: str, forca: float, x: float):
        """
        Conta remates e defesas a partir dos acontecimentos da bola.
        Remate = tacada forte na direção da baliza adversária (a equipa da casa ataca a da esquerda).
        Defesa = a bola bate no guarda-redes com força; a baliza diz de que equipa é.
        """
        st = self.stats_jogo
        if tipo == "tacada" and forca >= 420 and not getattr(self.bola, "foi_passe", False):
            quem = getattr(self.bola, "_cooldown_dono", None)
            equipa = getattr(quem, "equipa", None)
            vx = self.bola.vel.x
            if equipa == "azul" and vx < 0:
                st["azul"]["remates"] += 1
                self._est_remate(quem)
            elif equipa == "vermelho" and vx > 0:
                st["vermelho"]["remates"] += 1
                self._est_remate(quem)
        elif tipo == "defesa" and forca >= 200:
            st["vermelho" if x < self.rink.rect.centerx else "azul"]["defesas"] += 1
        # Comentador (comentador.py): a equipa é a da baliza onde foi o lance
        if tipo == "defesa" and forca >= 380:
            self._com_dizer("defesa", equipa="vermelho" if x < self.rink.rect.centerx else "azul")
        elif tipo == "poste" and forca >= 250:
            self._com_dizer("poste", equipa="vermelho" if x < self.rink.rect.centerx else "azul")

    def _contar_posse(self, dt: float):
        dono = self.bola.dono
        if dono is not None and self.jogo_ativo and getattr(dono, "equipa", None) in self.stats_jogo:
            self.stats_jogo[dono.equipa]["posse"] += dt

    def estatisticas_jogo(self) -> list:
        """Linhas para os ecrãs: (nome, valor da casa, valor de fora, texto da casa, texto de fora)."""
        a, v = self.stats_jogo["azul"], self.stats_jogo["vermelho"]
        total = a["posse"] + v["posse"]
        pa = round(100 * a["posse"] / total) if total > 0 else 50
        ba, bv = self.remates_a_baliza("azul"), self.remates_a_baliza("vermelho")
        return [("Remates", a["remates"], v["remates"], str(a["remates"]), str(v["remates"])),
                ("Remates à baliza", ba, bv, str(ba), str(bv)),
                ("Defesas", a["defesas"], v["defesas"], str(a["defesas"]), str(v["defesas"])),
                ("Posse de bola", pa, 100 - pa, f"{pa}%", f"{100 - pa}%"),
                ("Faltas", self.faltas_azul, self.faltas_vermelho, str(self.faltas_azul),
                 str(self.faltas_vermelho))]

    def _atualizar_canticos(self, dt: float):
        """Cânticos dos clubes: só durante o jogo; calam-se na pausa e acabam ao sair do jogo."""
        if self.estado not in ("jogo", "controlos"):
            if som.equipas_jogo:
                som.parar_canticos()
            return
        som.atualizar_canticos(dt, self.estado == "jogo" and not self.pausado and not self.fim_jogo)

    def _tocar_sons_bola(self):
        """Transforma os acontecimentos da bola (tacada, tabela, poste, defesa) em sons."""
        cam = self.rink.camera
        for tipo, forca, x, y in self.bola.eventos:
            sx, sy = cam.projetar(x, y)
            self._efeitos_bola(tipo, forca, sx, sy)
            self._contar_evento(tipo, forca, x)
            if tipo == "tacada":
                if forca >= 420 and not getattr(self.bola, "foi_passe", False):
                    som.tocar("remate", 0.55 + 0.45 * min(1.0, forca / 650), sx)
                elif forca >= 150:
                    som.tocar("passe", 0.75, sx)
            elif tipo == "tabela":
                som.tocar("tabela", min(1.0, 0.25 + forca / 600), sx)
            elif tipo == "poste":
                som.tocar("poste", min(1.0, 0.3 + forca / 500), sx)
                if forca > 300:
                    som.tocar("publico_uh", 0.8)
            elif tipo == "defesa":
                som.tocar("defesa", min(1.0, 0.35 + forca / 600), sx)
                if forca > 420:
                    som.tocar("publico_uh", 0.7)
        self.bola.eventos.clear()

    def _efeitos_bola(self, tipo: str, forca: float, sx: float, sy: float):
        """Estilo arcade: faíscas, tremer e textos conforme o que aconteceu à bola."""
        ef = self.efeitos
        if tipo == "tacada" and forca >= 420:
            ef.pausa(0.05)
            ef.tremer(3, 0.15)
            ef.faiscas(sx, sy, (255, 235, 140), 12, 300)
        elif tipo == "tabela" and forca > 200:
            ef.poeira(sx, sy, 7)
            if forca > 380:
                ef.tremer(min(5, forca / 110), 0.18)
        elif tipo == "poste":
            ef.faiscas(sx, sy, (210, 230, 255), 16, 340)
            ef.tremer(6, 0.3)
            ef.pausa(0.07)
            ef.texto_pop("POSTE!", sx, sy - 50, (120, 200, 255), 34)
        elif tipo == "defesa" and forca > 250:
            ef.faiscas(sx, sy, (255, 255, 255), 10, 240)
            ef.tremer(3.5, 0.2)
            ef.pausa(0.05)
            if forca > 380:
                ef.texto_pop("DEFESA!", sx, sy - 60, (120, 255, 160), 34)

    def _efeitos_posse(self):
        """Estilo arcade: quando a bola muda de equipa num choque, aparece "ROUBO!"."""
        dono = self.bola.dono
        ant = self._dono_anterior
        if dono is not None and ant is not None and dono is not ant and dono.equipa != ant.equipa:
            if math.hypot(dono.pos_x - ant.pos_x, dono.pos_y - ant.pos_y) < 70:
                sx, sy = self.rink.camera.projetar(dono.pos_x, dono.pos_y)
                self.efeitos.pausa(0.04)
                self.efeitos.tremer(2.5, 0.15)
                self.efeitos.faiscas(sx, sy - 20, (255, 200, 90), 8, 200)
                self.efeitos.texto_pop("ROUBO!", sx, sy - 70, (255, 170, 60), 26)
        if dono is not None:
            self._dono_anterior = dono

    def _abrir_definicoes(self, origem: str):
        self._origem_controlos = origem
        self.ecra_controlos.arena = self.rink._surf
        self.estado = "controlos"

    def handle_events(self):
        # Comando: os botões passam a teclas (ver comando.py). Tem de ser antes de ler os eventos.
        if self.estado == "jogo" and self.remate_pov is not None:
            comando.processar("pov", so_j2=self.dois_jogadores and self._pov_j2 and self._j2_comando)
        elif self.estado == "jogo" and not self.pausado and not self.fim_jogo:
            comando.processar("jogo")
        else:
            comando.processar("menu")
        if self.dois_jogadores and self.estado == "jogo":
            self._dois_ler()                     # o jogador 2 (dois_jogadores.py)
        # F11 funciona em qualquer ecrã. Tiram-se TODOS os eventos e os outros voltam para a fila pela
        # mesma ordem (antes só se tiravam as teclas, e uma tecla como o TAB podia passar à frente das
        # letras que se estavam a escrever).
        eventos = pygame.event.get()
        if any(e.type == pygame.KEYDOWN and e.key == pygame.K_F11 for e in eventos):
            self.alternar_ecra_inteiro()
        # Teclas escolhidas nas definições (teclado.py): durante a partida passam às teclas que o jogo
        # entende (J -> Z, K -> X, ...). Nos menus e na pausa ficam como estão.
        teclado.suspender(self.dois_jogadores)
        traduzir = self.estado == "jogo" and not self.pausado and not self.fim_jogo
        for e in eventos:
            if not (e.type == pygame.KEYDOWN and e.key == pygame.K_F11):
                if traduzir:
                    e = teclado.traduzir(e)
                    if e is None:
                        continue
                pygame.event.post(e)
        self.ecra_controlos.ecra_inteiro = self.ecra_inteiro
        self.ecra_controlos.estilo_arcade = self.estilo_arcade
        self.ecra_controlos.repeticao = self.repeticao_golos
        self.ecra_controlos.tipo_passe = self.tipo_passe
        self.ecra_controlos.daltonico = self.daltonico
        self.ecra_controlos.comentarios = self.comentarios

        # ── Menus (cada ecrã devolve uma "ação") ──────────────────────────
        if self.estado == "menu_principal":
            for event in pygame.event.get():
                if self._convite_evento(event):
                    continue                     # convite para o tutorial (1.ª vez)
                if self._online_convite_evento(event):
                    continue                     # um amigo desafiou-nos (online.py)
                if self._atualizacao_evento(event):
                    continue                     # aviso de versão nova (atualizacoes.py)
                acao = self.menu_principal.handle_event(event)
                self._som_acao(acao)
                if acao == "jogar":
                    self.abrir_selecao_equipas()
                elif acao == "online":
                    self.abrir_online()
                elif acao == "carreira":
                    self.abrir_escolha_carreira()
                elif acao == "carreira_jogador":
                    self.abrir_carreira_jogador()
                elif acao == "sonho":
                    self.abrir_sonho()
                elif acao == "teste":
                    self.ecra_teste = EcraEscolhaTeste(self.screen, arena=self.rink._surf)
                    self.estado = "teste_escolha"
                elif acao == "definicoes":
                    self._abrir_definicoes("menu_principal")
                elif acao == "conta":
                    self.abrir_conta()
                elif acao == "golos":
                    self.abrir_golos()                   # golos guardados (golos_menu.py)
                elif acao == "conquistas":
                    self.ecra_conquistas = EcraConquistas(self.screen, self.conquistas, arena=self.rink._surf,
                                                          com_conta=self.conta.ligada)
                    self.estado = "conquistas"
                elif acao == "sair":
                    self.running = False
            return

        if self.estado in ("golos", "golo_ver"):
            self._golos_eventos()                  # golos guardados (golos_menu.py)
            return

        if self.estado == "conquistas":
            for event in pygame.event.get():
                acao = self.ecra_conquistas.handle_event(event)
                self._som_acao(acao)
                if acao == "voltar":
                    self.estado = "menu_principal"
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "teste_escolha":
            for event in pygame.event.get():
                acao = self.ecra_teste.handle_event(event)
                self._som_acao(acao)
                if acao in ("teste_sozinho", "teste_colega", "teste_adversario", "teste_livre"):
                    self.iniciar_teste(acao.removeprefix("teste_"))
                elif acao == "teste_tutorial":
                    self.iniciar_tutorial()
                elif acao == "voltar":
                    self.estado = "menu_principal"
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "online":
            self._online_eventos_ecra()
            return

        if self.estado == "conta":
            self._conta_eventos()                  # ecrã da conta (conta.py)
            return

        if self.estado == "controlos":
            for event in pygame.event.get():
                acao = self.ecra_controlos.handle_event(event)
                self._som_acao(acao)
                if acao == "ecra_inteiro":
                    self.alternar_ecra_inteiro()
                elif acao == "estilo_arcade":
                    self.estilo_arcade = not self.estilo_arcade
                    self.efeitos.ativo = self.estilo_arcade
                    self._gravar_definicoes()
                elif acao == "repeticao":
                    self.repeticao_golos = not self.repeticao_golos
                    self.ecra_controlos.repeticao = self.repeticao_golos
                    self._gravar_definicoes()
                elif acao == "teclas":
                    self._gravar_definicoes()           # esquema ou tecla nova (teclado.py)
                elif acao == "daltonico":
                    self.daltonico = not self.daltonico         # daltonico.py
                    cores.DALTONICO = self.daltonico
                    self.ecra_controlos.daltonico = self.daltonico
                    self._atualizar_equipamentos()           # as cores mudam já (também a meio do jogo)
                    self._gravar_definicoes()
                elif acao == "comentarios":
                    self.comentarios = not self.comentarios     # comentador.py
                    self.ecra_controlos.comentarios = self.comentarios
                    self._gravar_definicoes()
                elif acao == "tipo_passe":
                    self.tipo_passe = "clique" if self.tipo_passe == "z" else "z"
                    self.ecra_controlos.tipo_passe = self.tipo_passe
                    self._gravar_definicoes()
                elif acao in ("volume_efeitos", "volume_publico"):
                    som.definir_volumes(self.ecra_controlos.vol_efeitos, self.ecra_controlos.vol_publico)
                    if acao == "volume_efeitos":
                        som.tocar("passe")              # para se ouvir o volume novo
                    self._gravar_definicoes()
                elif acao == "voltar":
                    # Se veio da pausa, volta ao jogo (que continua em pausa)
                    self.estado = "jogo" if self._origem_controlos == "pausa" else "menu_principal"
                elif acao == "sair":
                    self.running = False
            return

        if self.estado in ("sonho", "sonho_ligas"):
            self._sonho_eventos()                  # Equipa de Sonho (sonho_menu.py)
            return

        if self.estado == "carreira_escolha":
            for event in pygame.event.get():
                acao = self.ecra_carreira.handle_event(event)
                self._som_acao(acao)
                if acao == "comecar":
                    self._abrir_carreira().novo(self.ecra_carreira.equipa, self.ecra_carreira.dificuldade)
                    self.abrir_campeonato()
                elif acao == "voltar":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "carreira":
            for event in pygame.event.get():
                acao = self.ecra_campeonato.handle_event(event)
                self._som_acao(acao)
                if acao == "jogar":
                    self.iniciar_jogo_carreira()
                elif acao == "simular":
                    self.simular_jogo_carreira()
                elif acao == "simular_epoca":
                    self.simular_epoca_carreira()
                elif acao == "nova_epoca":
                    c = self.carreira
                    c.novo(c.equipa_jogador, c.dificuldade)
                    self.abrir_campeonato()
                elif acao == "clube_novo":
                    # Despedido: carreira nova no clube escolhido (carreira.ofertas_de_clube)
                    c = self.carreira
                    clube = self.ecra_campeonato.ofertas[self.ecra_campeonato.oferta]
                    c.novo(clube, c.dificuldade, continuar=False)
                    self.abrir_campeonato()
                elif acao == "nova_carreira":
                    self.abrir_escolha_carreira(nova=True)
                elif acao == "menu":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "cj_criar":
            for event in pygame.event.get():
                acao = self.ecra_cj_criar.handle_event(event)
                self._som_acao(acao)
                if acao == "comecar":
                    e = self.ecra_cj_criar
                    self._abrir_cj().novo(e.nome, e.numero, e.posicao, e.equipa)
                    self.abrir_carreira_jogador()
                elif acao == "voltar":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "cj":
            for event in pygame.event.get():
                acao = self.ecra_cj.handle_event(event)
                self._som_acao(acao)
                if acao == "jogar":
                    self.iniciar_jogo_cj()
                elif acao == "simular":
                    self.abrir_carreira_jogador(aviso=self.carreira_jog.simular_jogo())
                elif acao == "simular_epoca":
                    self.carreira_jog.simular_resto_da_epoca()
                    self.abrir_carreira_jogador()
                elif acao == "ficar":
                    self.carreira_jog.continuar()
                    self.abrir_carreira_jogador()
                elif acao and acao.startswith("assinar:"):
                    self.carreira_jog.continuar(acao.split(":", 1)[1])
                    self.abrir_carreira_jogador()
                elif acao == "nova_carreira":
                    self.abrir_criar_jogador()
                elif acao == "menu":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        if self.estado == "menu_selecao":
            for event in pygame.event.get():
                res = self.menu.handle_event(event)
                self._som_acao(res if res != "mudou" else "mover")
                if self.online and self.menu.online_lado:
                    self._online_eventos_escolha(res)   # online: cada um escolhe a sua equipa
                    if self.estado != "menu_selecao":
                        return
                elif res == "iniciar" and self.online == "anfitriao":
                    self._online_comecar(*self.menu.get_equipas())
                elif res == "iniciar":
                    c_id, f_id = self.menu.get_equipas()
                    self._escolha_2j = self.menu.dois_jogadores
                    self.iniciar_partida(c_id, f_id, dificuldade=self.menu.get_dificuldade())
                    if self._escolha_2j:
                        self._dois_comecar()
                elif res == "voltar" and self.online:
                    self.abrir_online()             # sai do jogo online
                elif res == "voltar":
                    c_id, f_id = self.menu.get_equipas()
                    self.dificuldade = self.menu.get_dificuldade()
                    self.ir_para_menu_principal(c_id, f_id)
                elif res == "sair":
                    self.running = False
            return

        # ── Jogo online: teclas próprias (o jogo não pára na pausa) ──────
        if self.online and self.estado == "jogo":
            self._online_eventos_jogo()
            return

        # ── Jogo em pausa ────────────────────────────────────────────────
        if self.pausado:
            for event in pygame.event.get():
                acao = self.menu_pausa.handle_event(event)
                self._som_acao(acao)
                if acao == "continuar":
                    self.pausado = False
                elif acao == "saltar":
                    self.pausado = False
                    self.tut_saltar()                # tutorial: passa à missão seguinte
                elif acao == "reiniciar":
                    self._reiniciar_partida()
                elif acao == "controlos":
                    self._abrir_definicoes("pausa")
                elif acao == "desistir":
                    if self.modo_jogador:
                        self.abrir_carreira_jogador()    # o jogo não conta
                    else:
                        self.abrir_campeonato()          # o jogo não conta
                elif acao == "menu":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        # ── Fim do jogo ──────────────────────────────────────────────────
        if self.fim_jogo:
            for event in pygame.event.get():
                acao = self.ecra_fim.handle_event(event)
                self._som_acao(acao)
                if acao == "continuar" and self.modo_jogador:
                    self._registar_jogo_cj()
                elif acao == "continuar" and self.modo_carreira:
                    jornada = self.carreira.registar_jogo_do_jogador(
                        self.golos_azul, self.golos_vermelho, penaltis=self.penaltis_resultado,
                        marcadores_eu=[m["nome"] for m in self.marcadores if m["equipa"] == "azul"],
                        marcadores_adv=[m["nome"] for m in self.marcadores if m["equipa"] == "vermelho"])
                    self.abrir_campeonato(destaque=jornada)
                elif acao == "reiniciar":
                    self._reiniciar_partida()
                elif acao == "equipas":
                    self.abrir_selecao_equipas()
                elif acao == "menu":
                    self.ir_para_menu_principal()
                elif acao == "sair":
                    self.running = False
            return

        # ── Remate na primeira pessoa ────────────────────────────────────
        if self.remate_pov is not None:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif self.dois_jogadores:
                    ev = self._dois_eventos_pov(event)   # só contam as teclas de quem remata
                    if ev is not None:
                        self.remate_pov.handle_event(ev)
                else:
                    self.remate_pov.handle_event(event)
            return

        # ── Partida a decorrer ───────────────────────────────────────────
        for event in pygame.event.get():
            if self._entrada_evento(event):
                continue                             # entrada das equipas: qualquer tecla salta (entrada.py)
            if self._intervalo_evento(event):
                continue                             # ecrã do intervalo (intervalo.py)
            if self._rep_evento(event):
                continue                             # repetição do golo: qualquer tecla salta
            if self._tut_evento(event):
                continue                             # teclas do tutorial
            if self.dois_jogadores and self._dois_evento(event):
                continue                             # tecla do jogador 2
            if (self._desempate is not None and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN)
                    and not (event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_m))):
                continue                             # nos penáltis só se joga no ecrã do remate
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_m):
                    # ESC com a mira aberta cancela o remate; caso contrário abre a pausa
                    if event.key == pygame.K_ESCAPE and self._mira_ativa:
                        self._mira_ativa = False
                    else:
                        self.abrir_pausa()
                elif event.key == pygame.K_F3:
                    self.show_debug = not self.show_debug
                elif self.modo_teste and event.key == pygame.K_r:
                    if self._livre_ativo():
                        self._livre_bola_nos_pes()     # treino livre: a bola nos pés, onde estás
                    else:
                        self._teste_novo_remate()
                elif self._livre_ativo() and event.key == pygame.K_t:
                    self._livre_mudar_gr()             # treino livre: guarda-redes parado/normal/difícil
                elif (self.modo_carreira or self.dois_jogadores) and event.key in (pygame.K_F4, pygame.K_t, pygame.K_y, pygame.K_1,
                                                          pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
                                                          pygame.K_6, pygame.K_7, pygame.K_8):
                    pass   # no campeonato não se pode trocar de equipa nem de dificuldade a meio
                elif event.key == pygame.K_F4:
                    # Alternar dificuldade em jogo
                    ordem_dif = ["facil", "normal", "dificil"]
                    idx_dif = ordem_dif.index(self.dificuldade) if self.dificuldade in ordem_dif else 1
                    prox_dif = ordem_dif[(idx_dif + 1) % len(ordem_dif)]
                    self.definir_dificuldade(prox_dif)
                elif event.key == pygame.K_z:
                    if self.modo_jogador and not self.jogador_humano.tem_bola:
                        self._pedir_bola()
                    elif self.tipo_passe == "z" or getattr(event, "comando", False):
                        # no modo "clique" o passe é feito com o rato (mas o botão A do comando passa sempre)
                        # Manter a tecla carrega um passe forte: o passe sai ao largar (passe_forte.py)
                        if not self._passe_premir():
                            self._acao_passe()
                elif event.key == pygame.K_x:
                    self._acao_remate()
                elif event.key == pygame.K_b:
                    self._sub_manual()               # substituição (substituicoes.py)
                elif event.key == pygame.K_q:
                    self._tatica_tecla("azul")       # tática (taticas.py)
                elif event.key == pygame.K_v:
                    self._pedir_finta_humano()       # finta (fintas.py)
                elif event.key == pygame.K_f:
                    self._pedir_finta_humano("roleta")
                elif event.key in (pygame.K_TAB, pygame.K_c, pygame.K_SPACE):
                    if self.modo_jogador:
                        self._pedir_bola()           # só controlas o teu jogador: pede a bola
                    else:
                        self._selecionar_jogador_proximo()
                elif event.key == pygame.K_t:
                    self.alternar_equipa_casa()
                elif event.key == pygame.K_y:
                    self.alternar_equipa_fora()
                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                                   pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8):
                    idx = event.key - pygame.K_1
                    if 0 <= idx < len(EQUIPAS_LISTA):
                        self.mudar_equipa_casa(EQUIPAS_LISTA[idx])
            elif event.type == pygame.KEYUP and event.key == pygame.K_z:
                forca = self._passe_largar()           # largou a tecla do passe (passe_forte.py)
                if forca is not None:
                    self._acao_passe(self._passe_quem, forca if forca > PASSE_NORMAL + 1 else None)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Confirmar mira com clique esquerdo
                if self._mira_ativa and event.button == 1:
                    mpos = self.rink.camera.desprojetar(*pygame.mouse.get_pos())
                    bx = round(self.jogador_humano.pos_x)
                    by = round(self.jogador_humano.pos_y)
                    v = pygame.math.Vector2(mpos[0] - bx, mpos[1] - by)
                    if v.length_squared() > 0:
                        self._mira_direcao = v.normalize()
                    self._confirmar_remate()
                    continue  # não processar clique noutros elementos
                # Botão de pausa no canto superior direito
                if event.pos[0] >= WIDTH - 56 and event.pos[1] <= 56:
                    self.abrir_pausa()
                elif not self._tratar_clique_botoes(event.pos) and self.tipo_passe == "clique":
                    alvo = self._colega_sob_rato()
                    if alvo is not None:
                        self._passe_para(alvo)

    def _tratar_clique_botoes(self, pos) -> bool:
        """Devolve True se o clique foi num dos botões do painel de baixo."""
        for chave, btn in self.hud.btn_rects.items():
            if btn["rect"].collidepoint(pos):
                if chave == "passe":
                    self._acao_passe()
                elif chave == "remate":
                    self._acao_remate()
                elif chave == "finta":
                    self._pedir_finta_humano()
                elif chave == "roleta":
                    self._pedir_finta_humano("roleta")
                elif chave in ("defender", "acelerar"):
                    self._selecionar_jogador_proximo()
                return True
        return False

    # Distância máxima (no ecrã) entre o rato e o colega para o clique contar
    _RAIO_CLIQUE = 55

    def _colega_sob_rato(self):
        """Modo de passe "clique": o colega mais perto do rato (se estiver perto o suficiente)."""
        eu = self.jogador_humano
        if not eu.tem_bola or not self.jogo_ativo or self._mira_ativa or self.remate_pov is not None:
            return None
        mx, my = pygame.mouse.get_pos()
        cam = self.rink.camera
        melhor, melhor_d = None, self._RAIO_CLIQUE
        for j in (self.equipa_azul if eu.equipa == "azul" else self.equipa_vermelha):
            if j is eu:
                continue
            # Centro do corpo no ecrã (os pés estão em pos_y; o corpo fica um pouco acima)
            sx, sy = cam.projetar(j.pos_x, j.pos_y)
            d = math.hypot(mx - sx, my - (sy - 25 * cam.escala(j.pos_y)))
            if d < melhor_d:
                melhor, melhor_d = j, d
        return melhor

    def _passe_para(self, alvo):
        """Passe para um colega escolhido, para onde ele VAI estar (como a IA faz)."""
        eu = self.jogador_humano
        from ball import PASSE_FORCA
        t = math.hypot(alvo.pos_x - eu.pos_x, alvo.pos_y - eu.pos_y) / PASSE_FORCA
        v = pygame.math.Vector2(alvo.pos_x + alvo.vel_x * t - eu.pos_x,
                                alvo.pos_y + alvo.vel_y * t - eu.pos_y)
        if v.length_squared() == 0:
            return
        eu.fazer_passe(self.bola, v.normalize())
        self.bola.marcar_recetor(alvo)

    # ================================================================== #
    # Ações do Jogador Humano                                              #
    # ================================================================== #

    def _direcao_vec(self, jogador=None) -> pygame.math.Vector2:
        if jogador is None:
            jogador = self.jogador_humano
        if hasattr(jogador, "vetor_direcao") and jogador.vetor_direcao.length_squared() > 0:
            return pygame.math.Vector2(jogador.vetor_direcao)
        mapa = {"direita":(1,0),"esquerda":(-1,0),"cima":(0,-1),"baixo":(0,1)}
        return pygame.math.Vector2(mapa.get(jogador.direcao, (-1, 0)))

    def _acao_passe(self, jogador=None, forca: float = None):
        """Passe do jogador controlado (no jogo online também do jogador do convidado).
        forca: passe forte (manter a tecla; _passe_largar) — procura colegas mais longe."""
        eu = jogador or self.jogador_humano
        forte = forca is not None and forca > PASSE_NORMAL + 1
        alcance = 800 if forte else 500
        if eu.tem_bola and self.jogo_ativo:
            direcao = self._direcao_vec(eu)
            melhor_colega = None
            melhor_score = -1.0

            # Procura o colega mais bem posicionado na direção apontada
            for j in (self.equipa_azul if eu.equipa == "azul" else self.equipa_vermelha):
                if j == eu:
                    continue
                to_j = pygame.math.Vector2(j.pos_x - eu.pos_x,
                                           j.pos_y - eu.pos_y)
                dist = to_j.length()
                if 30 < dist < alcance:
                    dot = direcao.dot(to_j.normalize())
                    if dot > 0.35:
                        # passe forte: prefere quem está mais longe (é para isso que serve)
                        score = dot * ((0.6 + dist / 1200.0) if forte else (1.0 - (dist / 1200.0)))
                        if score > melhor_score:
                            melhor_score = score
                            melhor_colega = j

            if melhor_colega:
                dir_passe = pygame.math.Vector2(melhor_colega.pos_x - eu.pos_x,
                                                melhor_colega.pos_y - eu.pos_y).normalize()
                eu.fazer_passe(self.bola, dir_passe, forca)
                self.bola.marcar_recetor(melhor_colega, 1.2 if forte else 1.6)
            else:
                eu.fazer_passe(self.bola, direcao, forca)

    def _acao_remate(self):
        """Ao premir X com a bola: abre o remate na primeira pessoa (apontar e escolher a força)."""
        if not self.jogo_ativo or self.remate_pov is not None:
            return
        j = self.jogador_humano
        if not j.tem_bola:
            return
        self._cj_contar("remates")
        gx, cy = self.rink.linha_golo_esq_x, self.rink.rect.centery
        if j.pos_x - gx < 30:
            # Atrás da linha de golo não se vê a baliza: remate rápido para o meio dela
            v = pygame.math.Vector2(gx - j.pos_x, cy - j.pos_y)
            if v.length_squared() > 0:
                from ball import REMATE_FORCA
                j.fazer_remate_com_forca(self.bola, v.normalize(), REMATE_FORCA * 0.7)
            return
        self.remate_pov = RematePOV(self.screen, self.rink, j, self.gr_vermelho, self.dificuldade,
                                    limite_tempo=None if self.modo_teste else 5.0,
                                    cor_linhas=self.rink.cor_linhas,
                                    defensores=list(self.equipa_vermelha),
                                    velocidade=(j.vel_x, j.vel_y), placar=self._placar_pov())

    def _placar_pov(self):
        """Resultado e tempo para o marcador eletrónico do pavilhão (no ecrã do remate)."""
        if self.modo_teste:
            tempo = "TESTE"
        else:
            m, sg = divmod(max(0, int(self.tempo_restante)), 60)
            tempo = f"{m:02d}:{sg:02d}"
        return (obter_info_equipa(self.equipa_casa_id)["sigla"], self.golos_azul,
                obter_info_equipa(self.equipa_fora_id)["sigla"], self.golos_vermelho, tempo)

    def _aplicar_remate(self, res, j=None, baliza: str = "esq"):
        """
        Depois do remate na primeira pessoa, põe a bola no sítio certo do jogo 2D.
        baliza: "esq" (a equipa da casa ataca a da esquerda) ou "dir" (no online, o convidado).
        """
        self.remate_pov = None
        if res is None:                     # cancelou com ESC: continua com a bola
            return
        j, b = j or self.jogador_humano, self.bola
        cy = self.rink.rect.centery
        if baliza == "dir":
            gx, o, gr, marca = self.rink.linha_golo_dir_x, 1, self.gr_azul, "vermelho"
        else:
            gx, o, gr, marca = self.rink.linha_golo_esq_x, -1, self.gr_vermelho, "azul"
        # o = lado de "dentro da baliza" (−1 para a esquerda, +1 para a direita)
        r, u, v = res["resultado"], res["u"], res["velocidade"]
        lado = 1 if u >= 0 else -1
        # O jogador continuou a patinar durante o remate: fica onde chegou, a 50 % da velocidade
        j.pos_x, j.pos_y = res["pos"]
        j.vel_x, j.vel_y = res["vel"]
        j.rect.center = (round(j.pos_x), round(j.pos_y))
        b.pos_x, b.pos_y = j.pos_x, j.pos_y
        j._comecar_acao("remate", 0.30)
        j.tem_bola = False
        b.libertar(pygame.math.Vector2(0, 0), dono_anterior=j)
        b.eventos.clear()                   # os sons já tocaram no ecrã do remate
        self.stats_jogo[marca]["remates"] += 1
        self._est_remate(j)
        if res["resultado"] == "defesa":
            self.stats_jogo["vermelho" if marca == "azul" else "azul"]["defesas"] += 1
        if self.modo_teste:
            self.teste["remates"] += 1
            chave = {"golo": "golos", "defesa": "defesas", "bloqueado": "defesas"}.get(r, "fora")
            self.teste[chave] += 1
            self.teste["ultimo_kmh"] = self._livre_kmh(v)
            self._teste_espera = 1.6
        self._cq_golo_pov = r == "golo"     # para a conquista «stickada certeira»
        if r != "golo":
            self._rep_cortar()              # o lance da repetição recomeça depois da stickada
        if r == "bloqueado":
            # A bola bate no defesa e ressalta para trás (para o lado de quem rematou)
            dx_, dy_ = res["pos_bloqueio"]
            vx, vy = j.pos_x - dx_, j.pos_y - dy_
            n = math.hypot(vx, vy) or 1
            b.pos_x, b.pos_y = dx_ + vx / n * 20, dy_ + vy / n * 20
            b.vel.update(vx / n * v * 0.25 + random.uniform(-60, 60), vy / n * v * 0.25 + random.uniform(-60, 60))
            sx, sy = self.rink.camera.projetar(b.pos_x, b.pos_y)
            self._efeitos_bola("defesa", v, sx, sy)
            self.efeitos.texto_pop("BLOQUEADO!", sx, sy - 60, (255, 150, 70), 30)
        elif r == "golo":
            b.pos_x, b.pos_y = gx + o * 16, cy + max(-28, min(28, u))
            b.vel.update(o * 60, 0)
            self._rep_voo_da_bola((j.pos_x, j.pos_y), (b.pos_x, b.pos_y), v)   # para a repetição
            self._golo(marca)
        elif r == "defesa":
            gr.repor()
            gr.pos_y = cy + res["u_gr"]
            b.pos_x, b.pos_y = gx - o * 26, cy + res["u_gr"] + lado * 8
            b.vel.update(-o * v * 0.3, random.uniform(-1, 1) * v * 0.2)
            sx, sy = self.rink.camera.projetar(gx, b.pos_y)
            self._efeitos_bola("defesa", v, sx, sy)
        elif r == "poste":
            b.pos_x, b.pos_y = gx - o * 8, cy + lado * (MEIA_BOCA + 7)
            b.vel.update(-o * v * 0.35, lado * v * 0.25)
            sx, sy = self.rink.camera.projetar(gx, b.pos_y)
            self._efeitos_bola("poste", v, sx, sy)
        else:
            if abs(u) > MEIA_BOCA + 3:      # ao lado da baliza
                b.pos_x, b.pos_y = gx + o * 10, cy + lado * min(abs(u) + 10, 75)
                b.vel.update(o * v * 0.3, lado * 40)
            else:                           # por cima da barra: cai atrás da baliza
                b.pos_x, b.pos_y = gx + o * 70, cy + u
                b.vel.update(o * v * 0.2, lado * 40)
        b.rect.center = (round(b.pos_x), round(b.pos_y))

    # ------------------------------------------------------------------ #
    # MODO TESTE: treinar remates contra o guarda-redes                   #
    # ------------------------------------------------------------------ #

    # Mensagem do início de cada treino do modo teste
    _MSG_TESTE = {
        "sozinho": "MODO TESTE  •  aproxima-te e carrega em {remate}",
        "colega": "COM UM COLEGA  •  passa e remata",
        "adversario": "CONTRA UM ADVERSÁRIO  •  não percas a bola",
        "livre": "TREINO LIVRE  •  R bola nos pés  •  T guarda-redes",
    }

    def iniciar_teste(self, variante: str = "sozinho"):
        """
        MODO TESTE: remates ilimitados e contagem dos golos, contra o guarda-redes adversário.
          • "sozinho"    - só o jogador
          • "colega"     - o jogador e um colega da equipa (controlado pela IA)
          • "adversario" - o jogador contra um defesa adversário (controlado pela IA)
        """
        self.iniciar_partida(self.equipa_casa_id, self.equipa_fora_id)
        self.modo_teste = True
        self.teste_variante = variante if variante in self._MSG_TESTE else "sozinho"
        humano = self.jogador_humano

        # Fica só o jogador humano (e, no treino com colega, o médio da equipa)
        colega = None
        if self.teste_variante == "colega" and self.agentes_azul:
            ag = next((a for a in self.agentes_azul if a.jogador.papel == "medio"), self.agentes_azul[0])
            colega = ag.jogador
            self.agentes_azul = [ag]
        else:
            self.agentes_azul = []
        for j in list(self.equipa_azul):
            if j is not humano and j is not colega:
                self.equipa_azul.remove(j)

        # Adversário: só o defesa (no treino contra um adversário)
        adversario = None
        if self.teste_variante == "adversario" and self.agentes_vermelhos:
            ag = next((a for a in self.agentes_vermelhos if a.jogador.papel == "defesa"), self.agentes_vermelhos[0])
            adversario = ag.jogador
            self.agentes_vermelhos = [ag]
        else:
            self.agentes_vermelhos = []
        for j in list(self.equipa_vermelha):
            if j is not adversario:
                self.equipa_vermelha.remove(j)

        self.todos_jogadores = pygame.sprite.Group(*self.equipa_azul, *self.equipa_vermelha)
        self.tempo_restante = 1e9
        self.teste = {"remates": 0, "golos": 0, "defesas": 0, "fora": 0, "perdidas": 0}
        self._teste_novo_remate()
        if self.teste_variante == "livre":
            self._livre_iniciar()              # treino livre (treino_livre.py)
        self._msg_texto = teclado.formatar(self._MSG_TESTE[self.teste_variante])
        self._msg_timer = 2.5
        self._msg_equipa = "azul"

    def _teste_novo_remate(self):
        """Põe o jogador com a bola num sítio novo à frente da baliza."""
        if self._tut_ativo():
            self._tut_preparar()               # no tutorial, cada missão põe tudo no sítio
            return
        r = self.rink.rect
        gx, cy = self.rink.linha_golo_esq_x, r.centery
        j = self.jogador_humano
        j.pos_x = gx + random.uniform(130, 420)
        j.pos_y = max(r.top + 40, min(r.bottom - 40, cy + random.uniform(-170, 170)))
        j.vel_x = j.vel_y = 0.0
        j.set_target(0.0, 0.0)
        j.rect.center = (round(j.pos_x), round(j.pos_y))
        self.bola.repor((j.pos_x, j.pos_y))
        self.bola.definir_dono(j)
        j.tem_bola = True
        self.bola.seguir_jogador(j)
        self.gr_vermelho.pos_y = float(cy)
        # Os outros jogadores do treino também vão para o sítio deles
        for o in self.todos_jogadores:
            if o is j:
                continue
            if o.equipa == j.equipa:
                # Colega: do outro lado do campo, um pouco mais longe da baliza
                ox = gx + random.uniform(220, 380)
                oy = cy - (j.pos_y - cy) * 0.8 + random.uniform(-40, 40)
            else:
                # Defesa: entre o jogador e a baliza, mais perto da baliza
                ox = gx + max(60.0, (j.pos_x - gx) * 0.3) + random.uniform(0, 20)
                oy = cy + (j.pos_y - cy) * 0.3 + random.uniform(-25, 25)
            o.pos_x = ox
            o.pos_y = max(r.top + 40, min(r.bottom - 40, oy))
            o.vel_x = o.vel_y = 0.0
            o.set_target(0.0, 0.0)
            o.tem_bola = False
            o.rect.center = (round(o.pos_x), round(o.pos_y))
        self._teste_espera = 0.0
        self._teste_livre = 0.0
        self._teste_arranque = 1.0          # segundos em que o defesa ainda não ataca
        self._reposicao_pendente = None

    def _update_teste(self, dt: float):
        """Depois de cada remate (ou se a bola ficar perdida), o jogador volta a ter a bola."""
        if self._tut_ativo():
            self._tut_update(dt)               # tutorial: verifica a missão (tutorial.py)
            return
        if self._livre_ativo():
            self._livre_update(dt)             # treino livre: a bola fica onde ficou (treino_livre.py)
            return
        if self._reposicao_pendente is not None:
            return
        if self._teste_espera > 0:
            self._teste_espera -= dt
            if self._teste_espera <= 0:
                self._teste_novo_remate()
            return
        # Treino contra um adversário: se o defesa fica com a bola, a jogada acaba
        # (o guarda-redes agarrar a bola não conta: é uma defesa)
        dono = self.bola.dono
        if dono is not None and dono in self.equipa_vermelha:
            self.teste["perdidas"] += 1
            if self.efeitos.ativo:
                sx, sy = self.rink.camera.projetar(dono.pos_x, dono.pos_y)
                self.efeitos.texto_pop("PERDESTE A BOLA!", sx, sy - 70, (255, 120, 90), 28)
            else:
                self._msg_texto, self._msg_timer, self._msg_equipa = "PERDESTE A BOLA", 1.2, "vermelho"
            self._teste_espera = 1.4
            return
        if self.bola.dono is None and self.bola.vel.length() < 20:
            self._teste_livre += dt
            if self._teste_livre > 2.0:
                self._teste_novo_remate()
        else:
            self._teste_livre = 0.0

    def _confirmar_remate(self):
        if not self._mira_ativa:
            return
        self._mira_ativa = False
        from ball import REMATE_FORCA
        # Força entre 30% e 100% da força máxima
        forca_real = (0.30 + self._mira_forca * 0.70) * REMATE_FORCA
        vec = pygame.math.Vector2(self._mira_direcao)
        if vec.length_squared() == 0:
            vec = pygame.math.Vector2(1, 0)
        self.jogador_humano.fazer_remate_com_forca(self.bola, vec.normalize(), forca_real)

    def _selecionar_jogador_proximo(self):
        """TAB / C: passa o controlo para o jogador azul mais perto da bola."""
        if self._bola_parada is not None:
            return                 # no livre quem tem a bola é que bate a falta
        melhor = None
        melhor_dist = float("inf")
        for j in self.equipa_azul:
            if j.humano:
                continue
            d = math.hypot(j.pos_x - self.bola.pos_x, j.pos_y - self.bola.pos_y)
            if d < melhor_dist:
                melhor_dist = d
                melhor = j
        if melhor:
            self._trocar_humano(melhor)

    def _trocar_humano(self, novo: Player):
        if novo == self.jogador_humano:
            return
        if self.modo_jogador and self._cj_jogador is not None and novo is not self._cj_jogador:
            return            # carreira de jogador: o controlo nunca passa para outro jogador

        antigo = self.jogador_humano
        antigo.humano      = False
        antigo.selecionado = False
        antigo.set_target(0.0, 0.0)

        papel    = getattr(antigo, "papel", "avancado")
        pos_base = getattr(antigo, "pos_tatica", self._pos_tatica_azul(papel, (antigo.pos_x, antigo.pos_y)))
        agente   = AgentIA(antigo, papel, "azul", pos_base,
                           self.rink.baliza_dir, self.rink.baliza_esq,
                           dificuldade=DIFICULDADE_EQUIPA_HUMANA,
                           gr_adversario=getattr(self, "gr_vermelho", None))
        agente.definir_forca(FORCA_EQUIPAS.get(self.equipa_casa_id, 79))
        self.agentes_azul.append(agente)

        self.agentes_azul = [a for a in self.agentes_azul if a.jogador != novo]
        novo.humano      = True
        novo.selecionado = True
        self.jogador_humano = novo

    # ================================================================== #
    # Update                                                               #
    # ================================================================== #

    def update(self, dt: float):
        self._atualizar_publico()
        self._atualizar_canticos(dt)
        self._online_tick(dt)                  # mensagens da rede (só no jogo online)
        self._cq_update(dt)                    # mensagem «conquista desbloqueada»
        self._online_presenca(dt)              # com conta: fica ligado para receber desafios
        if self._online_parado():
            if self.pausado:
                self.menu_pausa.update(dt)
            return                             # online: à espera que a ligação volte (o jogo pára)
        if self.estado != "jogo":
            self._nuvem_tick(dt)                   # progresso das carreiras para a nuvem (conta.py)
        if self.estado == "online":
            self.ecra_online.update(dt)
            return
        if self.estado == "conta":
            self._conta_update(dt)
            return
        if self.estado == "conquistas":
            self.ecra_conquistas.update(dt)
            return
        if self.estado in ("golos", "golo_ver"):
            self._golos_update(dt)
            return
        if self.online == "convidado" and self.estado == "jogo":
            self._update_convidado(dt)         # o convidado só mostra o que o anfitrião envia
            return
        if self.estado == "menu_principal":
            self.menu_principal.update(dt)
            return
        if self.estado == "controlos":
            self.ecra_controlos.update(dt)
            return
        if self.estado == "menu_selecao":
            self.menu.update(dt)
            return
        if self.estado in ("sonho", "sonho_ligas"):
            self._sonho_update(dt)
            return
        if self.estado == "carreira_escolha":
            self.ecra_carreira.update(dt)
            return
        if self.estado == "teste_escolha":
            self.ecra_teste.update(dt)
            return
        if self.estado == "carreira":
            self.ecra_campeonato.update(dt)
            return
        if self.estado == "cj_criar":
            self.ecra_cj_criar.update(dt)
            return
        if self.estado == "cj":
            self.ecra_cj.update(dt)
            return
        if self.pausado:
            self.menu_pausa.update(dt)
            if not self.online:                # online o jogo continua (o outro está a jogar)
                return
        if self.fim_jogo:
            self.ecra_fim.update(dt)
            return

        if not self.jogo_ativo:
            return

        if getattr(self, "_entrada_pendente", False):
            self._entrada_pendente = False
            self._pavilhao_aplicar()               # bancada cheia nos jogos grandes
            self._entrada_iniciar()                # entrada das equipas (entrada.py)
        if self._entrada_ativa():
            self._entrada_update(dt)               # os jogadores a entrar: o jogo ainda não começou
            return
        if self._intervalo_ativo():
            self._intervalo_update(dt)             # ecrã do intervalo: o jogo está parado (intervalo.py)
            return
        if self._repeticao is not None:
            self._rep_atualizar(dt)                # repetição do golo (o jogo está parado)
            return
        if self.remate_pov is not None:
            self.remate_pov.update(dt)
            if self.remate_pov.terminado:
                if self._desempate is not None:
                    self._desempate_fim_remate()   # penálti do desempate (desempate.py)
                elif self.online:
                    self._online_fechar_pov()      # anfitrião: aplica o remate de quem rematou
                elif self._dois_fechar_pov():
                    pass                           # remate do jogador 2
                else:
                    self._aplicar_remate(self.remate_pov.resultado)
            return
        if self._desempate is not None:
            self._desempate_update(dt)             # desempate por penáltis (desempate.py)
            return
        if self.modo_teste:
            self._update_teste(dt)

        # Estilo arcade: pausa curta nos impactos e câmara lenta depois dos golos
        dt_real = dt
        dt = self.efeitos.tempo(dt)
        if self._reposicao_pendente is not None:
            saida, falta = self._reposicao_pendente
            falta -= dt_real
            if falta <= 0:
                self._reposicao_pendente = None
                self._rep_ou_repor(saida)          # repetição do golo e só depois a saída
            else:
                self._reposicao_pendente = (saida, falta)
        if dt <= 0:
            if self._msg_timer > 0:
                self._msg_timer -= dt_real
            return

        if self._saida_pendente:
            self._preparar_saida()
        # Bola de saída, livre, penálti ou livre direto: o jogo está parado (faltas.py)
        if self._bola_parada is not None and self._atualizar_bola_parada(dt):
            self._rep_cortar()                 # a repetição não mostra o jogo parado
            return

        # Cronómetro (pára nas bolas paradas, como no hóquei a sério)
        if self._bola_parada is None:
            self.tempo_restante -= dt
            self._atualizar_suspensos(dt)       # jogadores fora por cartão
            self._subs_update(dt)               # banco a descansar e trocas do computador
            self._passe_update(dt)              # carga do passe forte (passe_forte.py)
            self._com_update(dt)                # comentários por texto (comentador.py)
            self._taticas_update(dt)            # o treinador do computador muda de tática
        if self.tempo_restante <= 0:
            self._fim_de_parte()
            return

        # Modo de mira ativa: slow-motion e atualizar direção pelo rato
        if self._mira_ativa:
            dt_real = dt
            dt = dt_real * 0.15  # slow-motion durante a mira

            # Atualizar direção pelo rato em tempo real
            mpos = self.rink.camera.desprojetar(*pygame.mouse.get_pos())
            bx = round(self.jogador_humano.pos_x)
            by = round(self.jogador_humano.pos_y)
            v = pygame.math.Vector2(mpos[0] - bx, mpos[1] - by)
            if v.length_squared() > 10:
                self._mira_direcao = v.normalize()

            # Oscilar a barra de força
            self._mira_forca += self._mira_forca_dir * self._mira_vel * dt_real
            if self._mira_forca >= 1.0:
                self._mira_forca = 1.0
                self._mira_forca_dir = -1.0
            elif self._mira_forca <= 0.0:
                self._mira_forca = 0.0
                self._mira_forca_dir = 1.0

        # Auto-seleção inteligente
        self._auto_selecionar()
        if self.online == "anfitriao" or self.dois_jogadores:
            self._online_controlar_remoto()    # o jogador do convidado (ou o jogador 2)

        # IA Vermelha
        lista_verm = list(self.equipa_vermelha)
        lista_azul = list(self.equipa_azul)
        # (no treino contra um adversário, o defesa espera um pouco no início de cada jogada)
        if self.modo_teste and self._teste_arranque > 0:
            self._teste_arranque -= dt
            for agente in self.agentes_vermelhos:
                agente.jogador.set_target(0.0, 0.0)
        else:
            for agente in self.agentes_vermelhos:
                if self._agente_espera(agente):      # vai marcar o livre: espera um instante
                    agente.jogador.set_target(0.0, 0.0)
                    continue
                colegas = [j for j in lista_verm if j != agente.jogador]
                agente.update(dt, self.bola, colegas, lista_azul)

        # IA Azul (colegas de equipa)
        for agente in self.agentes_azul:
            if self._agente_espera(agente):
                agente.jogador.set_target(0.0, 0.0)
                continue
            colegas_com_humano = [j for j in lista_azul if j != agente.jogador]
            agente.update(dt, self.bola, colegas_com_humano, lista_verm)

        # A IA finta às vezes quando um defesa lhe fecha o caminho (fintas.py)
        self._fintas_ia(dt)

        # Atualizar todos os jogadores (com colisão contra as balizas do campo)
        for j in self.todos_jogadores:
            if self.pausado and j is self.jogador_humano:
                # Jogo online com o menu de pausa aberto: as setas são do menu, o jogador pára
                j.humano = False
                j.set_target(0.0, 0.0)
                j.update(dt, self.rink.rect, self.bola, self.rink)
                j.humano = True
            else:
                j.update(dt, self.rink.rect, self.bola, self.rink)

        # Gestão de timers de falta
        if self._falta_cooldown > 0:
            self._falta_cooldown = max(0.0, self._falta_cooldown - dt)
        if self._falta_timer > 0:
            self._falta_timer = max(0.0, self._falta_timer - dt)
            if self._falta_timer <= 0:
                self._falta_ativa = False

        # Colisões físicas entre jogadores (separação, desarmes limpos e faltas)
        todos = list(self.todos_jogadores)
        falta_detetada = None
        for i in range(len(todos)):
            for k in range(i + 1, len(todos)):
                evento = todos[i].empurrar_separar(todos[k], self.bola)
                if evento and evento.get("tipo") == "falta" and not falta_detetada and self._falta_cooldown <= 0:
                    falta_detetada = evento

        # Os jogadores de campo também chocam com os guarda-redes (antes atravessavam-nos).
        # Só o jogador é empurrado: o guarda-redes não sai da baliza.
        for gr in (self.gr_azul, self.gr_vermelho):
            for j in todos:
                j.afastar_de(gr.pos_x, gr.pos_y, RAIO_GR_CORPO)

        if falta_detetada and self.jogo_ativo and self._reposicao_pendente is None:
            self.assinalar_falta(falta_detetada["infrator"], falta_detetada["vitima"], falta_detetada.get("pos"),
                                 falta_detetada.get("gravidade", "normal"))
        self._restricoes_livre()               # num livre, os adversários ficam afastados

        # Atualizar bola (com física de tabelas e balizas)
        # Guarda-redes primeiro (posicionam-se), depois a bola (que já testa as defesas deles)
        self.gr_azul.update(dt, self.bola)
        self.gr_vermelho.update(dt, self.bola)
        resultado = self.bola.update(dt, self.rink, todos_jogadores=todos,
                                     guarda_redes=(self.gr_azul, self.gr_vermelho))

        if self.online == "anfitriao":
            self._rede_eventos_bola.extend(self.bola.eventos)   # para o convidado ver os efeitos
        self._tocar_sons_bola()

        self._efeitos_posse()
        self._contar_posse(dt)
        self._est_seguir(dt)                   # passes e recuperações de cada jogador (estatisticas.py)
        if self.modo_jogador:
            self._seguir_jogador_cj(dt)

        # Golos (durante a festa de um golo, a bola ainda na rede não conta outra vez)
        if self._reposicao_pendente is not None:
            resultado = None
        if resultado == "golo_azul":
            self._golo("azul")
        elif resultado == "golo_vermelho":
            self._golo("vermelho")

        if self._msg_timer > 0:
            self._msg_timer -= dt
        self._rep_gravar(dt)                   # fotografia deste frame (repeticao.py)

    def _auto_selecionar(self):
        # Se um colega apanhou a bola, passa o controlo imediatamente para ele
        if self.bola.dono is not None:
            if self.bola.dono in self.equipa_azul and self.bola.dono != self.jogador_humano:
                self._trocar_humano(self.bola.dono)
            return

        if self.jogador_humano.tem_bola:
            return

        # Durante um remate ou passe rápido, não troca a meio da trajetória
        if self.bola.vel.length() > 220:
            return

        dist_humano = math.hypot(
            self.jogador_humano.pos_x - self.bola.pos_x,
            self.jogador_humano.pos_y - self.bola.pos_y
        )
        melhor = self.jogador_humano
        melhor_dist = dist_humano
        for j in self.equipa_azul:
            if j == self.jogador_humano:
                continue
            d = math.hypot(j.pos_x - self.bola.pos_x, j.pos_y - self.bola.pos_y)
            if d < melhor_dist - 80:
                melhor_dist = d
                melhor = j
        if melhor != self.jogador_humano:
            self._trocar_humano(melhor)

    # ------------------------------------------------------------------ #
    # Gestão e Alternância de Equipas                                     #
    # ------------------------------------------------------------------ #

    def iniciar_partida(self, casa_id: str, fora_id: str, dificuldade: str = None):
        """Inicia uma partida completa com as equipas selecionadas no menu e nível de IA."""
        self._cq_inicio_partida()          # golos deste jogo para o hat-trick
        self.equipa_casa_id = casa_id
        self.equipa_fora_id = fora_id
        if dificuldade:
            self.dificuldade = dificuldade
        self.modo_jogador = False          # a carreira de jogador liga-o depois (iniciar_jogo_cj)
        self._cj_jogador = None
        self.jogador_remoto = None         # o jogo online liga-o depois (online._online_comecar)

        # Repor estados da partida anterior (mira aberta, pausa, ...)
        self._cancelar_mira()
        self.pausado = False
        self.modo_teste = False
        self.remate_pov = None

        # Reiniciar contadores de faltas
        self.faltas_azul     = 0
        self.faltas_vermelho = 0
        self._falta_ativa    = False
        self._falta_timer    = 0.0
        self._falta_cooldown = 0.0
        self._faltas_reiniciar()
        self._fintas_reiniciar()
        self._dois_reiniciar()
        self._rep_reiniciar()
        self._resultado_enviado = False    # jogo online: o resultado vai para o ranking no fim
        if getattr(self, "_servidor", None) is not None:
            self._servidor.ranking_mudou = None

        # Atualizar o ringue com o emblema oficial da equipa da casa
        self.rink.definir_equipa_casa(self.equipa_casa_id)

        # Recriar os jogadores de campo e guarda-redes com as novas equipas
        self._criar_equipas()
        self._subs_reiniciar()                 # energia cheia e o banco de cada equipa (substituicoes.py)
        self._taticas_reiniciar()              # as duas equipas começam equilibradas (taticas.py)
        self._desempate_reiniciar()            # prolongamento e penáltis só nos jogos a eliminar

        # Repor bola no centro e dar a posse ao jogador humano
        cx = RINK_X + RINK_W // 2
        cy = RINK_Y + RINK_H // 2
        self.bola.repor((cx, cy))
        self.bola.definir_dono(self.jogador_humano)
        self.jogador_humano.tem_bola = True
        self.bola.seguir_jogador(self.jogador_humano)

        # Reiniciar marcador e cronómetro
        self.golos_azul     = 0
        self.golos_recarga  = 0                # golos na recarga (goalkeeper.py)
        self.golos_vermelho = 0
        self.marcadores     = []        # golos deste jogo: {"equipa", "nome", "minuto"}
        self.parte          = 1
        self.tempo_restante = float(DURACAO_PARTE)
        self.jogo_ativo     = True
        self.fim_jogo       = False
        self.estado         = "jogo"
        self.bola.eventos.clear()
        self.efeitos.reiniciar()
        self._reposicao_pendente = None
        self._dono_anterior = None
        self._saida_pendente = True             # começa com a bola de saída (o apito é quando se joga a bola)
        self._entrada_pendente = True           # entrada das equipas no 1.º frame (entrada.py)
        self._entrada = None
        if self.online:
            som.tocar("apito_curto")            # online o jogo começa logo
        som.comecar_canticos(casa_id, fora_id)  # a bancada vai cantando os cânticos dos dois clubes
        self.stats_jogo = self._stats_a_zero()
        self._est_reiniciar()                  # estatísticas de cada jogador (estatisticas.py)
        self._passe_reiniciar()                # passe forte (passe_forte.py)
        self._com_reiniciar()                  # comentários por texto (comentador.py)
        self._intervalo = None                 # ecrã do intervalo (intervalo.py)

        info_c = obter_info_equipa(casa_id)
        info_f = obter_info_equipa(fora_id)
        self._msg_texto     = f"{info_c['nome']}  vs  {info_f['nome']}"
        self._msg_timer     = 2.5

    def definir_dificuldade(self, nivel: str):
        """
        Define a dificuldade da equipa ADVERSÁRIA (jogadores e guarda-redes).
        Os colegas e o guarda-redes do jogador humano ficam sempre no nível normal,
        senão no "Difícil" a nossa equipa também ficava mais forte.
        """
        self.dificuldade = nivel
        for agente in self.agentes_vermelhos:
            agente.definir_dificuldade(nivel)
        if hasattr(self, "gr_vermelho"):
            self.gr_vermelho.definir_dificuldade(nivel)

        nomes = {"facil": "FÁCIL", "normal": "NORMAL", "dificil": "DIFÍCIL",
                 "auto": f"AUTO ({dificuldade_auto.percentagem()} %)"}
        self._msg_texto = f"Dificuldade da IA: {nomes.get(nivel, nivel.upper())}"
        self._msg_timer = 2.0

    def assinalar_falta(self, infrator, vitima, pos=None, gravidade: str = "normal"):
        """
        Assinala falta com apito oficial, registo no placar e reposição de posse.
        gravidade ("normal", "grave" ou "violenta") decide se há cartão (ver faltas.py).
        """
        if self._falta_cooldown > 0 or not self.jogo_ativo or self._bola_parada is not None:
            return
        self._falta_cartao = None

        self._falta_cooldown = 3.2
        self._falta_timer    = 2.2
        self._falta_ativa    = True
        som.tocar("apito_curto")
        if infrator.equipa == "vermelho" or gravidade != "normal":
            som.tocar("vaias", 0.55 if gravidade == "normal" else 0.8)   # a bancada (da casa) assobia

        # Incrementar faltas da equipa infratora
        if infrator.equipa == "azul":
            self.faltas_azul += 1
            total_faltas = self.faltas_azul
            info_infrator = obter_info_equipa(self.equipa_casa_id)
            info_vitima   = obter_info_equipa(self.equipa_fora_id)
        else:
            self.faltas_vermelho += 1
            total_faltas = self.faltas_vermelho
            info_infrator = obter_info_equipa(self.equipa_fora_id)
            info_vitima   = obter_info_equipa(self.equipa_casa_id)

        cx = RINK_X + RINK_W // 2
        cy = RINK_Y + RINK_H // 2
        r = self.rink

        f_x = pos[0] if pos else vitima.pos_x
        f_y = pos[1] if pos else vitima.pos_y

        # Verificar se ocorreu na grande área adversária (Penálti)
        is_penalti = False
        if vitima.equipa == "azul":
            if f_x < r.linha_golo_esq_x + 130 and abs(f_y - cy) < 100:
                is_penalti = True
        else:
            if f_x > r.linha_golo_dir_x - 130 and abs(f_y - cy) < 100:
                is_penalti = True

        is_livre_direto = (total_faltas >= 10 and (total_faltas == 10 or total_faltas % 5 == 0))
        # Cartão (faltas.py). Como nas regras, um cartão azul ou vermelho dá livre direto
        cartao = self._decidir_cartao(infrator, gravidade, is_penalti) if self._faltas_completas() else None
        por_cartao = cartao in ("azul", "vermelho") and not is_penalti and not is_livre_direto
        is_livre_direto = is_livre_direto or por_cartao

        if is_penalti:
            self._falta_tipo = "penalti"
            self._msg_falta = "GRANDE PENALIDADE  •  PENÁLTI!"
            self._msg_falta_sub = f"Falta cometida por {infrator.nome} ({info_infrator['sigla']}) dentro da área"
            pos_bola = (r.linha_golo_esq_x + 95 if vitima.equipa == 'azul' else r.linha_golo_dir_x - 95, cy)
        elif is_livre_direto:
            self._falta_tipo = "livre_direto"
            if por_cartao:
                self._msg_falta = f"CARTÃO {cartao.upper()}  •  LIVRE DIRETO!"
                self._msg_falta_sub = f"Livre Direto para {info_vitima['nome']}"
            else:
                self._msg_falta = f"{total_faltas}.ª FALTA DE EQUIPA  •  LIVRE DIRETO!"
                self._msg_falta_sub = f"Livre Direto para {info_vitima['nome']} (limite de 10 faltas atingido)"
            # Marca de livre direto: em frente à baliza, mais longe do que a de penálti
            pos_bola = (r.linha_golo_esq_x + 135 if vitima.equipa == 'azul' else r.linha_golo_dir_x - 135, cy)
        else:
            self._falta_tipo = "livre"
            self._msg_falta = f"FALTA!  LIVRE: {info_vitima['nome'].upper()}"
            self._msg_falta_sub = f"Infração de {infrator.nome} ({info_infrator['sigla']})  •  Faltas de Equipa: {total_faltas}"
            # Clampar bola dentro do campo de jogo
            pos_bola = (max(r.rect.left + 70, min(r.rect.right - 70, f_x)),
                        max(r.rect.top + 45,  min(r.rect.bottom - 45, f_y)))

        # Repor a bola no ponto do livre
        self.bola.parar()
        self.bola.pos_x = float(pos_bola[0])
        self.bola.pos_y = float(pos_bola[1])
        self.bola.rect.center = (round(self.bola.pos_x), round(self.bola.pos_y))

        # Atribuir posse de bola à equipa que sofreu a falta
        if vitima.equipa == "azul":
            self._trocar_humano(vitima)
            self.jogador_humano.pos_x = float(pos_bola[0])
            self.jogador_humano.pos_y = float(pos_bola[1])
            self.jogador_humano.rect.center = (round(self.jogador_humano.pos_x), round(self.jogador_humano.pos_y))
            self.jogador_humano.set_target(0.0, 0.0)
            self.bola.definir_dono(self.jogador_humano)
            self.jogador_humano.tem_bola = True
            self.bola.seguir_jogador(self.jogador_humano)
        else:
            vitima.pos_x = float(pos_bola[0])
            vitima.pos_y = float(pos_bola[1])
            vitima.rect.center = (round(vitima.pos_x), round(vitima.pos_y))
            vitima.set_target(0.0, 0.0)
            self.bola.definir_dono(vitima)
            vitima.tem_bola = True
            self.bola.seguir_jogador(vitima)

        # Quem marca o livre fica protegido durante um instante
        if self.bola.dono is not None:
            self.bola.dono._cooldown_desarme = 1.0

        # Afastar os defesas adversários para a distância regulamentar (mínimo 90px)
        for j in self.todos_jogadores:
            if j.equipa == infrator.equipa:
                dist = math.hypot(j.pos_x - pos_bola[0], j.pos_y - pos_bola[1])
                if dist < 90 and dist > 0.1:
                    nx = (j.pos_x - pos_bola[0]) / dist
                    ny = (j.pos_y - pos_bola[1]) / dist
                    j.pos_x = pos_bola[0] + nx * 105
                    j.pos_y = pos_bola[1] + ny * 105
                    j.rect.center = (round(j.pos_x), round(j.pos_y))
                    j.set_target(0.0, 0.0)

        # Livre com o jogo parado, penálti / livre direto a sério e cartões (faltas.py)
        if self._faltas_completas():
            self._depois_da_falta(infrator, vitima, cartao, pos_bola)

    def _cancelar_mira(self):
        self._mira_ativa = False
        self._mira_forca = 0.0

    def abrir_pausa(self):
        if self.jogo_ativo and not self.fim_jogo:
            self._cancelar_mira()
            self.pausado = True
            self.menu_pausa = MenuPausa(self.screen, modo_carreira=self.modo_carreira, modo_teste=self.modo_teste,
                                        tutorial=self._tut_ativo(),
                                        obrigatorio=self._tut_ativo() and self._tut_obrigatorio())

    def _reiniciar_partida(self):
        """Jogar de novo com as mesmas equipas (e, se era a dois, outra vez a dois)."""
        dois = self.dois_jogadores
        self.iniciar_partida(self.equipa_casa_id, self.equipa_fora_id, self.dificuldade)
        if dois:
            self._dois_comecar()

    def abrir_selecao_equipas(self):
        """Vai para o ecrã de seleção de equipas, mantendo as últimas escolhas e a dificuldade."""
        self._dois_reiniciar()
        self._cancelar_mira()
        self.modo_carreira = False
        self.pausado = False
        self.jogo_ativo = False
        self.fim_jogo = False
        self.estado = "menu_selecao"
        self.menu = TeamSelectMenu(self.screen, self.equipa_casa_id, self.equipa_fora_id,
                                   dificuldade=self.dificuldade, arena=self.rink._surf,
                                   dois_jogadores=self._escolha_2j and not self.online)
        if self.online:
            self.menu.botoes_jog = []          # no jogo online não há a opção de dois jogadores

    # ------------------------------------------------------------------ #
    # Modo carreira                                                       #
    # ------------------------------------------------------------------ #

    def _abrir_carreira(self) -> Campeonato:
        """Abre a base de dados do campeonato (só na primeira vez que é preciso)."""
        if self.carreira is None:
            self.carreira = Campeonato(self.caminho_carreira)
        return self.carreira

    def abrir_escolha_carreira(self, nova: bool = False):
        """Menu principal -> Modo carreira: continua o campeonato guardado ou escolhe uma equipa."""
        camp = self._abrir_carreira()
        if camp.existe and not nova:
            self.abrir_campeonato()
            return
        equipa = camp.equipa_jogador if camp.existe else self.equipa_casa_id
        dif = camp.dificuldade if camp.existe else self.dificuldade
        self.ecra_carreira = EcraCarreiraEscolha(self.screen, equipa, dif, arena=self.rink._surf)
        self.estado = "carreira_escolha"

    def abrir_campeonato(self, destaque: int | None = None, aviso: tuple | None = None):
        """Ecrã do campeonato (classificação, próximo jogo, resultados)."""
        self._cancelar_mira()
        self.modo_carreira = False
        self.pausado = False
        self.jogo_ativo = False
        self.fim_jogo = False
        self.ecra_campeonato = EcraCampeonato(self.screen, self.carreira, destaque,
                                              arena=self.rink._surf, aviso=aviso)
        self._cq_epoca(self.carreira)          # época acabada: subida, campeão, Taça Europeia
        self.estado = "carreira"

    def simular_jogo_carreira(self):
        """Simula o próximo jogo do jogador (em vez de o jogar) e mostra o resultado num cartão."""
        camp = self.carreira
        jogo = camp.proximo_jogo()
        if jogo is None:
            return
        jornada, g_eu, g_adv = camp.simular_jogo_do_jogador()
        jogo = camp.partida(jogo["id"])                 # já com o resultado (e os penáltis, se houve)
        vence = Campeonato.vencedor(jogo) if jogo["pen_casa"] is not None else None
        if g_eu > g_adv or vence == camp.equipa_jogador:
            txt, cor = "VITÓRIA", (50, 170, 90)
            som.tocar("golo", 0.7)
        elif g_eu < g_adv or vence is not None:
            txt, cor = "DERROTA", (200, 60, 60)
            som.tocar("apito_final", 0.6)
        else:
            txt, cor = "EMPATE", (200, 150, 30)
            som.tocar("apito_final", 0.6)
        if vence is not None:
            txt += f" (PEN. {jogo['pen_casa']}-{jogo['pen_fora']})"
        em_casa = jogo["casa_id"] == camp.equipa_jogador
        aviso = {"tipo": "jogo", "jornada": jornada, "ronda": Campeonato.nome_ronda_curto(jogo),
                 "casa": jogo["casa_id"], "fora": jogo["fora_id"],
                 "gc": g_eu if em_casa else g_adv, "gf": g_adv if em_casa else g_eu, "texto": txt, "cor": cor}
        self.abrir_campeonato(destaque=jornada, aviso=aviso)

    def simular_epoca_carreira(self):
        """Simula todas as jornadas que faltam até ao fim do campeonato."""
        camp = self.carreira
        n = camp.simular_resto_da_epoca()
        if n == 0:
            return
        pos = camp.posicao_do_jogador()
        if pos == 1:
            som.tocar("golo")
            txt, cor = "CAMPEÃO!", (50, 170, 90)
        else:
            som.tocar("apito_final", 0.6)
            txt, cor = f"{pos}.º LUGAR", (50, 110, 210)
        aviso = {"tipo": "epoca", "jornadas": n, "posicao": pos, "texto": txt, "cor": cor}
        self.abrir_campeonato(destaque=camp.ultima_jornada_jogada(), aviso=aviso)

    def iniciar_jogo_carreira(self):
        """Joga o próximo jogo do campeonato. A equipa do jogador é sempre a que ele controla."""
        camp = self.carreira
        jogo = camp.proximo_jogo()
        if jogo is None:
            return
        eu = camp.equipa_jogador
        em_casa = jogo["casa_id"] == eu
        adversario = jogo["fora_id"] if em_casa else jogo["casa_id"]
        self._jornada_carreira = Campeonato.nome_ronda_curto(jogo)
        self.iniciar_partida(eu, adversario, dificuldade=camp.dificuldade)
        self.modo_carreira = True
        self.eliminatoria = jogo["competicao"] == EUROPA   # empate: prolongamento e penáltis
        if not em_casa:
            # Jogo fora: joga-se no pavilhão do adversário (emblema e cores do ringue dele)
            self.rink.definir_equipa_casa(adversario)
        local = "EM CASA" if em_casa else "FORA"
        self._msg_texto = f"{Campeonato.nome_ronda_curto(jogo).upper()}  •  {local}"
        self._msg_timer = 2.5
        self._msg_equipa = "azul"

    # ------------------------------------------------------------------ #
    # Carreira de jogador (só se controla o próprio jogador)              #
    # ------------------------------------------------------------------ #

    def _abrir_cj(self) -> CarreiraJogador:
        """Abre a base de dados da carreira de jogador (só na primeira vez que é preciso)."""
        if self.carreira_jog is None:
            self.carreira_jog = CarreiraJogador(self.caminho_carreira_jogador)
        return self.carreira_jog

    def abrir_criar_jogador(self):
        self._cancelar_mira()
        self._abrir_cj()
        self.ecra_cj_criar = EcraCriarJogador(self.screen, arena=self.rink._surf)
        self.estado = "cj_criar"

    def abrir_carreira_jogador(self, aviso: dict | None = None):
        """Painel da carreira de jogador (ou o ecrã para criar o jogador, se ainda não há nenhum)."""
        cj = self._abrir_cj()
        self._cancelar_mira()
        self.modo_jogador = False
        self.modo_carreira = False
        self.pausado = False
        self.jogo_ativo = False
        self.fim_jogo = False
        self.remate_pov = None
        if not cj.existe:
            self.abrir_criar_jogador()
            return
        self.ecra_cj = EcraCarreiraJogador(self.screen, cj, arena=self.rink._surf, aviso=aviso)
        self.estado = "cj"

    def iniciar_jogo_cj(self):
        """Joga o próximo jogo da carreira: o clube do jogador é a equipa azul e só se controla ele."""
        cj = self.carreira_jog
        jogo = cj.camp.proximo_jogo()
        if jogo is None or not cj.vida.pode_jogar()[0]:
            return
        a = cj.atleta
        eu = a["equipa_id"]
        em_casa = jogo["casa_id"] == eu
        adversario = jogo["fora_id"] if em_casa else jogo["casa_id"]
        self._jornada_carreira = Campeonato.nome_ronda_curto(jogo)
        self.iniciar_partida(eu, adversario, dificuldade="normal")
        self.modo_carreira = True          # o resultado conta: sem "reiniciar" nem trocar de equipa
        self.eliminatoria = jogo["competicao"] == EUROPA   # empate: prolongamento e penáltis
        if not em_casa:
            self.rink.definir_equipa_casa(adversario)
        self._preparar_jogador_cj(a)
        local = "EM CASA" if em_casa else "FORA"
        self._msg_texto = f"{Campeonato.nome_ronda_curto(jogo).upper()}  •  {local}  •  {a['nome']}"
        self._msg_timer = 2.5
        self._msg_equipa = "azul"

    def _preparar_jogador_cj(self, a):
        """
        Põe o jogador da carreira em campo, no lugar de quem joga na mesma posição, e prende o
        controlo nele. Fica com o nome, o número e os atributos do jogador criado.
        """
        alvo = next((j for j in self.equipa_azul if getattr(j, "papel", "") == a["posicao"]),
                    self.jogador_humano)
        antigo = self.jogador_humano
        if alvo is not antigo:
            # Troca de lugar com quem ia dar a saída de bola, e fica ele com a bola
            alvo.pos_x, antigo.pos_x = antigo.pos_x, alvo.pos_x
            alvo.pos_y, antigo.pos_y = antigo.pos_y, alvo.pos_y
            for j in (alvo, antigo):
                j.rect.center = (round(j.pos_x), round(j.pos_y))
            self._trocar_humano(alvo)
            antigo.tem_bola = False
            self.bola.definir_dono(alvo)
            alvo.tem_bola = True
            self.bola.seguir_jogador(alvo)
        alvo.nome = a["nome"]
        alvo.numero = a["numero"]
        # A vida conta: forma e moral somam (ou tiram) aos atributos (vida.py)
        at = atributos_jogador(a["geral"] + self.carreira_jog.vida.modificador(), a["posicao"])
        alvo.stat_velocidade = at["velocidade"]
        alvo.stat_remate = at["remate"]
        alvo.stat_passe = at["passe"]
        alvo.stat_defesa = at["defesa"]
        self._cj_jogador = alvo
        self.modo_jogador = True
        self.stats_jogador = {k: 0 for k in ("golos", "assistencias", "remates", "passes", "recuperacoes", "perdas")}
        self._cj_dono_ant = self.bola.dono
        self._cj_assist = None
        self._cj_t = 0.0
        self._cj_pedido_cd = 0.0
        self._cj_pedido_msg = 0.0

    def _cj_contar(self, chave: str, n: int = 1):
        if self.modo_jogador and chave in self.stats_jogador:
            self.stats_jogador[chave] += n

    def _seguir_jogador_cj(self, dt: float):
        """
        Estatísticas do jogador, vendo quem tem a bola em cada frame:
          eu -> colega      = passe certo (e o colega pode dar-me uma assistência)
          eu -> adversário  = bola perdida
          adversário -> eu  = bola recuperada (desarme ou interceção)
        """
        self._cj_t += dt
        self._cj_pedido_cd = max(0.0, self._cj_pedido_cd - dt)
        self._cj_pedido_msg = max(0.0, getattr(self, "_cj_pedido_msg", 0.0) - dt)
        dono = self.bola.dono
        if not isinstance(dono, Player) or dono is self._cj_dono_ant:
            return
        eu, ant = self._cj_jogador, self._cj_dono_ant
        self._cj_dono_ant = dono
        if ant is eu:
            if dono.equipa == eu.equipa:
                self._cj_contar("passes")
                self._cj_assist = (dono, self._cj_t)
            else:
                self._cj_contar("perdas")
        elif dono is eu and ant is not None and ant.equipa != eu.equipa:
            self._cj_contar("recuperacoes")

    def _cj_golo(self, equipa: str, marcador):
        """Golo: conta o golo do jogador, ou a assistência se o último passe dele foi para quem marcou."""
        eu = self._cj_jogador
        if equipa == "azul" and eu is not None:
            if marcador is eu:
                self._cj_contar("golos")
            elif self._cj_assist and self._cj_assist[0] is marcador and self._cj_t - self._cj_assist[1] < 10:
                self._cj_contar("assistencias")
        self._cj_assist = None
        self._cj_dono_ant = None           # a saída de bola depois do golo não conta como recuperação

    def _pedir_bola(self):
        """Carreira de jogador: pede a bola ao colega que a tem (ele passa logo)."""
        eu = self._cj_jogador or self.jogador_humano
        if self._cj_pedido_cd > 0 or eu.tem_bola:
            return
        for agente in self.agentes_azul:
            if agente.jogador.tem_bola:
                agente._passar(self.bola, eu)
                self._cj_pedido_cd = 1.0
                self._cj_pedido_msg = 1.0
                sx, sy = self.rink.camera.projetar(eu.pos_x, eu.pos_y)
                self.efeitos.texto_pop("BOLA!", sx, sy - 70, (120, 230, 255), 24)
                som.tocar("passe", 0.4)
                return

    def _nota_ao_vivo(self) -> float:
        return calcular_nota(self.stats_jogador, self.golos_azul, self.golos_vermelho)

    def _resumo_jogo_cj(self) -> dict:
        eu = self._cj_jogador
        return dict(self.stats_jogador, nome=eu.nome if eu else "", nota=self._nota_ao_vivo())

    def _registar_jogo_cj(self):
        """Fim de um jogo da carreira de jogador: grava o resultado e a atuação e volta ao painel."""
        resumo = self.carreira_jog.registar_jogo(
            self.golos_azul, self.golos_vermelho, dict(self.stats_jogador), penaltis=self.penaltis_resultado,
            marcadores_eu=[m["nome"] for m in self.marcadores if m["equipa"] == "azul"],
            marcadores_adv=[m["nome"] for m in self.marcadores if m["equipa"] == "vermelho"])
        self.abrir_carreira_jogador(aviso=resumo)

    def _draw_hud_jogador(self):
        """Cartão do jogador por baixo do marcador: nome, nota ao vivo e estatísticas do jogo."""
        eu = self._cj_jogador
        if eu is None:
            return
        from carreira_jogador_menu import cor_nota
        s = self.screen
        caixa = pygame.Rect(WIDTH - 384, 10, 324, 52)       # entre o marcador e o botão de pausa
        painel_hud = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(painel_hud, (8, 12, 26, 215), painel_hud.get_rect(), border_radius=10)
        pygame.draw.rect(painel_hud, (*self.kit_casa["principal"], 255), painel_hud.get_rect(), 2, border_radius=10)
        s.blit(painel_hud, caixa)
        nota = self._nota_ao_vivo()
        centro = (caixa.left + 30, caixa.centery)
        pygame.draw.circle(s, cor_nota(nota), centro, 21)
        txt = self.font_num.render(f"{nota:.1f}".replace(".", ","), True, (15, 20, 35))
        s.blit(txt, txt.get_rect(center=centro))
        f = self.font_num
        nome = f.render(f"{eu.numero}  {eu.nome.upper()}", True, (255, 255, 255))
        s.blit(nome, (caixa.left + 60, caixa.top + 9))
        st = self.stats_jogador
        if getattr(self, "_cj_pedido_msg", 0) > 0:
            linha, cor = "A pedir a bola...", (120, 230, 255)
        else:
            linha = (f"G {st['golos']}   A {st['assistencias']}   REM {st['remates']}   "
                     f"PAS {st['passes']}   REC {st['recuperacoes']}")
            cor = (190, 205, 235)
        s.blit(f.render(linha, True, cor), (caixa.left + 60, caixa.top + 29))

    def ir_para_menu_principal(self, casa_id: str = None, fora_id: str = None):
        self._online_fechar_rede()
        self._dois_reiniciar()
        self._cancelar_mira()
        self.modo_teste = False
        self.remate_pov = None
        self.modo_carreira = False
        self.modo_jogador = False
        self.pausado = False
        self.jogo_ativo = False
        self.fim_jogo = False
        if casa_id:
            self.equipa_casa_id = casa_id
        if fora_id:
            self.equipa_fora_id = fora_id
        self.estado = "menu_principal"
        self.menu_principal = MenuPrincipal(self.screen, self.equipa_casa_id, self.equipa_fora_id,
                                            arena=self.rink._surf)
        self.menu_principal.lista.botoes.append(BotaoConta(self.conta))   # botão da conta (canto)
        self.menu_principal.lista.botoes.append(BotaoConquistas(self.conquistas))   # por baixo da engrenagem
        self.menu_principal.lista.botoes.append(BotaoGolos())                       # por baixo da taça

    def _atualizar_equipamentos(self):
        """Recalcula os equipamentos das duas equipas e aplica-os aos jogadores."""
        self.kit_casa, self.kit_fora = definir_equipamentos(self.equipa_casa_id, self.equipa_fora_id)
        for j in self.equipa_azul:
            j.aplicar_equipamento(self.kit_casa)
        for j in self.equipa_vermelha:
            j.aplicar_equipamento(self.kit_fora)
        self.gr_azul.kit     = self.kit_casa
        self.gr_vermelho.kit = self.kit_fora

    def mudar_equipa_casa(self, equipa_id: str):
        if equipa_id == self.equipa_fora_id:
            return  # as duas equipas não podem ser iguais
        self.equipa_casa_id = equipa_id
        self.rink.definir_equipa_casa(equipa_id)
        for j, (nome, _p, num) in zip(self.equipa_azul, obter_plantel(equipa_id)["jogadores"]):
            j.equipa_id, j.nome, j.numero = equipa_id, nome, num
        self.gr_azul.nome = obter_plantel(equipa_id)["guarda_redes"]
        for a in self.agentes_azul:
            a.definir_forca(FORCA_EQUIPAS.get(equipa_id, 79))
        self._atualizar_equipamentos()
        info = obter_info_equipa(equipa_id)
        self._msg_texto = f"Equipa da Casa: {info['nome']}"
        self._msg_timer = 2.0

    def mudar_equipa_fora(self, equipa_id: str):
        if equipa_id == self.equipa_casa_id:
            return  # as duas equipas não podem ser iguais
        self.equipa_fora_id = equipa_id
        for j, (nome, _p, num) in zip(self.equipa_vermelha, obter_plantel(equipa_id)["jogadores"]):
            j.equipa_id, j.nome, j.numero = equipa_id, nome, num
        self.gr_vermelho.nome = obter_plantel(equipa_id)["guarda_redes"]
        for a in self.agentes_vermelhos:
            a.definir_forca(FORCA_EQUIPAS.get(equipa_id, 79))
        self._atualizar_equipamentos()
        info = obter_info_equipa(equipa_id)
        self._msg_texto = f"Equipa Visitante: {info['nome']}"
        self._msg_timer = 2.0

    def alternar_equipa_casa(self):
        idx = EQUIPAS_LISTA.index(self.equipa_casa_id) if self.equipa_casa_id in EQUIPAS_LISTA else 0
        prox_idx = (idx + 1) % len(EQUIPAS_LISTA)
        if EQUIPAS_LISTA[prox_idx] == self.equipa_fora_id:
            prox_idx = (prox_idx + 1) % len(EQUIPAS_LISTA)
        self.mudar_equipa_casa(EQUIPAS_LISTA[prox_idx])

    def alternar_equipa_fora(self):
        idx = EQUIPAS_LISTA.index(self.equipa_fora_id) if self.equipa_fora_id in EQUIPAS_LISTA else 0
        prox_idx = (idx + 1) % len(EQUIPAS_LISTA)
        if EQUIPAS_LISTA[prox_idx] == self.equipa_casa_id:
            prox_idx = (prox_idx + 1) % len(EQUIPAS_LISTA)
        self.mudar_equipa_fora(EQUIPAS_LISTA[prox_idx])

    # ------------------------------------------------------------------ #
    # Golos e Fim de Parte                                                #
    # ------------------------------------------------------------------ #

    def _golo(self, equipa: str):
        self._t_golo = time.perf_counter()     # o público festeja durante uns segundos
        info_casa = obter_info_equipa(self.equipa_casa_id)
        info_fora = obter_info_equipa(self.equipa_fora_id)
        # Marcador: o último jogador da equipa que marcou a tocar na bola
        marcador = self.bola.ultimo_por_equipa.get(equipa)
        nome = marcador.nome if marcador is not None else None
        self._est_golo(equipa, marcador)       # golo do jogador e no mapa dos remates (estatisticas.py)
        recarga = getattr(self.bola, "recarga_timer", 0) > 0      # golo na recarga (goalkeeper.py)
        self.bola.recarga_timer = 0
        self.golos_recarga = getattr(self, "golos_recarga", 0) + (1 if recarga else 0)
        if self.modo_jogador:
            self._cj_golo(equipa, marcador)
        self._cq_golo(equipa, marcador)        # conquistas (primeiro golo, hat-trick, roleta, stickada...)
        self._cq_golo_pov = False
        decorrido = (self.parte - 1) * DURACAO_PARTE + (DURACAO_PARTE - max(0.0, self.tempo_restante))
        self.marcadores.append({"equipa": equipa, "nome": nome, "minuto": int(decorrido // 60) + 1})
        if equipa == "azul":
            self.golos_azul += 1
            self._msg_texto = f"GOLO!  {info_casa['nome'].upper()}"
        else:
            self.golos_vermelho += 1
            self._msg_texto = f"GOLO!  {info_fora['nome'].upper()}"
        if nome:
            self._msg_texto += f"  •  {nome}"
        if recarga:
            self._msg_texto += "  •  NA RECARGA"
        self._com_dizer("golo_recarga" if recarga else "golo", marcador, equipa, forcar=True)
        self._msg_timer = 2.5
        self._msg_equipa = equipa
        som.tocar("golo")
        som.cantico_golo(self.equipa_casa_id if equipa == "azul" else self.equipa_fora_id)
        if self.online == "anfitriao":
            self._rede_x.append(["golo", equipa, nome])      # o convidado também faz a festa
        self._bola_parada = None
        self._rep_marcar_golo()                # o lance fica guardado para a repetição
        self._faltas_golo(equipa)              # quem sofreu o golo recupera o jogador do cartão azul
        # Recomeça com a bola a equipa que sofreu o golo
        saida = "vermelho" if equipa == "azul" else "azul"
        if self.efeitos.ativo:
            # Festa e só depois se repõe
            self._festa_golo(equipa, nome)
            self._reposicao_pendente = (saida, 2.0)
        elif self._rep_lance is not None:
            self._reposicao_pendente = (saida, 0.9)   # vê-se a bola entrar e depois a repetição
        else:
            self._repor_posicoes(saida=saida)

    def _festa_golo(self, equipa: str, nome):
        """Festa: câmara lenta, ecrã a tremer, confetes e "GOLO!" gigante (estilo arcade)."""
        if not self.efeitos.ativo:
            return
        kit = self.kit_casa if equipa == "azul" else self.kit_fora
        info = obter_info_equipa(self.equipa_casa_id if equipa == "azul" else self.equipa_fora_id)
        gx = self.rink.linha_golo_esq_x if equipa == "azul" else self.rink.linha_golo_dir_x
        sx, sy = self.rink.camera.projetar(gx, self.rink.rect.centery)
        self.efeitos.golo(info["nome"], nome, kit["principal"])
        self.efeitos.confetis(sx, sy, [kit["principal"], kit.get("secundaria", (255, 255, 255)),
                                       (255, 220, 60), (255, 255, 255)], 90)
        self.efeitos.tremer(11, 0.5)
        self.efeitos.flash(0.9)
        self.efeitos.camara_lenta(1.5, 0.25)

    def _repor_posicoes(self, saida: str = "azul"):
        """Volta a pôr todos nas posições iniciais. 'saida' = equipa que fica com a bola."""
        self._cancelar_mira()
        if self.modo_teste:
            self._teste_novo_remate()
            return
        cx = RINK_X + RINK_W // 2
        cy = RINK_Y + RINK_H // 2
        self.bola.repor((cx, cy))

        posicoes_azul = [(cx + dx, cy + dy) for dx, dy, _ in FORMACAO]
        posicoes_verm = [(cx - dx, cy + dy) for dx, dy, _ in FORMACAO]
        for j, pos in zip(list(self.equipa_azul), posicoes_azul):
            j.pos_x, j.pos_y = float(pos[0]), float(pos[1])
            j.vel_x = j.vel_y = 0.0
            j.set_target(0.0, 0.0)
            j.rect.center = pos
            j.tem_bola = False

        for j, pos in zip(list(self.equipa_vermelha), posicoes_verm):
            j.pos_x, j.pos_y = float(pos[0]), float(pos[1])
            j.vel_x = j.vel_y = 0.0
            j.set_target(0.0, 0.0)
            j.rect.center = pos
            j.tem_bola = False

        # Dá a bola à equipa que faz a saída (humano, ou o primeiro avançado vermelho)
        if saida == "azul":
            dono = self.jogador_humano
        else:
            dono = list(self.equipa_vermelha)[0]
        self.bola.definir_dono(dono)
        dono.tem_bola = True
        self.bola.seguir_jogador(dono)
        self._dono_anterior = dono          # a saída de bola não conta como "roubo"
        for j in self.todos_jogadores:
            j._bloqueio_desarme = 0.0
            j._estado_action = None
        dono._cooldown_desarme = 1.0

        # Repor guarda-redes (no centro da baliza, de pé)
        self.gr_azul.repor()
        self.gr_vermelho.repor()
        self._saida_pendente = True             # o jogo fica parado até se jogar a bola de saída

    def _preparar_saida(self):
        """
        Bola de saída: o jogo (e o relógio) fica parado até quem tem a bola no meio-campo a jogar,
        com um passe ou uma stickada. Funciona como um livre (faltas.py). A IA joga-a ao fim de
        um instante. É preparada no primeiro frame do jogo, depois de cada modo escolher quem controlas.
        """
        self._saida_pendente = False
        dono = self.bola.dono
        if self.online or self.modo_teste or dono is None or self._bola_parada is not None:
            return
        self._bola_parada = {"tipo": "livre", "saida": True, "marcador": dono, "t": 0.0,
                             "pos": (dono.pos_x, dono.pos_y), "defesa": "vermelho" if dono.equipa == "azul" else "azul",
                             "espera": random.uniform(1.4, 2.0)}
        # Fica virado para o colega mais perto (o anel amarelo mostra logo a quem vai o passe)
        colegas = [c for c in (self.equipa_azul if dono.equipa == "azul" else self.equipa_vermelha) if c is not dono]
        if colegas:
            c = min(colegas, key=lambda c: math.hypot(c.pos_x - dono.pos_x, c.pos_y - dono.pos_y))
            v = pygame.math.Vector2(c.pos_x - dono.pos_x, c.pos_y - dono.pos_y)
            if v.length_squared() > 0:
                dono.vetor_direcao = v.normalize()
                dono._olhar_para(dono.vetor_direcao)
        if dono.equipa == "vermelho" and self._msg_timer <= 0:
            self._msg_texto, self._msg_timer, self._msg_equipa = "BOLA DE SAÍDA", 1.6, "vermelho"

    def _fim_de_parte(self):
        self._bola_parada = None
        if self.parte == 1:
            self.parte = 2
            self.tempo_restante = float(DURACAO_PARTE)
            self._msg_texto = "Intervalo  —  2.ª Parte"
            self._msg_timer = 3.0
            som.tocar("apito_longo")
            self._subs_intervalo()             # todos descansam e cada equipa troca os mais cansados
            self._repor_posicoes(saida="vermelho")
            self._intervalo_abrir()            # ecrã do intervalo com o resumo (intervalo.py)
        elif not self._desempate_fim_de_parte():   # jogo a eliminar empatado: prolongamento / penáltis
            self._terminar_jogo()

    def _terminar_jogo(self):
        """Apito final e ecrã do fim do jogo."""
        self._cancelar_mira()
        self.jogo_ativo = False
        self.fim_jogo   = True
        som.tocar("apito_final")
        self._cq_fim_jogo()                    # conquistas do fim do jogo (vitória, goleada, ...)
        self._auto_mudanca = None
        if (self.dificuldade == "auto" and not self.modo_carreira and not self.modo_jogador and not self.online
                and not self.dois_jogadores and not self.modo_teste):
            # Dificuldade AUTO: o nível muda conforme o resultado (dificuldade_auto.py)
            self._auto_mudanca = dificuldade_auto.registar_jogo(self.golos_azul - self.golos_vermelho)
            self._gravar_definicoes()
        self.ecra_fim   = EcraFimJogo(self.screen, modo_carreira=self.modo_carreira,
                                      jornada=self._jornada_carreira,
                                      jogador=self._resumo_jogo_cj() if self.modo_jogador else None,
                                      online=self.online)

    # ================================================================== #
    # Desenho Principal                                                    #
    # ================================================================== #

    def draw(self):
        if self.estado == "menu_principal":
            self.menu_principal.draw()
            self._atualizacao_desenhar()           # versão nova (atualizacoes.py)
            self._desenhar_convite()
            self._online_desenhar_convite_menu()   # desafio de um amigo
        elif self.estado == "menu_selecao":
            self.menu.draw()
        elif self.estado == "online":
            self.ecra_online.draw()
        elif self.estado == "conta":
            self.ecra_conta.draw()
        elif self.estado == "conquistas":
            self.ecra_conquistas.draw()
        elif self.estado in ("golos", "golo_ver"):
            self._golos_draw()
        elif self.estado in ("sonho", "sonho_ligas"):
            self._sonho_draw()
        elif self.estado == "carreira_escolha":
            self.ecra_carreira.draw()
        elif self.estado == "teste_escolha":
            self.ecra_teste.draw()
        elif self.estado == "carreira":
            self.ecra_campeonato.draw()
        elif self.estado == "cj_criar":
            self.ecra_cj_criar.draw()
        elif self.estado == "cj":
            self.ecra_cj.draw()
        elif self.estado == "controlos":
            if self._origem_controlos == "pausa":
                self._draw_cena()
                self.ecra_controlos.draw(por_cima_do_jogo=True)
            else:
                self.ecra_controlos.draw()
        elif self.remate_pov is not None:
            self.remate_pov.draw()
        else:
            self._draw_cena()
            self._intervalo_desenhar()             # ecrã do intervalo, por cima de tudo (intervalo.py)
            self._entrada_desenhar(self.screen)    # faixa da entrada das equipas (entrada.py)
            self._emotes_desenhar(self.screen)     # balões dos emotes no online (emotes.py)
            self._online_desenhar_espera(self.screen)   # «a ligação caiu» / «à espera do adversário»
            if self.pausado:
                self.menu_pausa.draw(self)
            elif self.fim_jogo:
                self.ecra_fim.draw(self)
                if self.online:
                    self._desenhar_ranking_online(self.screen)   # pontos ganhos ou perdidos
        self._cq_desenhar(self.screen)         # «conquista desbloqueada», por cima de tudo
        self._transicao()
        pygame.display.flip()

    # Duração da transição entre ecrãs (segundos)
    _DURACAO_TRANSICAO = 0.28

    def _chave_ecra(self):
        """Identifica o ecrã que está à vista; quando muda, faz-se uma transição."""
        ecras = {"menu_principal": "menu_principal", "menu_selecao": "menu", "carreira_escolha": "ecra_carreira",
                 "carreira": "ecra_campeonato", "cj_criar": "ecra_cj_criar", "cj": "ecra_cj",
                 "controlos": "ecra_controlos", "online": "ecra_online", "teste_escolha": "ecra_teste",
                 "conta": "ecra_conta", "sonho": "ecra_sonho", "sonho_ligas": "ecra_sonho_ligas",
                 "golos": "ecra_golos"}
        obj = getattr(self, ecras.get(self.estado, ""), None)
        return (self.estado, id(obj), self.pausado, self.fim_jogo, self.remate_pov is not None)

    def _transicao(self):
        """
        Transição suave entre ecrãs: a imagem do ecrã anterior desaparece aos poucos por cima
        do novo (fade de 0,28 s). Guarda-se uma cópia de cada frame para isso.
        """
        if self._DURACAO_TRANSICAO <= 0:          # transições desligadas (capturas de ecrã automáticas)
            return
        agora = pygame.time.get_ticks() / 1000
        chave = self._chave_ecra()
        anterior = getattr(self, "_frame_anterior", None)
        if chave != getattr(self, "_chave_anterior", None) and anterior is not None:
            self._fade = (anterior.copy(), agora)
        self._chave_anterior = chave
        fade = getattr(self, "_fade", None)
        if fade is not None:
            k = (agora - fade[1]) / (fade[2] if len(fade) > 2 else self._DURACAO_TRANSICAO)
            if k >= 1:
                self._fade = None
            else:
                img = fade[0]
                img.set_alpha(int(255 * (1 - k) ** 2))
                self.screen.blit(img, (0, 0))
        if getattr(self, "_frame_anterior", None) is None or self._frame_anterior.get_size() != self.screen.get_size():
            self._frame_anterior = self.screen.copy()
        else:
            self._frame_anterior.blit(self.screen, (0, 0))

    def _draw_cena(self):
        """Desenha o ringue, os jogadores e o HUD (sem os menus por cima)."""
        if self._repeticao is not None:
            self._rep_desenhar()               # repetição do golo (repeticao.py)
            return
        self.screen.fill(COR_FUNDO)

        # 1. Ringue e Balizas traseiras (e o público, que se mexe)
        self.rink.draw(self.screen)
        self.rink.draw_publico(self.screen, self._excitacao_publico())

        cam = self.rink.camera

        # 2. Raspas dos patins (ficam no chão, por baixo dos jogadores)
        for j in self.todos_jogadores:
            j.draw_rastos(self.screen, cam)

        # 3. Jogadores, guarda-redes, bola e balizas, por ordem de profundidade:
        #    quem está mais ao fundo do campo é desenhado primeiro (fica por trás).
        r = self.rink
        atores = sorted(list(self.todos_jogadores) + list(self.grupo_gr), key=lambda s: s.pos_y)

        b = self.bola
        bola_na_rede = (r.baliza_topo_y <= b.pos_y <= r.baliza_base_y and
                        (b.pos_x < r.linha_golo_esq_x or b.pos_x > r.linha_golo_dir_x))

        # A bola também entra na ordem de profundidade: se passar atrás de um jogador ou do
        # guarda-redes, fica tapada por ele (antes era sempre desenhada por cima de todos).
        # A bola no stick conta um pouco mais à frente, para ficar à frente de quem a conduz.
        def profundidade(s):
            if s is b:
                return b.pos_y + (8 if b.dono is not None else 0)
            return s.pos_y

        itens = list(atores) + ([] if bola_na_rede else [b])
        itens.sort(key=profundidade)
        # Atrás das balizas = os pés estão mais ao fundo do que o poste de cima
        atras  = [a for a in itens if profundidade(a) < r.baliza_topo_y]
        frente = [a for a in itens if profundidade(a) >= r.baliza_topo_y]

        def desenhar(a):
            if a is b:
                self._desenhar_bola(cam)
            else:
                self._desenhar_ator(a, cam)

        for a in atras:
            desenhar(a)
        if bola_na_rede:
            self._desenhar_bola(cam)

        # 4. Travessas, postes da frente e rede lateral das balizas
        self.rink.draw_frente(self.screen)

        for a in frente:
            desenhar(a)

        # 5. Indicadores por cima dos jogadores (usam o retângulo no ecrã)
        for a in atores:
            guardado = a.rect
            a.rect = getattr(a, "rect_ecra", a.rect)
            if a in self.grupo_gr:
                a.draw_extra(self.screen, self.font_num)
            else:
                a.draw_extra(self.screen, self.font_num, self.show_debug)
            a.rect = guardado

        # Passe com clique: anel nos pés do colega que está por baixo do rato
        if self.tipo_passe == "clique" and not self.online:
            alvo = self._colega_sob_rato()
            if alvo is not None:
                cam = self.rink.camera
                sx, sy = cam.projetar(alvo.pos_x, alvo.pos_y)
                k = cam.escala(alvo.pos_y)
                anel = pygame.Rect(0, 0, round(54 * k), round(20 * k))
                anel.center = (round(sx), round(sy))
                pygame.draw.ellipse(self.screen, (255, 220, 60), anel, 3)

        # Estilo arcade: partículas por cima do campo e o ecrã a tremer (o marcador não treme)
        if self.efeitos.ativo:
            self.efeitos.desenhar_mundo(self.screen)
            dx, dy = self.efeitos.deslocamento()
            if dx or dy:
                copia = self.screen.copy()
                self.screen.fill(COR_FUNDO)
                self.screen.blit(copia, (dx, dy))

        # Vinheta suave nas bordas, como numa transmissão de televisão
        self.screen.blit(vinheta(WIDTH, HEIGHT, FORCA_VINHETA), (0, 0))

        # 6. Mira e marcador superior
        self._draw_mira()
        self.hud.draw_top_bar(self.screen, self)
        self._desenhar_suspensos(self.screen)
        self._daltonico_desenhar(self.screen)        # símbolos nos pés (daltonico.py)
        self._desenhar_energia(self.screen)
        if self.online != "convidado":
            self._desenhar_carga_passe(self.screen)   # barrinha do passe forte (passe_forte.py)
        self._livre_desenhar(self.screen)            # contador do treino livre (treino_livre.py)
        self._com_desenhar(self.screen)              # faixa do comentador (comentador.py)
        self._desenhar_desempate(self.screen)
        self._desenhar_fintas(self.screen)
        self._desenhar_dois(self.screen)
        self._desenhar_tutorial(self.screen)
        self.hud.draw_foul_banner(self.screen, self)

        # 7. Painel Inferior (Mini-mapa, Cartão de Jogador e Controlos)
        self.hud.draw_bottom_panel(self.screen, self)
        if self.modo_jogador:
            self._draw_hud_jogador()

        # 8. Mensagens (golo, intervalo, ...)
        golo_arcade = self.efeitos.ativo and self._msg_texto.startswith("GOLO")
        if self._msg_timer > 0 and not self.fim_jogo and not golo_arcade:
            self._draw_mensagem(self._msg_texto)
        self.efeitos.desenhar_ui(self.screen)
        if self.show_debug:
            self._draw_debug()

    # Distância (no mundo) entre o centro do jogador e os patins: a câmara põe os patins no chão
    _PES = 22

    def _desenhar_ator(self, a, cam):
        """Desenha um jogador/guarda-redes no ecrã: posição e tamanho dados pela câmara."""
        k = cam.escala(a.pos_y)
        img = a.image
        w, h = img.get_size()
        if abs(k - 1.0) > 0.01:
            img = pygame.transform.smoothscale(img, (max(1, round(w * k)), max(1, round(h * k))))
        sx, sy = cam.projetar(a.pos_x, a.pos_y)
        rect = img.get_rect()
        rect.centerx = round(sx)
        # Os patins (centro da imagem + _PES) ficam no ponto do chão projetado
        rect.top = round(sy - (h / 2 + self._PES) * k)
        self._desenhar_reflexo(img, rect, round((h / 2 + self._PES) * k))
        if self.efeitos.ativo:
            # Contorno grosso, como num desenho animado
            self.screen.blit(contornar(img, 2), rect.move(-2, -2))
        else:
            self.screen.blit(img, rect)
        # Para os indicadores (triângulo, "GR") usamos só a parte visível do sprite
        a.rect_ecra = img.get_bounding_rect().move(rect.topleft)

    def _excitacao_publico(self) -> float:
        """
        Quanto o público está entusiasmado (0 a 1): muito depois de um golo (vai acalmando em
        DURACAO_FESTA segundos) e um pouco quando a bola está perto de uma das balizas.
        """
        festa = max(0.0, 1.0 - (time.perf_counter() - getattr(self, "_t_golo", -99.0)) / DURACAO_FESTA)
        r = self.rink
        perto = min(abs(self.bola.pos_x - r.linha_golo_esq_x), abs(self.bola.pos_x - r.linha_golo_dir_x))
        ataque = 0.35 * max(0.0, 1.0 - perto / 260)
        return max(festa, ataque)

    def _desenhar_reflexo(self, img, rect, pes: int, forca: float = 1.0):
        """
        Reflexo no piso envernizado: a parte do desenho acima dos patins, virada ao contrário,
        achatada e cada vez mais transparente. Só aparece dentro do ringue (não passa as tabelas).
        """
        w = img.get_width()
        pes = max(1, min(pes, img.get_height()))
        alt = max(1, round(pes * ALTURA_REFLEXO))
        corpo = pygame.transform.smoothscale(img.subsurface((0, 0, w, pes)), (w, alt))
        reflexo = pygame.transform.flip(corpo, False, True)
        reflexo.blit(_mascara_reflexo(w, alt, forca), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        recorte = self.screen.get_clip()
        self.screen.set_clip(pygame.Rect(0, CAM_TOPO, WIDTH, CAM_BASE - CAM_TOPO))
        self.screen.blit(reflexo, (rect.x, rect.y + pes - 2))
        self.screen.set_clip(recorte)

    def _desenhar_bola(self, cam):
        b = self.bola
        k = cam.fator(b.pos_y) * 1.1      # a bola cresce menos do que os jogadores
        img = b.image
        if abs(k - 1.0) > 0.01:
            img = pygame.transform.smoothscale(
                img, (max(1, round(img.get_width() * k)), max(1, round(img.get_height() * k))))
        sx, sy = cam.projetar(b.pos_x, b.pos_y)
        # Sombra suave no chão, um pouco abaixo e à direita (a luz vem de cima, à esquerda)
        sombra = sombra_suave(max(4, round(20 * k)), max(2, round(8 * k)), 120)
        self.screen.blit(sombra, sombra.get_rect(center=(round(sx + 2 * k), round(sy + 5 * k))))
        rb = img.get_rect(center=(round(sx), round(sy)))
        self._desenhar_reflexo(img, rb, rb.h, forca=0.8)
        self.efeitos.bola(sx, sy, b.vel.length(), b.dono is None)
        if self.efeitos.ativo:
            self.efeitos.desenhar_rasto(self.screen)
            img = contornar(img, 1)
        self.screen.blit(img, img.get_rect(center=(round(sx), round(sy))))

    def _draw_mensagem(self, texto: str):
        """Faixa horizontal a meio do ringue; nos golos usa as cores da equipa que marcou."""
        cy = RINK_Y + RINK_H // 2
        altura = 96
        cor = (20, 40, 90)
        if texto.startswith("GOLO"):
            kit = self.kit_casa if getattr(self, "_msg_equipa", "azul") == "azul" else self.kit_fora
            cor = kit["principal"]

        # Entra a deslizar e desvanece no fim
        alpha = int(225 * min(1.0, self._msg_timer / 0.4))
        faixa = pygame.Surface((WIDTH, altura), pygame.SRCALPHA)
        for y in range(altura):
            t = abs(y - altura / 2) / (altura / 2)
            c = misturar(cor, (5, 8, 18), 0.25 + 0.5 * t)
            pygame.draw.line(faixa, (*c, alpha), (0, y), (WIDTH, y))
        pygame.draw.line(faixa, (*COR_DESTAQUE, alpha), (0, 0), (WIDTH, 0), 3)
        pygame.draw.line(faixa, (*COR_DESTAQUE, alpha), (0, altura - 3), (WIDTH, altura - 3), 3)
        self.screen.blit(faixa, (0, cy - altura // 2))

        cor_txt = cor_texto_sobre(misturar(cor, (5, 8, 18), 0.25))
        for c, off in [((0, 0, 0), 3), (cor_txt, 0)]:
            t = self.font_big.render(texto, True, c)
            self.screen.blit(t, (WIDTH // 2 - t.get_width() // 2 + off,
                                 cy - t.get_height() // 2 + off))

    def _draw_debug(self):
        fps = self.font_num.render(f"FPS: {self.clock.get_fps():.0f}", True, (255, 255, 100))
        self.screen.blit(fps, (WIDTH - 120, HUD_H + 8))
        dono = self.bola.dono.nome if self.bola.dono else "livre"
        db = self.font_num.render(f"Bola: {dono}", True, (200, 255, 200))
        self.screen.blit(db, (WIDTH - 120, HUD_H + 24))

    def _draw_mira(self):
        """Desenha a linha de mira e barra de força estilo 8 Ball Pool."""
        if not (self._mira_ativa or self._online_mira) or not self.jogador_humano.tem_bola:
            return

        screen = self.screen
        cam = self.rink.camera
        bx = self.jogador_humano.pos_x
        by = self.jogador_humano.pos_y
        direc = self._mira_direcao

        # ── 1. Linha tracejada de trajetória ──────────────────────────────
        comprimento_linha = 220
        num_tracos = 14
        taco = comprimento_linha / (num_tracos * 2)
        surf_linha = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        for i in range(num_tracos):
            t_ini = (i * 2)       * taco
            t_fim = (i * 2 + 1.2) * taco
            px_ini = bx + direc.x * t_ini
            py_ini = by + direc.y * t_ini
            px_fim = bx + direc.x * t_fim
            py_fim = by + direc.y * t_fim
            # Cor varia com a força: verde (fraco) → amarelo → vermelho (forte)
            f = self._mira_forca
            r = int(255 * min(f * 2, 1.0))
            g = int(255 * min((1 - f) * 2, 1.0))
            cor_linha = (r, g, 30, 210)
            pygame.draw.line(surf_linha, cor_linha,
                             cam.projetar(px_ini, py_ini),
                             cam.projetar(px_fim, py_fim), 3)

        screen.blit(surf_linha, (0, 0))

        # ── 2. Círculo de mira no fim da linha ────────────────────────────
        alvo = cam.projetar(bx + direc.x * comprimento_linha, by + direc.y * comprimento_linha)
        pygame.draw.circle(screen, (255, 255, 100, 180), (round(alvo[0]), round(alvo[1])), 8, 2)

        # ── 3. Barra de Força (estilo 8 Ball Pool) ────────────────────────
        ex, ey = cam.projetar(bx, by)
        bar_x  = round(ex) - 60
        bar_y  = round(ey) + 14
        bar_w  = 120
        bar_h  = 14

        # Fundo da barra
        pygame.draw.rect(screen, (20, 20, 20), (bar_x - 2, bar_y - 2, bar_w + 4, bar_h + 4), border_radius=8)
        pygame.draw.rect(screen, (50, 50, 60), (bar_x, bar_y, bar_w, bar_h), border_radius=6)

        # Preenchimento da barra com gradiente de cor
        fill_w = int(bar_w * self._mira_forca)
        if fill_w > 0:
            f = self._mira_forca
            r = int(255 * min(f * 2, 1.0))
            g = int(255 * min((1 - f) * 2, 1.0))
            pygame.draw.rect(screen, (r, g, 20), (bar_x, bar_y, fill_w, bar_h), border_radius=6)

        # Borda da barra
        pygame.draw.rect(screen, (200, 200, 200), (bar_x, bar_y, bar_w, bar_h), 1, border_radius=6)

        # Texto "FORÇA"
        f_txt = fontes.SysFont("Arial", 11, bold=True)
        pct = int(self._mira_forca * 100)
        t = f_txt.render(f"FORÇA  {pct}%", True, (255, 255, 255))
        screen.blit(t, (bar_x + bar_w // 2 - t.get_width() // 2, bar_y - 18))

        # ── 4. Instrução ──────────────────────────────────────────────────
        fi = fontes.SysFont("Arial", 13, bold=True)
        instrucao = ("Aponta com o rato  •  larga o [X] ou clica para rematar  •  [ESC] cancela"
                     if self._online_mira else "[X] ou Clique para rematar  •  [ESC] para cancelar")
        ti = fi.render(instrucao, True, (220, 220, 100))
        screen.blit(ti, (WIDTH // 2 - ti.get_width() // 2, HEIGHT - 30))
