# -*- coding: utf-8 -*-
"""main.py - ponto de entrada do jogo de hóquei em patins.

O jogo é aberto pelo jogar.vbs com o pythonw (sem a janela preta da consola). Sem consola,
um erro não se veria: por isso, se o jogo fechar com um erro:
  • a mensagem fica gravada em saves/erro.txt (no jogo instalado, %APPDATA%\\StickMania), com a data,
    a versão e o modo de jogo, e em erros.txt ficam os últimos MAX_ERROS erros;
  • o nome da pasta do utilizador do Windows é tirado dos caminhos (não pode haver dados pessoais);
  • o texto é copiado para a área de transferência e aparece uma janela do Windows que pergunta se
    se quer abrir a pasta do ficheiro (para o enviar a quem fez o jogo).
"""
import os
import sys
import time
import traceback

PASTA = os.path.dirname(os.path.abspath(__file__))
# Garante que a pasta do jogo está sempre no sys.path e é a pasta atual; o caminhos.py junta as
# subpastas (partida, modos, ecras, ...) para os módulos se encontrarem uns aos outros pelo nome
sys.path.insert(0, PASTA)
os.chdir(PASTA)
import caminhos  # noqa: E402,F401

MAX_ERROS = 5
SEPARADOR = "\n" + "=" * 70 + "\n"


def _modo_de_jogo(jogo) -> str:
    """Em que parte do jogo estava (sem dados pessoais)."""
    if jogo is None:
        return "a abrir o jogo"
    try:
        if getattr(jogo, "online", None):
            return f"jogo online ({jogo.online})"
        if getattr(jogo, "modo_teste", False):
            return f"modo teste ({getattr(jogo, 'teste_variante', '')})"
        if getattr(jogo, "modo_jogador", False):
            return "carreira de jogador"
        if getattr(jogo, "modo_carreira", False):
            return "modo carreira"
        if getattr(jogo, "dois_jogadores", False):
            return "jogo a dois"
        return f"ecrã: {getattr(jogo, 'estado', '?')}"
    except Exception:
        return "?"


def _sem_dados_pessoais(texto: str) -> str:
    """Troca a pasta do utilizador (C:\\Users\\<nome>) por ~ em todos os caminhos."""
    casa = os.path.expanduser("~")
    for variante in {casa, casa.replace("\\", "/"), casa.lower()}:
        if variante and len(variante) > 3:
            texto = texto.replace(variante, "~")
    return texto


def registar_erro(detalhe: str, jogo=None, mostrar: bool = True) -> str:
    """Grava o erro (erro.txt e erros.txt) e, se mostrar=True, avisa numa janela. Devolve o caminho."""
    try:
        from carreira import PASTA_SAVES     # no programa instalado é %APPDATA%\StickMania
    except Exception:
        PASTA_SAVES = os.path.join(PASTA, "saves")
    try:
        from settings import VERSAO_JOGO
    except Exception:
        VERSAO_JOGO = "?"
    texto = (f"StickMania - erro\nData: {time.strftime('%Y-%m-%d %H:%M:%S')}\nVersão: {VERSAO_JOGO}\n"
             f"Onde: {_modo_de_jogo(jogo)}\nSistema: {sys.platform}, Python {sys.version.split()[0]}\n\n"
             + _sem_dados_pessoais(detalhe))
    caminho = os.path.join(PASTA_SAVES, "erro.txt")
    try:
        os.makedirs(PASTA_SAVES, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(texto)
        # Os últimos MAX_ERROS erros, do mais recente para o mais antigo
        todos = os.path.join(PASTA_SAVES, "erros.txt")
        antigos = []
        if os.path.exists(todos):
            with open(todos, encoding="utf-8") as f:
                antigos = [e for e in f.read().split(SEPARADOR) if e.strip()]
        with open(todos, "w", encoding="utf-8") as f:
            f.write(SEPARADOR.join([texto] + antigos[:MAX_ERROS - 1]))
    except OSError:
        caminho = "(não foi possível gravar o ficheiro)"
    if sys.stderr is not None:
        print(texto, file=sys.stderr)
    if mostrar and os.name == "nt":
        _copiar(texto)
        import ctypes
        resposta = ctypes.windll.user32.MessageBoxW(
            None, "O StickMania fechou com um erro.\n\n" + texto[-700:] +
            f"\n\nO texto do erro já foi copiado: podes colá-lo numa mensagem.\nFicou também em:\n{caminho}"
            "\n\nQueres abrir a pasta do ficheiro?", "StickMania - erro", 0x10 | 0x04)   # ícone de erro, Sim/Não
        if resposta == 6 and os.path.isdir(PASTA_SAVES):                                   # 6 = Sim
            os.startfile(PASTA_SAVES)
    return caminho


def _copiar(texto: str):
    """Copia o texto para a área de transferência do Windows (com o programa clip, que vem no Windows)."""
    try:
        import subprocess
        subprocess.run(["clip"], input=texto.encode("utf-16-le"), check=False,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass


if __name__ == "__main__":
    jogo = None
    try:
        from game import Game
        jogo = Game()
        jogo.run()
    except SystemExit:
        raise
    except Exception:
        registar_erro(traceback.format_exc(), jogo)
        sys.exit(1)
