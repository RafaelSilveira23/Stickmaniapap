# -*- coding: utf-8 -*-
"""
dificuldade_auto.py - dificuldade AUTO: a IA ajusta-se aos resultados de quem joga.

• Na escolha das equipas do jogo rápido há um quarto botão, AUTO, ao lado de FÁCIL, NORMAL e DIFÍCIL.
• O nível vai de 0 % (igual ao fácil) a 100 % (igual ao difícil); 50 % é o normal. Pelo meio, cada
  número da IA (velocidades, pontaria, tempo de reação, agressividade...) e do guarda-redes é
  misturado entre os dois níveis vizinhos (ai.DIFICULDADES e goalkeeper.GR_NIVEIS).
• Depois de cada jogo rápido com o AUTO, guarda-se a diferença de golos (os nossos menos os da IA) dos
  últimos 5 jogos e o nível muda PASSO por cada golo de diferença, em média: quem ganha por muitos
  apanha uma IA mais forte, quem perde sempre apanha uma mais fraca. Muda aos poucos.
• Na carreira, no online e no jogo a dois não mexe. O nível fica gravado nas definições.
"""
from ai import DIFICULDADES

NIVEIS = ("facil", "normal", "dificil")
CHAVES = ("vel_normal", "vel_sprint", "vel_defesa", "raio_perseguir", "remate_cooldown", "passe_cooldown",
          "dist_remate", "erro_mira", "agressividade", "reacao")
PASSO = 0.025           # o nível muda 2,5 % por cada golo de diferença (média dos últimos jogos)
JOGOS = 5               # quantos jogos contam para a média
COR = (170, 110, 255)

nivel = 0.5
historico = []          # diferença de golos dos últimos jogos (os nossos - os da IA)


def _misturar(a, b, k):
    return a + (b - a) * k


def _vizinhos(n: float):
    """(nível de baixo, nível de cima, quanto) para um nível de 0 a 1."""
    n = max(0.0, min(1.0, n))
    if n <= 0.5:
        return NIVEIS[0], NIVEIS[1], n / 0.5
    return NIVEIS[1], NIVEIS[2], (n - 0.5) / 0.5


def cfg_ia(n: float) -> dict:
    baixo, cima, k = _vizinhos(n)
    a, b = DIFICULDADES[baixo], DIFICULDADES[cima]
    return {chave: _misturar(a[chave], b[chave], k) for chave in CHAVES}


def parametros_gr(n: float = None) -> dict:
    """Números do guarda-redes para o nível n (ver goalkeeper.GR_NIVEIS)."""
    from goalkeeper import GR_NIVEIS
    baixo, cima, k = _vizinhos(nivel if n is None else n)
    a, b = GR_NIVEIS[baixo], GR_NIVEIS[cima]
    return {chave: _misturar(a[chave], b[chave], k) for chave in a}


def percentagem() -> int:
    return round(nivel * 100)


def atualizar_entrada():
    """Põe (ou atualiza) a entrada «auto» em ai.DIFICULDADES com o nível atual."""
    entrada = cfg_ia(nivel)
    entrada.update({
        "id": "auto",
        "nome": f"Auto {percentagem()}%",
        "descricao": (f"A IA ajusta-se aos teus resultados nos jogos rápidos  •  agora: {percentagem()} %  "
                      "(0 % = fácil, 50 % = normal, 100 % = difícil)"),
        "cor": COR,
    })
    DIFICULDADES["auto"] = entrada


def registar_jogo(diferenca: int):
    """Fim de um jogo rápido com o AUTO. Devolve (percentagem antes, percentagem depois)."""
    global nivel
    antes = percentagem()
    historico.append(max(-10, min(10, int(diferenca))))
    del historico[:-JOGOS]
    media = sum(historico) / len(historico)
    nivel = max(0.0, min(1.0, nivel + PASSO * max(-2.5, min(2.5, media))))
    atualizar_entrada()
    return antes, percentagem()


def para_gravar() -> dict:
    return {"nivel": round(nivel, 4), "historico": list(historico)}


def carregar(dados):
    global nivel, historico
    try:
        nivel = max(0.0, min(1.0, float(dados.get("nivel", 0.5))))
        historico = [max(-10, min(10, int(x))) for x in dados.get("historico", [])][-JOGOS:]
    except (AttributeError, TypeError, ValueError):
        nivel, historico = 0.5, []
    atualizar_entrada()


atualizar_entrada()
