# Publicar no Cinnamon Spices

Estudo feito em 23/12/2026, com base nos READMEs, nos validadores e no guia de
revisão dos repositórios `linuxmint/cinnamon-spices-*`.

## Conclusão

Dá para enviar as três partes, em repositórios diferentes, um pull request para cada:

| Parte | Repositório | Situação |
|---|---|---|
| MintD Glass (extensão) | `cinnamon-spices-extensions` | passa no validador oficial |
| MintD Menu (applet) | `cinnamon-spices-applets` | passa no validador oficial |
| MintD-Glass e MintD-Glass-Dark (temas) | `cinnamon-spices-themes` | passam no validador oficial |

Passar no validador não garante a aprovação: pessoas da equipe revisam cada envio.

`tools/build-spices.py PASTA USUARIO_DO_GITHUB` monta os pacotes.

## O que não cabe lá

As regras aceitam só arquivos do próprio tema. Ficam de fora os ícones, os papéis
de parede, a fonte, o estilo dos apps libadwaita, a paleta do terminal, a cópia
para programas de administrador e o ajuste do painel. Quem instalar pelo Spices
terá o visual principal, mas precisará ativar cada parte em Configurações.

## Regras que nos afetam

- **Nada de apontar para fora.** Um pacote do Spices não pode indicar uma versão
  "completa" em outro lugar, mesmo gratuita. Os textos dos pacotes não citam este
  repositório nem o `install.sh`, e devem continuar assim.
- **O autor é a conta do GitHub** que abre o pull request.
- **Código feito com ajuda de IA** é aceito, mas eles pedem que uma pessoa leia o
  guia `.github/copilot-instructions.md` e revise o código antes de enviar.
- **Funções repetidas** podem ser motivo de recusa ou remoção. Já existe a
  extensão *Blur Cinnamon*. As diferenças que valem citar no envio: blur ao vivo
  das janelas que estão atrás, cantos em todas as superfícies e painel que encosta.
- **Temas pouco usados são retirados** de tempos em tempos.

## O que falta antes de enviar

- [ ] Trocar a leitura síncrona de `/proc/PID/maps`, em `windows.js`: o guia pede
      para evitar qualquer leitura síncrona.
- [ ] Usar `GLib.SOURCE_REMOVE` e `Clutter.EVENT_*` no lugar de `true` e `false`.
- [ ] Testar no X11 e, se possível, em outra versão do Cinnamon.
- [ ] Testar cada parte sozinha, sem as outras instaladas.
- [ ] Testar a instalação com o `test-spice` de cada repositório.
- [ ] Leitura do código por uma pessoa.

Ordem sugerida: a extensão primeiro, por ser a parte que mais se destaca; depois
os temas, cujo texto poderá citar uma extensão já aprovada; por fim, o menu.
