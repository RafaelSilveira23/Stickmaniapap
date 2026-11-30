# -*- coding: utf-8 -*-
"""
preparar_sons.py - transforma as gravações reais (CC0) nos sons do jogo.

As gravações originais não ficam no projeto (são grandes). Para as voltar a ter:
  • Kenney "Impact Sounds" (kenney.nl/assets/impact-sounds): descompactar para <originais>/kenney
  • Freesound (cada número é freesound.org/s/<número>): guardar como <originais>/fs_<número>.mp3
Os números, autores e licenças estão em jogo/recursos/sons/reais/CREDITOS.txt.

Uso:  python ferramentas/som/preparar_sons.py <pasta das originais>

Para cada som do jogo: corta o bocado certo (os tempos foram escolhidos a olhar para o gráfico do
volume e para o espectrograma de cada gravação), tira o ruído de fundo entre pancadas, põe entradas
e saídas suaves, junta eco de pavilhão às pancadas gravadas "secas" e acerta o volume de todos para
ficarem equilibrados. O resultado vai para jogo/recursos/sons/reais (WAV de 16 bits).
Não precisa de numpy nem de ffmpeg: o pygame abre os MP3/OGG e o resto é Python normal.
"""
import array
import math
import os
import random
import sys
import wave

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAIDA = os.path.join(RAIZ, "jogo", "recursos", "sons", "reais")
TAXA = 44100

pygame.mixer.init(TAXA, -16, 2)


# ---------------------------------------------------------------------- #
# Ler, cortar, gravar                                                    #
# ---------------------------------------------------------------------- #

def carregar(caminho):
    """Devolve (esquerda, direita) em listas de -1..1, a 44100 Hz."""
    a = array.array("h")
    a.frombytes(pygame.mixer.Sound(caminho).get_raw())
    return [x / 32768 for x in a[0::2]], [x / 32768 for x in a[1::2]]


def cortar(canais, t0, t1):
    return [c[int(t0 * TAXA):int(t1 * TAXA)] for c in canais]


def mono(canais):
    e, d = canais
    return [[(x + y) / 2 for x, y in zip(e, d)]]


def fade(canais, entrada=0.005, saida=0.05):
    n = len(canais[0])
    ne, ns = max(1, int(entrada * TAXA)), max(1, int(saida * TAXA))
    for c in canais:
        for i in range(min(ne, n)):
            c[i] *= i / ne
        for i in range(min(ns, n)):
            c[n - 1 - i] *= (i / ns) ** 1.5
    return canais


def pico(canais):
    return max(max(abs(x) for x in c) for c in canais) or 1e-9


def rms(canais):
    s = sum(x * x for c in canais for x in c)
    return math.sqrt(s / max(1, sum(len(c) for c in canais))) or 1e-9


def ganho(canais, g):
    return [[x * g for x in c] for c in canais]


def ao_pico(canais, alvo):
    return ganho(canais, alvo / pico(canais))


def ao_rms(canais, alvo, limite=0.95):
    c = ganho(canais, alvo / rms(canais))
    p = pico(c)
    return ganho(c, limite / p) if p > limite else c


def misturar(a, b, gb=1.0, atraso=0.0):
    """Soma b (vezes gb) a a, começando 'atraso' segundos depois."""
    k = int(atraso * TAXA)
    saida = []
    for ca, cb in zip(a, b if len(b) == len(a) else b * len(a)):
        n = max(len(ca), k + len(cb))
        c = ca + [0.0] * (n - len(ca))
        for i, x in enumerate(cb):
            c[k + i] += x * gb
        saida.append(c)
    return saida


def cruzar(a, b, segundos):
    """Junta b a seguir a a, com 'segundos' de passagem suave (crossfade de potência igual)."""
    n = int(segundos * TAXA)
    saida = []
    for ca, cb in zip(a, b):
        c = ca[:-n]
        for i in range(n):
            k = i / n
            c.append(ca[len(ca) - n + i] * math.cos(k * math.pi / 2) + cb[i] * math.sin(k * math.pi / 2))
        saida.append(c + cb[n:])
    return saida


def ciclo(canais, segundos):
    """Faz um som que toca em ciclo sem se notar a emenda (o fim entra devagar no início)."""
    n = int(segundos * TAXA)
    saida = []
    for c in canais:
        corpo = c[:-n]
        for i in range(n):
            k = i / n
            corpo[i] = corpo[i] * math.sin(k * math.pi / 2) + c[len(c) - n + i] * math.cos(k * math.pi / 2)
        saida.append(corpo)
    return saida


def portao(canais, limiar_db=-50, solta=0.03):
    """Tira o ruído de fundo abaixo do limiar (entre as pancadas fica silêncio)."""
    lim = 10 ** (limiar_db / 20)
    k = 1 - math.exp(-1 / (solta * TAXA))
    saida = []
    for c in canais:
        env, g, out = 0.0, 0.0, []
        for x in c:
            env = max(abs(x), env * 0.9995)
            alvo = 1.0 if env > lim else 0.0
            g += (alvo - g) * (0.5 if alvo > g else k)
            out.append(x * g)
        saida.append(out)
    return saida


def passa_alto(canais, corte):
    """Tira os graves abaixo de 'corte' Hz (o ronco do microfone e do vento)."""
    rc = 1 / (2 * math.pi * corte)
    a = rc / (rc + 1 / TAXA)
    saida = []
    for c in canais:
        y, xa, out = 0.0, 0.0, []
        for x in c:
            y = a * (y + x - xa)
            xa = x
            out.append(y)
        saida.append(out)
    return saida


def eco_pavilhao(canais, tempo=1.1, molhado=0.16, estereo=True):
    """
    Reverberação de um pavilhão (filtro de Schroeder: 4 ecos que se repetem e 2 que espalham o som).
    As pancadas da Kenney foram gravadas num estúdio "seco"; com isto parecem dadas num pavilhão.
    """
    seco = canais[0]
    cauda = int(tempo * TAXA)
    x = seco + [0.0] * cauda
    resultados = []
    for lado, atrasos in enumerate(((1557, 1617, 1491, 1422), (1617, 1557, 1422, 1491))):
        soma = [0.0] * len(x)
        for d in atrasos:
            d = d + 23 * lado
            g = 10 ** (-3 * d / TAXA / tempo)            # cada eco perde 60 dB em 'tempo' segundos
            buf = [0.0] * d
            amort = 0.0
            for i, v in enumerate(x):
                saida = buf[i % d]
                amort = saida * 0.7 + amort * 0.3      # as paredes engolem os agudos
                buf[i % d] = v + amort * g
                soma[i] += saida
        for d, g in ((225, 0.7), (556, 0.7)):
            buf = [0.0] * d
            for i, v in enumerate(soma):
                b = buf[i % d]
                y = -g * v + b
                buf[i % d] = v + g * y
                soma[i] = y
        resultados.append(soma)
        if not estereo:
            break
    m = max(1e-9, max(abs(v) for v in resultados[0]))
    p = max(abs(v) for v in seco) or 1e-9
    saida = [[(seco[i] if i < len(seco) else 0.0) + r[i] / m * p * molhado for i in range(len(x))]
             for r in resultados]
    # Corta o fim quando o eco já não se ouve
    lim = 10 ** (-62 / 20)
    fim = len(x)
    while fim > len(seco) and all(abs(c[fim - 1]) < lim for c in saida):
        fim -= 1
    return fade([c[:fim] for c in saida], 0.0, 0.08)


def metade_da_taxa(canais):
    """De 44100 para 22050 Hz (média de pares de amostras): para os sons compridos ocuparem menos."""
    return [[(c[i] + c[i + 1]) / 2 for i in range(0, len(c) - 1, 2)] for c in canais]


def gravar(nome, canais, taxa=TAXA):
    os.makedirs(SAIDA, exist_ok=True)
    caminho = os.path.join(SAIDA, nome + ".wav")
    with wave.open(caminho, "wb") as f:
        f.setnchannels(len(canais))
        f.setsampwidth(2)
        f.setframerate(taxa)
        dados = array.array("h")
        for amostras in zip(*canais):
            for v in amostras:
                dados.append(int(max(-1.0, min(1.0, v)) * 32767))
        f.writeframes(dados.tobytes())
    print(f"  {nome:18s} {len(canais[0]) / taxa:5.2f} s  {'estéreo' if len(canais) > 1 else 'mono'}"
          f"  {os.path.getsize(caminho) // 1024} KB")


def pancadas(canais, t0, t1, min_db=-40, separacao=0.3):
    """Encontra o início de cada pancada entre t0 e t1 (o primeiro pico depois de silêncio)."""
    c = canais[0]
    i, fim, achadas = int(t0 * TAXA), int(t1 * TAXA), []
    lim = 10 ** (min_db / 20)
    while i < fim:
        if abs(c[i]) > lim:
            j = max(0, i - int(0.004 * TAXA))
            p = max(abs(v) for v in c[i:i + int(0.03 * TAXA)])
            achadas.append((j / TAXA, 20 * math.log10(p)))
            i += int(separacao * TAXA)
        else:
            i += 1
    return achadas


# ---------------------------------------------------------------------- #
# Os sons do jogo                                                        #
# ---------------------------------------------------------------------- #

def main(orig):
    fs = lambda n: os.path.join(orig, f"fs_{n}.mp3")
    kenney = lambda n: os.path.join(orig, "kenney", "Audio", n + ".ogg")
    random.seed(7)
    for f in os.listdir(SAIDA) if os.path.isdir(SAIDA) else ():
        if f.endswith(".wav"):
            os.remove(os.path.join(SAIDA, f))

    # Passes e remates: bola de hóquei batida com o stick (freesound 707784).
    # As pancadas soltas entre os 8 e os 18 s são as mais fracas (passes) e as dos 18 aos 22 s as fortes.
    print("Stick e bola")
    bola = mono(carregar(fs(707784)))
    bola = passa_alto(bola, 70)
    achadas = pancadas(bola, 8.0, 22.6, min_db=-38)
    fracas = [t for t, p in achadas if t < 17.8]
    fortes = sorted([(p, t) for t, p in achadas if t >= 17.8], reverse=True)
    print("   pancadas:", ", ".join(f"{t:.2f}s ({p:.0f} dB)" for t, p in achadas))
    for k, t in enumerate(fracas[:6]):
        s = portao(fade(cortar(bola, t, t + 0.32), 0.002, 0.12), -46)
        gravar(f"passe_{k}", ao_pico(eco_pavilhao(s, 0.7, 0.06, estereo=False), 0.55))
    for k, (_p, t) in enumerate(sorted(fortes[:5], key=lambda x: x[1])):
        s = portao(fade(cortar(bola, t, t + 0.40), 0.002, 0.15), -46)
        gravar(f"remate_{k}", ao_pico(eco_pavilhao(s, 1.0, 0.14, estereo=False), 0.92))

    # Tabela: as tabelas do ringue são de madeira -> tábua (Kenney impactPlank) com eco de pavilhão
    print("Tabela")
    for k in range(5):
        s = mono(carregar(kenney(f"impactPlank_medium_{k:03d}")))
        s = fade(cortar(s, 0, 0.45), 0.001, 0.15)
        gravar(f"tabela_{k}", ao_pico(eco_pavilhao(s, 1.0, 0.13, estereo=False), 0.70))

    # Poste: pancada de metal (Kenney impactMetal_heavy) com um pouco de "sino" a ressoar
    print("Poste")
    for k in range(4):
        s = mono(carregar(kenney(f"impactMetal_heavy_{k:03d}")))
        sino = mono(carregar(kenney(f"impactBell_heavy_{(k % 2) + 2:03d}")))
        s = misturar(ao_pico(s, 0.9), ao_pico(sino, 0.9), 0.30)
        gravar(f"poste_{k}", ao_pico(eco_pavilhao(fade(s, 0.001, 0.2), 1.2, 0.15, estereo=False), 0.72))

    # Defesa do guarda-redes: a bola a bater nas caneleiras. Pancada seca (Kenney impactPunch_heavy)
    # com um pouco do "tum" abafado (impactSoft_heavy); sem os graves mais fundos, que só faziam ronco.
    print("Defesa")
    for k in range(4):
        seca = mono(carregar(kenney(f"impactPunch_heavy_{k:03d}")))
        tum = mono(carregar(kenney(f"impactSoft_heavy_{k:03d}")))
        s = misturar(ao_pico(seca, 0.9), ao_pico(tum, 0.9), 0.45)
        s = fade(cortar(passa_alto(s, 110), 0, 0.42), 0.001, 0.18)
        gravar(f"defesa_{k}", ao_pico(eco_pavilhao(s, 0.9, 0.12, estereo=False), 0.78))

    # Apito: gravado dentro de um pavilhão (freesound 218318). O apito dura dos 0,07 aos 0,52 s e
    # depois ouve-se o eco do pavilhão até aos 2 s.
    print("Apito")
    apito = mono(carregar(fs(218318)))
    curto = fade(cortar(apito, 0.04, 2.0), 0.01, 0.4)
    gravar("apito_curto", ao_pico(curto, 0.75))
    # Apito comprido: repete a parte do meio do apito (com passagens suaves) e acaba com o eco
    inicio = cortar(apito, 0.04, 0.40)
    meio = cortar(apito, 0.20, 0.40)
    fim = cortar(apito, 0.20, 2.0)
    longo = cruzar(cruzar(cruzar(inicio, meio, 0.06), meio, 0.06), fim, 0.06)
    gravar("apito_longo", ao_pico(fade(longo, 0.01, 0.4), 0.75))
    # Fim do jogo: dois curtos e um comprido
    curtinho = fade(cortar(apito, 0.04, 0.42), 0.01, 0.10)      # só o sopro, sem o eco
    final = misturar(misturar(curtinho, curtinho, 1.0, 0.55), longo, 1.0, 1.10)
    gravar("apito_final", ao_pico(fade(final, 0.01, 0.4), 0.75))

    # Golo: buzina de um pavilhão de hóquei e os aplausos (freesound 702099). A buzina vai dos 3,5
    # aos 11,5 s; fica só com 4 s dela e passa para os aplausos.
    print("Golo")
    golo = carregar(fs(702099))
    buzina = cortar(golo, 3.30, 8.2)
    aplausos = cortar(golo, 11.3, 18.5)
    s = fade(cruzar(buzina, aplausos, 0.9), 0.03, 2.5)
    gravar("golo", metade_da_taxa(ao_pico(s, 0.85)), TAXA // 2)

    # Público: adeptos de hóquei (freesound 268932). Dos 65 aos 118 s não há música do pavilhão
    # (vê-se no espectrograma); usa-se 30 s, em ciclo.
    print("Público")
    publico = carregar(fs(268932))
    amb = passa_alto(cortar(publico, 70.0, 102.0), 90)
    gravar("publico", metade_da_taxa(ao_rms(ciclo(amb, 2.0), 0.16)), TAXA // 2)
    # «Uhhh» quando a bola quase entra: as duas ondas do público aos 125 e aos 175 s
    for k, (t0, t1) in enumerate(((124.4, 129.4), (174.2, 179.6))):
        s = fade(passa_alto(cortar(publico, t0, t1), 90), 0.35, 1.0)
        gravar(f"publico_uh_{k}", metade_da_taxa(ao_pico(s, 0.8)), TAXA // 2)

    # Vaias nas faltas (freesound 557189)
    print("Vaias")
    vaias = carregar(fs(557189))
    for k, t0 in enumerate((2.5, 8.0)):
        s = fade(cortar(vaias, t0, t0 + 3.6), 0.3, 1.2)
        gravar(f"vaias_{k}", metade_da_taxa(ao_pico(s, 0.7)), TAXA // 2)

    # Patins: treino de patinagem num pavilhão, rodas no parquet (freesound 790874), em ciclo
    print("Patins")
    patins = passa_alto(cortar(carregar(fs(790874)), 4.0, 18.0), 120)
    gravar("patins", metade_da_taxa(ao_rms(ciclo(patins, 1.5), 0.14)), TAXA // 2)
    print("Feito:", SAIDA)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
