// O painel como barra flutuante, que encosta na borda da tela quando uma janela
// maximizada ou lado a lado chega até ela.
//
// O ator do painel é uma margem maior que a barra visível de cada lado. A barra é um
// ator próprio, logo abaixo dele, para poder ser animada: ao encostar, o painel
// desliza essa margem para fora da tela enquanto a barra se alarga até as laterais.
// A espessura da barra e a área reservada para ela são sempre as mesmas, e por
// isso as janelas não mudam de tamanho durante a transição.

const Clutter = imports.gi.Clutter;
const GObject = imports.gi.GObject;
const Main = imports.ui.main;
const Mainloop = imports.mainloop;
const Meta = imports.gi.Meta;
const St = imports.gi.St;
const { PanelLoc } = imports.ui.panel;
const Me = imports.ui.extension.getCurrentExtension();
const { barAt, reserved } = Me.imports.geometry;
const { BeforeRedraw } = Me.imports.later;

const MANAGED = 'diolinux-panel';    // no tema: quem desenha a barra é a extensão
const DURATION = 260;
const SIDES = { [PanelLoc.top]: 'top', [PanelLoc.bottom]: 'bottom', [PanelLoc.left]: 'left', [PanelLoc.right]: 'right' };

// Uma barra, ligada a um painel do Cinnamon.
class PanelBar {
    constructor(panel) {
        this.panel = panel;
        this._progress = 0;    // 0 = flutuando, 1 = encostada
        this._docked = false;
        this._restack = new BeforeRedraw(() => {
            if (panel.actor.get_parent() === Main.uiGroup) Main.uiGroup.set_child_below_sibling(this.actor, panel.actor);
        });
        this.margin = this._radius = 0;
        this.actor = new St.Widget({ style_class: 'diolinux-panel-bar', reactive: false });
        Main.uiGroup.insert_child_below(this.actor, panel.actor);
        panel.actor.add_style_class_name(MANAGED);
        this._bindings = ['visible', 'opacity'].map(p =>
            panel.actor.bind_property(p, this.actor, p, GObject.BindingFlags.SYNC_CREATE));
        this._ids = [panel.actor.connect('notify::allocation', () => this._layout()),
                     panel.actor.connect('style-changed', () => { this._readTheme(); this._layout(); })];
        this._readTheme();
        this._reserve();
        this._layout();
    }

    // Reserva só a espessura da barra. O Cinnamon lê a área pela posição e pelo
    // tamanho do painel. No X11 os mesmos valores definem onde o mouse funciona,
    // e por isso lá fica o cálculo original.
    _reserve() {
        if (!Meta.is_wayland_compositor()) return;
        let area = () => reserved(this._box(), this.margin);
        this.panel.actor.get_transformed_position = () => { let { x, y } = area(); return [x, y]; };
        this.panel.actor.get_transformed_size = () => { let { width, height } = area(); return [width, height]; };
        Main.layoutManager.updateChrome();
    }

    _box() {
        let { actor, panelPosition } = this.panel, [width, height] = actor.get_size();    // panel.height é outra coisa
        return { x: actor.x, y: actor.y, width, height, side: SIDES[panelPosition] };
    }

    // As medidas e as cores vêm do tema (theme/metrics.json e palette.json).
    _readTheme() {
        let node = this.panel.actor.get_theme_node(), margin = this.margin;
        this.margin = node.get_length('-diolinux-bar-margin');
        this._radius = node.get_length('-diolinux-bar-radius') / global.ui_scale;    // o CSS multiplica de novo
        if (this.margin !== margin && Meta.is_wayland_compositor()) Main.layoutManager.updateChrome();
    }

    get docked() { return this._docked; }
    get opaque() { return this._progress === 1; }

    // Onde a barra fica depois da transição.
    get target() {
        let box = this._box();
        return { side: box.side, bar: barAt(box, this.margin, this._docked ? 1 : 0).bar };
    }

    setDocked(docked) {
        if (docked === this._docked) return;
        this._docked = docked;
        this._stop();
        let from = this._progress, to = docked ? 1 : 0;
        if (!Main.animations_enabled || !this.panel.actor.mapped) {
            this._progress = to;
            this._layout();
            return;
        }
        this._timeline = new Clutter.Timeline({ duration: DURATION });
        this._timeline.set_progress_mode(Clutter.AnimationMode.EASE_IN_OUT_CUBIC);
        this._timeline.connect('new-frame', t => {
            this._progress = from + (to - from) * t.get_progress();
            this._layout();
        });
        this._timeline.connect('completed', () => {
            this._timeline = null;
            this._progress = to;
            this._layout();
        });
        this._timeline.start();
    }

    _stop() {
        if (this._timeline) this._timeline.stop();
        this._timeline = null;
    }

    _color(name) {
        let [found, color] = this.panel.actor.get_theme_node().lookup_color(name, false);
        return found ? color : new Clutter.Color({ red: 0, green: 0, blue: 0, alpha: 0 });
    }

    _layout() {
        let actor = this.panel.actor, t = this._progress;
        if (!actor.get_stage()) return;
        let { slide, bar } = barAt(this._box(), this.margin, t);
        actor.set_translation(slide[0], slide[1], 0);
        this.actor.set_position(bar.x, bar.y);
        this.actor.set_size(bar.width, bar.height);

        let mix = (a, b) => Math.round(a + (b - a) * t);
        let css = (a, b, fade = 1) => `rgba(${mix(a.red, b.red)}, ${mix(a.green, b.green)}, ${mix(a.blue, b.blue)}, ${(mix(a.alpha, b.alpha) * fade / 255).toFixed(3)})`;
        let glass = this._color('-diolinux-bar'), solid = this._color('-diolinux-bar-docked'), line = this._color('-diolinux-bar-edge');
        this.actor.set_style(`background-color: ${css(glass, solid)}; border: ${t < 1 ? 1 : 0}px solid ${css(line, line, 1 - t)}; ` +
                             `border-radius: ${Math.round(this._radius * (1 - t))}px;`);
        if (this.actor.get_next_sibling() !== actor) this._restack.queue();
    }

    // gone: o painel já foi destruído.
    destroy(gone = false) {
        this._stop();
        this._restack.cancel();
        this._bindings.forEach(b => b.unbind());
        if (!gone) {
            let actor = this.panel.actor;
            this._ids.forEach(id => actor.disconnect(id));
            delete actor.get_transformed_position;
            delete actor.get_transformed_size;
            actor.set_translation(0, 0, 0);
            actor.remove_style_class_name(MANAGED);
        }
        this.actor.destroy();
        Main.layoutManager.updateChrome();
    }
}

var PanelDocker = class {
    constructor() {
        this._idle = 0;
        this._windows = new Map();    // MetaWindow -> ids de sinais
        this._bars = new Map();       // painel -> { bar, destroyId }
        let update = () => this._queue();
        this._ids = [
            [global.window_manager, global.window_manager.connect('map', (wm, actor) => this._track(actor.meta_window))],
            [global.window_manager, global.window_manager.connect('destroy', (wm, actor) => this._untrack(actor.meta_window))],
            [global.window_manager, global.window_manager.connect('minimize', update)],
            [global.window_manager, global.window_manager.connect('unminimize', update)],
            [global.window_manager, global.window_manager.connect('switch-workspace', update)],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', update)],
            [global.settings, global.settings.connect('changed::panels-enabled', update)],
        ];
        global.get_window_actors().forEach(a => this._track(a.meta_window));
        this._syncBars();
        this._queue();
    }

    // Distância entre a barra e a borda da tela, em pixels da tela.
    get margin() { return Math.max(0, ...[...this._bars.values()].map(({ bar }) => bar.margin)); }

    // Barras encostadas do monitor: [{ side, bar: retângulo visível }].
    dockedBars(monitorIndex) {
        return [...this._bars].filter(([panel, { bar }]) => bar.docked && panel.monitorIndex === monitorIndex)
            .map(([, { bar }]) => bar.target);
    }

    // Verdadeiro se o ator é uma barra que já não deixa ver nada atrás.
    hides(actor) { return [...this._bars.values()].some(({ bar }) => bar.actor === actor && bar.opaque); }

    // Acompanha painéis criados, removidos ou movidos de lado.
    _syncBars() {
        let panels = Main.getPanels().filter(p => p);
        this._bars.forEach(({ bar, side }, panel) => {
            if (!panels.includes(panel) || panel.panelPosition !== side) this._dropBar(panel);
        });
        panels.forEach(panel => {
            if (this._bars.has(panel)) return;
            let bar = new PanelBar(panel);
            let destroyId = panel.actor.connect('destroy', () => this._dropBar(panel, true));
            this._bars.set(panel, { bar, destroyId, side: panel.panelPosition });
        });
    }

    _dropBar(panel, gone = false) {
        let entry = this._bars.get(panel);
        if (!entry) return;
        this._bars.delete(panel);
        if (!gone) panel.actor.disconnect(entry.destroyId);
        entry.bar.destroy(gone);
    }

    _track(win) {
        if (!win || this._windows.has(win)) return;
        this._windows.set(win, ['notify::maximized-horizontally', 'notify::maximized-vertically', 'notify::minimized',
                                'position-changed', 'size-changed', 'workspace-changed'].map(s => win.connect(s, () => this._queue())));
        this._queue();
    }

    _untrack(win) {
        (this._windows.get(win) || []).forEach(id => win.disconnect(id));
        this._windows.delete(win);
        this._queue();
    }

    _queue() {
        if (!this._idle)
            this._idle = Mainloop.idle_add(() => { this._idle = 0; this._update(); return false; });
    }

    // Janela maximizada, ou presa a um lado da tela, que chega até o painel.
    _reaches(win, panel) {
        if (win.get_monitor() !== panel.monitorIndex) return false;
        if (win.maximized_horizontally && win.maximized_vertically) return true;
        if (!win.maximized_horizontally && !win.maximized_vertically && !win.tile_mode) return false;
        let { x, y } = panel.actor, f = win.get_frame_rect();
        let [width, height] = panel.actor.get_size();    // panel.height é outra coisa
        return f.x < x + width && f.x + f.width > x && f.y < y + height && f.y + f.height > y;
    }

    _update() {
        this._syncBars();
        let workspace = global.workspace_manager.get_active_workspace();
        let windows = [...this._windows.keys()].filter(w => !w.minimized && w.located_on_workspace(workspace));
        this._bars.forEach(({ bar }, panel) => bar.setDocked(windows.some(w => this._reaches(w, panel))));
    }

    destroy() {
        if (this._idle) Mainloop.source_remove(this._idle);
        this._ids.forEach(([obj, id]) => obj.disconnect(id));
        this._windows.forEach((ids, win) => ids.forEach(id => win.disconnect(id)));
        this._windows.clear();
        [...this._bars.keys()].forEach(panel => this._dropBar(panel));
    }
};
