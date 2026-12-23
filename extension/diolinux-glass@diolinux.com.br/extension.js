// Diolinux Glass: ponto de entrada. Liga e desliga cada recurso conforme as
// preferências e desfaz tudo em disable().

const Main = imports.ui.main;
const Settings = imports.ui.settings;
const Me = imports.ui.extension.getCurrentExtension();
const { BlurBehind } = Me.imports.blur;
const { WindowCorners } = Me.imports.corners;

let instance = null;

class DiolinuxGlass {
    constructor(uuid) {
        this._blurs = new Map();   // ator -> BlurBehind
        this._corners = null;
        this.settings = new Settings.ExtensionSettings(this, uuid);
        this.settings.bind('blur-enabled', 'blurEnabled', () => this._applyBlur());
        this.settings.bind('blur-radius', 'blurRadius', () => this._blurs.forEach(b => b.setRadius(this.blurRadius)));
        this.settings.bind('corners-enabled', 'cornersEnabled', () => this._applyCorners());
        this.settings.bind('corner-radius', 'cornerRadius', () => this._corners && this._corners.setRadius(this.cornerRadius));
        this._applyBlur();
        this._applyCorners();
    }

    _applyBlur() {
        this._clearBlur();
        if (!this.blurEnabled) return;
        // O window_group nasce com tamanho 0x0 e um Clutter.Clone dele não
        // desenharia nada; dar-lhe o tamanho do palco resolve.
        let fit = () => global.window_group.set_size(global.stage.width, global.stage.height);
        this._monitorsId = Main.layoutManager.connect('monitors-changed', fit);
        fit();
        this._addedId = Main.uiGroup.connect('actor-added', (g, actor) => this._maybeBlur(actor));
        Main.uiGroup.get_children().forEach(a => this._maybeBlur(a));
    }

    _maybeBlur(actor) {
        if (this._blurs.has(actor)) return;
        let isPanel = Main.getPanels().some(p => p && p.actor === actor);
        let isMenu = actor.has_style_class_name && actor.has_style_class_name('menu');
        if (!isPanel && !isMenu) return;
        this._blurs.set(actor, new BlurBehind(actor, this.blurRadius));
        actor.connect('destroy', () => {
            let blur = this._blurs.get(actor);
            this._blurs.delete(actor);
            if (blur) { blur._ids = []; blur.destroy(); }
        });
    }

    _clearBlur() {
        if (this._addedId) Main.uiGroup.disconnect(this._addedId);
        this._addedId = 0;
        if (this._monitorsId) {
            Main.layoutManager.disconnect(this._monitorsId);
            global.window_group.set_size(-1, -1);
        }
        this._monitorsId = 0;
        this._blurs.forEach(b => b.destroy());
        this._blurs.clear();
    }

    _applyCorners() {
        if (this._corners) this._corners.destroy();
        this._corners = this.cornersEnabled ? new WindowCorners(this.cornerRadius) : null;
    }

    destroy() {
        this._clearBlur();
        if (this._corners) this._corners.destroy();
        this.settings.finalize();
    }
}

let uuid;
function init(metadata) { uuid = metadata.uuid; }
function enable() { instance = new DiolinuxGlass(uuid); return instance; }
function disable() { if (instance) instance.destroy(); instance = null; }
