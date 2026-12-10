# -*- coding: utf-8 -*-
"""
correr.py - corre todos os testes do StickMania de uma vez:

    python testes/correr.py

Procura os ficheiros test_*.py desta pasta e corre cada função test_...; no fim diz quantos passaram.
Os testes também funcionam com o pytest (python -m pytest testes), se estiver instalado.
Correm sem janela, sem som e sem internet, e não mexem nos jogos gravados (ajuda.py).
"""
import importlib
import os
import sys
import time
import traceback

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)


def main() -> int:
    import ajuda  # noqa: F401  (prepara o ambiente antes de importar o jogo)
    passaram, falharam = 0, []
    inicio = time.perf_counter()
    for nome in sorted(f[:-3] for f in os.listdir(PASTA) if f.startswith("test_") and f.endswith(".py")):
        modulo = importlib.import_module(nome)
        for teste in sorted(n for n in dir(modulo) if n.startswith("test_")):
            t0 = time.perf_counter()
            try:
                getattr(modulo, teste)()
                passaram += 1
                print(f"  OK     {nome}.{teste}  ({time.perf_counter() - t0:.1f} s)")
            except Exception:
                falharam.append((f"{nome}.{teste}", traceback.format_exc()))
                print(f"  FALHOU {nome}.{teste}")
    for nome, erro in falharam:
        print(f"\n--- {nome} ---\n{erro}")
    total = passaram + len(falharam)
    print(f"\n{passaram} de {total} testes passaram  ({time.perf_counter() - inicio:.0f} s)")
    return 0 if not falharam else 1


if __name__ == "__main__":
    sys.exit(main())
