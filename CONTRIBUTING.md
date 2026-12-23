# Como contribuir

Relatos de defeitos e sugestões são bem-vindos nas *issues*, em português ou
inglês. *Issues and pull requests in English are welcome too.*

## Preparar

Os testes usam o Cinnamon do próprio sistema, Pillow e
[gitleaks](https://github.com/gitleaks/gitleaks).

- `tools/nested.sh COMANDO` abre um Cinnamon isolado, sem afetar a sua sessão.
- `cjs tests/rules/run.js` testa em um instante as regras que não dependem da tela.
- `tests/run-all.sh` executa tudo (cerca de 2 minutos). Rode antes de enviar.

Os temas são gerados por `tools/build-theme.py` a partir do Mint-Y instalado:
edite `theme/`, nunca o resultado. Os termos do código estão no
[GLOSSARY.md](GLOSSARY.md).

## Auditoria visual

`tools/audit.py` captura programas em uma sessão isolada e mede a distância do
botão fechar até as bordas (o padrão é 20 px):

```sh
NEST_SETUP=$PWD/tests/nested-setup.sh tools/nested.sh python3 tools/audit.py /tmp/telas "calc=gnome-calculator"
```

## Site

O site é a pasta `docs/`. Para refazer as fotos do comparativo:

```sh
tools/showcase.sh /tmp/fotos && tools/build-site-images.py /tmp/fotos
```
