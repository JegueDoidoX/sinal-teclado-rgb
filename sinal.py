"""Sinal: le a questao na tela, pergunta ao Claude Fable e pisca no teclado
a tecla da alternativa. Sem janela; controlado por atalhos globais.

  Ctrl+Alt+Q    captura a tela e responde (junto com os prints guardados)
  Ctrl+Alt+W    guarda um print sem responder (questao que nao cabe numa tela)
  Ctrl+Alt+F12  encerra

Sinais:
  tecla A-E piscando branco     resposta com confianca
  tecla A-E piscando amarelo    palpite: o modelo nao tem certeza
  teclado pisca azul            questao incompleta: role a tela e aperte Ctrl+Alt+Q de novo
  teclado pisca verde (1x)      print guardado
  teclado pisca branco          nenhuma questao encontrada
  teclado pisca laranja         erro (veja sinal.log)

Iniciar sem janela:  pythonw sinal.py   (ou iniciar.bat)
Cada resposta fica registrada em sinal.log, com uma linha de justificativa.
"""
import base64
import ctypes
import io
import logging
import re
import threading
import time
from ctypes import wintypes
from pathlib import Path

import anthropic
from PIL import ImageGrab

import teclado

# ---------------- configuracao ----------------
MODELO = "claude-fable-5-2"
ESFORCO = "high"            # low | medium | high | xhigh | max
COR_TECLA = (255, 255, 255)   # tecla da resposta, com confianca
COR_PALPITE = (255, 200, 0)   # tecla da resposta, sem certeza
COR_PENSANDO = (40, 40, 40)   # branco fraco enquanto espera a API
COR_REPOUSO = (0, 60, 80)     # cor do teclado quando ocioso
COR_SEM_QUESTAO = (255, 255, 255)
COR_INCOMPLETA = (0, 0, 255)
COR_GUARDADO = (0, 255, 0)
COR_ERRO = (255, 80, 0)
SEGUNDOS_MOSTRANDO = 8
LADO_MAXIMO = 1920            # a captura e reduzida para caber nisso
MAX_PRINTS = 6                # prints por pergunta
VALIDADE_PRINTS = 180         # segundos ate os prints guardados serem descartados
# ----------------------------------------------

PASTA = Path(__file__).resolve().parent
logging.basicConfig(filename=PASTA / "sinal.log", level=logging.INFO,
                    format="%(asctime)s %(message)s", encoding="utf-8")

SISTEMA = """Voce recebe uma ou mais capturas de tela, em ordem, com uma questao de \
multipla escolha (alternativas A a E) que o usuario esta estudando. Quando ha varias \
capturas, elas sao partes da mesma questao (a tela foi rolada). Resolva a questao que \
esta em destaque ou mais visivel.

Termine a resposta com exatamente tres linhas:
RESPOSTA: <uma letra de A a E; ou I se o enunciado ou as alternativas estiverem \
cortados e isso impedir a resposta; ou X se nao houver questao de multipla escolha legivel>
CONFIANCA: <ALTA ou BAIXA; use BAIXA quando voce estiver em duvida real entre \
alternativas ou a questao for ambigua>
MOTIVO: <uma frase curta justificando>"""

user32 = ctypes.windll.user32
ID_CAPTURA, ID_SAIR, ID_GUARDA = 1, 2, 3
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
VK_Q, VK_W, VK_F12 = 0x51, 0x57, 0x7B
WM_HOTKEY = 0x0312

cliente = anthropic.Anthropic()
ocupado = threading.Lock()
guardados = []        # prints (base64) aguardando a proxima pergunta
guardados_em = 0.0    # hora do ultimo print guardado


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def captura_png():
    """Captura o monitor onde esta a janela em primeiro plano."""
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    monitor = user32.MonitorFromWindow(user32.GetForegroundWindow(), 2)
    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.GetMonitorInfoW(wintypes.HANDLE(monitor), ctypes.byref(info))
    r = info.rcMonitor
    img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
    img.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    saida = io.BytesIO()
    img.convert("RGB").save(saida, format="PNG", optimize=True)
    return base64.standard_b64encode(saida.getvalue()).decode()


def pergunta(prints):
    """Envia os prints e devolve (letra, confianca_alta, motivo)."""
    conteudo = [{"type": "image", "source": {"type": "base64",
                                             "media_type": "image/png", "data": p}}
                for p in prints]
    conteudo.append({"type": "text", "text": "Qual e a alternativa correta?"})
    resp = cliente.messages.create(
        model=MODELO,
        max_tokens=16000,
        output_config={"effort": ESFORCO},
        system=SISTEMA,
        messages=[{"role": "user", "content": conteudo}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("o modelo recusou a pergunta")
    texto = "".join(b.text for b in resp.content if b.type == "text")
    letras = re.findall(r"RESPOSTA:\s*([A-EIX])\b", texto, re.IGNORECASE)
    if not letras:
        raise RuntimeError("resposta fora do formato: " + texto[-200:])
    confianca = re.findall(r"CONFIAN[CÇ]A:\s*(ALTA|BAIXA)", texto, re.IGNORECASE)
    motivo = re.findall(r"MOTIVO:\s*(.+)", texto)
    alta = bool(confianca) and confianca[-1].upper() == "ALTA"
    return letras[-1].upper(), alta, (motivo[-1].strip() if motivo else "")


def _pega_guardados():
    """Devolve os prints guardados ainda validos e esvazia a lista."""
    global guardados
    validos = guardados if time.time() - guardados_em < VALIDADE_PRINTS else []
    guardados = []
    return validos


def _guarda(prints):
    global guardados, guardados_em
    guardados = prints[-(MAX_PRINTS - 1):]
    guardados_em = time.time()


def _com_trava(acao):
    """Roda uma acao por vez; erros viram luz laranja e linha no log."""
    if not ocupado.acquire(blocking=False):
        return  # ja ha uma acao em andamento
    try:
        acao()
    except Exception as erro:  # sem interface: o unico aviso possivel e a luz
        logging.exception("erro: %s", erro)
        try:
            teclado.pisca(COR_ERRO)
        except Exception:
            logging.exception("erro tambem no teclado")
    finally:
        try:
            teclado.cor(*COR_REPOUSO)
        except Exception:
            logging.exception("nao foi possivel restaurar a cor de repouso")
        ocupado.release()


def guarda():
    def acao():
        _guarda(_pega_guardados() + [captura_png()])
        logging.info("print guardado (%d)", len(guardados))
        teclado.pisca(COR_GUARDADO, vezes=1)
    _com_trava(acao)


def responde():
    def acao():
        prints = _pega_guardados() + [captura_png()]
        teclado.cor(*COR_PENSANDO)
        letra, alta, motivo = pergunta(prints)
        logging.info("%s  %s  (%d print(s))  %s", letra,
                     "confianca alta" if alta else "confianca BAIXA", len(prints), motivo)
        if letra in teclado.TECLAS:
            teclado.cor(*COR_REPOUSO)
            teclado.pisca_tecla(letra, COR_TECLA if alta else COR_PALPITE,
                                COR_REPOUSO, SEGUNDOS_MOSTRANDO)
        elif letra == "I":
            _guarda(prints)  # o proximo Ctrl+Alt+Q completa a questao
            teclado.pisca(COR_INCOMPLETA)
        else:
            teclado.pisca(COR_SEM_QUESTAO)
    _com_trava(acao)


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # captura em resolucao real
    mods = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
    atalhos = {ID_CAPTURA: VK_Q, ID_GUARDA: VK_W, ID_SAIR: VK_F12}
    for ident, tecla in atalhos.items():
        if not user32.RegisterHotKey(None, ident, mods, tecla):
            logging.error("atalho ja em uso por outro programa (ou o Sinal ja esta aberto)")
            return
    logging.info("iniciado")
    teclado.cor(*COR_REPOUSO)
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message != WM_HOTKEY:
            continue
        if msg.wParam == ID_SAIR:
            break
        alvo = guarda if msg.wParam == ID_GUARDA else responde
        threading.Thread(target=alvo, daemon=True).start()
    logging.info("encerrado")


if __name__ == "__main__":
    main()
