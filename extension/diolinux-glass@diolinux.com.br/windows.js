// Cuida das janelas: cantos arredondados em todas e blur nas translúcidas.

const Meta = imports.gi.Meta;
const Me = imports.ui.extension.getCurrentExtension();
const { RoundedCorners } = Me.imports.effects;
const { WindowBlur } = Me.imports.blur;

const NAME = 'diolinux-rounded-corners';
const ROUNDED_TYPES = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG,
                       Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY];

var WindowDecorator = class {
    // options: { corners, cornerRadius, blur, blurRadius, blurExclude }
    constructor(options) {
        this._opts = options;
        this._windows = new Map();   // MetaWindowActor -> { win, winIds, actorIds, blur }
        this._mapId = global.window_manager.connect('map', (wm, actor) => this._track(actor));
        this._stackId = global.display.connect('restacked', () => this._eachBlur(b => b.restack()));
        global.get_window_actors().forEach(a => this._track(a));
    }

    _eachBlur(callback) {
        this._windows.forEach(data => { if (data.blur) callback(data.blur); });
    }

    _track(actor) {
        let win = actor.meta_window;
        if (this._windows.has(actor) || !win || !ROUNDED_TYPES.includes(win.get_window_type()))
            return;
        let sync = () => this._sync(actor);
        let data = {
            win,
            blur: null,
            winIds: ['size-changed', 'notify::fullscreen', 'notify::maximized-horizontally',
                     'notify::maximized-vertically'].map(s => win.connect(s, sync)),
            actorIds: [actor.connect('notify::allocation', sync),
                       actor.connect('destroy', () => this._untrack(actor, true))],
        };
        this._windows.set(actor, data);
        let o = this._opts;
        // Não há como saber se a janela é translúcida; atrás de uma opaca o blur
        // apenas não aparece.
        if (o.blur && !o.blurExclude.includes((win.get_wm_class() || '').toLowerCase()))
            data.blur = new WindowBlur(actor, o.blurRadius, o.corners ? o.cornerRadius : 0);
        sync();
    }

    // A superfície da janela; o blur também é filho do mesmo ator.
    _surface(actor) {
        return actor.get_children().find(c => c.toString().includes('MetaSurfaceActor'));
    }

    _sync(actor) {
        let { win, blur } = this._windows.get(actor);
        if (blur) blur.sync();
        this._eachBlur(b => b.syncLayer(actor));
        let surface = this._surface(actor);
        if (!surface || !this._opts.corners) return;
        let effect = surface.get_effect(NAME);

        // Janela encostada nas bordas da tela fica reta, como se espera.
        if (win.is_fullscreen() || win.maximized_horizontally || win.maximized_vertically) {
            if (effect) surface.remove_effect(effect);
            return;
        }
        if (!effect) {
            effect = new RoundedCorners();
            surface.add_effect_with_name(NAME, effect);
        }
        let f = win.get_frame_rect(), b = win.get_buffer_rect();
        let [x, y] = [f.x - b.x, f.y - b.y];
        effect.update(surface.width, surface.height,
                      [x, y, x + f.width, y + f.height], this._opts.cornerRadius);
    }

    _untrack(actor, destroyed = false) {
        let data = this._windows.get(actor);
        if (!data) return;
        this._windows.delete(actor);
        this._eachBlur(b => b.dropLayer(actor));
        data.winIds.forEach(id => data.win.disconnect(id));
        if (data.blur) data.blur.destroy(destroyed);
        if (destroyed) return;
        data.actorIds.forEach(id => actor.disconnect(id));
        let surface = this._surface(actor);
        if (surface && surface.get_effect(NAME)) surface.remove_effect_by_name(NAME);
    }

    destroy() {
        global.window_manager.disconnect(this._mapId);
        global.display.disconnect(this._stackId);
        [...this._windows.keys()].forEach(a => this._untrack(a));
    }
};
