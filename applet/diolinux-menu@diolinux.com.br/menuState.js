// Estado do menu: o que está à mostra, o que está selecionado e onde cada item
// fica na grade. Só decide; quem desenha é applet.js, depois de cada mudança.
// Não usa nada do Cinnamon, para ser testado fora dele (tests/rules).

// Sem acentos nem maiúsculas: "Calculadora" é achada por "calc", "relógio" por "relogio".
var normalize = s => (s || '').normalize('NFKD').replace(/\p{Grapheme_Extend}/gu, '').toLowerCase();

var MenuState = class {
    constructor() {
        this._items = [];
        this._categories = [];
        this._grid = false;
        this._words = [];
        this._category = null;     // null = todos
        this._expanded = false;
        this._columns = 1;
        this.visible = [];         // itens à mostra, em ordem
        this.selected = null;      // o que o Enter abre
    }

    // items: objetos com { name, keywords, categories: Set }; voltam os mesmos em
    // visible e selected. categories: [{ id, name }].
    load(items, categories, grid) {
        this._items = items.map(item => ({ item, name: normalize(item.name), text: normalize(`${item.name} ${item.keywords || ''}`) }));
        this._categories = categories;
        this._grid = grid;
        this._columns = 1;
        if (!categories.some(c => c.id === this._category)) this._category = null;
        this._refresh();
    }

    // Todas as palavras precisam aparecer; a busca ignora a categoria.
    search(text) {
        this._words = normalize(text).split(/\s+/).filter(w => w);
        this._refresh();
    }

    choose(id) {
        this._category = id;
        this._refresh();
    }

    toggleCategories() { this._expanded = !this._expanded; }

    // Como o menu abre: tudo à mostra, sem busca, categorias recolhidas.
    reset() {
        this._words = [];
        this._category = null;
        this._expanded = false;
        this._refresh();
    }

    get grid() { return this._grid; }
    get searching() { return this._words.length > 0; }
    get category() { return this._categories.find(c => c.id === this._category) || null; }

    // O que aparece em volta dos aplicativos. Na lista as categorias ficam sempre
    // à vista; na grade, um botão as revela.
    get panes() {
        let browsing = !this.searching;
        return { favorites: browsing, toggle: browsing && this._grid,
                 categories: browsing && (!this._grid || this._expanded), expanded: this._expanded };
    }

    // Uma tecla de direção: 'up', 'down', 'left' ou 'right'. Falso se ela não tem uso aqui.
    move(direction) {
        // Os lados só valem na grade e com um item escolhido; na busca, movem o cursor do texto.
        let sideways = this._grid && this.selected && !this.searching ? 1 : 0;
        let step = { up: -this._columns, down: this._columns, left: -sideways, right: sideways }[direction];
        if (!step) return false;
        let i = this.visible.indexOf(this.selected);
        if (this.visible.length)
            this.selected = this.visible[Math.max(0, Math.min(this.visible.length - 1, i < 0 ? 0 : i + step))];
        return true;
    }

    // Distribui os itens em colunas iguais: { columns, rows, cell, at(i) -> [coluna, linha] }.
    arrange(width, minCell) {
        let columns = this._columns = Math.max(1, Math.floor(width / minCell));
        return { columns, rows: Math.ceil(this.visible.length / columns), cell: Math.floor(width / columns),
                 at: i => [i % columns, Math.floor(i / columns)] };
    }

    _refresh() {
        let words = this._words, shown = this._items.filter(({ item, text }) =>
            words.length ? words.every(w => text.includes(w)) : this._category === null || item.categories.has(this._category));
        this.visible = shown.map(entry => entry.item);
        // Na busca, quem tem o termo no começo do nome é a melhor escolha.
        let best = !words.length ? null : shown.find(e => e.name.startsWith(words[0])) || shown.find(e => e.name.includes(words[0])) || shown[0];
        this.selected = best ? best.item : null;
    }
};
