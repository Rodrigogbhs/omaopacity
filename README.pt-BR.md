# OmaOpacity

> 🇺🇸 [Read in English](README.md)

Widget de barra para o [Omarchy](https://omarchy.org) que controla a
**opacidade global das janelas** do Hyprland, com uma bandeja igual à de
volume do Omarchy. Use a rodinha sobre o ícone para ajustes rápidos ou clique
para abrir a bandeja e ajustar separadamente a janela ativa e as inativas.

![Bandeja do OmaOpacity](preview.png)

| Ícone | Estado |
|-------|--------|
| `󰖌` | 100% — totalmente opaco |
| `󰖎` | abaixo de 100% — transparência ativa (ícone destacado) |
| `󰖐` | janela ativa em 50% ou menos |

## Recursos

- **Bandeja estilo volume** (clique esquerdo) com:
  - switch liga/desliga da transparência,
  - slider **Janela ativa** (`decoration:active_opacity`),
  - slider **Janelas inativas** (`decoration:inactive_opacity`),
  - **predefinições** com um clique (100 / 90 / 80 / 70 / 60 %),
  - navegação completa por teclado, como os outros painéis do Omarchy.
- **Rodinha** sobre o ícone ajusta os dois valores (passo padrão 5%),
  mantendo a diferença entre ativa e inativas.
- **Clique direito** alterna entre 100% e os últimos valores usados.
- **OSD** nativo do Omarchy (quando a bandeja está fechada).
- **Persistente** — sobrevive a restart do shell, reboot e `hyprctl reload`.
- **Multi-monitor** — todas as instâncias da barra ficam sincronizadas.
- **IPC** — controle por atalhos ou scripts.
- Não altera nenhum arquivo de configuração; só opções de runtime do Hyprland.

## Prints

| Opaco | Transparente | OSD (rodinha no ícone) |
|:-----:|:------------:|:----------------------:|
| ![Bandeja em 100%](screenshots/tray-opaque.png) | ![Bandeja em 85% / 70%](screenshots/tray-transparent.png) | ![OSD](screenshots/osd.png) |

## Instalação

```sh
omarchy plugin add https://github.com/Rodrigogbhs/omaopacity.git --enable
```

Manual:

```sh
git clone https://github.com/Rodrigogbhs/omaopacity.git \
  ~/.config/omarchy/plugins/io.github.rodrigogbhs.omaopacity
omarchy plugin enable io.github.rodrigogbhs.omaopacity
```

## Uso

### Ícone na barra

| Ação | Resultado |
|------|-----------|
| Clique esquerdo | Abre / fecha a bandeja |
| Rodinha ↑ / ↓ | + / − um passo (nos dois sliders, mantendo a diferença) |
| Clique direito | Alterna 100% ↔ últimos valores |

### Bandeja

```
┌──────────────────────────────────────┐
│ 󰖎  Opacidade                 [■■ ]   │  ← switch: transparência on/off
│    ATIVA 80% · INATIVAS 65%          │
├──────────────────────────────────────┤
│ JANELA ATIVA                    80%  │
│ ━━━━━━━━━━━━━━━━━━━━━●──────────     │
├──────────────────────────────────────┤
│ JANELAS INATIVAS                65%  │
│ ━━━━━━━━━━━━━━━●────────────────     │
├──────────────────────────────────────┤
│ PREDEFINIÇÕES                        │
│ [100%] [90%] [80%] [70%] [60%]       │
└──────────────────────────────────────┘
```

| Entrada | Resultado |
|---------|-----------|
| Arrastar / rodinha no slider | Define aquele valor |
| Clique direito no slider | Volta aquele slider para 100% |
| Clique numa predefinição | Aplica o valor nos dois sliders |
| `j` `k` / `↑` `↓` | Navega entre switch, sliders e predefinições |
| `h` `l` / `←` `→` | Ajusta o slider selecionado (ou escolhe a predefinição) |
| `Enter` | Alterna transparência / aplica a predefinição selecionada |
| `Esc` | Fecha a bandeja |
| `Tab` | Pula para o próximo painel da barra |

## Configurações

Ficam na entrada do widget em `~/.config/omarchy/shell.json` (recarrega ao salvar):

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true,
  "presets": [100, 90, 80, 70, 60]
}
```

| Chave | Padrão | Descrição |
|-------|--------|-----------|
| `step` | `5` | Percentual por "clique" da rodinha / `up`/`down` via IPC. |
| `min` | `20` | Opacidade mínima permitida em % (limite rígido: 5). |
| `osd` | `true` | Mostra o OSD quando o valor muda (só com a bandeja fechada). |
| `presets` | `[100, 90, 80, 70, 60]` | Botões da linha de predefinições. |

## IPC / atalhos

```sh
omarchy-shell omaopacity up           # + passo (as duas)
omarchy-shell omaopacity down         # − passo (as duas)
omarchy-shell omaopacity reset        # 100% / 100%
omarchy-shell omaopacity toggle       # 100% ↔ últimos valores
omarchy-shell omaopacity set 80       # as duas num valor exato
omarchy-shell omaopacity active 85    # só a janela ativa
omarchy-shell omaopacity inactive 70  # só as inativas
omarchy-shell omaopacity get          # mostra "<ativa> <inativas>"
omarchy-shell omaopacity panel        # abre/fecha a bandeja
omarchy-shell omaopacity open         # abre a bandeja
omarchy-shell omaopacity close        # fecha a bandeja
```

Exemplo em `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + ALT + EQUAL", "Opacity up", "omarchy-shell omaopacity up")
o.bind("SUPER + ALT + MINUS", "Opacity down", "omarchy-shell omaopacity down")
o.bind("SUPER + ALT + 0", "Opacity toggle", "omarchy-shell omaopacity toggle")
```

## Como funciona

Ajusta `decoration:active_opacity` e `decoration:inactive_opacity` do Hyprland
em runtime (`hyprctl eval hl.config(...)` no Omarchy Quattro com config Lua,
`hyprctl keyword` no Hyprland legado). Esses valores **multiplicam** as regras
de opacidade por janela. O valor fica salvo em `~/.local/state/omaopacity` e é
reaplicado a cada evento `configreloaded`.

## Atualizar / remover

```sh
omarchy plugin update io.github.rodrigogbhs.omaopacity
omarchy plugin remove io.github.rodrigogbhs.omaopacity
```

## Licença

[MIT](LICENSE) © Rodrigo Guimaraes
