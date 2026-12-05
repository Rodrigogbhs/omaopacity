# OmaOpacity

> 🇺🇸 [Read in English](README.md)

Widget minimalista para a barra do [Omarchy](https://omarchy.org), com controle
de opacidade do Hyprland. A bandeja principal mantém os dois sliders e os
presets. **Perfis e configurações** abre os controles opcionais.

![Bandeja do OmaOpacity (interface 1.1)](preview.png)

## Versão 1.2.2

- Limita a 128 KiB a saída combinada dos comandos do Hyprland durante a leitura, antes de decodificar o texto ou interpretar o JSON. Isso também vale para os dados da janela em foco.

### Novidades introduzidas na versão 1.2.1

- Ajustes repetidos de opacidade por aplicativo não acumulam regras sem limite.
  Após atualizar da versão 1.2.0, uma recarga normal da configuração do
  Hyprland limpa os registros antigos desativados. O plugin não força a recarga.

### Novidades introduzidas na versão 1.2.0

- Um controlador e um alvo IPC compartilhados entre todos os monitores.
- Ajustes agrupados em intervalos de 80 ms, preservando o último valor.
- Respostas do `hyprctl` verificadas, limite de 2,5 s por comando, espera de
  bloqueio limitada, tentativa de reversão em falhas parciais e erros visíveis.
- Seleção prévia de Lua ou Hyprlang; nunca executa ambos por tentativa.
- Estado gravado de forma atômica e privada, com migração dos formatos 1.0/1.1.
- Primeira instalação acompanha o tema até você fazer um ajuste.
- Restauração explícita dos valores anteriores antes da remoção.
- Idioma do Omarchy acompanhado ao vivo: português brasileiro e inglês, com
  fallback para inglês, números localizados e espelhamento da bandeja pelo shell.
- Até 12 perfis nomeados, atalho manual **Foco · 100% / 65%**, configurações
  gráficas de passo/mínimo/OSD e percentual opcional na barra.
- Alternância de blur quando disponível. Regras por aplicativo no backend Lua,
  com classe exata, valores próprios para foco/sem foco e remoção individual.

O plugin não acessa a rede em execução, não coleta dados, não altera arquivos de
configuração e não exige privilégios ou pacotes Python externos.

## Compatibilidade

Requer o shell Quickshell do Omarchy com `qs.Ui` e
`qs.Commons.Translations`, Python **3.10+** e `hyprctl` no PATH. Ambiente
validado: Omarchy **4.5.0-3**, Hyprland **0.56.2**, Quickshell **0.3.2**.
Não foi determinada uma versão mínima antiga do Omarchy; shells sem esses
componentes não carregam esta versão.

Os comandos globais Lua e Hyprlang têm testes de regressão. Regras por
aplicativo exigem `hl.window_rule` com handles e `set_enabled`; ficam
indisponíveis no Hyprlang, para evitar remover regras anônimas do tema ou de
outras ferramentas. O blur só é oferecido quando a opção correspondente pode
ser consultada; raio e passes continuam definidos pelo tema.

Os testes efetivamente executados e seus limites estão em
[VALIDATION.md](VALIDATION.md).

## Instalação e atualização

```sh
omarchy plugin add https://github.com/Rodrigogbhs/omaopacity.git --enable
# Para uma instalação existente:
omarchy plugin update io.github.rodrigogbhs.omaopacity
```

A instalação segue a branch padrão do repositório. O catálogo oficial pode
continuar oferecendo um commit verificado anterior enquanto a atualização
aguarda revisão. Veja [SUBMISSION.md](SUBMISSION.md).

## Uso

| Ação | Resultado |
| --- | --- |
| Clique esquerdo no ícone | Abre/fecha a bandeja |
| Rodinha no ícone | Ajusta os dois valores globais, mantendo a diferença nos limites |
| Clique direito / interruptor | Alterna 100% ↔ último par transparente |
| Arrastar/rodinha no slider | Ajusta aquele valor global |
| Clique direito no slider | Define aquele valor em 100% |
| Preset | Aplica o valor às duas opacidades |
| `j/k`, setas e `Enter` | Navega e ativa a bandeja principal |
| `Tab` na bandeja principal | Troca de painel da barra |
| Perfis e configurações | Expande controles opcionais; `Tab` navega e `Esc` retorna |

Perfis salvam apenas o par global com foco/sem foco. Digite um nome e salve o
par atual. Clique no perfil para aplicar; clique direito ou Delete no botão do
perfil para excluir. **Foco** é um preset manual, sem automação por aplicativo.

Para regras por aplicativo, informe a classe exata indicada por
`hyprctl -j clients`, ajuste os sliders do aplicativo e salve. Esses sliders
não alteram a opacidade global. A regra vale para janelas existentes e futuras
da mesma classe; **Remover <classe>** remove apenas a regra do plugin.

A opacidade global normalmente multiplica as regras do tema. As regras próprias
por aplicativo usam `override` para foco/sem foco, evitando essa multiplicação;
a transparência do próprio aplicativo, tela cheia e regras posteriores ainda
podem afetar o resultado. Handles desativados permanecem no compositor até o
próximo reload. Regras de outras ferramentas não são apagadas.

## Configurações

As configurações inline anteriores em `~/.config/omarchy/shell.json` continuam
aceitas:

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true,
  "indicator": false,
  "presets": [100, 90, 80, 70, 60],
  "backend": "auto"
}
```

`step` aceita 1–100; `min`, 5–100; `presets` exibe até seis valores numéricos.
`osd` ativa o indicador nativo após um ajuste confirmado, com a bandeja fechada.
`indicator` acrescenta o percentual ao ícone. `backend: auto` usa
`Hyprland.usingLua`; `lua` e `hyprlang` permitem seleção explícita.

Preferências alteradas pela interface são salvas no arquivo de estado e **têm
prioridade** sobre os valores inline. Não há polling, agendamento, regras por
workspace ou troca automática de perfil.

## IPC

Os comandos existentes continuam disponíveis:

```sh
omarchy-shell omaopacity up
omarchy-shell omaopacity down
omarchy-shell omaopacity reset           # 100/100; não restaura o estado anterior
omarchy-shell omaopacity toggle
omarchy-shell omaopacity set 80
omarchy-shell omaopacity active 85
omarchy-shell omaopacity inactive 70
omarchy-shell omaopacity get             # "<ativa> <inativa>"
omarchy-shell omaopacity panel           # também open / close
```

Novos comandos:

```sh
omarchy-shell omaopacity status
omarchy-shell omaopacity saveProfile Trabalho
omarchy-shell omaopacity profile Trabalho
omarchy-shell omaopacity deleteProfile Trabalho
omarchy-shell omaopacity blur on         # on / off
omarchy-shell omaopacity app Alacritty 90 75
omarchy-shell omaopacity removeApp Alacritty
omarchy-shell omaopacity restore
```

A aplicação é assíncrona: a resposta numérica representa o valor solicitado.
Consulte `status` e aguarde `busy: false`, nenhuma operação pendente e `error`
vazio para confirmar a conclusão. A bandeja mostra falhas. Entradas inválidas
ou não finitas são rejeitadas; números válidos são limitados à faixa permitida.

## Restaurar e remover com segurança

**Restaure antes de desativar ou remover.** `reset` define 100/100. `restore`
restaura os valores exatos capturados antes do primeiro ajuste nesta sessão do
compositor e desativa as regras próprias. Reload de tema/configuração renova a
referência antes de reaplicar os valores gerenciados. A referência não é
reutilizada em outra sessão após reiniciar o compositor.

1. Clique em **Restaurar os ajustes anteriores do compositor**, ou execute
   `omarchy-shell omaopacity restore`.
2. Aguarde `status` indicar ociosidade, `state.paused: true` e `error` vazio.
3. Remova:

```sh
omarchy plugin remove io.github.rodrigogbhs.omaopacity
```

A reaplicação fica pausada até o próximo ajuste de opacidade/blur/aplicativo.
O Omarchy não oferece um hook assíncrono confiável de remoção: encerrar ou matar
o shell não garante restauração. O plugin não dispara comandos sem confirmação
no destrutor nem executa `hyprctl reload` indiscriminadamente.

Se o shell estiver indisponível e os arquivos do plugin ainda existirem, use o
helper local e confira `ok: true` na resposta JSON:

```sh
python3 ~/.config/omarchy/plugins/io.github.rodrigogbhs.omaopacity/backend/omaopacity.py \
  '{"action":"restore","backend":"auto"}'
```

Em Hyprland antigo sem `status.configProvider`, informe `backend: hyprlang`
explicitamente. Referência ausente/corrompida impede reconstruir alterações
anteriores; o plugin preserva o arquivo corrompido e apresenta erro.

## Estado, testes e diagnóstico

O arquivo continua em `$XDG_STATE_HOME/omaopacity` (normalmente
`~/.local/state/omaopacity`), agora com versão de formato, perfis, preferências,
regras e referência de restauração. Os formatos antigos migram automaticamente.
Há trava `.lock`, permissões 0600, substituição atômica e fsync.

```sh
python3 -m unittest discover -s tests -v
python3 tests/check_qml.py                # Qt 6 qmlformat
python3 tests/qml_smoke.py                # Omarchy + Quickshell instalados
python3 tests/qml_smoke.py --panel        # bandeja isolada, backend simulado
omarchy plugin validate .
```

O GitHub Actions verifica Python 3.10/3.13, empacotamento, traduções e sintaxe
QML. Os testes de runtime QML são locais. Consulte `omaopacity status` em caso
de falha; verifique Python/`hyprctl` e instalações duplicadas com ID antigo
`omaopacity`. Falhas preservam o estado salvo anterior e tentam reverter a
mutação; se o compositor também recusar a reversão, um registro de recuperação
impede novos ajustes até uma restauração bem-sucedida. Outras ferramentas de opacidade podem
conflitar com os valores salvos.

A arquitetura, opções completas e limitações também estão no
[README em inglês](README.md).

## Licença

[MIT](LICENSE) © Rodrigo Guimaraes
