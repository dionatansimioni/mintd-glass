const { MenuState } = imports.menuState;

const app = (name, categories, keywords = '') => ({ name, keywords, categories: new Set(categories) });
const APPS = [app('Alarmes', ['util'], 'relógio despertador'), app('Área de Trabalho', ['prefs']), app('Calculadora', ['util', 'office'], 'conta'),
              app('Editor de texto', ['util']), app('Firefox', ['net'], 'navegador calc'), app('Gerenciador de Contas', ['prefs']), app('Terminal', ['prefs'])];
const CATEGORIES = [{ id: null, name: 'Todos' }, { id: 'util', name: 'Acessórios' }, { id: 'prefs', name: 'Preferências' }];
const menu = (grid = false) => { let m = new MenuState(); m.load(APPS, CATEGORIES, grid); return m; };
const names = m => m.visible.map(i => i.name);
const chosen = m => m.selected && m.selected.name;

test('abre com todos os aplicativos e nada selecionado', () => {
    let m = menu();
    equal([m.visible.length, m.selected, m.category.name], [7, null, 'Todos']);
});
test('a categoria filtra a lista', () => {
    let m = menu();
    m.choose('prefs');
    equal(names(m), ['Área de Trabalho', 'Gerenciador de Contas', 'Terminal']);
    equal(m.category.name, 'Preferências');
});
test('a busca ignora acentos e maiúsculas, e olha as palavras-chave', () => {
    let m = menu();
    m.search('AREA'); equal(names(m), ['Área de Trabalho']);
    m.search('relogio'); equal(names(m), ['Alarmes']);
});
test('a busca exige todas as palavras e vale para todas as categorias', () => {
    let m = menu();
    m.choose('util');
    m.search('  gerenciador   contas '); equal(names(m), ['Gerenciador de Contas']);
    m.search('gerenciador xyz'); equal([names(m), chosen(m)], [[], null]);
    m.search(''); equal(m.category.name, 'Acessórios');
});
test('a melhor escolha: começo do nome, depois o meio, depois palavras-chave', () => {
    let m = menu();
    m.search('t'); equal(chosen(m), 'Terminal');
    m.search('cont'); equal(chosen(m), 'Gerenciador de Contas');
    m.search('navegador'); equal(chosen(m), 'Firefox');
});
test('na lista, o teclado anda de um em um e para nas pontas', () => {
    let m = menu();
    equal([m.move('up'), chosen(m)], [true, 'Alarmes']);
    m.move('down'); equal(chosen(m), 'Área de Trabalho');
    m.move('up'); m.move('up'); equal(chosen(m), 'Alarmes');
    equal(m.move('right'), false);
});
test('na grade, anda por linhas e colunas', () => {
    let m = menu(true);
    m.arrange(300, 100);
    equal(m.move('right'), false);    // sem escolha, a seta é do campo de busca
    m.move('down'); m.move('right'); equal(chosen(m), 'Área de Trabalho');
    m.move('down'); equal(chosen(m), 'Firefox');
    m.move('down'); equal(chosen(m), 'Terminal');
    m.search('a'); equal(m.move('left'), false);
    equal(m.move('down'), true);
});
test('sem resultados, as setas não escolhem nada', () => {
    let m = menu();
    m.search('xyz');
    equal([m.move('down'), m.selected], [true, null]);
});
test('a grade divide a largura em colunas iguais', () => {
    let grid = menu(true).arrange(644, 96);
    equal([grid.columns, grid.cell, grid.rows, grid.at(0), grid.at(6)], [6, 107, 2, [0, 0], [0, 1]]);
    equal(menu(true).arrange(50, 96).columns, 1);
});
test('categorias: sempre na lista, por botão na grade, nunca na busca', () => {
    equal(menu().panes, { favorites: true, toggle: false, categories: true, expanded: false });
    let m = menu(true);
    equal(m.panes, { favorites: true, toggle: true, categories: false, expanded: false });
    m.toggleCategories(); equal(m.panes.categories, true);
    m.choose('util'); equal(m.panes.categories, true);
    m.search('a'); equal([m.panes.favorites, m.panes.toggle, m.panes.categories], [false, false, false]);
});
test('ao fechar, volta tudo ao começo', () => {
    let m = menu(true);
    m.toggleCategories(); m.choose('util'); m.search('a'); m.reset();
    equal([m.visible.length, m.selected, m.category.id, m.panes.categories], [7, null, null, false]);
});
test('recarregar os aplicativos mantém a categoria, se ela ainda existir', () => {
    let m = menu();
    m.choose('util'); m.load(APPS, CATEGORIES, false); equal(m.category.id, 'util');
    m.load(APPS, CATEGORIES.slice(0, 1), false); equal([m.category.id, m.visible.length], [null, 7]);
});
