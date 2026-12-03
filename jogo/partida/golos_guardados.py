# -*- coding: utf-8 -*-
"""
golos_guardados.py - guardar golos para os ver outra vez (galeria «GOLOS GUARDADOS» do menu principal).

Durante a repetição de um golo (repeticao.py) carrega-se em G e o lance fica guardado num ficheiro
.zip na pasta dos jogos gravados (saves/golos). Cada ficheiro tem:
  • golo.json       quem jogou, o resultado, quem marcou, o minuto, a data e, para cada frame, onde
                    estava cada jogador e a bola (e que imagem tinha);
  • img/N.png       os desenhos base dos jogadores e da bola. As imagens que se veem no jogo são
                    montadas de novo em cada frame (o jogador inclina-se, balança, vira-se e a bola
                    roda), por isso quase nunca se repetem: guardá-las todas dava uns 4 MB por golo.
                    Em vez disso guarda-se a «receita» de cada imagem (o desenho base da animação, que
                    se repete muito, mais o ângulo, o balanço, ...) e na galeria a imagem volta a ser
                    montada com as mesmas funções do jogo (player.compor_jogador, goalkeeper.compor_gr).
                    Cada desenho base diferente só se guarda uma vez;
  • miniatura.png   a imagem pequena que aparece na galeria.
Para ver, lê-se o ficheiro e o lance volta a ter o formato da repetição, que o desenha como sempre.
"""
import hashlib
import io
import json
import os
import time
import zipfile

import pygame

from carreira import PASTA_SAVES

PASTA_GOLOS = os.path.join(PASTA_SAVES, "golos")
MAX_GOLOS = 40               # para a pasta não crescer sem fim (apagam-se na galeria)
TAM_MINIATURA = (256, 144)
VERSAO = 2


def _montar(tipo: str, base: pygame.Surface, parametros) -> pygame.Surface:
    """Volta a montar uma imagem a partir da receita (as mesmas funções que o jogo usa)."""
    if tipo == "jogador":
        from player import compor_jogador
        return compor_jogador(base, *parametros)
    if tipo == "gr":
        from goalkeeper import compor_gr
        return compor_gr(base, *parametros)
    if tipo == "bola":
        return pygame.transform.rotate(base, parametros[0])
    return base


def _png(surf: pygame.Surface) -> bytes:
    buf = io.BytesIO()
    pygame.image.save(surf, buf, "img.png")
    return buf.getvalue()


def listar() -> list:
    """Os golos guardados, do mais recente para o mais antigo: [{"ficheiro", "meta", ...}]."""
    golos = []
    if not os.path.isdir(PASTA_GOLOS):
        return golos
    for nome in os.listdir(PASTA_GOLOS):
        if not nome.endswith(".zip"):
            continue
        caminho = os.path.join(PASTA_GOLOS, nome)
        try:
            with zipfile.ZipFile(caminho) as z:
                dados = json.loads(z.read("golo.json"))
                mini = None
                if "miniatura.png" in z.namelist():
                    mini = pygame.image.load(io.BytesIO(z.read("miniatura.png")), "m.png")
        except (OSError, zipfile.BadZipFile, KeyError, ValueError, pygame.error):
            continue                                   # ficheiro estragado: não aparece
        golos.append({"ficheiro": caminho, "meta": dados.get("meta", {}), "miniatura": mini})
    golos.sort(key=lambda g: g["meta"].get("data", 0), reverse=True)
    return golos


def cheio() -> bool:
    return os.path.isdir(PASTA_GOLOS) and sum(n.endswith(".zip") for n in os.listdir(PASTA_GOLOS)) >= MAX_GOLOS


def guardar(lance, t_golo: float, meta: dict, miniatura: pygame.Surface = None) -> str:
    """Grava o lance (lista de (dt, fotografia) da repetição). Devolve o caminho do ficheiro."""
    indices, imagens = {}, []          # chave da imagem -> índice;  bytes PNG de cada imagem
    por_id = {}

    def indice(img):
        k = por_id.get(id(img))
        if k is not None:
            return k
        chave = (img.get_size(), hashlib.md5(pygame.image.tobytes(img, "RGBA")).digest())
        k = indices.get(chave)
        if k is None:
            k = indices[chave] = len(imagens)
            imagens.append(_png(img))
        por_id[id(img)] = k
        return k

    def ref(img, receita):
        """Número da imagem, ou [tipo, número do desenho base, parâmetros...] se houver receita."""
        if receita is not None:
            tipo, base, parametros = receita
            return [tipo, indice(base), *parametros]
        return indice(img)

    frames = []
    for dt, (atores, bola) in lance:
        b_img, bx, by, dono = bola[:4]
        b_rec = bola[4] if len(bola) > 4 else None
        frames.append([round(dt, 4),
                       [[ref(a[0], a[3] if len(a) > 3 else None), round(a[1], 1), round(a[2], 1)] for a in atores],
                       [ref(b_img, b_rec), round(bx, 1), round(by, 1), 1 if dono else 0]])
    meta = dict(meta)
    meta.setdefault("data", time.time())
    dados = {"versao": VERSAO, "meta": meta, "t_golo": round(t_golo, 4), "frames": frames}
    os.makedirs(PASTA_GOLOS, exist_ok=True)
    nome = time.strftime("golo_%Y%m%d_%H%M%S", time.localtime(meta["data"]))
    caminho = os.path.join(PASTA_GOLOS, nome + ".zip")
    n = 2
    while os.path.exists(caminho):
        caminho = os.path.join(PASTA_GOLOS, f"{nome}_{n}.zip")
        n += 1
    temp = caminho + ".tmp"
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("golo.json", json.dumps(dados, separators=(",", ":")))
        for i, png in enumerate(imagens):
            z.writestr(f"img/{i}.png", png, compress_type=zipfile.ZIP_STORED)   # o PNG já vem comprimido
        if miniatura is not None:
            z.writestr("miniatura.png", _png(pygame.transform.smoothscale(miniatura, TAM_MINIATURA)))
    os.replace(temp, caminho)          # só aparece quando está completo
    return caminho


def carregar(caminho: str):
    """Lê um golo: (lance no formato da repetição, t_golo, meta). Dá erro se o ficheiro estiver estragado."""
    with zipfile.ZipFile(caminho) as z:
        dados = json.loads(z.read("golo.json"))
        cache, montadas = {}, {}

        def imagem(i):
            if i not in cache:
                img = pygame.image.load(io.BytesIO(z.read(f"img/{i}.png")), "i.png")
                cache[i] = img.convert_alpha() if pygame.display.get_surface() else img
            return cache[i]

        def obter(r):
            if isinstance(r, int):
                return imagem(r)
            chave = tuple(r)
            if chave not in montadas:
                montadas[chave] = _montar(r[0], imagem(r[1]), r[2:])
            return montadas[chave]

        lance = []
        for dt, atores, (bi, bx, by, dono) in dados["frames"]:
            lance.append((dt, ([(obter(i), x, y) for i, x, y in atores], (obter(bi), bx, by, bool(dono)))))
    return lance, dados["t_golo"], dados.get("meta", {})


def apagar(caminho: str) -> bool:
    try:
        if os.path.dirname(os.path.abspath(caminho)) == os.path.abspath(PASTA_GOLOS):
            os.remove(caminho)
            return True
    except OSError:
        pass
    return False
