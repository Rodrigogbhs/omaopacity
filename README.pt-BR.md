# OmaOpacity

> 🇺🇸 [Read in English](README.md)

Widget de barra para o [Omarchy](https://omarchy.org) que controla a
**opacidade global das janelas** do Hyprland. Passe o mouse sobre o ícone e
use a rodinha: todas as janelas ficam mais (ou menos) transparentes na hora,
com um OSD mostrando o valor atual.

| Ícone | Estado |
|-------|--------|
| `󰖌` | 100% — totalmente opaco |
| `󰖎` | abaixo de 100% — transparência ativa (ícone destacado) |

## Recursos

- **Rodinha** sobre o ícone ajusta a opacidade em passos configuráveis (padrão 5%).
- **Clique esquerdo** volta para 100%.
- **Clique direito** alterna entre 100% e o último valor usado.
- **OSD** nativo do Omarchy.
- **Persistente** — sobrevive a restart do shell, reboot e `hyprctl reload`.
- **Multi-monitor** — todas as instâncias da barra ficam sincronizadas.
- **IPC** — controle por atalhos ou scripts.
- Não altera nenhum arquivo de configuração; só opções de runtime do Hyprland.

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

| Ação | Resultado |
|------|-----------|
| Rodinha ↑ / ↓ sobre o ícone | + / − um passo |
| Clique esquerdo | Volta para 100% |
| Clique direito | Alterna 100% ↔ último valor |

## Configurações

Ficam na entrada do widget em `~/.config/omarchy/shell.json` (recarrega ao salvar):

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true
}
```

| Chave | Padrão | Descrição |
|-------|--------|-----------|
| `step` | `5` | Percentual por "clique" da rodinha / `up`/`down` via IPC. |
| `min` | `20` | Opacidade mínima permitida em % (limite rígido: 5). |
| `osd` | `true` | Mostra o OSD quando o valor muda. |

## IPC / atalhos

```sh
omarchy-shell omaopacity up        # + passo
omarchy-shell omaopacity down      # − passo
omarchy-shell omaopacity reset     # 100%
omarchy-shell omaopacity toggle    # 100% ↔ último valor
omarchy-shell omaopacity set 80    # valor exato
omarchy-shell omaopacity get       # mostra o valor atual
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
