// Cantos arredondados em todas as janelas, inclusive nos inferiores.

const Meta = imports.gi.Meta;
const Me = imports.ui.extension.getCurrentExtension();
const { RoundedCorners } = Me.imports.effects;

const NAME = 'diolinux-rounded-corners';
const ROUNDED_TYPES = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG,
                       Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY];

var WindowCorners = class {
    constructor(radius) {
        this._radius = radius;
        this._windows = new Map();   // MetaWindowActor -> ids de sinais
        this._mapId = global.window_manager.connect('map', (wm, actor) => this._track(actor));
        global.get_window_actors().forEach(a => this._track(a));
    }

    setRadius(radius) {
        this._radius = radius;
        for (let actor of this._windows.keys()) this._sync(actor);
    }

    _track(actor) {
        let win = actor.meta_window;
        if (this._windows.has(actor) || !win || !ROUNDED_TYPES.includes(win.get_window_type()))
            return;
        let sync = () => this._sync(actor);
        this._windows.set(actor, {
            win,
            winIds: ['size-changed', 'notify::fullscreen', 'notify::maximized-horizontally',
                     'notify::maximized-vertically'].map(s => win.connect(s, sync)),
            actorIds: [actor.connect('notify::allocation', sync),
                       actor.connect('destroy', () => this._untrack(actor, true))],
        });
        sync();
    }

    _sync(actor) {
        let { win } = this._windows.get(actor);
        let surface = actor.get_first_child();
        if (!surface) return;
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
                      [x, y, x + f.width, y + f.height], this._radius);
    }

    _untrack(actor, destroyed = false) {
        let data = this._windows.get(actor);
        if (!data) return;
        this._windows.delete(actor);
        data.winIds.forEach(id => data.win.disconnect(id));
        if (destroyed) return;
        data.actorIds.forEach(id => actor.disconnect(id));
        let surface = actor.get_first_child();
        if (surface) surface.remove_effect_by_name(NAME);
    }

    destroy() {
        global.window_manager.disconnect(this._mapId);
        [...this._windows.keys()].forEach(a => this._untrack(a));
    }
};
