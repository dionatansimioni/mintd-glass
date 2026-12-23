// Diolinux Glass: ponto de entrada. Liga e desliga cada recurso conforme as
// preferências e desfaz tudo em disable().

const Main = imports.ui.main;
const Settings = imports.ui.settings;
const Me = imports.ui.extension.getCurrentExtension();
const { BlurBehind } = Me.imports.blur;
const { WindowShapes } = Me.imports.shape;
const { WindowDecorator } = Me.imports.windows;
const { PanelDocker } = Me.imports.panels;
const { MenuSpacer } = Me.imports.menus;
const { ThumbnailRounder } = Me.imports.thumbnails;
const { WindowOpener } = Me.imports.opening;

let instance = null;

class DiolinuxGlass {
    constructor(uuid) {
        this._blurs = new Map();   // ator -> BlurBehind
        this._windows = null;
        this._docker = new PanelDocker();
        this._spacer = new MenuSpacer(this._docker);
        this._thumbnails = null;
        this._opener = new WindowOpener();
        this.settings = new Settings.ExtensionSettings(this, uuid);
        let all = () => { this._applyBlur(); this._applyWindows(); };
        this.settings.bind('blur-enabled', 'blurEnabled', all);
        this.settings.bind('blur-radius', 'blurRadius', all);
        this.settings.bind('blur-exclude', 'blurExclude', () => this._applyWindows());
        this.settings.bind('corners-enabled', 'cornersEnabled', () => this._applyWindows());
        this.settings.bind('corner-radius', 'cornerRadius', () => this._applyWindows());
        all();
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
        let hasClass = c => actor.has_style_class_name && actor.has_style_class_name(c);
        let isPopup = ['menu', 'info-osd', 'osd-window', 'diolinux-panel-bar'].some(hasClass) || actor.name === 'Tooltip';
        if (!isPopup) return;
        this._blurs.set(actor, new BlurBehind(actor, this.blurRadius, () => this._docker.hides(actor)));
        actor.connect('destroy', () => {
            let blur = this._blurs.get(actor);
            this._blurs.delete(actor);
            if (blur) blur.destroy(true);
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

    _applyWindows() {
        if (this._windows) this._windows.destroy();
        if (this._thumbnails) this._thumbnails.destroy();
        let shapes = new WindowShapes({ corners: this.cornersEnabled, cornerRadius: this.cornerRadius });
        this._thumbnails = new ThumbnailRounder(shapes);
        this._windows = new WindowDecorator(shapes, {
            blur: this.blurEnabled,
            blurRadius: this.blurRadius,
            blurExclude: this.blurExclude.toLowerCase().split(',').map(c => c.trim()).filter(c => c),
        });
    }

    destroy() {
        this._docker.destroy();
        this._spacer.destroy();
        if (this._thumbnails) this._thumbnails.destroy();
        this._opener.destroy();
        this._clearBlur();
        if (this._windows) this._windows.destroy();
        this.settings.finalize();
    }
}

let uuid;
function init(metadata) { uuid = metadata.uuid; }
function enable() { instance = new DiolinuxGlass(uuid); return instance; }
function disable() { if (instance) instance.destroy(); instance = null; }
