"""
Ecrã de carregamento: aparece logo que a janela abre, enquanto o jogo prepara os sons, o ringue,
os jogadores e os menus. A barra avança com o que está mesmo a ser carregado (Game.__init__ chama
passo() entre cada parte). No fim pede uma tecla e o menu principal aparece com um fade.
"""
import math
import random
import time

import pygame

import teclado

import fontes
from settings import WIDTH, HEIGHT, VERSAO_JOGO
from componentes import texto
from graficos import emblema_sticks, gradiente_radial, cone_luz, vinheta, titulo_estilizado

DICAS = [
    "Na bola de saída o jogo só começa quando passas ou rematas.",
    "Carrega em {remate} perto da baliza para fazeres uma stickada na primeira pessoa.",
    "Com {finta} fazes uma finta e com {roleta} a roleta.",
    "Num livre as setas escolhem o colega que recebe o passe.",
    "Dois cartões azuis no mesmo jogo dão vermelho.",
    "Na Equipa de Sonho os pontos vêm dos jogos reais do campeonato.",
    "Na carreira de jogador a forma e a moral mudam os teus atributos.",
    "Podes jogar com um comando: o botão A passa e o B remata.",
    "Com {trocar} passas a controlar o colega mais perto da bola.",
    "Joga com um amigo no mesmo PC ou online.",
    "O sprint cansa: carrega em {substituir} para trocar o jogador mais cansado.",
    "A perder? Carrega em {tatica} para a pressão alta (mas cansa mais).",
    "Nas definições podes escolher as teclas, por exemplo WASD para mexer e J, K, L para jogar.",
]
TEMPO_DICA = 3.8          # segundos que cada dica fica no ecrã
LARG_BARRA = 520


class EcraCarregamento:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.t0 = time.perf_counter()
        self.alvo = 0.0                 # progresso real (0 a 1)
        self.mostrado = 0.0             # progresso desenhado (vai atrás do real, para andar suave)
        self.texto_passo = "A abrir o pavilhão"
        self.pronto = False
        self.fechar = False             # o jogador fechou a janela durante o carregamento
        self._dicas = [teclado.formatar(d) for d in DICAS]
        random.shuffle(self._dicas)
        self._fundo = self._criar_fundo()
        self._feixe = cone_luz(300, 820, (190, 215, 255), 6, 30)
        self._emblema = emblema_sticks(150)
        self._halo = gradiente_radial(420, 420, (70, 130, 255), 120)
        self._titulo = titulo_estilizado("STICKMANIA", fontes.SysFont("Arial Black", 78),
                                         (255, 255, 255), (170, 200, 255), contorno=5,
                                         cor_brilho=(60, 120, 255))
        self._vinheta = vinheta(WIDTH, HEIGHT, 150)
        self._ultimo = time.perf_counter()

    @staticmethod
    def _criar_fundo() -> pygame.Surface:
        """Azul-escuro do pavilhão às escuras, um pouco mais claro em baixo (o piso)."""
        s = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            k = y / HEIGHT
            cor = (int(8 + 14 * k), int(12 + 20 * k), int(28 + 34 * k))
            pygame.draw.line(s, cor, (0, y), (WIDTH, y))
        return s

    # ------------------------------------------------------------------ #
    def passo(self, progresso: float, txt: str):
        """Chamado entre cada parte do carregamento: mostra o progresso e não deixa a janela 'congelar'."""
        self.alvo = max(self.alvo, progresso)
        self.texto_passo = txt
        self._eventos()
        self._desenhar()
        pygame.display.flip()

    def _eventos(self) -> bool:
        """Devolve True se o jogador carregou numa tecla ou clicou (para começar)."""
        carregou = False
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.fechar = True
            elif e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.JOYBUTTONDOWN):
                carregou = True
        return carregou

    def esperar(self, clock: pygame.time.Clock) -> pygame.Surface | None:
        """
        Fim do carregamento: a barra acaba de encher e espera por uma tecla.
        Devolve a última imagem (para o fade para o menu), ou None se a janela foi fechada.
        """
        self.alvo = 1.0
        self.texto_passo = "Tudo pronto!"
        while not self.fechar:
            clock.tick(60)
            carregou = self._eventos()
            self.pronto = self.mostrado > 0.995
            self._desenhar()
            pygame.display.flip()
            if carregou and self.pronto:
                return self.screen.copy()
        return None

    # ------------------------------------------------------------------ #
    def _desenhar(self):
        agora = time.perf_counter()
        dt = min(0.1, agora - self._ultimo)
        self._ultimo = agora
        t = agora - self.t0
        self.mostrado += (self.alvo - self.mostrado) * min(1.0, dt * 6)
        if self.alvo >= 1.0 and self.alvo - self.mostrado < 0.004:
            self.mostrado = 1.0
        s = self.screen
        s.blit(self._fundo, (0, 0))

        # Dois projetores a varrer o pavilhão devagar (como no menu)
        for x0, fase in ((190, 0.0), (WIDTH - 190, 2.3)):
            ang = 18 * math.sin(t * 0.5 + fase)
            feixe = pygame.transform.rotate(self._feixe, round(ang, 1))
            dx = math.sin(math.radians(ang)) * 410
            s.blit(feixe, feixe.get_rect(center=(x0 - dx, -50 + 410 * math.cos(math.radians(ang)))),
                   special_flags=pygame.BLEND_RGB_ADD)

        # Emblema: entra a crescer e depois "respira" devagar, com um halo por trás
        cx = WIDTH // 2
        entrada = min(1.0, t / 0.6)
        escala = (1 - (1 - entrada) ** 3) * (1 + 0.03 * math.sin(t * 2.2))
        halo = self._halo.copy()
        halo.set_alpha(int(255 * entrada * (0.75 + 0.25 * math.sin(t * 2.2))))
        s.blit(halo, halo.get_rect(center=(cx, 190)))
        if escala > 0.02:
            em = pygame.transform.rotozoom(self._emblema, 0, escala)
            s.blit(em, em.get_rect(center=(cx, 190)))

        # Título e subtítulo
        tit = self._titulo.copy()
        tit.set_alpha(int(255 * min(1.0, max(0.0, (t - 0.2) / 0.5))))
        s.blit(tit, tit.get_rect(center=(cx, 345)))
        texto(s, "HÓQUEI EM PATINS", 18, (150, 175, 225), (cx, 405))

        self._desenhar_barra(s, cx, 470, t)
        self._desenhar_dica(s, cx, 585, t)

        s.blit(self._vinheta, (0, 0))
        texto(s, "Projeto PAP  •  Vasco Andreia e Rafael Silveira", 13, (110, 128, 170),
              (cx, HEIGHT - 22), negrito=False)
        texto(s, f"versão {VERSAO_JOGO}", 13, (90, 105, 145), (WIDTH - 20, HEIGHT - 22), "midright", negrito=False)

    def _desenhar_barra(self, s, cx, y, t):
        caixa = pygame.Rect(0, 0, LARG_BARRA, 14)
        caixa.center = (cx, y)
        pygame.draw.rect(s, (14, 20, 40), caixa.inflate(6, 6), border_radius=10)
        pygame.draw.rect(s, (60, 80, 130), caixa.inflate(6, 6), 2, border_radius=10)
        cheio = round(LARG_BARRA * self.mostrado)
        if cheio > 2:
            barra = pygame.Rect(caixa.x, caixa.y, cheio, caixa.height)
            pygame.draw.rect(s, (235, 120, 25), barra, border_radius=7)
            pygame.draw.rect(s, (255, 175, 80), (barra.x + 3, barra.y + 2, max(0, cheio - 6), 4), border_radius=2)
        # A bola de hóquei rola na ponta da barra
        bx, by = caixa.x + cheio, caixa.centery
        pygame.draw.circle(s, (20, 10, 4), (bx, by), 12)
        pygame.draw.circle(s, (255, 140, 30), (bx, by), 10)
        a = cheio / 10.0                          # o brilho roda com a bola
        pygame.draw.circle(s, (255, 215, 150), (bx + round(4 * math.cos(a)), by + round(4 * math.sin(a))), 3)

        if self.pronto:
            k = 0.5 + 0.5 * math.sin(t * 4.0)
            cor = (int(200 + 55 * k), int(205 + 45 * k), 255)
            texto(s, "PRIME QUALQUER TECLA PARA COMEÇAR", 20, cor, (cx, y + 42))
        else:
            pontos = "." * (int(t * 3) % 4)
            texto(s, f"{self.texto_passo}{pontos}", 15, (190, 205, 240), (caixa.x, y + 34), "midleft", negrito=False)
            texto(s, f"{int(self.mostrado * 100)}%", 15, (255, 190, 110), (caixa.right, y + 34), "midright")

    def _desenhar_dica(self, s, cx, y, t):
        i = int(t // TEMPO_DICA) % len(self._dicas)
        fase = (t % TEMPO_DICA) / TEMPO_DICA
        alpha = min(1.0, fase / 0.12, (1 - fase) / 0.12)
        dica = self._dicas[i]
        f = fontes.SysFont("Arial", 16)
        img = f.render(dica, True, (220, 228, 250))
        caixa = pygame.Rect(0, 0, img.get_width() + 130, 40)
        caixa.center = (cx, y)
        camada = pygame.Surface(caixa.size, pygame.SRCALPHA)
        pygame.draw.rect(camada, (20, 30, 60, 200), camada.get_rect(), border_radius=20)
        pygame.draw.rect(camada, (80, 110, 180, 220), camada.get_rect(), 1, border_radius=20)
        etiqueta = fontes.SysFont("Arial", 14, bold=True).render("DICA", True, (255, 190, 90))
        camada.blit(etiqueta, etiqueta.get_rect(midleft=(20, caixa.height // 2)))
        camada.blit(img, img.get_rect(midleft=(70, caixa.height // 2)))
        camada.set_alpha(int(255 * max(0.0, alpha)))
        s.blit(camada, caixa)
