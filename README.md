# Tema Diolinux para Linux Mint (Cinnamon)

Em desenvolvimento. Os objetivos estão em `objetivos.txt`.

## Estrutura

- `extension/`: extensão **Diolinux Glass**: blur atrás do painel e dos menus e
  cantos arredondados em todas as janelas.
- `tools/nested.sh`: abre um Cinnamon aninhado, isolado da sua sessão, para
  desenvolver sem risco. `tools/nest-eval.sh` avalia JavaScript dentro dele.
- `tests/test-extension.sh`: testes da extensão, medidos em pixels da tela.

## Testar

    tests/test-extension.sh

Requer Cinnamon 6.8 (Wayland), Python 3 com PyGObject e Pillow.
