"""Controle do RGB do teclado interno do Alienware m15 R7 (Darfon 0D62:DABC).

Protocolo "V5" documentado pelo projeto AlienFX-SDK (T-Troll, MIT):
feature reports de 64 bytes, report ID 0xCC, na colecao HID de usage 0xCC.

Uso direto para teste:  python teclado.py ff0000
"""
import sys
import threading
import time

import hid

VID, PID, USAGE = 0x0D62, 0xDABC, 0xCC
REPORT_ID, TAMANHO = 0xCC, 64
LUZES = range(1, 161)  # IDs no fio (indice + 1); os inexistentes sao ignorados

_trava = threading.Lock()


def _caminho():
    for d in hid.enumerate(VID, PID):
        if d["usage"] == USAGE:
            return d["path"]
    raise RuntimeError("Teclado RGB nao encontrado (0D62:DABC, usage 0xCC)")


def _envia(dev, *dados):
    pacote = bytes([REPORT_ID, *dados]).ljust(TAMANHO, b"\0")
    if dev.send_feature_report(pacote) < 0:
        raise RuntimeError("Falha ao enviar comando ao teclado: " + dev.error())


def pinta(mapa):
    """Pinta luzes individuais: mapa = {id_da_luz: (r, g, b)}."""
    with _trava:
        dev = hid.device()
        dev.open_path(_caminho())
        try:
            itens = list(mapa.items())
            for i in range(0, len(itens), 15):  # 15 luzes por pacote
                bloco = []
                for luz, (r, g, b) in itens[i:i + 15]:
                    bloco += [luz, r, g, b]
                _envia(dev, 0x8C, 0x02, 0x00, *bloco)
            _envia(dev, 0x8C, 0x13)        # fim da lista
            _envia(dev, 0x8B, 0x01, 0xFF)  # aplica
        finally:
            dev.close()


def cor(r, g, b):
    """Pinta o teclado inteiro com uma cor."""
    pinta({luz: (r, g, b) for luz in LUZES})


# IDs das luzes das teclas, mapeados neste m15 R7
TECLAS = {"A": 63, "B": 88, "C": 86, "D": 65, "E": 45}


def pisca_tecla(letra, rgb, fundo, segundos, intervalo=0.35):
    """Pisca uma unica tecla em rgb; ao final ela volta a cor de fundo."""
    luz = TECLAS[letra]
    fim = time.time() + segundos
    while time.time() < fim:
        pinta({luz: rgb})
        time.sleep(intervalo)
        pinta({luz: fundo})
        time.sleep(intervalo)


def pisca(rgb, vezes=3, intervalo=0.25):
    for _ in range(vezes):
        cor(*rgb)
        time.sleep(intervalo)
        cor(0, 0, 0)
        time.sleep(intervalo)


if __name__ == "__main__":
    h = sys.argv[1] if len(sys.argv) > 1 else "ff0000"
    cor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    print("ok", h)
