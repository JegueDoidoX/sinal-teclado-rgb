# Sinal

App sem interface para estudar com simulados: captura a tela, envia a questão de
múltipla escolha ao Claude Fable 5.2 pela API e pisca no teclado RGB a tecla da
alternativa (A–E).

Feito para o teclado interno do **Alienware m15 R7** (Darfon `0D62:DABC`, RGB por
tecla), no Windows. Não depende do Alienware Command Center.

## Instalação

```powershell
pip install -r requirements.txt
setx ANTHROPIC_API_KEY "sua-chave"
```

Depois, abra um terminal novo e rode `iniciar.bat` (inicia sem janela; leva uns
10 segundos para ficar pronto).

## Atalhos

| Atalho | Ação |
|---|---|
| Ctrl+Alt+Q | captura a tela e responde (junto com os prints guardados) |
| Ctrl+Alt+W | guarda um print sem responder, para questões que não cabem numa tela |
| Ctrl+Alt+F12 | encerra |

## Sinais

| Sinal | Significado |
|---|---|
| Teclado em branco fraco | aguardando a resposta |
| Tecla A–E piscando branco | resposta com confiança |
| Tecla A–E piscando amarelo | palpite: o modelo não tem certeza |
| Teclado pisca azul | questão incompleta: role a tela e aperte Ctrl+Alt+Q de novo |
| Teclado pisca verde (1x) | print guardado |
| Teclado pisca branco | nenhuma questão encontrada |
| Teclado pisca laranja | erro (veja `sinal.log`) |

Cada resposta fica registrada em `sinal.log`, com a confiança e uma frase de
justificativa. Modelo, cores e tempos ficam no bloco de configuração no topo de
`sinal.py`.

## Arquivos

- `sinal.py` — o app: atalhos globais, captura de tela e chamada à API.
- `teclado.py` — controle das luzes por feature reports HID. Os IDs das teclas
  A–E em `TECLAS` foram mapeados neste notebook.
- `mapear.py` — auxiliar para descobrir o ID da luz de outras teclas.

## Créditos

O protocolo do teclado (64 bytes, report ID `0xCC`) vem da documentação do
projeto [AlienFX-SDK](https://github.com/T-Troll/AlienFX-SDK), de T-Troll.

## Uso

Ferramenta de estudo. Não use em provas ou avaliações onde consulta é proibida.
