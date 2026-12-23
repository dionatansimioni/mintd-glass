// Cuida das janelas: cantos arredondados em todas e blur nas translúcidas.

const GLib = imports.gi.GLib;
const Meta = imports.gi.Meta;
const Me = imports.ui.extension.getCurrentExtension();
const { RoundedCorners } = Me.imports.effects;
const { WindowBlur } = Me.imports.blur;
const { SurfaceWatcher, surfacesOf } = Me.imports.surfaces;

const NAME = 'diolinux-rounded-corners';
const ROUNDED_TYPES = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG,
                       Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY];

// Menus e listas de seleção dos apps: já vêm arredondados, só falta o blur.
const POPUP_TYPES = [Meta.WindowType.DROPDOWN_MENU, Meta.WindowType.POPUP_MENU, Meta.WindowType.COMBO];
const POPUP_RADIUS = 12;    // o mesmo de theme/gtk-3.0.css

// Só os menus do GTK3 usam o nosso tema e têm a forma exata da janela. Os do
// Firefox, Chromium e GTK4 incluem sombra ou seta, e o blur apareceria em volta.
const gtk3Pids = new Map();
function isGtk3(pid) {
    if (pid <= 0) return false;
    if (!gtk3Pids.has(pid)) {
        let answer = false;
        try {
            let maps = imports.byteArray.toString(GLib.file_get_contents(`/proc/${pid}/maps`)[1]);
            answer = maps.includes('libgtk-3.so') && !/libxul|libcef|chrome|electron|libffmpeg\.so$/m.test(maps);
        } catch (e) { /* processo de outro usuário ou já encerrado */ }
        if (gtk3Pids.size > 200) gtk3Pids.clear();
        gtk3Pids.set(pid, answer);
    }
    return gtk3Pids.get(pid);
}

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
        if (this._windows.has(actor) || !win) return;
        let popup = POPUP_TYPES.includes(win.get_window_type());
        if (popup ? !(this._opts.blur && isGtk3(win.get_pid())) : !ROUNDED_TYPES.includes(win.get_window_type()))
            return;
        let sync = () => this._sync(actor);
        let data = {
            win,
            popup,
            blur: null,
            winIds: ['size-changed', 'notify::fullscreen', 'notify::maximized-horizontally',
                     'notify::maximized-vertically'].map(s => win.connect(s, sync)),
            actorIds: [actor.connect('notify::allocation', sync),
                       actor.connect('destroy', () => this._untrack(actor, true))],
        };
        this._windows.set(actor, data);
        data.watcher = new SurfaceWatcher(actor, sync);
        let o = this._opts;
        // Não há como saber se a janela é translúcida; atrás de uma opaca o blur
        // apenas não aparece.
        if (o.blur && !o.blurExclude.includes((win.get_wm_class() || '').toLowerCase()))
            data.blur = new WindowBlur(actor, o.blurRadius, popup ? POPUP_RADIUS : o.corners ? o.cornerRadius : 0);
        sync();
    }

    _sync(actor) {
        let data = this._windows.get(actor);
        if (!data) return;    // sinal que chegou durante a remoção
        let { win, blur, popup } = data;
        if (blur) blur.sync();
        this._eachBlur(b => b.syncLayer(actor));
        if (popup || !this._opts.corners) return;
        // Janela encostada nas bordas da tela fica reta, como se espera.
        let square = win.is_fullscreen() || win.maximized_horizontally || win.maximized_vertically;
        let f = win.get_frame_rect(), b = win.get_buffer_rect();
        let bounds = [f.x - b.x, f.y - b.y, f.x - b.x + f.width, f.y - b.y + f.height];
        surfacesOf(actor).forEach((surface, i) => {
            let effect = surface.get_effect(NAME);
            // Das superfícies extras, só interessam as que ocupam uma quina.
            if (square || this._overflows(surface) || (i > 0 && !this._coversCorner(surface, bounds))) {
                if (effect) surface.remove_effect(effect);
                return;
            }
            if (!effect) {
                effect = new RoundedCorners();
                surface.add_effect_with_name(NAME, effect);
            }
            let { x, y } = surface;
            effect.update(surface.width, surface.height,
                          [bounds[0] - x, bounds[1] - y, bounds[2] - x, bounds[3] - y], this._opts.cornerRadius);
        });
    }

    // Um efeito do Clutter desenha no máximo o tamanho da tela e cortaria o resto.
    // Só passa disso quem traz a própria sombra, e esses já vêm arredondados.
    _overflows(surface) {
        return surface.width > global.stage.width - 4 || surface.height > global.stage.height - 4;
    }

    // Conteúdo do app que chega até uma quina da janela sem sair dela. Popovers
    // passam por cima das bordas e não devem ser recortados.
    _coversCorner(surface, [left, top, right, bottom]) {
        let { x, y, width, height } = surface;
        if (!surface.visible || width < 1 || height < 1) return false;
        let near = (a, b) => Math.abs(a - b) <= 2;
        let inside = x >= left - 2 && y >= top - 2 && x + width <= right + 2 && y + height <= bottom + 2;
        return inside && (near(x, left) || near(x + width, right)) && (near(y, top) || near(y + height, bottom));
    }

    _untrack(actor, destroyed = false) {
        let data = this._windows.get(actor);
        if (!data) return;
        data.watcher.destroy(destroyed);
        this._windows.delete(actor);
        this._eachBlur(b => b.dropLayer(actor));
        data.winIds.forEach(id => data.win.disconnect(id));
        if (data.blur) data.blur.destroy(destroyed);
        if (destroyed) return;
        data.actorIds.forEach(id => actor.disconnect(id));
        surfacesOf(actor).forEach(s => { if (s.get_effect(NAME)) s.remove_effect_by_name(NAME); });
    }

    destroy() {
        global.window_manager.disconnect(this._mapId);
        global.display.disconnect(this._stackId);
        [...this._windows.keys()].forEach(a => this._untrack(a));
    }
};
