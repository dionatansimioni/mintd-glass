# Glossário

Termos usados no código, nos comentários e nos testes.

**Painel**: o painel do Cinnamon. O ator dele é maior que a barra visível: sobra
a margem de cada lado.

**Barra**: a parte visível do painel, desenhada pela extensão. _Evitar_: chamar a
barra de painel quando a diferença de tamanho importa.

**Flutuando / encostada**: os dois estados da barra. Flutuando, ela fica afastada
das bordas da tela; encostada, vai de ponta a ponta, porque uma janela maximizada
ou lado a lado chegou até ela.

**Margem**: a distância entre a barra flutuando e a borda da tela. Os menus
guardam a mesma distância da barra e das bordas.

**Vidro**: superfície translúcida com blur atrás. Sem o blur, é só translúcida.

**Quase sólida**: superfície sem vidro, com opacidade alta para ser legível
(notificações, Alt+Tab).

**Forma da janela**: o contorno sem a sombra e o raio dos cantos, já com as opções
do usuário. É **reta** quando o raio é zero.

**Miniatura**: cópia reduzida de uma janela, na lista de janelas e no Alt+Tab.

**Superfície**: cada imagem que um app entrega para uma janela. Uma janela pode
ter várias.

**Estado do menu**: o que o Diolinux Menu mostra e o que está selecionado, sem
depender de como é desenhado.

**Medidas**: tamanhos fixos do painel, em `theme/metrics.json`. As cores ficam na
**paleta**, em `theme/palette.json`.

**Gerador**: `tools/build-theme.py`, que cria os temas a partir do Mint-Y.

**Registro**: a lista do que o instalador gravou, usada para apagar o que uma
versão nova deixou de usar.

**Sessão isolada**: um Cinnamon aninhado e descartável, aberto por
`tools/nested.sh`. **Sessão real** é a do usuário.

**Bancada**: `tools/bench.py`, o que os testes usam para conversar com a sessão
isolada.
