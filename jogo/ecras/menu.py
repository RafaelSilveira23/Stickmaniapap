# -*- coding: utf-8 -*-
"""menu.py - Ecrãs de menu do StickMania PAP.

  • MenuPrincipal   - ecrã inicial (Jogo rápido, Modo carreira, Controlos, Sair)
  • EcraEscolhaTeste - escolher o treino do modo teste (sozinho, com um colega, contra um adversário)
  • EcraControlos   - lista de teclas
  • TeamSelectMenu  - seleção das equipas, do equipamento e da dificuldade
  • MenuPausa       - pausa durante a partida
  • EcraFimJogo     - resultado final

Cada ecrã tem handle_event(event) -> ação (str) ou None, update(dt) e draw().
Quem decide o que fazer com a ação é a classe Game (game.py).
"""
import math
import random
import pygame
import fontes
from settings import WIDTH, HEIGHT, VERSAO_JOGO
import comando
import teclado
from team import EQUIPAS_LISTA, COMPETICOES, competicao_da_equipa, obter_info_equipa, carregar_logo_equipa
from ai import DIFICULDADES
from cores import (definir_equipamentos, cor_linhas_campo, cor_visivel_em_escuro,
                   cor_texto_sobre, misturar, clarear, escurecer)
from componentes import (fonte, texto, painel, fundo_menu, Botao, ListaBotoes, painel_vidro, fundo_desfocado, sprite_equipamento, amostra_cor, faixa_equipa, escurecer_ecra, gradiente_vertical, COR_DESTAQUE, COR_TEXTO, COR_TEXTO_SUAVE)
from graficos import (gradiente_radial, luz, cone_luz, sombra_suave, brilho_retangulo, vinheta,
                      icone, emblema_sticks, titulo_estilizado)


# ====================================================================== #
# Estatísticas da partida                                                #
# ====================================================================== #

def desenhar_estatisticas(s, game, centro_x: int, y: int, largura: int, passo: int = 26, sem=()):
    """
    Estatísticas da partida (remates, defesas, posse e faltas), usadas na pausa e no fim do jogo.
    Cada linha tem o valor da casa à esquerda, o nome ao centro e o valor do visitante à direita,
    e por baixo uma barra dividida nas cores das duas equipas, proporcional aos valores.
    """
    cor_c = cor_visivel_em_escuro(game.kit_casa["principal"], 120)
    cor_f = cor_visivel_em_escuro(game.kit_fora["principal"], 120)
    x0 = centro_x - largura // 2
    linhas = [l for l in game.estatisticas_jogo() if l[0] not in sem]     # sem = linhas a esconder
    for k, (nome, va, vv, ta, tv) in enumerate(linhas):
        yy = y + k * passo
        texto(s, ta, 15, COR_TEXTO if va >= vv else COR_TEXTO_SUAVE, (x0, yy), ancora="midleft")
        texto(s, nome.upper(), 10, COR_TEXTO_SUAVE, (centro_x, yy))
        texto(s, tv, 15, COR_TEXTO if vv >= va else COR_TEXTO_SUAVE, (x0 + largura, yy), ancora="midright")
        barra = pygame.Rect(x0, yy + 9, largura, 4)
        total = va + vv
        meio = round(largura * (va / total if total else 0.5))
        pygame.draw.rect(s, (22, 32, 60), barra, border_radius=2)
        if total:
            if meio > 1:
                pygame.draw.rect(s, cor_c, (barra.left, barra.top, meio - 1, 4), border_radius=2)
            if largura - meio > 1:
                pygame.draw.rect(s, cor_f, (barra.left + meio + 1, barra.top, largura - meio - 1, 4),
                                 border_radius=2)


# ====================================================================== #
# Menu Principal                                                         #
# ====================================================================== #

class BotaoMenu:
    """
    Botão grande do menu principal: ícone num círculo, título e uma linha de descrição.
    Quando tem o foco acende-se na sua cor (com um halo) e desliza um pouco para a direita.
    Tem a mesma "interface" do Botao (rect, acao, por_cima, draw) para funcionar na ListaBotoes.
    """

    def __init__(self, rect, titulo: str, descricao: str, acao: str, cor, nome_icone: str,
                 seta: bool = True, tamanho: int = 22):
        self.rect = pygame.Rect(rect)
        self.seta = seta              # seta "▶" à direita quando tem o foco
        self.tamanho = tamanho        # tamanho do título quando não há descrição
        self.titulo = titulo
        self.descricao = descricao
        self.acao = acao
        self.cor = cor
        self.nome_icone = nome_icone
        self.k = 0.0          # 0 = normal, 1 = com foco (vai mudando aos poucos: transição suave)

    def por_cima(self, pos) -> bool:
        return self.rect.collidepoint(pos)

    def animar(self, dt: float, focado: bool):
        alvo = 1.0 if focado else 0.0
        self.k += (alvo - self.k) * min(1.0, dt * 12)

    def draw(self, surf, _mpos=None, focado: bool = False):
        # As cores usam o foco arredondado a 5 %: assim o fundo e o ícone ficam em cache
        # (antes o gradiente do fundo era redesenhado linha a linha em todos os frames)
        k = round(self.k * 20) / 20
        r = self.rect.move(round(8 * self.k), 0)
        raio = 16

        # Halo de luz quando tem o foco
        if k > 0.02:
            halo = brilho_retangulo(r.size, self.cor, raio, 22, 150).copy()
            halo.set_alpha(int(255 * k))
            surf.blit(halo, (r.x - 22, r.y - 22))

        surf.blit(_fundo_botao(r.size, self.cor, k, raio), (r.x, r.y))

        # Ícone dentro de um círculo, que cabe sempre dentro do botão (nos botões baixos, como o SAIR,
        # um círculo fixo de 25 px saía por cima e por baixo)
        rc = min(25, r.height // 2 - 3)
        cx, cy = r.x + 15 + rc, r.centery
        cor_circ = misturar(escurecer(self.cor, 0.3), (255, 255, 255), k)
        pygame.draw.circle(surf, misturar(cor_circ, (0, 0, 0), 0.5), (cx, cy + 2), rc)
        pygame.draw.circle(surf, cor_circ, (cx, cy), rc)
        pygame.draw.circle(surf, clarear(self.cor, 0.5), (cx, cy), rc, 2)
        cor_ic = misturar((255, 255, 255), self.cor, k)
        ic = icone(self.nome_icone, round(rc * 1.04), cor_ic)
        surf.blit(ic, ic.get_rect(center=(cx, cy)))

        # Textos
        cor_tit = misturar((225, 232, 250), (255, 255, 255), k)
        cor_desc = misturar((130, 150, 195), (235, 240, 255), k)
        x_txt = cx + rc + 17
        if self.descricao:
            texto(surf, self.titulo, 24, cor_tit, (x_txt, cy - 10), ancora="midleft")
            texto(surf, self.descricao, 14, cor_desc, (x_txt, cy + 15), ancora="midleft", negrito=False)
        else:
            texto(surf, self.titulo, self.tamanho, cor_tit, (x_txt, cy), ancora="midleft")

        # Seta à direita quando tem o foco
        if k > 0.05 and self.seta:
            seta = icone("jogar", 16, (255, 255, 255)).copy()
            seta.set_alpha(int(255 * k))
            surf.blit(seta, seta.get_rect(center=(r.right - 30, cy)))


_cache_fundo_botao = {}


def _fundo_botao(tamanho, cor, k, raio):
    """Sombra, vidro com gradiente, reflexo e borda de um BotaoMenu (feito uma vez por cor e foco)."""
    chave = (tamanho, tuple(cor), k, raio)
    img = _cache_fundo_botao.get(chave)
    if img is None:
        w, h = tamanho
        img = pygame.Surface((w + 3, h + 6), pygame.SRCALPHA)
        pygame.draw.rect(img, (0, 0, 0, 110), (3, 6, w, h), border_radius=raio)          # sombra
        topo = misturar((22, 32, 62), clarear(cor, 0.05), k * 0.85)
        base = misturar((12, 18, 38), escurecer(cor, 0.35), k * 0.85)
        camada = pygame.Surface((w, h), pygame.SRCALPHA)
        gradiente_vertical(camada, camada.get_rect(), topo, base, raio=raio)
        camada.set_alpha(int(215 + 40 * k))
        img.blit(camada, (0, 0))
        reflexo = pygame.Surface((w - 8, h // 2 - 4), pygame.SRCALPHA)                  # reflexo de vidro
        pygame.draw.rect(reflexo, (255, 255, 255, int(14 + 16 * k)), reflexo.get_rect(), border_radius=raio - 4)
        img.blit(reflexo, (4, 4))
        pygame.draw.rect(img, misturar((70, 95, 150), clarear(cor, 0.45), k), (0, 0, w, h), 2, border_radius=raio)
        if len(_cache_fundo_botao) > 400:
            _cache_fundo_botao.clear()
        _cache_fundo_botao[chave] = img
    return img


class BotaoEngrenagem:
    """Botão redondo com uma engrenagem (abre as definições). Roda quando tem o foco."""

    def __init__(self, centro, raio: int = 28, acao: str = "definicoes"):
        self.centro = centro
        self.raio = raio
        self.rect = pygame.Rect(0, 0, raio * 2, raio * 2)
        self.rect.center = centro
        self.acao = acao
        self.k = 0.0
        self.angulo = 0.0

    def por_cima(self, pos) -> bool:
        return math.dist(pos, self.centro) <= self.raio + 4

    def animar(self, dt: float, focado: bool):
        self.k += ((1.0 if focado else 0.0) - self.k) * min(1.0, dt * 12)
        self.angulo -= dt * (25 + 120 * self.k)

    def draw(self, surf, _mpos=None, focado: bool = False):
        k = self.k
        cx, cy = self.centro
        if k > 0.02:
            halo = gradiente_radial(self.raio * 4, self.raio * 4, (120, 180, 255), int(110 * k))
            surf.blit(halo, halo.get_rect(center=self.centro))
        pygame.draw.circle(surf, (0, 0, 0), (cx + 2, cy + 4), self.raio)
        fundo = misturar((18, 28, 56), (50, 110, 230), k)
        pygame.draw.circle(surf, fundo, self.centro, self.raio)
        pygame.draw.circle(surf, misturar((80, 110, 170), (190, 220, 255), k), self.centro, self.raio, 2)
        eng = icone("engrenagem", 34, misturar((200, 215, 245), (255, 255, 255), k))
        eng = pygame.transform.rotozoom(eng, self.angulo, 1.0)
        surf.blit(eng, eng.get_rect(center=self.centro))
        # Etiqueta "DEFINIÇÕES" que aparece ao lado
        if k > 0.05:
            f = fonte(14)
            img = f.render("DEFINIÇÕES", True, (255, 255, 255))
            caixa = pygame.Rect(0, 0, img.get_width() + 24, 30)
            caixa.midright = (cx - self.raio - 10 + round(10 * (1 - k)), cy)
            etiqueta = pygame.Surface(caixa.size, pygame.SRCALPHA)
            pygame.draw.rect(etiqueta, (20, 34, 70, 230), etiqueta.get_rect(), border_radius=15)
            pygame.draw.rect(etiqueta, (110, 160, 240, 255), etiqueta.get_rect(), 1, border_radius=15)
            etiqueta.blit(img, img.get_rect(center=(caixa.width // 2, caixa.height // 2)))
            etiqueta.set_alpha(int(255 * k))
            surf.blit(etiqueta, caixa)


_fundo_arena_cache = {}


def _fundo_arena(arena: pygame.Surface | None) -> pygame.Surface:
    """O pavilhão do jogo desfocado e escurecido (fundo do menu principal)."""
    chave = id(arena)
    if chave in _fundo_arena_cache:
        return _fundo_arena_cache[chave]
    fundo = pygame.Surface((WIDTH, HEIGHT))
    if arena is None:
        fundo_menu(fundo, 0.0)
    else:
        fundo.fill((10, 14, 28))
        # Desfocar numa imagem mais pequena é muito mais rápido e o resultado é o mesmo
        peq = pygame.transform.smoothscale(arena.convert(), (WIDTH // 2, HEIGHT // 2))
        peq = pygame.transform.gaussian_blur(peq, 5)
        fundo.blit(pygame.transform.smoothscale(peq, (WIDTH, HEIGHT)), (0, 0))
    # Escurecer, mais em cima (para o título se ler bem) e em baixo
    escuro = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        a = 200 - 70 * math.sin(t * math.pi)
        pygame.draw.line(escuro, (8, 12, 30, int(a)), (0, y), (WIDTH, y))
    fundo.blit(escuro, (0, 0))
    fundo.blit(vinheta(WIDTH, HEIGHT, 190), (0, 0))
    _fundo_arena_cache.clear()
    _fundo_arena_cache[chave] = fundo
    return fundo


class MenuPrincipal:
    def __init__(self, screen: pygame.Surface, casa_id: str = "fc_porto", fora_id: str = "riba_dave",
                 arena: pygame.Surface | None = None):
        self.screen = screen
        self.casa_id = casa_id
        self.fora_id = fora_id
        self.t = 0.0
        self.arena = arena
        bw, x = 460, WIDTH // 2 - 230
        self.engrenagem = BotaoEngrenagem((WIDTH - 50, 48))
        # Seis modos (54 px de altura, um a cada 58 px) e o SAIR por baixo
        modos = [
            ("JOGO RÁPIDO", "Escolhe dois clubes e joga uma partida", "jogar", (40, 190, 100), "jogar"),
            ("JOGAR ONLINE", "Jogo aleatório ou sala privada com um amigo", "online", (40, 200, 210), "globo"),
            ("MODO CARREIRA", "Duas divisões, Taça Europeia e subidas de divisão", "carreira", (255, 175, 40),
             "trofeu"),
            ("CARREIRA DE JOGADOR", "Cria o teu jogador e joga só com ele", "carreira_jogador", (255, 110, 160),
             "jogador"),
            ("EQUIPA DE SONHO", "Fantasy online com os jogos reais do campeonato", "sonho",
             (255, 205, 60), "estrela"),
            ("MODO TESTE", "Tutorial com missões e treinos de remates, passes e fintas", "teste", (80, 170, 255),
             "alvo"),
        ]
        self.lista = ListaBotoes([
            *[BotaoMenu((x, 232 + i * 58, bw, 54), t, d, a, c, ic) for i, (t, d, a, c, ic) in enumerate(modos)],
            BotaoMenu((x + 90, 584, bw - 180, 42), "SAIR", "", "sair", (230, 70, 70), "sair", seta=False, tamanho=19),
            self.engrenagem,
        ])
        # Posição final de cada botão (entram a deslizar, um a seguir ao outro, quando o menu abre)
        self._y_botoes = [b.rect.y for b in self.lista.botoes]
        self._cone = cone_luz(360, 470)
        self._feixe = cone_luz(240, 760, (190, 215, 255), 6, 26)
        fonte_titulo = fontes.SysFont("Arial Black", 86)
        self._titulo = titulo_estilizado("STICKMANIA", fonte_titulo, (255, 255, 255), (170, 200, 255),
                                         contorno=5, cor_brilho=(60, 120, 255))
        self._mascara_titulo = fonte_titulo.render("STICKMANIA", True, (255, 255, 255))
        # Partículas de pó a flutuar na luz dos projetores (sempre as mesmas)
        rnd = random.Random(3)
        self._po = [(rnd.uniform(0, WIDTH), rnd.uniform(0, HEIGHT), rnd.uniform(6, 22),
                     rnd.uniform(1.0, 2.4), rnd.uniform(0, 6.28)) for _ in range(55)]

    def handle_event(self, event) -> str | None:
        if event.type == pygame.QUIT:
            return "sair"
        return self.lista.handle_event(event)

    def update(self, dt: float):
        self.t += dt
        for i, b in enumerate(self.lista.botoes):
            b.animar(dt, i == self.lista.foco)

    # ------------------------------------------------------------------ #
    def _desenhar_fundo(self, s):
        s.blit(_fundo_arena(self.arena), (0, 0))
        # Dois projetores a varrer o pavilhão devagar
        for x0, fase in ((150, 0.0), (WIDTH - 150, 2.2)):
            ang = 22 * math.sin(self.t * 0.35 + fase)
            # O feixe é uma luz esbatida: rodar sem suavização (rotate) dá o mesmo aspeto e é muito
            # mais rápido do que rotozoom
            feixe = pygame.transform.rotate(self._feixe, round(ang, 1))
            # O topo do feixe fica preso ao projetor (por cima do ecrã)
            dx = math.sin(math.radians(ang)) * 380
            s.blit(feixe, feixe.get_rect(center=(x0 - dx, -60 + 380 * math.cos(math.radians(ang)))),
                   special_flags=pygame.BLEND_RGB_ADD)
        # Pó a brilhar na luz
        for x, y, vel, tam, fase in self._po:
            yy = (y - self.t * vel) % HEIGHT
            xx = x + 10 * math.sin(self.t * 0.6 + fase)
            a = int(60 + 50 * math.sin(self.t * 1.3 + fase))
            pygame.draw.circle(s, (a, a, int(a * 1.1)), (xx, yy), tam / 2)

    def _desenhar_titulo(self, s):
        cx = WIDTH // 2
        emb = emblema_sticks(124)
        flutuar = 3 * math.sin(self.t * 1.8)
        brilho = luz(300, 200, (255, 210, 150), 70)
        s.blit(brilho, brilho.get_rect(center=(cx, 68)), special_flags=pygame.BLEND_RGB_ADD)
        s.blit(emb, emb.get_rect(center=(cx, 60 + flutuar)))

        tr = self._titulo.get_rect(center=(cx, 158))
        s.blit(self._titulo, tr)
        # Reflexo de luz que atravessa o título de vez em quando
        ciclo = (self.t % 5.0) / 1.2
        if ciclo < 1.0:
            m = self._mascara_titulo
            faixa = pygame.Surface(m.get_size(), pygame.SRCALPHA)
            x = -120 + (m.get_width() + 240) * ciclo
            pygame.draw.polygon(faixa, (255, 255, 255, 150),
                                [(x, 0), (x + 50, 0), (x + 10, m.get_height()), (x - 40, m.get_height())])
            brilho_txt = m.copy()
            brilho_txt.blit(faixa, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(brilho_txt, brilho_txt.get_rect(center=(cx, 158)))

        # Subtítulo dourado com riscas dos lados
        y = 216
        r = texto(s, "H Ó Q U E I   E M   P A T I N S", 17, COR_DESTAQUE, (cx, y))
        for sinal in (-1, 1):
            xa = cx + sinal * (r.width // 2 + 18)
            pygame.draw.line(s, COR_DESTAQUE, (xa, y), (xa + sinal * 70, y), 2)
            pygame.draw.circle(s, COR_DESTAQUE, (xa + sinal * 76, y), 3)

    def _desenhar_jogador(self, s, kit, eq_id, cx, virar):
        chao = 572
        # Projetor de palco por cima do jogador
        s.blit(self._cone, self._cone.get_rect(midbottom=(cx, chao + 30)), special_flags=pygame.BLEND_RGB_ADD)
        mancha = luz(300, 70, (255, 240, 200), 120)
        s.blit(mancha, mancha.get_rect(center=(cx, chao - 4)), special_flags=pygame.BLEND_RGB_ADD)
        sombra = sombra_suave(150, 30, 170)
        s.blit(sombra, sombra.get_rect(center=(cx, chao - 4)))
        img = sprite_equipamento(kit, 220, self.t, virar=virar)
        s.blit(img, img.get_rect(midbottom=(cx, chao)))
        # Emblema com um halo
        logo = carregar_logo_equipa(eq_id, (66, 66))
        ly = 318 + 4 * math.sin(self.t * 1.6 + cx)
        halo = luz(150, 150, kit["principal"], 90)
        s.blit(halo, halo.get_rect(center=(cx, ly)), special_flags=pygame.BLEND_RGB_ADD)
        if logo:
            s.blit(logo, logo.get_rect(center=(cx, ly)))
        # Nome numa etiqueta
        nome = obter_info_equipa(eq_id)["nome"]
        f = fonte(15)
        img_n = f.render(nome.upper(), True, (255, 255, 255))
        caixa = pygame.Rect(0, 0, img_n.get_width() + 30, 30)
        caixa.center = (cx, 606)
        etiqueta = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(etiqueta, (*escurecer(kit["principal"], 0.35), 220), etiqueta.get_rect(), border_radius=15)
        pygame.draw.rect(etiqueta, (*clarear(kit["principal"], 0.4), 255), etiqueta.get_rect(), 2, border_radius=15)
        s.blit(etiqueta, caixa)
        s.blit(img_n, img_n.get_rect(center=caixa.center))

    def draw(self):
        s = self.screen
        kit_casa, kit_fora = definir_equipamentos(self.casa_id, self.fora_id)
        self._desenhar_fundo(s)
        self._desenhar_titulo(s)

        for kit, eq_id, cx, virar in ((kit_casa, self.casa_id, 200, False),
                                      (kit_fora, self.fora_id, WIDTH - 200, True)):
            self._desenhar_jogador(s, kit, eq_id, cx, virar)

        # Entrada: cada botão sobe para o seu lugar, 0,05 s depois do anterior
        for i, (b, y_final) in enumerate(zip(self.lista.botoes, self._y_botoes)):
            if b is self.engrenagem:
                continue
            k = max(0.0, min(1.0, (self.t - 0.05 * i) / 0.32))
            b.rect.y = y_final + round(46 * (1 - k) ** 3)
        if self.t < 0.75:
            # Enquanto entram, os botões são desenhados numa camada que vai ficando opaca
            camada = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            self.lista.draw(camada)
            camada.set_alpha(int(255 * min(1.0, self.t / 0.45)))
            s.blit(camada, (0, 0))
        else:
            self.lista.draw(s)

        texto(s, "↑ ↓  escolher     ENTER  confirmar", 12, (120, 145, 195),
              (WIDTH // 2, 648), negrito=False)
        # Rodapé
        pygame.draw.line(s, (40, 60, 105), (WIDTH // 2 - 220, HEIGHT - 42), (WIDTH // 2 + 220, HEIGHT - 42), 1)
        texto(s, "Projeto PAP  •  Vasco Andreia e Rafael Silveira  •  2026/2027", 13, (110, 130, 175),
              (WIDTH // 2, HEIGHT - 24), negrito=False)
        texto(s, f"v{VERSAO_JOGO}", 12, (80, 100, 145), (18, HEIGHT - 24), ancora="midleft")


# ====================================================================== #
# Escolha do Modo Teste                                                  #
# ====================================================================== #

# (ação, título, descrição, cor, ícone)
MODOS_TESTE = [
    ("teste_tutorial", "TUTORIAL", "Missões curtas: fintas, roleta, stickada, livres e cartões",
     (255, 190, 50), "estrela"),
    ("teste_sozinho", "SOZINHO", "Só tu contra o guarda-redes: treina os remates",
     (80, 170, 255), "alvo"),
    ("teste_colega", "COM UM COLEGA", "Tu e um colega da tua equipa: treina os passes",
     (40, 190, 100), "jogador"),
    ("teste_adversario", "CONTRA UM ADVERSÁRIO", "Um defesa tenta tirar-te a bola antes do remate",
     (255, 110, 90), "escudo"),
    ("teste_livre", "TREINO LIVRE", "Sem adversários nem relógio: R bola nos pés, T muda o guarda-redes",
     (190, 120, 255), "avancar"),
]


class EcraEscolhaTeste:
    """Ecrã que abre no MODO TESTE do menu principal: escolher um dos 3 treinos."""

    def __init__(self, screen: pygame.Surface, arena: pygame.Surface | None = None):
        self.screen = screen
        self.arena = arena
        self.t = 0.0
        bw, x = 560, WIDTH // 2 - 280
        botoes = [BotaoMenu((x, 210 + i * 78, bw, 62), titulo, desc, acao, cor, ic)
                  for i, (acao, titulo, desc, cor, ic) in enumerate(MODOS_TESTE)]
        botoes.append(BotaoMenu((x + 140, 210 + len(MODOS_TESTE) * 78 + 4, bw - 280, 46), "VOLTAR", "", "voltar", (150, 110, 255), "casa",
                                seta=False, tamanho=19))
        self.lista = ListaBotoes(botoes)

    def handle_event(self, event) -> str | None:
        if event.type == pygame.QUIT:
            return "sair"
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "voltar"
        return self.lista.handle_event(event)

    def update(self, dt: float):
        self.t += dt
        for i, b in enumerate(self.lista.botoes):
            b.animar(dt, i == self.lista.foco)

    def draw(self):
        s = self.screen
        s.blit(_fundo_arena(self.arena), (0, 0))
        alvo = icone("alvo", 40, COR_DESTAQUE)
        r_tit = texto(s, "MODO TESTE", 44, COR_TEXTO, (WIDTH // 2 + 26, 110), sombra=True)
        s.blit(alvo, alvo.get_rect(center=(r_tit.left - 32, 110)))
        pygame.draw.rect(s, COR_DESTAQUE, (WIDTH // 2 - 90, 142, 180, 4), border_radius=2)
        texto(s, "Sem tempo e sem limite de remates  •  R = nova jogada", 15, COR_TEXTO_SUAVE,
              (WIDTH // 2, 172), negrito=False)
        self.lista.draw(s)
        texto(s, "↑ ↓  escolher     ENTER  confirmar     ESC  voltar", 13, (130, 155, 205),
              (WIDTH // 2, HEIGHT - 40), negrito=False)


# ====================================================================== #
# Ecrã de Controlos                                                      #
# ====================================================================== #

# Teclado: (secção, [(ação de teclado.py ou None, tecla fixa, descrição)]). As teclas das ações
# mudam-se nas definições (teclado.py); as fixas não.
CONTROLOS = [
    ("MOVIMENTO", [
        (None, "W A S D  /  Setas", "Mover o jogador"),
        ("sprint", None, "Sprint (correr mais rápido)"),
        ("trocar", None, "Trocar de jogador (carreira de jogador: pedir a bola)"),
    ]),
    ("COM A BOLA", [
        ("passe", None, "Passe (ou clicar no colega, nas definições)"),
        ("remate", None, "Remate: aponta com o rato, mantém para a força"),
        ("finta", None, "Finta: engana para um lado e corta para o outro"),
        ("roleta", None, "Roleta: dá uma volta com a bola e passa pelo defesa"),
    ]),
    ("JOGO", [
        (None, "ESC  /  P", "Pausa (no ecrã do remate, ESC cancela o remate)"),
        ("substituir", None, "Substituição: sai o jogador mais cansado"),
        ("tatica", None, "Tática: equilibrado, pressão alta ou defender"),
    ]),
]

# Com um comando ligado, o ecrã das definições mostra os botões dele (nomes da Xbox)
CONTROLOS_COMANDO = [
    ("MOVIMENTO", [
        ("Stick esquerdo  /  Setas", "Mover o jogador"),
        ("RT", "Sprint (correr mais rápido)"),
        ("X", "Trocar de jogador (carreira de jogador: pedir a bola)"),
    ]),
    ("COM A BOLA", [
        ("A", "Passe"),
        ("B", "Remate na primeira pessoa"),
        ("Y  (+ stick)", "Finta: engana para um lado e corta para o outro"),
        ("LB", "Roleta: dá uma volta com a bola e passa pelo defesa"),
        ("Stick esquerdo", "Apontar à baliza (no remate)"),
        ("Manter B", "Força do remate (larga para rematar)"),
    ]),
    ("JOGO E MENUS", [
        ("START", "Pausa"),
        ("BACK", "Pausa (no ecrã do remate, cancela o remate)"),
        ("LT", "Substituição: sai o jogador mais cansado"),
        ("RB", "Tática: equilibrado, pressão alta ou defender"),
        ("A  /  B", "Confirmar  /  voltar, nos menus"),
        ("LB  /  RB", "Mudar de separador, nos menus"),
    ]),
]


def _interruptor(surf, centro, ligado: bool, k_foco: float):
    """Interruptor (ligado/desligado) como nos telemóveis."""
    r = pygame.Rect(0, 0, 64, 32)
    r.center = centro
    if k_foco > 0.02:
        halo = brilho_retangulo(r.size, (90, 160, 255), 16, 12, 140).copy()
        halo.set_alpha(int(255 * k_foco))
        surf.blit(halo, (r.x - 12, r.y - 12))
    fundo = (40, 190, 100) if ligado else (52, 64, 96)
    pygame.draw.rect(surf, fundo, r, border_radius=16)
    pygame.draw.rect(surf, clarear(fundo, 0.35), r, 2, border_radius=16)
    bx = r.right - 16 if ligado else r.left + 16
    pygame.draw.circle(surf, (0, 0, 0), (bx + 1, r.centery + 2), 12)
    pygame.draw.circle(surf, (255, 255, 255), (bx, r.centery), 12)
    return r


class EcraControlos:
    """
    Ecrã de DEFINIÇÕES (abre na engrenagem do menu principal e nas «Definições» da pausa):
    à esquerda os controlos (o esquema de teclas e a tecla de cada ação, que se pode mudar),
    à direita o ecrã inteiro, o estilo arcade e o volume do som.
    """
    # Itens que podem ter o foco (setas ↑ ↓). Os "k_..." são as ações do teclado (teclado.py).
    ITENS_TECLAS = ("esquema",) + tuple("k_" + a for _s, linhas in CONTROLOS for a, _t, _d in linhas if a)
    ITENS = ITENS_TECLAS + ("ecra", "arcade", "passe", "repeticao", "comentarios", "daltonico", "efeitos",
                            "publico", "voltar")

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.t = 0.0
        self.ecra_inteiro = False          # o Game atualiza isto antes de desenhar
        self.estilo_arcade = True
        self.repeticao = True               # repetição dos golos (repeticao.py)
        self.comentarios = True             # comentários por texto (comentador.py)
        self.daltonico = False              # modo para daltónicos (daltonico.py)
        self.tipo_passe = "z"               # "z" (tecla do passe) ou "clique" (clicar no colega)
        self.vol_efeitos = 0.8              # 0.0 a 1.0 (o Game lê e grava)
        self.vol_publico = 0.5
        self.arena = None                   # fundo (pavilhão desfocado), dado pelo Game
        self.btn_voltar = Botao((WIDTH // 2 - 140, HEIGHT - 84, 280, 52), "VOLTAR", "voltar",
                                cor=(50, 140, 255), icone="◄")
        self.foco = self.ITENS.index("voltar")
        self._k_foco = [0.0] * len(self.ITENS)
        self._a_arrastar = None             # barra de volume que está a ser arrastada com o rato
        self.a_mudar = None                 # ação à espera da tecla nova (teclado.py)
        self.aviso, self._aviso_t = "", 0.0
        self.rect_painel_teclas = pygame.Rect(70, 118, 730, 500)
        c = self.rect_painel_teclas
        # Esquema de teclas: três opções lado a lado
        self.rect_esquema = pygame.Rect(c.left + 16, c.top + 54, c.width - 32, 44)
        self.rects_opcoes = []
        larg = 136
        x0 = c.right - 30 - 3 * larg
        for k, nome in enumerate(teclado.ORDEM_ESQUEMAS):
            self.rects_opcoes.append((nome, pygame.Rect(x0 + k * larg, self.rect_esquema.centery - 16, larg, 32)))
        # Linhas das ações (e as fixas), com a posição y de cada uma
        self.linhas_teclas = {}              # ação -> retângulo da linha
        self._layout = []                    # (tipo, ação ou secção, tecla fixa, descrição, y)
        y = c.top + 120
        for secao, linhas in CONTROLOS:
            self._layout.append(("secao", secao, None, None, y))
            y += 25
            for acao, fixa, desc in linhas:
                self._layout.append(("linha", acao, fixa, desc, y))
                if acao:
                    self.linhas_teclas[acao] = pygame.Rect(c.left + 16, y - 13, c.width - 32, 26)
                y += 27
            y += 6
        p = self.rect_painel_ecra = pygame.Rect(830, 118, 380, 500)
        self.linhas = {
            "ecra": pygame.Rect(p.left + 16, p.top + 42, p.width - 32, 40),
            "arcade": pygame.Rect(p.left + 16, p.top + 82, p.width - 32, 40),
            "passe": pygame.Rect(p.left + 16, p.top + 122, p.width - 32, 40),
            "repeticao": pygame.Rect(p.left + 16, p.top + 162, p.width - 32, 40),
            "comentarios": pygame.Rect(p.left + 16, p.top + 202, p.width - 32, 40),
            "daltonico": pygame.Rect(p.left + 16, p.top + 242, p.width - 32, 40),
            "efeitos": pygame.Rect(p.left + 16, p.top + 322, p.width - 32, 38),
            "publico": pygame.Rect(p.left + 16, p.top + 360, p.width - 32, 38),
        }
        # Seletor do tipo de passe: duas metades, a tecla do passe e "CLIQUE"
        self.rect_seletor_passe = pygame.Rect(0, 0, 132, 32)
        self.rect_seletor_passe.midright = (p.right - 30, self.linhas["passe"].centery)
        self.rect_interruptor = pygame.Rect(0, 0, 64, 32)
        self.rect_interruptor.center = (p.right - 62, self.linhas["ecra"].centery)
        self.rect_interruptor_arcade = self.rect_interruptor.copy()
        self.rect_interruptor_arcade.centery = self.linhas["arcade"].centery
        self.rect_interruptor_rep = self.rect_interruptor.copy()
        self.rect_interruptor_rep.centery = self.linhas["repeticao"].centery
        self.rect_interruptor_com = self.rect_interruptor.copy()
        self.rect_interruptor_com.centery = self.linhas["comentarios"].centery
        self.rect_interruptor_dal = self.rect_interruptor.copy()
        self.rect_interruptor_dal.centery = self.linhas["daltonico"].centery
        self.barras = {k: pygame.Rect(p.left + 150, self.linhas[k].centery - 4, 190, 8)
                       for k in ("efeitos", "publico")}

    # ------------------------------------------------------------------ #
    def _itens(self):
        """Com um comando ligado o painel mostra os botões dele e as teclas não se escolhem."""
        return self.ITENS[len(self.ITENS_TECLAS):] if comando.ligado() else self.ITENS

    def _mover_foco(self, passo: int):
        itens = self._itens()
        atual = self.ITENS[self.foco]
        k = itens.index(atual) if atual in itens else 0
        self.foco = self.ITENS.index(itens[(k + passo) % len(itens)])

    def _avisar(self, txt: str):
        self.aviso, self._aviso_t = txt, 3.0

    def _escolher_esquema(self, nome: str) -> str:
        self.a_mudar = None
        teclado.escolher_esquema(nome)
        if nome == "medida":
            self._avisar("Clica numa ação (ou ENTER) e carrega na tecla que queres")
        else:
            self._avisar(f"Esquema {teclado.NOME_ESQUEMA[nome]}")
        return "teclas"

    def _rodar_esquema(self, passo: int) -> str:
        ordem = teclado.ORDEM_ESQUEMAS
        return self._escolher_esquema(ordem[(ordem.index(teclado.esquema) + passo) % len(ordem)])

    def _mudar_volume(self, qual: str, valor: float) -> str:
        valor = round(max(0.0, min(1.0, valor)) * 20) / 20       # passos de 5 %
        if qual == "efeitos":
            self.vol_efeitos = valor
        else:
            self.vol_publico = valor
        return "volume_" + qual

    def _valor_do_rato(self, qual: str, x: int) -> float:
        b = self.barras[qual]
        return (x - b.left) / b.width

    def _evento_tecla_nova(self, event) -> str | None:
        """À espera da tecla nova para a ação self.a_mudar."""
        if event.type == pygame.QUIT:
            return "sair"
        if event.type == pygame.KEYDOWN and not getattr(event, "comando", False):
            acao, self.a_mudar = self.a_mudar, None
            if event.key == pygame.K_ESCAPE:
                return "mover"
            aviso = teclado.mudar_tecla(acao, event.key)
            if aviso and aviso.startswith("Essa tecla"):
                self._avisar(aviso)
                self.a_mudar = acao               # continua à espera de outra tecla
                return None
            nome_acao = teclado.NOME_CURTO[acao]
            self._avisar(aviso or f"{nome_acao}: {teclado.nome(acao)}")
            return "teclas"
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.a_mudar = None                   # clicar fora cancela
            return "mover"
        return None

    def handle_event(self, event) -> str | None:
        """Devolve 'voltar', 'ecra_inteiro', 'estilo_arcade', 'tipo_passe', 'volume_efeitos',
        'volume_publico', 'teclas' (mudou o teclado), 'mover', 'sair' ou None."""
        if event.type == pygame.QUIT:
            return "sair"
        if self.a_mudar is not None:
            return self._evento_tecla_nova(event)
        if self.ITENS[self.foco] not in self._itens():
            self.foco = self.ITENS.index("voltar")
        item = self.ITENS[self.foco]
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return "voltar"
            if event.key in (pygame.K_UP, pygame.K_w):
                self._mover_foco(-1)
                return "mover"
            if event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                self._mover_foco(1)
                return "mover"
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if item == "esquema":
                    return self._rodar_esquema(1)
                if item.startswith("k_"):
                    self.a_mudar = item[2:]
                    return "mover"
                if item == "ecra":
                    return "ecra_inteiro"
                if item == "arcade":
                    return "estilo_arcade"
                if item == "passe":
                    return "tipo_passe"
                if item == "repeticao":
                    return "repeticao"
                if item in ("comentarios", "daltonico"):
                    return item
                if item == "voltar":
                    return "voltar"
            if event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                direita = event.key in (pygame.K_RIGHT, pygame.K_d)
                passo = 0.1 if direita else -0.1
                if item == "esquema":
                    return self._rodar_esquema(1 if direita else -1)
                if item == "ecra":
                    return "ecra_inteiro"
                if item == "arcade":
                    return "estilo_arcade"
                if item == "passe":
                    return "tipo_passe"
                if item == "repeticao":
                    return "repeticao"
                if item in ("comentarios", "daltonico"):
                    return item
                if item in ("efeitos", "publico"):
                    atual = self.vol_efeitos if item == "efeitos" else self.vol_publico
                    return self._mudar_volume(item, atual + passo)
        if event.type == pygame.MOUSEMOTION:
            if self._a_arrastar:
                return self._mudar_volume(self._a_arrastar, self._valor_do_rato(self._a_arrastar, event.pos[0]))
            for k in self._itens():
                r = self._rect_item(k)
                if r is not None and r.collidepoint(event.pos):
                    self.foco = self.ITENS.index(k)
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._a_arrastar = None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_voltar.por_cima(event.pos):
                return "voltar"
            if not comando.ligado():
                for nome, r in self.rects_opcoes:
                    if r.collidepoint(event.pos):
                        self.foco = self.ITENS.index("esquema")
                        return self._escolher_esquema(nome)
                for acao, r in self.linhas_teclas.items():
                    if r.collidepoint(event.pos):
                        self.foco = self.ITENS.index("k_" + acao)
                        self.a_mudar = acao
                        return "mover"
            for k, acao in (("ecra", "ecra_inteiro"), ("arcade", "estilo_arcade"),
                            ("passe", "tipo_passe"), ("repeticao", "repeticao"), ("comentarios", "comentarios"),
                            ("daltonico", "daltonico")):
                if self.linhas[k].collidepoint(event.pos):
                    self.foco = self.ITENS.index(k)
                    return acao
            for k in ("efeitos", "publico"):
                if self.linhas[k].collidepoint(event.pos):
                    self.foco = self.ITENS.index(k)
                    self._a_arrastar = k
                    return self._mudar_volume(k, self._valor_do_rato(k, event.pos[0]))
        return None

    def _rect_item(self, k: str):
        if k == "voltar":
            return self.btn_voltar.rect
        if k == "esquema":
            return self.rect_esquema
        if k.startswith("k_"):
            return self.linhas_teclas[k[2:]]
        return self.linhas.get(k)

    def update(self, dt: float):
        self.t += dt
        self._aviso_t = max(0.0, self._aviso_t - dt)
        for i in range(len(self.ITENS)):
            alvo = 1.0 if i == self.foco else 0.0
            self._k_foco[i] += (alvo - self._k_foco[i]) * min(1.0, dt * 12)

    # ------------------------------------------------------------------ #
    def _destaque(self, s, rect, k):
        if k > 0.02:
            destaque = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(destaque, (60, 110, 220, int(70 * k)), destaque.get_rect(), border_radius=10)
            s.blit(destaque, rect)

    def _barra_volume(self, s, qual: str, valor: float, k: float):
        b = self.barras[qual]
        pygame.draw.rect(s, (30, 44, 80), b, border_radius=4)
        cheio = b.copy()
        cheio.width = max(0, round(b.width * valor))
        if cheio.width:
            gradiente_vertical(s, cheio, (90, 200, 255), (40, 120, 230), raio=4)
        pygame.draw.rect(s, (80, 110, 170), b, 1, border_radius=4)
        x = b.left + round(b.width * valor)
        raio = 10 + round(2 * k)
        pygame.draw.circle(s, (0, 0, 0), (x + 1, b.centery + 2), raio)
        pygame.draw.circle(s, (255, 255, 255), (x, b.centery), raio)
        pygame.draw.circle(s, (60, 140, 255), (x, b.centery), raio, 2)
        texto(s, f"{round(valor * 100)}%", 13, COR_TEXTO_SUAVE, (b.right + 26, b.centery))

    def _seletor(self, s, partes, k: float):
        """Opções lado a lado [(rect, nome, escolhida)]; a escolhida fica acesa."""
        r = partes[0][0].unionall([p[0] for p in partes[1:]])
        if k > 0.02:
            halo = brilho_retangulo(r.size, (90, 160, 255), 16, 12, 140).copy()
            halo.set_alpha(int(255 * k))
            s.blit(halo, (r.x - 12, r.y - 12))
        pygame.draw.rect(s, (30, 44, 80), r, border_radius=16)
        for parte, nome, escolhido in partes:
            if escolhido:
                pygame.draw.rect(s, (40, 190, 100), parte.inflate(-4, -4), border_radius=14)
            texto(s, nome, 13, (255, 255, 255) if escolhido else COR_TEXTO_SUAVE, parte.center)
        pygame.draw.rect(s, (80, 110, 170), r, 2, border_radius=16)

    def _seletor_passe(self, s, k: float):
        """Duas metades: a tecla do passe e "CLIQUE"; a escolhida fica acesa."""
        r = self.rect_seletor_passe
        metade = r.width // 2
        self._seletor(s, [(pygame.Rect(r.left + i * metade, r.top, metade, r.height), nome, self.tipo_passe == valor)
                          for i, (valor, nome) in enumerate((("z", teclado.nome("passe")), ("clique", "CLIQUE")))], k)

    @staticmethod
    def _tecla_desenhada(s, nome: str, x: int, y: int, acesa: bool = False):
        """'Tecla' desenhada como uma tecla de teclado, com o lado esquerdo em x e o centro em y."""
        img = fonte(13).render(nome, True, (255, 255, 255))
        tecla_r = pygame.Rect(x, y - 13, img.get_width() + 22, 26)
        pygame.draw.rect(s, (12, 20, 40), tecla_r.move(0, 3), border_radius=6)
        if acesa:
            gradiente_vertical(s, tecla_r, (230, 180, 60), (170, 120, 30), raio=6)
        else:
            gradiente_vertical(s, tecla_r, (44, 66, 118), (28, 44, 86), raio=6)
        pygame.draw.rect(s, (90, 130, 210), tecla_r, 1, border_radius=6)
        s.blit(img, img.get_rect(center=tecla_r.center))
        return tecla_r

    def _desenhar_teclado(self, s, caixa):
        """Painel da esquerda sem comando: o esquema e a tecla de cada ação (clica para mudar)."""
        texto(s, "CONTROLOS", 18, COR_TEXTO, (caixa.left + 30, caixa.top + 28), ancora="midleft")
        texto(s, "clica numa ação para mudar a tecla", 12, COR_TEXTO_SUAVE, (caixa.right - 30, caixa.top + 28),
              ancora="midright", negrito=False)
        i = self.ITENS.index("esquema")
        self._destaque(s, self.rect_esquema, self._k_foco[i])
        texto(s, "Esquema", 16, COR_TEXTO, (caixa.left + 30, self.rect_esquema.centery - 8), ancora="midleft")
        texto(s, "mexer é sempre com WASD ou as setas", 11, COR_TEXTO_SUAVE,
              (caixa.left + 30, self.rect_esquema.centery + 11), ancora="midleft", negrito=False)
        self._seletor(s, [(r, teclado.NOME_ESQUEMA[nome], teclado.esquema == nome) for nome, r in self.rects_opcoes],
                      self._k_foco[i])
        for tipo, acao, fixa, desc, y in self._layout:
            if tipo == "secao":
                texto(s, acao, 13, COR_DESTAQUE, (caixa.left + 30, y), ancora="midleft")
                pygame.draw.line(s, (40, 65, 120), (caixa.left + 140, y), (caixa.right - 30, y), 1)
                continue
            if acao:
                self._destaque(s, self.linhas_teclas[acao], self._k_foco[self.ITENS.index("k_" + acao)])
            if acao and self.a_mudar == acao:
                r = self._tecla_desenhada(s, "?", caixa.left + 30, y, acesa=math.sin(self.t * 8) > 0)
                texto(s, "carrega na tecla nova  •  ESC cancela", 14, (255, 215, 90), (r.right + 14, y),
                      ancora="midleft")
                continue
            nome = fixa if fixa else teclado.nome(acao, todas=True)
            if acao == "finta":
                nome += "  (+ setas)"
            self._tecla_desenhada(s, nome, caixa.left + 30, y)
            texto(s, desc, 14, (210, 225, 250), (caixa.left + 270, y), ancora="midleft", negrito=False)
        if self._aviso_t > 0:
            img = fonte(13).render(self.aviso, True, (255, 215, 90))
            img.set_alpha(int(255 * min(1.0, self._aviso_t / 0.4)))
            s.blit(img, img.get_rect(center=(caixa.centerx, caixa.bottom - 16)))

    def _desenhar_comando(self, s, caixa):
        """Painel da esquerda com um comando ligado: os botões dele."""
        texto(s, "CONTROLOS  •  COMANDO", 18, COR_TEXTO, (caixa.left + 30, caixa.top + 28), ancora="midleft")
        y = caixa.top + 62
        for secao, linhas in CONTROLOS_COMANDO:
            texto(s, secao, 13, COR_DESTAQUE, (caixa.left + 30, y), ancora="midleft")
            pygame.draw.line(s, (40, 65, 120), (caixa.left + 130, y), (caixa.right - 30, y), 1)
            y += 27
            for tecla, descricao in linhas:
                self._tecla_desenhada(s, tecla, caixa.left + 30, y)
                texto(s, descricao, 14, (210, 225, 250), (caixa.left + 270, y), ancora="midleft", negrito=False)
                y += 25
            y += 6

    def draw(self, por_cima_do_jogo: bool = False):
        s = self.screen
        if por_cima_do_jogo:
            escurecer_ecra(s, 210)
        else:
            s.blit(_fundo_arena(self.arena), (0, 0))

        # Título com a engrenagem
        eng = pygame.transform.rotozoom(icone("engrenagem", 38, COR_DESTAQUE), -self.t * 20, 1.0)
        r_tit = texto(s, "DEFINIÇÕES", 40, COR_TEXTO, (WIDTH // 2 + 24, 62), sombra=True)
        s.blit(eng, eng.get_rect(center=(r_tit.left - 30, 62)))
        pygame.draw.rect(s, COR_DESTAQUE, (WIDTH // 2 - 90, 92, 180, 4), border_radius=2)

        # ── Painel dos controlos ─────────────────────────────────────────
        caixa = self.rect_painel_teclas
        painel(s, caixa, alpha=228)
        if comando.ligado():
            self._desenhar_comando(s, caixa)
        else:
            self._desenhar_teclado(s, caixa)

        # ── Painel do ecrã e do som ──────────────────────────────────────
        caixa = self.rect_painel_ecra
        painel(s, caixa, alpha=228)
        texto(s, "JOGO", 16, COR_DESTAQUE, (caixa.left + 30, caixa.top + 28), ancora="midleft")
        i_ecra, i_arcade = self.ITENS.index("ecra"), self.ITENS.index("arcade")
        linha = self.linhas["ecra"]
        self._destaque(s, linha, self._k_foco[i_ecra])
        texto(s, "Ecrã inteiro", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, "Atalho: F11", 12, COR_TEXTO_SUAVE, (caixa.left + 30, linha.centery + 12),
              ancora="midleft", negrito=False)
        _interruptor(s, self.rect_interruptor.center, self.ecra_inteiro, self._k_foco[i_ecra])
        linha = self.linhas["arcade"]
        self._destaque(s, linha, self._k_foco[i_arcade])
        texto(s, "Estilo arcade", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, "golos e impactos com mais energia", 11, COR_TEXTO_SUAVE, (caixa.left + 30, linha.centery + 12),
              ancora="midleft", negrito=False)
        _interruptor(s, self.rect_interruptor_arcade.center, self.estilo_arcade, self._k_foco[i_arcade])
        i_passe = self.ITENS.index("passe")
        linha = self.linhas["passe"]
        self._destaque(s, linha, self._k_foco[i_passe])
        texto(s, "Tipo de passe", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, f"tecla {teclado.nome('passe')} ou clicar no colega", 11, COR_TEXTO_SUAVE,
              (caixa.left + 30, linha.centery + 12), ancora="midleft", negrito=False)
        self._seletor_passe(s, self._k_foco[i_passe])
        i_rep = self.ITENS.index("repeticao")
        linha = self.linhas["repeticao"]
        self._destaque(s, linha, self._k_foco[i_rep])
        texto(s, "Repetição dos golos", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, "o lance passa outra vez em câmara lenta", 11, COR_TEXTO_SUAVE,
              (caixa.left + 30, linha.centery + 12), ancora="midleft", negrito=False)
        _interruptor(s, self.rect_interruptor_rep.center, self.repeticao, self._k_foco[i_rep])
        i_com = self.ITENS.index("comentarios")
        linha = self.linhas["comentarios"]
        self._destaque(s, linha, self._k_foco[i_com])
        texto(s, "Comentários", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, "frases do comentador nos lances", 11, COR_TEXTO_SUAVE,
              (caixa.left + 30, linha.centery + 12), ancora="midleft", negrito=False)
        _interruptor(s, self.rect_interruptor_com.center, self.comentarios, self._k_foco[i_com])
        i_dal = self.ITENS.index("daltonico")
        linha = self.linhas["daltonico"]
        self._destaque(s, linha, self._k_foco[i_dal])
        texto(s, "Modo para daltónicos", 16, COR_TEXTO, (caixa.left + 30, linha.centery - 8), ancora="midleft")
        texto(s, "azul contra laranja e símbolos nos pés", 11, COR_TEXTO_SUAVE,
              (caixa.left + 30, linha.centery + 11), ancora="midleft", negrito=False)
        _interruptor(s, self.rect_interruptor_dal.center, self.daltonico, self._k_foco[i_dal])

        y = caixa.top + 288
        pygame.draw.line(s, (40, 65, 120), (caixa.left + 30, y), (caixa.right - 30, y), 1)
        texto(s, "SOM", 16, COR_DESTAQUE, (caixa.left + 30, y + 22), ancora="midleft")
        for i, (k, nome, desc, valor) in enumerate((
                ("efeitos", "Efeitos", "apito, bola, golos", self.vol_efeitos),
                ("publico", "Público", "ambiente do pavilhão", self.vol_publico)), start=self.ITENS.index("efeitos")):
            r = self.linhas[k]
            self._destaque(s, r, self._k_foco[i])
            texto(s, nome, 16, COR_TEXTO, (caixa.left + 30, r.centery - 8), ancora="midleft")
            texto(s, desc, 11, COR_TEXTO_SUAVE, (caixa.left + 30, r.centery + 11), ancora="midleft", negrito=False)
            self._barra_volume(s, k, valor, self._k_foco[i])

        # Sobre o jogo
        y = caixa.top + 408
        pygame.draw.line(s, (40, 65, 120), (caixa.left + 30, y), (caixa.right - 30, y), 1)
        texto(s, "SOBRE", 16, COR_DESTAQUE, (caixa.left + 30, y + 16), ancora="midleft")
        emb = emblema_sticks(42)
        s.blit(emb, emb.get_rect(center=(caixa.left + 62, y + 56)))
        texto(s, "STICKMANIA", 18, COR_TEXTO, (caixa.left + 106, y + 40), ancora="midleft")
        texto(s, f"Hóquei em patins 2D  •  versão {VERSAO_JOGO}", 12, COR_TEXTO_SUAVE, (caixa.left + 106, y + 58),
              ancora="midleft", negrito=False)
        texto(s, "Projeto PAP  •  2026/2027  •  Python + pygame-ce", 12, COR_TEXTO_SUAVE,
              (caixa.left + 106, y + 74), ancora="midleft", negrito=False)

        self.btn_voltar.draw(s, (-1, -1), focado=self.ITENS[self.foco] == "voltar")
        texto(s, "↑ ↓  escolher     ← →  ajustar     ENTER  confirmar ou mudar a tecla     ESC  voltar", 12,
              (120, 145, 195), (WIDTH // 2, HEIGHT - 16), negrito=False)


# ====================================================================== #
# Seleção de Equipas                                                     #
# ====================================================================== #

class TeamSelectMenu:
    def __init__(self, screen: pygame.Surface, casa_id: str = "fc_porto",
                 fora_id: str = "riba_dave", dificuldade: str = "normal", arena: pygame.Surface | None = None,
                 dois_jogadores: bool = False):
        self.screen = screen
        self.dois_jogadores = dois_jogadores   # jogador 2 com a equipa de fora (dois_jogadores.py)
        # Jogo online: cada jogador escolhe só a sua equipa ("casa" = anfitrião, "fora" = convidado)
        # e vê a do adversário a mudar em direto. Começa quando os dois carregam em ESTOU PRONTO.
        self.online_lado = None
        self.pronto = False
        self.adv_pronto = False
        self.adv_nome = None
        self.arena = arena                  # pavilhão do jogo (fundo desfocado, como no menu principal)
        self.casa_idx = EQUIPAS_LISTA.index(casa_id) if casa_id in EQUIPAS_LISTA else 0
        self.fora_idx = EQUIPAS_LISTA.index(fora_id) if fora_id in EQUIPAS_LISTA else 1
        if self.fora_idx == self.casa_idx:
            self.fora_idx = (self.casa_idx + 1) % len(EQUIPAS_LISTA)
        self.dificuldade = dificuldade if dificuldade in DIFICULDADES else "normal"
        self.anim_t = 0.0
        # Separador da grelha: 1.ª divisão, 2.ª divisão ou Europa (começa no da equipa da casa)
        self.aba = competicao_da_equipa(EQUIPAS_LISTA[self.casa_idx])
        self._setup_rects()

    # ------------------------------------------------------------------ #
    def _setup_rects(self):
        self.btn_voltar = Botao((24, 18, 130, 40), "VOLTAR", "voltar", cor=(50, 140, 255),
                                tamanho_texto=15, icone="◄")

        self.rect_casa = pygame.Rect(130, 96, 420, 252)
        self.rect_fora = pygame.Rect(WIDTH - 130 - 420, 96, 420, 252)
        for nome, card in (("casa", self.rect_casa), ("fora", self.rect_fora)):
            prev = pygame.Rect(card.left + 12, card.top + 104, 34, 46)
            nxt = pygame.Rect(card.right - 46, card.top + 104, 34, 46)
            setattr(self, f"btn_{nome}_prev", prev)
            setattr(self, f"btn_{nome}_next", nxt)

        # Separadores das competições, por cima da grelha
        aw, ag = 150, 10
        x0 = (WIDTH - (len(COMPETICOES) * aw + (len(COMPETICOES) - 1) * ag)) // 2
        self.rects_abas = [pygame.Rect(x0 + i * (aw + ag), 352, aw, 26) for i in range(len(COMPETICOES))]
        self._montar_grelha()

        # Dificuldade
        cx = WIDTH // 2
        self.botoes_dif = [
            Botao((cx - 222, 512, 140, 38), "FÁCIL", "facil", cor=(40, 180, 90), tamanho_texto=17),
            Botao((cx - 70, 512, 140, 38), "NORMAL", "normal", cor=(50, 140, 255), tamanho_texto=17),
            Botao((cx + 82, 512, 140, 38), "DIFÍCIL", "dificil", cor=(230, 70, 70), tamanho_texto=17),
            Botao((cx + 234, 512, 140, 38), "AUTO", "auto", cor=(150, 90, 230), tamanho_texto=17),
        ]
        # Um ou dois jogadores (à esquerda da dificuldade)
        self.botoes_jog = [
            Botao((cx - 510, 512, 130, 38), "1 JOGADOR", "1", cor=(50, 140, 255), tamanho_texto=15),
            Botao((cx - 374, 512, 130, 38), "2 JOGADORES", "2", cor=(230, 120, 40), tamanho_texto=15),
        ]
        self.btn_jogar = Botao((WIDTH // 2 - 160, 596, 320, 56), "INICIAR PARTIDA", "iniciar",
                               cor=(40, 190, 100), tamanho_texto=22, icone="►")

    def _montar_grelha(self):
        """Grelha com as equipas do separador escolhido: (id, índice em EQUIPAS_LISTA, retângulo)."""
        equipas = COMPETICOES[self.aba][1]
        card_w, card_h, gap = 118, 88, 14
        total_w = len(equipas) * card_w + (len(equipas) - 1) * gap
        start_x = (WIDTH - total_w) // 2
        self.grid_rects = []
        for i, eq_id in enumerate(equipas):
            r = pygame.Rect(start_x + i * (card_w + gap), 384, card_w, card_h)
            self.grid_rects.append((eq_id, EQUIPAS_LISTA.index(eq_id), r))

    def mudar_aba(self, aba: int):
        if aba != self.aba:
            self.aba = aba % len(COMPETICOES)
            self._montar_grelha()

    # ------------------------------------------------------------------ #
    # Lógica                                                             #
    # ------------------------------------------------------------------ #
    def mudar_casa(self, delta: int):
        self.casa_idx = (self.casa_idx + delta) % len(EQUIPAS_LISTA)
        if self.casa_idx == self.fora_idx:
            self.casa_idx = (self.casa_idx + delta) % len(EQUIPAS_LISTA)
        self.mudar_aba(competicao_da_equipa(EQUIPAS_LISTA[self.casa_idx]))   # a grelha acompanha a escolha

    def mudar_fora(self, delta: int):
        self.fora_idx = (self.fora_idx + delta) % len(EQUIPAS_LISTA)
        if self.fora_idx == self.casa_idx:
            self.fora_idx = (self.fora_idx + delta) % len(EQUIPAS_LISTA)

    def escolher_casa(self, idx: int):
        """Escolhe a equipa da casa; se for a mesma da visitante, a visitante passa à seguinte."""
        self.casa_idx = idx
        if self.fora_idx == self.casa_idx:
            self.fora_idx = (self.casa_idx + 1) % len(EQUIPAS_LISTA)

    def escolher_fora(self, idx: int):
        self.fora_idx = idx
        if self.casa_idx == self.fora_idx:
            self.casa_idx = (self.fora_idx + 1) % len(EQUIPAS_LISTA)

    def get_equipas(self) -> tuple[str, str]:
        return EQUIPAS_LISTA[self.casa_idx], EQUIPAS_LISTA[self.fora_idx]

    def get_dificuldade(self) -> str:
        return self.dificuldade

    def ciclar_dificuldade(self):
        ordem = ["facil", "normal", "dificil", "auto"]
        idx = ordem.index(self.dificuldade) if self.dificuldade in ordem else 1
        self.dificuldade = ordem[(idx + 1) % len(ordem)]

    # ------------------------------------------------------------------ #
    # Jogo online                                                        #
    # ------------------------------------------------------------------ #
    def minha_equipa(self) -> str:
        return EQUIPAS_LISTA[self.casa_idx if self.online_lado == "casa" else self.fora_idx]

    def _mudar_minha(self, delta: int = 0, idx: int = None) -> str | None:
        if self.pronto:
            return None                          # pronto: para mudar, primeiro cancela
        antes = self.minha_equipa()
        outro = self.fora_idx if self.online_lado == "casa" else self.casa_idx
        if idx is not None and idx == outro:
            return None                          # é a equipa do adversário
        if self.online_lado == "casa":
            self.escolher_casa(idx) if idx is not None else self.mudar_casa(delta)
        else:
            self.escolher_fora(idx) if idx is not None else self.mudar_fora(delta)
        if self.online_lado == "fora":
            self.mudar_aba(competicao_da_equipa(self.minha_equipa()))
        return "mudou" if self.minha_equipa() != antes else None

    def por_adversario(self, equipa_id: str, pronto: bool):
        """O adversário mudou de equipa (chega pela rede)."""
        if equipa_id not in EQUIPAS_LISTA:
            return
        idx = EQUIPAS_LISTA.index(equipa_id)
        self.adv_pronto = bool(pronto)
        if self.online_lado == "casa":
            if idx != self.casa_idx:
                self.fora_idx = idx
        else:
            if idx == self.fora_idx:              # escolheram a mesma: o convidado muda
                self.pronto = False
                self.fora_idx = (idx + 1) % len(EQUIPAS_LISTA)
            self.casa_idx = idx

    def _evento_online(self, event) -> str | None:
        if event.type == pygame.QUIT:
            return "sair"
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return "pronto"
            if k in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return "voltar"
            if k in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
                return self._mudar_minha(-1)
            if k in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s):
                return self._mudar_minha(1)
            if k in (pygame.K_q, pygame.K_e, pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.mudar_aba(self.aba + (1 if k in (pygame.K_e, pygame.K_PAGEDOWN) else -1))
            elif pygame.K_1 <= k <= pygame.K_8:
                i = k - pygame.K_1
                if 0 <= i < len(self.grid_rects):
                    return self._mudar_minha(idx=self.grid_rects[i][1])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            mpos = event.pos
            if self.btn_jogar.por_cima(mpos):
                return "pronto"
            if self.btn_voltar.por_cima(mpos):
                return "voltar"
            for i, rr in enumerate(self.rects_abas):
                if rr.collidepoint(mpos):
                    self.mudar_aba(i)
                    return None
            meu = "casa" if self.online_lado == "casa" else "fora"
            if getattr(self, f"btn_{meu}_prev").collidepoint(mpos):
                return self._mudar_minha(-1)
            if getattr(self, f"btn_{meu}_next").collidepoint(mpos):
                return self._mudar_minha(1)
            for _eq, idx, rr in self.grid_rects:
                if rr.collidepoint(mpos):
                    return self._mudar_minha(idx=idx)
        return None

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Devolve 'iniciar', 'voltar', 'sair' ou None (online: 'pronto', 'mudou', 'voltar')."""
        if self.online_lado:
            return self._evento_online(event)
        if event.type == pygame.QUIT:
            return "sair"

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return "iniciar"
            elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return "voltar"
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.mudar_casa(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.mudar_casa(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.mudar_fora(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.mudar_fora(1)
            elif event.key == pygame.K_j and self.botoes_jog:
                self.dois_jogadores = not self.dois_jogadores
            elif event.key == pygame.K_TAB:
                self.ciclar_dificuldade()
            elif event.key in (pygame.K_f, pygame.K_F1):
                self.dificuldade = "facil"
            elif event.key in (pygame.K_n, pygame.K_F2):
                self.dificuldade = "normal"
            elif event.key in (pygame.K_g, pygame.K_F3):
                self.dificuldade = "dificil"
            elif event.key in (pygame.K_q, pygame.K_e, pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.mudar_aba(self.aba + (1 if event.key in (pygame.K_e, pygame.K_PAGEDOWN) else -1))
            elif pygame.K_1 <= event.key <= pygame.K_8:
                k = event.key - pygame.K_1          # número do cartão no separador
                if 0 <= k < len(self.grid_rects):
                    self.escolher_casa(self.grid_rects[k][1])

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            mpos = event.pos
            if event.button == 1:
                if self.btn_jogar.por_cima(mpos):
                    return "iniciar"
                if self.btn_voltar.por_cima(mpos):
                    return "voltar"
                for b in self.botoes_jog:
                    if b.por_cima(mpos):
                        self.dois_jogadores = b.acao == "2"
                        return None
                for b in ([] if self.dois_jogadores else self.botoes_dif):
                    if b.por_cima(mpos):
                        self.dificuldade = b.acao
                        return None
                for i, r in enumerate(self.rects_abas):
                    if r.collidepoint(mpos):
                        self.mudar_aba(i)
                        return None
                if self.btn_casa_prev.collidepoint(mpos):
                    self.mudar_casa(-1)
                elif self.btn_casa_next.collidepoint(mpos):
                    self.mudar_casa(1)
                elif self.btn_fora_prev.collidepoint(mpos):
                    self.mudar_fora(-1)
                elif self.btn_fora_next.collidepoint(mpos):
                    self.mudar_fora(1)

            for eq_id, idx, r in self.grid_rects:
                if r.collidepoint(mpos):
                    if event.button == 1:
                        self.escolher_casa(idx)     # clique esquerdo = casa
                    else:
                        self.escolher_fora(idx)     # clique direito = visitante
                    break
        return None

    def update(self, dt: float):
        self.anim_t += dt

    # ------------------------------------------------------------------ #
    # Desenho                                                            #
    # ------------------------------------------------------------------ #
    def draw(self):
        s = self.screen
        id_casa, id_fora = self.get_equipas()
        info_casa, info_fora = obter_info_equipa(id_casa), obter_info_equipa(id_fora)
        kit_casa, kit_fora = definir_equipamentos(id_casa, id_fora)
        mpos = pygame.mouse.get_pos()

        if self.arena is not None:
            # O pavilhão desfocado, com a luz das cores de cada equipa do seu lado
            s.blit(_fundo_arena(self.arena), (0, 0))
            for kit, x in ((kit_casa, 340), (kit_fora, WIDTH - 340)):
                halo = luz(620, 460, cor_visivel_em_escuro(kit["principal"], 110), 70)
                s.blit(halo, halo.get_rect(center=(x, 230)), special_flags=pygame.BLEND_RGB_ADD)
        else:
            fundo_menu(s, self.anim_t, kit_casa["principal"], kit_fora["principal"])

        # Cabeçalho
        texto(s, "SELEÇÃO DE EQUIPAS", 34, COR_TEXTO, (WIDTH // 2, 34), sombra=True)
        sub = ("Escolhe a tua equipa  •  o adversário escolhe a dele e vês a escolha em direto" if self.online_lado
               else "Escolhe a tua equipa e o adversário  •  as cores do equipamento e do ringue mudam com a escolha")
        texto(s, sub, 14, COR_TEXTO_SUAVE, (WIDTH // 2, 68), negrito=False)
        self.btn_voltar.draw(s, mpos)

        # Cartões principais
        dois = self.dois_jogadores
        if self.online_lado:
            adv = f"ADVERSÁRIO{' (' + self.adv_nome + ')' if self.adv_nome else ''}"
            tit_casa = "A TUA EQUIPA  •  CASA" if self.online_lado == "casa" else adv + "  •  CASA"
            tit_fora = "A TUA EQUIPA  •  FORA" if self.online_lado == "fora" else adv + "  •  FORA"
        else:
            tit_casa = "JOGADOR 1  •  CASA" if dois else "A TUA EQUIPA  •  CASA"
            tit_fora = "JOGADOR 2  •  VISITANTE" if dois else "ADVERSÁRIO  •  VISITANTE (IA)"
        self._desenhar_card(self.rect_casa, tit_casa, info_casa,
                            kit_casa, self.btn_casa_prev, self.btn_casa_next, virar=False)
        self._desenhar_card(self.rect_fora, tit_fora,
                            info_fora, kit_fora,
                            self.btn_fora_prev, self.btn_fora_next, virar=True)

        # VS + pré-visualização do ringue
        self._desenhar_centro(info_casa)

        # Separadores e grelha
        for i, (r, (nome, equipas)) in enumerate(zip(self.rects_abas, COMPETICOES)):
            ativa = i == self.aba
            tem_escolhida = any(EQUIPAS_LISTA.index(e) in (self.casa_idx, self.fora_idx) for e in equipas)
            pygame.draw.rect(s, (40, 80, 150) if ativa else (20, 32, 62), r, border_radius=8)
            borda = (110, 170, 255) if ativa else ((90, 120, 190) if r.collidepoint(mpos) else (45, 70, 130))
            pygame.draw.rect(s, borda, r, 1, border_radius=8)
            texto(s, nome, 13, COR_TEXTO if ativa else COR_TEXTO_SUAVE, r.center)
            if tem_escolhida and not ativa:
                pygame.draw.circle(s, (255, 205, 60), (r.right - 10, r.top + 7), 4)   # há uma equipa escolhida aqui
        texto(s, "clica numa equipa para a escolheres" if self.online_lado else
              "clique esquerdo = casa  •  direito = visitante", 11, (140, 170, 220),
              (self.rects_abas[-1].right + 16, self.rects_abas[-1].centery), ancora="midleft", negrito=False)
        for k, (eq_id, idx, r) in enumerate(self.grid_rects):
            self._desenhar_mini_card(eq_id, idx, r, mpos, k)

        if self.online_lado:
            self._desenhar_estado_online(s)
        else:
            # Jogadores e dificuldade
            if self.botoes_jog:
                texto(s, "JOGADORES  [J]", 14, (200, 220, 255),
                      ((self.botoes_jog[0].rect.left + self.botoes_jog[1].rect.right) // 2, 496))
            for b in self.botoes_jog:
                b.ativo = (b.acao == "2") == dois
                b.draw(s, mpos)
            if dois:
                texto(s, "OS DOIS NO MESMO PC", 14, (200, 220, 255), (WIDTH // 2 + 110, 496))
                texto(s, "Colegas e guarda-redes das duas equipas no nível normal", 13, (160, 195, 240),
                      (WIDTH // 2 + 110, 531), negrito=False)
                if comando.ligado():
                    ajuda = "O jogador 2 joga com o comando (o último ligado); o jogador 1 com o teclado ou o outro comando"
                else:
                    ajuda = ("Sem comando: J1 com WASD, Z, X, C, V, F e SHIFT esq.  •  J2 com as setas, "
                             "vírgula, ponto, hífen, CTRL dir., ENTER e SHIFT dir.")
                texto(s, ajuda, 13, (255, 200, 140), (WIDTH // 2, 568), negrito=False)
            else:
                texto(s, "DIFICULDADE DA IA", 14, (200, 220, 255), (WIDTH // 2, 496))
                for b in self.botoes_dif:
                    b.ativo = (b.acao == self.dificuldade)
                    if b.acao == "auto":
                        b.texto = DIFICULDADES["auto"]["nome"].upper()     # «AUTO 64%» (dificuldade_auto.py)
                    b.draw(s, mpos)
                desc = DIFICULDADES.get(self.dificuldade, {}).get("descricao", "")
                texto(s, desc, 13, (160, 195, 240), (WIDTH // 2, 568), negrito=False)

        # Botão principal (pulsa ligeiramente para chamar a atenção)
        if self.online_lado:
            self.btn_jogar.texto = "CANCELAR (À ESPERA)" if self.pronto else "ESTOU PRONTO"
            self.btn_jogar.ativo = self.pronto
        self.btn_jogar.draw(s, mpos, focado=(math.sin(self.anim_t * 3) > 0.6))
        if self.online_lado:
            texto(s, "← →  mudar a tua equipa   [Q/E] divisão   [1-8] escolher   [ENTER] pronto   [ESC] sair do jogo",
                  12, (110, 140, 190), (WIDTH // 2, 682), negrito=False)
            return

        texto(s, "[A/D] casa   [W/S] visitante   [Q/E] divisão   [1-8] escolher casa   [TAB] dificuldade   [J] jogadores   "
                 "[ENTER] começar   [ESC] voltar",
              12, (110, 140, 190), (WIDTH // 2, 682), negrito=False)

    def _desenhar_estado_online(self, s):
        """Online: quem já está pronto (em vez da dificuldade, que não existe no online)."""
        for lado, x in (("casa", WIDTH // 2 - 200), ("fora", WIDTH // 2 + 200)):
            meu = lado == self.online_lado
            pronto = self.pronto if meu else self.adv_pronto
            nome = "TU" if meu else (self.adv_nome or "ADVERSÁRIO")
            cor = (90, 230, 130) if pronto else (240, 200, 90)
            caixa = pygame.Rect(0, 0, 300, 44)
            caixa.center = (x, 520)
            pygame.draw.rect(s, (10, 16, 34), caixa, border_radius=22)
            pygame.draw.rect(s, cor, caixa, 2, border_radius=22)
            estado = "PRONTO" if pronto else "a escolher" + "." * (1 + int(self.anim_t * 2.5) % 3)
            texto(s, f"{nome}: {estado}", 17, cor, caixa.center)
        texto(s, "Cada um escolhe a sua equipa. O jogo começa quando os dois estiverem prontos.", 13,
              (160, 195, 240), (WIDTH // 2, 568), negrito=False)

    def _desenhar_card(self, rect, titulo, info, kit, btn_prev, btn_next, virar: bool):
        s = self.screen
        cor = info.get("cor_primaria", (20, 50, 120))
        mpos = pygame.mouse.get_pos()

        painel_vidro(s, rect, 12, 225, misturar(cor_visivel_em_escuro(cor), (255, 255, 255), 0.2))
        faixa_equipa(s, (rect.left, rect.top, rect.width, 38), cor)
        texto(s, titulo, 14, cor_texto_sobre(cor), (rect.centerx, rect.top + 19))

        # Emblema (esquerda) e jogador com o equipamento (direita)
        logo = carregar_logo_equipa(info["id"], (104, 104))
        if logo:
            s.blit(logo, logo.get_rect(center=(rect.left + 140, rect.top + 108)))
        cx_kit = rect.right - 140
        foco = luz(150, 46, (255, 240, 210), 90)
        s.blit(foco, foco.get_rect(center=(cx_kit, rect.top + 162)), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.ellipse(s, (6, 10, 22), (cx_kit - 34, rect.top + 156, 68, 12))
        jogador = sprite_equipamento(kit, 136, self.anim_t, virar=virar)
        s.blit(jogador, jogador.get_rect(midbottom=(cx_kit, rect.top + 166)))

        # Nome e detalhes
        texto(s, info["nome"], 24, COR_TEXTO, (rect.centerx, rect.top + 190))
        linha = f"{info['sigla']}   •   EQUIPAMENTO {'ALTERNATIVO' if kit['alternativo'] else 'PRINCIPAL'}"
        cor_linha = COR_DESTAQUE if kit["alternativo"] else (150, 185, 240)
        texto(s, linha, 12, cor_linha, (rect.centerx, rect.top + 216))

        # Amostras de cor: camisola e detalhes
        x0 = rect.centerx - 26
        amostra_cor(s, kit["principal"], (x0, rect.top + 228, 22, 14))
        amostra_cor(s, kit["secundaria"], (x0 + 30, rect.top + 228, 22, 14))

        lado_card = "casa" if btn_prev is self.btn_casa_prev else "fora"
        if self.online_lado and lado_card != self.online_lado:
            btn_prev = btn_next = None                # online: o cartão do adversário não se muda
        for btn, seta in ((btn_prev, "◄"), (btn_next, "►")):
            if btn is None:
                continue
            hover = btn.collidepoint(mpos)
            pygame.draw.rect(s, (35, 65, 130) if hover else (22, 38, 76), btn, border_radius=8)
            pygame.draw.rect(s, (110, 160, 255) if hover else (45, 80, 160), btn, 1, border_radius=8)
            texto(s, seta, 18, (255, 255, 255), btn.center)

    def _desenhar_centro(self, info_casa):
        s = self.screen
        cx = WIDTH // 2
        cy = 150
        pulso = 1.0 + 0.05 * math.sin(self.anim_t * 4.0)
        raio = int(36 * pulso)
        pygame.draw.circle(s, (22, 38, 76), (cx, cy), raio + 5)
        pygame.draw.circle(s, COR_DESTAQUE, (cx, cy), raio, 3)
        texto(s, "VS", 30, (255, 225, 70), (cx, cy))

        # Mini ringue com as linhas na cor da equipa da casa
        r = pygame.Rect(cx - 78, 222, 156, 88)
        cor_l = cor_linhas_campo(info_casa.get("cor_primaria", (30, 95, 210)))
        pygame.draw.rect(s, (235, 238, 245), r.inflate(8, 8), border_radius=18)
        pygame.draw.rect(s, (224, 178, 122), r, border_radius=14)
        for y in range(r.top + 6, r.bottom, 8):
            pygame.draw.line(s, (210, 165, 110), (r.left + 6, y), (r.right - 6, y), 1)
        pygame.draw.line(s, cor_l, (r.centerx, r.top + 2), (r.centerx, r.bottom - 2), 2)
        pygame.draw.circle(s, cor_l, r.center, 16, 2)
        pygame.draw.rect(s, cor_l, (r.left + 14, r.centery - 24, 26, 48), 2)
        pygame.draw.rect(s, cor_l, (r.right - 40, r.centery - 24, 26, 48), 2)
        texto(s, "RINGUE DA CASA", 11, (170, 200, 255), (cx, r.bottom + 18))

    def _desenhar_mini_card(self, eq_id, idx, r, mpos, k: int = 0):
        s = self.screen
        info = obter_info_equipa(eq_id)
        e_casa, e_fora = idx == self.casa_idx, idx == self.fora_idx
        hover = r.collidepoint(mpos)

        if e_casa:
            bg, borda, bw = (20, 50, 110), (80, 170, 255), 3
        elif e_fora:
            bg, borda, bw = (80, 20, 30), (255, 90, 100), 3
        elif hover:
            bg, borda, bw = (25, 40, 75), (140, 190, 255), 2
        else:
            bg, borda, bw = None, (45, 70, 120), 1

        sobe = -3 if hover else 0
        rr = r.move(0, sobe)
        if bg is None:
            painel_vidro(s, rr, 10, 215, borda)
        else:
            pygame.draw.rect(s, bg, rr, border_radius=10)
            if e_casa or e_fora:
                brilho = luz(rr.width + 40, rr.height + 30, borda, 60)
                s.blit(brilho, brilho.get_rect(center=rr.center), special_flags=pygame.BLEND_RGB_ADD)
        # Faixa inferior com as cores do clube
        cor_p, cor_s = info.get("cor_primaria", (40, 40, 40)), info.get("cor_secundaria", (255, 255, 255))
        pygame.draw.rect(s, cor_p, (rr.left + 10, rr.bottom - 7, rr.width // 2 - 10, 3))
        pygame.draw.rect(s, cor_s, (rr.centerx, rr.bottom - 7, rr.width // 2 - 10, 3))
        pygame.draw.rect(s, borda, rr, bw, border_radius=10)

        logo = carregar_logo_equipa(eq_id, (42, 42))
        if logo:
            s.blit(logo, logo.get_rect(center=(rr.centerx, rr.top + 28)))
        texto(s, info["sigla"], 12, (255, 255, 255), (rr.centerx, rr.bottom - 32))

        if e_casa:
            etiqueta, cor_et = "CASA", (110, 200, 255)
        elif e_fora:
            etiqueta, cor_et = "FORA", (255, 130, 130)
        else:
            etiqueta, cor_et = f"#{k + 1}", (90, 120, 170)
        texto(s, etiqueta, 11, cor_et, (rr.centerx, rr.bottom - 17))


# ====================================================================== #
# Menu de Pausa                                                          #
# ====================================================================== #

class MenuPausa:
    """
    Pausa: o jogo fica desfocado por trás, com um painel de vidro, o resultado e o tempo
    num marcador pequeno e botões grandes com ícones (os mesmos do menu principal).
    """

    def __init__(self, screen: pygame.Surface, modo_carreira: bool = False, modo_teste: bool = False,
                 modo_online: bool = False, tutorial: bool = False, obrigatorio: bool = False):
        self.screen = screen
        self.t = 0.0
        self.modo_carreira = modo_carreira
        self.modo_teste = modo_teste
        self.modo_online = modo_online
        self._fundo = None                     # imagem desfocada do jogo (feita no primeiro desenho)
        if modo_online:
            # Online o jogo não pára (o outro jogador continua a jogar): só se pode voltar ou sair
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("ABANDONAR O JOGO", "menu", (150, 110, 255), "casa"),
                     ("SAIR DO JOGO", "sair", (230, 70, 70), "sair")]
        elif obrigatorio:
            # Tutorial da conta nova: não se pode saltar missões nem ir para o menu (só sair do jogo)
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("DEFINIÇÕES", "controlos", (50, 140, 255), "engrenagem"),
                     ("SAIR DO JOGO", "sair", (230, 70, 70), "sair")]
        elif tutorial:
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("SALTAR A MISSÃO", "saltar", (255, 180, 40), "recomecar"),
                     ("DEFINIÇÕES", "controlos", (50, 140, 255), "engrenagem"),
                     ("MENU PRINCIPAL", "menu", (150, 110, 255), "casa")]
        elif modo_teste:
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("DEFINIÇÕES", "controlos", (50, 140, 255), "engrenagem"),
                     ("MENU PRINCIPAL", "menu", (150, 110, 255), "casa"),
                     ("SAIR DO JOGO", "sair", (230, 70, 70), "sair")]
        elif modo_carreira:
            # No modo carreira não há "reiniciar": desistir volta ao campeonato e o jogo não conta
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("DEFINIÇÕES", "controlos", (50, 140, 255), "engrenagem"),
                     ("DESISTIR DO JOGO", "desistir", (255, 180, 40), "recomecar"),
                     ("MENU PRINCIPAL", "menu", (150, 110, 255), "casa"),
                     ("SAIR DO JOGO", "sair", (230, 70, 70), "sair")]
        else:
            itens = [("CONTINUAR", "continuar", (40, 190, 100), "jogar"),
                     ("REINICIAR PARTIDA", "reiniciar", (255, 180, 40), "recomecar"),
                     ("DEFINIÇÕES", "controlos", (50, 140, 255), "engrenagem"),
                     ("MENU PRINCIPAL", "menu", (150, 110, 255), "casa"),
                     ("SAIR DO JOGO", "sair", (230, 70, 70), "sair")]
        n = len(itens)
        # No modo teste não há estatísticas da partida (só os remates, que já aparecem em cima)
        self.com_stats = not modo_teste
        extra = 104 if self.com_stats else 0
        altura = 178 + extra + n * 58
        self.caixa = pygame.Rect(WIDTH // 2 - 230, (HEIGHT - altura) // 2 - 10, 460, altura)
        y0 = self.caixa.top + 164 + extra
        self.lista = ListaBotoes([BotaoMenu((WIDTH // 2 - 195, y0 + i * 58, 390, 50), titulo, "", acao, cor, ic,
                                            seta=(i == 0), tamanho=19)
                                  for i, (titulo, acao, cor, ic) in enumerate(itens)])
        self._titulo = titulo_estilizado("PAUSA", fontes.SysFont("Arial Black", 44), (255, 255, 255),
                                         (170, 200, 255), contorno=4)

    def handle_event(self, event) -> str | None:
        if event.type == pygame.QUIT:
            return "sair"
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_p):
            return "continuar"
        return self.lista.handle_event(event)

    def update(self, dt: float):
        self.t += dt
        for i, b in enumerate(self.lista.botoes):
            b.animar(dt, i == self.lista.foco)

    def draw(self, game):
        s = self.screen
        if self.modo_online:
            # O jogo continua por trás: desfoca-se o frame atual (não uma imagem parada)
            escurecer_ecra(s, 150)
        else:
            if self._fundo is None:
                self._fundo = fundo_desfocado(s)
            s.blit(self._fundo, (0, 0))
        caixa = self.caixa
        painel_vidro(s, caixa, 20, 238, (90, 130, 210))
        s.blit(self._titulo, self._titulo.get_rect(center=(WIDTH // 2, caixa.top + 46)))

        # Marcador pequeno: emblemas, resultado e tempo
        info_c = obter_info_equipa(game.equipa_casa_id)
        info_f = obter_info_equipa(game.equipa_fora_id)
        pilula = pygame.Rect(0, 0, 330, 46)
        pilula.center = (WIDTH // 2, caixa.top + 104)
        pygame.draw.rect(s, (8, 12, 26), pilula, border_radius=23)
        pygame.draw.rect(s, (70, 100, 160), pilula, 1, border_radius=23)
        for eq, x in ((game.equipa_casa_id, pilula.left + 28), (game.equipa_fora_id, pilula.right - 28)):
            logo = carregar_logo_equipa(eq, (32, 32))
            if logo:
                s.blit(logo, logo.get_rect(center=(x, pilula.centery)))
        if self.modo_teste and getattr(game, "teste_variante", "") == "tutorial":
            texto(s, f"TUTORIAL  •  missão {game.teste.get('missao', 1)}", 17, COR_DESTAQUE, pilula.center)
        elif self.modo_teste:
            t = game.teste
            pct = round(100 * t["golos"] / t["remates"]) if t["remates"] else 0
            texto(s, f"{t['golos']} golos  /  {t['remates']} remates", 17, COR_DESTAQUE, pilula.center)
            texto(s, f"MODO TESTE  •  {pct}% de golos  •  defesas {t['defesas']}  •  fora/poste {t['fora']}", 12,
                  COR_TEXTO_SUAVE, (WIDTH // 2, caixa.top + 140), negrito=False)
        else:
            mins, segs = divmod(max(0, int(game.tempo_restante)), 60)
            texto(s, f"{info_c['sigla']}   {game.golos_azul}  -  {game.golos_vermelho}   {info_f['sigla']}", 19,
                  (255, 255, 255), pilula.center)
            texto(s, f"{game.parte}.ª parte  •  faltam {mins:02d}:{segs:02d}", 12, COR_TEXTO_SUAVE,
                  (WIDTH // 2, caixa.top + 140), negrito=False)
        if self.com_stats:
            pygame.draw.line(s, (45, 65, 115), (caixa.left + 40, caixa.top + 156), (caixa.right - 40, caixa.top + 156))
            desenhar_estatisticas(s, game, WIDTH // 2, caixa.top + 172, 300, 23, sem=("Remates à baliza",))

        self.lista.draw(s)
        if self.modo_carreira:
            texto(s, "Se desistires, o jogo não conta e podes jogá-lo outra vez.", 12, COR_TEXTO_SUAVE,
                  (WIDTH // 2, caixa.bottom + 18), negrito=False)
        elif self.modo_online:
            texto(s, "Jogo online: o jogo não pára enquanto estás neste menu.", 12, COR_TEXTO_SUAVE,
                  (WIDTH // 2, caixa.bottom + 18), negrito=False)
        texto(s, "↑ ↓  escolher     ENTER  confirmar     ESC  continuar", 12, (120, 145, 195),
              (WIDTH // 2, HEIGHT - 22), negrito=False)


# ====================================================================== #
# Fim de Jogo                                                            #
# ====================================================================== #

class EcraFimJogo:
    """
    Fim do jogo: o jogo desfocado por trás, cada equipa do seu lado com as suas cores,
    o resultado ao centro, "VENCEDOR" por cima de quem ganhou e confetes quando ganhas.
    """

    def __init__(self, screen: pygame.Surface, modo_carreira: bool = False, jornada: int | None = None,
                 jogador: dict | None = None, online: str | None = None):
        self.screen = screen
        self.t = 0.0
        self.modo_carreira = modo_carreira
        self.jornada = jornada
        self.jogador = jogador          # carreira de jogador: {"nome", "nota", "golos", "assistencias", ...}
        self.online = online            # None, "anfitriao" ou "convidado"
        self._fundo = None
        self._confetes = None
        self.caixa = pygame.Rect(WIDTH // 2 - 460, 62, 920, 586)
        y, bh = self.caixa.bottom - 84, 58
        cx = WIDTH // 2
        if online:
            # Jogo online: REVANCHE (os dois têm de carregar; revanche.py) e sair. Só o anfitrião muda as equipas.
            bw = 270
            botoes = [BotaoMenu((cx - bw - bw // 2 - 14, y, bw, bh), "REVANCHE", "", "revanche", (40, 190, 100),
                                "recomecar", seta=False, tamanho=19)]
            if online == "anfitriao":
                botoes.append(BotaoMenu((cx - bw // 2, y, bw, bh), "MUDAR EQUIPAS", "", "equipas", (50, 140, 255),
                                        "jogador", seta=False, tamanho=19))
            botoes.append(BotaoMenu((cx + bw // 2 + 14, y, bw, bh), "SAIR DO ONLINE", "", "menu", (150, 110, 255),
                                    "casa", seta=False, tamanho=19))
            self.lista = ListaBotoes(botoes)
        elif modo_carreira:
            # O resultado conta para o campeonato: só se pode continuar
            self.lista = ListaBotoes([
                BotaoMenu((cx - 210, y, 420, bh), "CONTINUAR", f"O resultado conta  •  {jornada}",
                          "continuar", (40, 190, 100), "jogar")])
        else:
            bw = 270
            self.lista = ListaBotoes([
                BotaoMenu((cx - bw - bw // 2 - 14, y, bw, bh), "JOGAR DE NOVO", "", "reiniciar", (40, 190, 100),
                          "recomecar", seta=False, tamanho=19),
                BotaoMenu((cx - bw // 2, y, bw, bh), "MUDAR EQUIPAS", "", "equipas", (50, 140, 255), "jogador",
                          seta=False, tamanho=19),
                BotaoMenu((cx + bw // 2 + 14, y, bw, bh), "MENU PRINCIPAL", "", "menu", (150, 110, 255), "casa",
                          seta=False, tamanho=19),
            ])
        self._titulo = titulo_estilizado("FIM DO JOGO", fontes.SysFont("Arial Black", 46), (255, 255, 255),
                                         (170, 200, 255), contorno=4)
        # Separadores RESUMO | ESTATÍSTICAS (tecla TAB ou clique)
        self.vista = "resumo"
        self.rects_vista = [(v, pygame.Rect(self.caixa.right - 268 + k * 126, self.caixa.top + 16, 120, 28))
                            for k, v in enumerate(("resumo", "estatisticas"))]

    def handle_event(self, event) -> str | None:
        if event.type == pygame.QUIT:
            return "sair"
        if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
            self.vista = "estatisticas" if self.vista == "resumo" else "resumo"
            return "mover"
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for v, r in self.rects_vista:
                if r.collidepoint(event.pos):
                    self.vista = v
                    return "mover"
        if event.type == pygame.KEYDOWN and self.online:
            if event.key == pygame.K_r:
                return "revanche"
            if event.key == pygame.K_ESCAPE:
                return "menu"
        if event.type == pygame.KEYDOWN and self.modo_carreira:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
                return "continuar"
            return None
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                return "reiniciar"
            if event.key == pygame.K_ESCAPE:
                return "menu"
            # Botões estão lado a lado: esquerda/direita também navegam
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.lista.foco = (self.lista.foco - 1) % len(self.lista.botoes)
                return None
            if event.key in (pygame.K_RIGHT, pygame.K_d):
                self.lista.foco = (self.lista.foco + 1) % len(self.lista.botoes)
                return None
        return self.lista.handle_event(event)

    def update(self, dt: float):
        self.t += dt
        for i, b in enumerate(self.lista.botoes):
            b.animar(dt, i == self.lista.foco)
        if self._confetes:
            for c in self._confetes:
                c[1] += c[2] * dt
                c[0] += math.sin(self.t * 2 + c[4]) * 30 * dt
                if c[1] > HEIGHT + 10:
                    c[1] = -10

    def _criar_confetes(self, cores):
        rnd = random.Random(5)
        self._confetes = [[rnd.uniform(0, WIDTH), rnd.uniform(-HEIGHT, 0), rnd.uniform(60, 150),
                           rnd.choice(cores), rnd.uniform(0, 6.3), rnd.choice((6, 8, 10))] for _ in range(120)]

    def _lado(self, s, game, equipa, info, kit, cx, virar, venceu, perdeu):
        caixa = self.caixa
        cor = kit["principal"]
        zona = pygame.Rect(0, 0, 320, 330)
        zona.center = (cx, caixa.top + 268)
        # Luz com a cor da equipa por trás (mais forte em quem ganhou)
        halo = luz(420, 380, cor_visivel_em_escuro(cor, 120), 130 if venceu else 80)
        s.blit(halo, halo.get_rect(center=zona.center), special_flags=pygame.BLEND_RGB_ADD)
        if venceu:
            fita = pygame.Rect(0, 0, 150, 30)
            fita.center = (cx, caixa.top + 128)
            pygame.draw.rect(s, COR_DESTAQUE, fita, border_radius=15)
            texto(s, "VENCEDOR", 15, (30, 22, 5), fita.center)
        logo = carregar_logo_equipa(info["id"], (118, 118))
        dx = -48 if not virar else 48
        if logo:
            s.blit(logo, logo.get_rect(center=(cx + dx, caixa.top + 220)))
        pygame.draw.ellipse(s, (4, 6, 14), (cx - dx - 34, caixa.top + 272, 68, 12))
        jog = sprite_equipamento(kit, 140, self.t, virar=virar)
        s.blit(jog, jog.get_rect(midbottom=(cx - dx, caixa.top + 280)))
        texto(s, info["nome"], 24, COR_TEXTO, (cx, caixa.top + 312), sombra=True)
        # Marcadores da equipa (nome e minuto), os golos do mesmo jogador juntos
        por_jogador = {}
        for m in getattr(game, "marcadores", []):
            if m["equipa"] == equipa:
                por_jogador.setdefault(m["nome"] or "Golo", []).append(f"{m['minuto']}'")
        for k, (nome, minutos) in enumerate(list(por_jogador.items())[:4]):
            texto(s, f"{nome}  {', '.join(minutos)}", 13, COR_TEXTO_SUAVE, (cx, caixa.top + 340 + k * 19),
                  negrito=False)
        if perdeu:
            # Quem perdeu fica um pouco mais escuro
            zona_s = pygame.Rect(0, 0, 330, 290)
            zona_s.center = (cx, caixa.top + 262)
            sombra = pygame.Surface(zona_s.size, pygame.SRCALPHA)
            pygame.draw.rect(sombra, (5, 8, 20, 60), sombra.get_rect(), border_radius=24)
            s.blit(sombra, zona_s)

    def _separadores(self, s):
        mpos = pygame.mouse.get_pos()
        for v, r in self.rects_vista:
            ativo = self.vista == v
            pygame.draw.rect(s, (40, 110, 220) if ativo else ((34, 48, 86) if r.collidepoint(mpos) else (20, 30, 58)),
                             r, border_radius=15)
            pygame.draw.rect(s, (140, 180, 255) if ativo else (70, 90, 140), r, 1, border_radius=15)
            texto(s, "RESUMO" if v == "resumo" else "ESTATÍSTICAS", 13,
                  (255, 255, 255) if ativo else COR_TEXTO_SUAVE, r.center)

    def _draw_estatisticas(self, s, game):
        """Vista ESTATÍSTICAS: mapa dos remates, melhor em campo, barras das equipas e cada jogador."""
        from estatisticas import desenhar_mapa_remates
        caixa = self.caixa
        info_c = obter_info_equipa(game.equipa_casa_id)
        info_f = obter_info_equipa(game.equipa_fora_id)
        cor_c = cor_visivel_em_escuro(game.kit_casa["principal"], 140)
        cor_f = cor_visivel_em_escuro(game.kit_fora["principal"], 140)
        texto(s, f"{info_c['nome']}   {game.golos_azul} - {game.golos_vermelho}   {info_f['nome']}", 22,
              (255, 255, 255), (WIDTH // 2, caixa.top + 100), sombra=True)
        # Mapa dos remates (à esquerda)
        mapa = pygame.Rect(caixa.left + 40, caixa.top + 150, 420, 214)
        desenhar_mapa_remates(s, game, mapa, cor_c, cor_f)
        # Melhor em campo (à direita, em cima)
        col = pygame.Rect(caixa.left + 500, caixa.top + 138, caixa.width - 540, 74)
        melhor = game.melhor_em_campo() if hasattr(game, "melhor_em_campo") else None
        pygame.draw.rect(s, (40, 32, 10), col, border_radius=14)
        pygame.draw.rect(s, COR_DESTAQUE, col, 2, border_radius=14)
        texto(s, "MELHOR EM CAMPO", 12, COR_DESTAQUE, (col.left + 18, col.top + 16), ancora="midleft")
        if melhor:
            nome, equipa, nota, st = melhor
            cor = cor_c if equipa == "azul" else cor_f
            texto(s, nome, 22, (255, 255, 255), (col.left + 18, col.top + 42), ancora="midleft", sombra=True)
            texto(s, f"{st['golos']} golos  •  {st['remates']} remates  •  {st['passes']} passes  •  "
                     f"{st['recuperacoes']} recuperações", 11, (225, 215, 180), (col.left + 18, col.top + 62),
                  ancora="midleft", negrito=False)
            nota_txt = f"{nota:.1f}".replace(".", ",")
            pygame.draw.circle(s, cor, (col.right - 38, col.centery), 24)
            texto(s, nota_txt, 18, (255, 255, 255), (col.right - 38, col.centery), sombra=True)
        else:
            texto(s, "Ninguém se destacou neste jogo", 15, COR_TEXTO_SUAVE, (col.left + 18, col.top + 44),
                  ancora="midleft", negrito=False)
        # Barras das equipas
        desenhar_estatisticas(s, game, col.centerx, caixa.top + 246, col.width - 40, 26)
        # Os jogadores de cada equipa (os que mais fizeram)
        y0 = caixa.top + 400
        for equipa, info, cor, x in (("azul", info_c, cor_c, caixa.left + 40), ("vermelho", info_f, cor_f, caixa.left + 480)):
            texto(s, info["nome"].upper(), 12, cor, (x, y0), ancora="midleft")
            texto(s, "G   R   P   REC", 11, COR_TEXTO_SUAVE, (x + 400, y0), ancora="midright", negrito=False)
            jogadores = game.jogadores_da_equipa(equipa) if hasattr(game, "jogadores_da_equipa") else []
            for k, (nome, st) in enumerate(jogadores):
                yy = y0 + 21 + k * 19
                texto(s, nome, 13, (220, 230, 250), (x, yy), ancora="midleft", negrito=False)
                texto(s, f"{st['golos']}   {st['remates']}   {st['passes']}   {st['recuperacoes']}", 13,
                      (220, 230, 250), (x + 400, yy), ancora="midright", negrito=False)
            if not jogadores:
                texto(s, "sem dados", 12, COR_TEXTO_SUAVE, (x, y0 + 21), ancora="midleft", negrito=False)

    def draw(self, game):
        s = self.screen
        if self._fundo is None:
            self._fundo = fundo_desfocado(s, 120)
            # Confetes quando ganhas (online, o convidado joga com a equipa de fora)
            ga_, gv_ = game.golos_azul, game.golos_vermelho
            pen_ = getattr(game, "penaltis_resultado", None)
            if pen_ and ga_ == gv_:
                ga_, gv_ = pen_
            if self.online == "convidado":
                ganhei, kit = gv_ > ga_, game.kit_fora
            else:
                ganhei, kit = ga_ > gv_, game.kit_casa
            if ganhei:
                self._criar_confetes([kit["principal"], kit["secundaria"], COR_DESTAQUE, (255, 255, 255)])
        s.blit(self._fundo, (0, 0))
        caixa = self.caixa
        painel_vidro(s, caixa, 22, 236, (90, 130, 210))
        s.blit(self._titulo, self._titulo.get_rect(center=(WIDTH // 2, caixa.top + 46)))
        self._separadores(s)
        if self.vista == "estatisticas":
            self._draw_estatisticas(s, game)
            self._draw_fundo_ecra(s)
            return

        info_c = obter_info_equipa(game.equipa_casa_id)
        info_f = obter_info_equipa(game.equipa_fora_id)
        kit_c, kit_f = game.kit_casa, game.kit_fora
        ga, gv = game.golos_azul, game.golos_vermelho
        pen = getattr(game, "penaltis_resultado", None)
        # Quem ganhou (nos penáltis, se o jogo acabou empatado)
        da, dv = (pen if pen and ga == gv else (ga, gv))
        self._lado(s, game, "azul", info_c, kit_c, caixa.left + 200, False, da > dv, da < dv)
        self._lado(s, game, "vermelho", info_f, kit_f, caixa.right - 200, True, dv > da, dv < da)

        # Resultado ao centro, com um brilho por trás
        brilho = luz(300, 200, (120, 160, 255), 60)
        s.blit(brilho, brilho.get_rect(center=(WIDTH // 2, caixa.top + 228)), special_flags=pygame.BLEND_RGB_ADD)
        texto(s, f"{ga}", 78, (255, 255, 255), (WIDTH // 2 - 62, caixa.top + 222), sombra=True)
        texto(s, "-", 60, COR_TEXTO_SUAVE, (WIDTH // 2, caixa.top + 218))
        texto(s, f"{gv}", 78, (255, 255, 255), (WIDTH // 2 + 62, caixa.top + 222), sombra=True)

        if pen and ga == gv:
            texto(s, f"{pen[0]} - {pen[1]} nos penáltis", 18, COR_DESTAQUE, (WIDTH // 2, caixa.top + 270))
        elif getattr(game, "prolongamento", False):
            texto(s, "após prolongamento", 15, COR_TEXTO_SUAVE, (WIDTH // 2, caixa.top + 270))
        extra = " NOS PENÁLTIS" if pen and ga == gv else ""
        if da > dv:
            msg, cor = f"VITÓRIA DO {info_c['nome'].upper()}{extra}!", cor_visivel_em_escuro(kit_c["principal"], 140)
        elif dv > da:
            msg, cor = f"VITÓRIA DO {info_f['nome'].upper()}{extra}!", cor_visivel_em_escuro(kit_f["principal"], 140)
        else:
            msg, cor = "EMPATE!", COR_DESTAQUE
        texto(s, msg, 28, cor, (WIDTH // 2, caixa.top + 442), sombra=True)
        # Estatísticas da partida entre as duas equipas
        desenhar_estatisticas(s, game, WIDTH // 2, caixa.top + 298, 172, 25)

        if self.jogador:
            j = self.jogador
            from carreira_jogador_menu import cor_nota
            nota = f"{j['nota']:.1f}".replace(".", ",")
            linha = (f"{j['nome']}  •  NOTA {nota}  •  {j['golos']} golo(s)  •  "
                     f"{j['assistencias']} assist.  •  {j['passes']} passes certos")
            pil = pygame.Rect(0, 0, fonte(15).size(linha)[0] + 40, 32)
            pil.center = (WIDTH // 2, caixa.top + 96)
            pygame.draw.rect(s, (8, 12, 26), pil, border_radius=16)
            pygame.draw.rect(s, cor_nota(j["nota"]), pil, 2, border_radius=16)
            texto(s, linha, 15, cor_nota(j["nota"]), pil.center)
        elif self.modo_carreira:
            texto(s, f"MODO CARREIRA  •  {self.jornada}", 14, COR_DESTAQUE, (WIDTH // 2, caixa.top + 96))
        elif getattr(game, "_auto_mudanca", None):
            antes, depois = game._auto_mudanca           # dificuldade AUTO (dificuldade_auto.py)
            seta = "sobe" if depois > antes else ("desce" if depois < antes else "fica")
            texto(s, f"DIFICULDADE AUTO  •  a IA {seta}: {antes} % → {depois} %", 14, (190, 150, 255),
                  (WIDTH // 2, caixa.top + 96))
        elif self.online:
            rev = game.rev_texto() if hasattr(game, "rev_texto") else None      # revanche.py
            msg = rev or "JOGO ONLINE  •  carrega em REVANCHE para jogarem outra vez com os clubes trocados"
            texto(s, msg, 14, (120, 230, 150) if rev else COR_DESTAQUE, (WIDTH // 2, caixa.top + 96))

        self._draw_fundo_ecra(s)

    def _draw_fundo_ecra(self, s):
        """Botões de baixo, a linha das teclas e os confetes (as duas vistas)."""
        self.lista.draw(s)
        if self.online:
            dica = "← →  escolher     ENTER  confirmar     R  revanche     TAB  estatísticas     ESC  sair do online"
        elif self.modo_carreira:
            dica = "ENTER  continuar     TAB  estatísticas"
        else:
            dica = "← →  escolher     ENTER  confirmar     R  jogar de novo     TAB  estatísticas     ESC  menu principal"
        texto(s, dica, 12, (120, 145, 195), (WIDTH // 2, HEIGHT - 22), negrito=False)
        if self._confetes:
            for x, y, _v, cor, fase, tam in self._confetes:
                larg = max(2, abs(round(tam * math.cos(self.t * 5 + fase))))
                pygame.draw.rect(s, cor, (int(x), int(y), larg, tam))
