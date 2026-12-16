"""Auxiliar para descobrir o ID da luz de cada tecla.

python mapear.py rodada N   -> pinta cada luz com a cor do digito N (base 6) do seu ID
python mapear.py so ID...   -> acende em branco apenas os IDs dados
"""
import sys

import teclado

CORES = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 200, 0), (255, 0, 255), (255, 255, 255)]
# 0 vermelho, 1 verde, 2 azul, 3 amarelo, 4 magenta, 5 branco

if sys.argv[1] == "rodada":
    n = int(sys.argv[2])
    teclado.pinta({i: CORES[(i // 6 ** n) % 6] for i in teclado.LUZES})
else:
    alvo = {int(a) for a in sys.argv[2:]}
    teclado.pinta({i: ((255, 255, 255) if i in alvo else (0, 0, 0)) for i in teclado.LUZES})
print("ok")
