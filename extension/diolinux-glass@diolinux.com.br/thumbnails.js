// Arredonda as miniaturas de janelas da lista de janelas e do Alt+Tab.

const Main = imports.ui.main;
const Me = imports.ui.extension.getCurrentExtension();
const { RoundedCorners } = Me.imports.effects;

const NAME = 'diolinux-thumbnail';
const MENU = 'grouped-window-list-thumbnail-menu';
const CLONE = /^(RealWindowClone|TextureWindowClone) /;    // nomes dados por misc/windowUtils.js
const MIN_RADIUS = 7;
const WINDOW_RADIUS = 12;

var ThumbnailRounder = class {
    constructor() {
        this._ids = new Map();       // ator -> ids de sinais
        this._rootId = Main.uiGroup.connect('actor-added', (g, actor) => this._consider(actor));
        Main.uiGroup.get_children().forEach(a => this._consider(a));
    }

    _connect(actor, handlers) {
        if (this._ids.has(actor)) return false;
        let ids = Object.entries(handlers).map(([sig, fn]) => actor.connect(sig, fn));
        ids.push(actor.connect('destroy', () => this._ids.delete(actor)));
        this._ids.set(actor, ids);
        return true;
    }

    // Um menu só se revela como o das miniaturas depois de montado; por isso a
    // verificação é ao aparecer, e os outros menus não são percorridos.
    _consider(actor) {
        if (actor.name === 'altTabPopup') {
            this._scan(actor);
        } else if (actor.has_style_class_name && actor.has_style_class_name('menu')) {
            let check = () => {
                if (this._watching(actor)) return;
                if ([actor, ...actor.get_children()].some(a => a.has_style_class_name && a.has_style_class_name(MENU)))
                    actor.get_children().forEach(c => this._scan(c));
            };
            this._connect(actor, { show: check });
            check();
        }
    }

    _watching(menu) { return menu.get_children().some(c => this._ids.has(c)); }

    // As miniaturas são criadas e trocadas com o menu já aberto.
    _scan(actor) {
        if (CLONE.test(actor.name || '')) this._round(actor);
        else if (this._connect(actor, { 'actor-added': (a, child) => this._scan(child) }))
            actor.get_children().forEach(c => this._scan(c));
    }

    _round(clone) {
        let source = clone.source || global.get_window_actors().find(a => a.get_texture() === clone.content);
        if (!source || !source.meta_window || clone.get_effect(NAME)) return;
        let effect = new RoundedCorners();
        let update = () => {
            let [w, h] = clone.get_size(), win = source.meta_window;
            if (w <= 0 || h <= 0 || !win) return;
            // A imagem inclui a margem da sombra; o recorte é na borda da janela.
            let f = win.get_frame_rect(), b = win.get_buffer_rect(), k = w / b.width;
            let bounds = [f.x - b.x, f.y - b.y, f.x - b.x + f.width, f.y - b.y + f.height].map(v => v * k);
            effect.update(w, h, bounds, Math.max(MIN_RADIUS * global.ui_scale, WINDOW_RADIUS * k));
        };
        clone.add_effect_with_name(NAME, effect);
        this._connect(clone, { 'notify::allocation': update });
        update();
    }

    destroy() {
        Main.uiGroup.disconnect(this._rootId);
        this._ids.forEach((ids, actor) => {
            ids.forEach(id => actor.disconnect(id));
            if (actor.get_effect(NAME)) actor.remove_effect_by_name(NAME);
        });
        this._ids.clear();
    }
};
