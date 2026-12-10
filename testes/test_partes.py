# -*- coding: utf-8 -*-
"""Testes das partes do jogo que não precisam de um jogo a correr: teclas, dificuldade AUTO,
golos guardados, prémios da carreira, aviso de versão e registo de erros."""
import os
import pathlib
import time

import pygame

from ajuda import novo_jogo, correr, PASTA_TEMP


def test_teclas_traduzidas_e_trocadas():
    import teclado
    teclado.escolher_esquema("mao_direita")
    ev = teclado.traduzir(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_j))
    assert ev.key == pygame.K_z                                   # J vale como o passe
    assert teclado.traduzir(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z)) is None
    assert teclado.mudar_tecla("remate", pygame.K_w) is not None  # tecla de mexer: recusada
    aviso = teclado.mudar_tecla("passe", pygame.K_k)              # K era do remate: trocam
    assert teclado.nome("passe") == "K" and teclado.nome("remate") == "J" and aviso
    teclado.escolher_esquema("classico")


def test_dificuldade_auto_mistura_os_niveis():
    import dificuldade_auto as DA
    from ai import DIFICULDADES
    for n, nome in ((0.0, "facil"), (0.5, "normal"), (1.0, "dificil")):
        c = DA.cfg_ia(n)
        assert all(abs(c[k] - DIFICULDADES[nome][k]) < 1e-9 for k in DA.CHAVES)
    DA.nivel, DA.historico = 0.5, []
    assert DA.registar_jogo(3)[1] > 50 and DA.registar_jogo(0)[1] > 50
    DA.nivel, DA.historico = 0.5, []
    assert DA.registar_jogo(-3)[1] < 50
    DA.nivel, DA.historico = 0.5, []


def test_golos_guardados_ida_e_volta():
    import golos_guardados as GG
    GG.PASTA_GOLOS = os.path.join(PASTA_TEMP, "golos")
    g = novo_jogo()
    g.iniciar_partida("fc_porto", "benfica")
    correr(g, 5)
    g._acao_passe()
    lance = []
    for _ in range(40):
        correr(g, 1)
        lance.append((1 / 60, g._rep_foto()))
    caminho = GG.guardar(lance, 0.5, {"casa": "fc_porto", "fora": "benfica", "marcador": "Teste"})
    assert os.path.getsize(caminho) < 400_000                    # receitas, não imagens
    lido, t_golo, meta = GG.carregar(caminho)
    assert len(lido) == 40 and meta["marcador"] == "Teste"
    for (_, (atores, _b)), (_, (atores2, _b2)) in zip(lance, lido):
        for (img, *_r), (img2, *_r2) in zip(atores, atores2):
            assert pygame.image.tobytes(img, "RGBA") == pygame.image.tobytes(img2, "RGBA")
    assert len(GG.listar()) == 1 and GG.apagar(caminho) and GG.listar() == []


def test_premios_do_fim_de_epoca():
    from carreira import Campeonato
    c = Campeonato(os.path.join(PASTA_TEMP, "carreira_teste.db"))
    c.novo("fc_porto", semente=3)
    assert c.calcular_premios() == []                            # antes do primeiro jogo
    c.simular_resto_da_epoca(semente=5)
    pr = c.guardar_premios()
    golos = {m["nome"]: m["golos"] for m in c.melhores_marcadores(30)}
    marcador = next(p for p in pr if p["tipo"] == "marcador")
    assert golos[marcador["nome"]] == max(golos.values())
    equipa = [p for p in pr if p["tipo"] == "equipa_ano"]
    assert len(equipa) == 5 and len({p["equipa_id"] for p in equipa}) == 5
    assert len(c.guardar_premios()) == len(pr)                   # não duplica
    c.fechar()


def test_aviso_de_versao_nova():
    import atualizacoes as A
    assert A.ler_versao('VERSAO_JOGO     = "57"   # x\n') == "57"
    f = pathlib.Path(PASTA_TEMP) / "settings_falso.py"
    f.write_text('VERSAO_JOGO = "99"\n', encoding="utf-8")
    del os.environ["STICKMANIA_SEM_ATUALIZACOES"]
    try:
        v = A.VerificarVersao("51", f.as_uri())
        for _ in range(50):
            if v.terminado:
                break
            time.sleep(0.1)
        assert v.nova == "99"
        v = A.VerificarVersao("99", f.as_uri())
        while not v.terminado:
            time.sleep(0.05)
        assert v.nova is None
    finally:
        os.environ["STICKMANIA_SEM_ATUALIZACOES"] = "1"


def test_registo_de_erros_sem_dados_pessoais():
    import sys
    import traceback
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep + "jogo")
    import main
    import carreira
    antes = carreira.PASTA_SAVES
    carreira.PASTA_SAVES = os.path.join(PASTA_TEMP, "erros")
    try:
        for i in range(7):
            try:
                raise ValueError(f"erro {i} em " + os.path.expanduser("~"))
            except ValueError:
                caminho = main.registar_erro(traceback.format_exc(), None, mostrar=False)
        texto = open(caminho, encoding="utf-8").read()
        assert "Versão:" in texto and os.path.basename(os.path.expanduser("~")) not in texto
        todos = open(os.path.join(carreira.PASTA_SAVES, "erros.txt"), encoding="utf-8").read().split(main.SEPARADOR)
        assert len(todos) == 5 and "erro 6" in todos[0]
    finally:
        carreira.PASTA_SAVES = antes


def test_direcao_despede_quem_perde_sempre():
    from carreira import Campeonato
    c = Campeonato(os.path.join(PASTA_TEMP, "direcao_teste.db"))
    c.novo("fc_porto", semente=2)
    assert c.direcao()["texto"] == "Ser campeão"
    while not c.terminado and not c.direcao()["despedido"]:
        c.registar_jogo_do_jogador(0, 5)
    assert c.direcao()["despedido"] and c.direcao()["confianca"] == 0
    assert len(c.ofertas_de_clube(3)) == 3 and "fc_porto" not in c.ofertas_de_clube(3)
    c.fechar()
