// O painel como barra flutuante, que encosta na borda da tela quando uma janela
// maximizada ou lado a lado chega até ela.
//
// O ator do painel é MARGIN maior que a barra visível de cada lado. A barra é um
// ator próprio, logo abaixo dele, para poder ser animada: ao encostar, o painel
// desliza MARGIN para fora da tela enquanto a barra se alarga até as laterais.
// A espessura da barra e a área reservada para ela são sempre as mesmas, e por
// isso as janelas não mudam de tamanho durante a transição.

const Clutter = imports.gi.Clutter;
const GObject = imports.gi.GObject;
const Main = imports.ui.main;
const Mainloop = imports.mainloop;
const Meta = imports.gi.Meta;
const St = imports.gi.St;
const { PanelLoc } = imports.ui.panel;

const DOCKED = 'diolinux-docked';
const MANAGED = 'diolinux-panel';    // no tema: quem desenha a barra é a extensão
const DURATION = 260;

var MARGIN = 8;
const RADIUS = 16;

// Uma barra, ligada a um painel do Cinnamon.
class PanelBar {
    constructor(panel) {
        this.panel = panel;
        this._progress = 0;    // 0 = flutuando, 1 = encostada
        this._docked = false;
        this.actor = new St.Widget({ style_class: 'diolinux-panel-bar', reactive: false });
        Main.uiGroup.insert_child_below(this.actor, panel.actor);
        panel.actor.add_style_class_name(MANAGED);
        this._bindings = ['visible', 'opacity'].map(p =>
            panel.actor.bind_property(p, this.actor, p, GObject.BindingFlags.SYNC_CREATE));
        this._ids = [panel.actor.connect('notify::allocation', () => this._layout()),
                     panel.actor.connect('style-changed', () => this._layout())];
        this._reserve();
        this._layout();
    }

    // Reserva só a espessura da barra. O Cinnamon lê a área pela posição e pelo
    // tamanho do painel. No X11 os mesmos valores definem onde o mouse funciona,
    // e por isso lá fica o cálculo original.
    _reserve() {
        if (!Meta.is_wayland_compositor()) return;
        let actor = this.panel.actor, trim = 2 * MARGIN * global.ui_scale;
        let { panelPosition: side } = this.panel;
        let vertical = side === PanelLoc.left || side === PanelLoc.right;
        actor.get_transformed_position = () => [actor.x + (side === PanelLoc.right ? trim : 0),
                                                actor.y + (side === PanelLoc.bottom ? trim : 0)];
        actor.get_transformed_size = () => vertical ? [actor.get_width() - trim, actor.get_height()] : [actor.get_width(), actor.get_height() - trim];
        Main.layoutManager.updateChrome();
    }

    setDocked(docked) {
        if (docked === this._docked) return;
        this._docked = docked;
        if (docked) this.panel.actor.add_style_class_name(DOCKED);
        else this.panel.actor.remove_style_class_name(DOCKED);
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
        let actor = this.panel.actor, scale = global.ui_scale, t = this._progress;
        if (!actor.get_stage()) return;
        let slide = MARGIN * scale * t, side = MARGIN * scale * (1 - t), edge = MARGIN * scale;
        let { panelPosition: loc } = this.panel;
        let dx = loc === PanelLoc.left ? -slide : loc === PanelLoc.right ? slide : 0;
        let dy = loc === PanelLoc.top ? -slide : loc === PanelLoc.bottom ? slide : 0;
        actor.set_translation(dx, dy, 0);
        let [mx, my] = dx || loc === PanelLoc.left || loc === PanelLoc.right ? [edge, side] : [side, edge];
        this.actor.set_position(actor.x + dx + mx, actor.y + dy + my);
        this.actor.set_size(Math.max(1, actor.get_width() - 2 * mx), Math.max(1, actor.get_height() - 2 * my));

        this.actor.diolinuxOpaque = t === 1;
        let mix = (a, b) => Math.round(a + (b - a) * t);
        let css = (a, b, fade = 1) => `rgba(${mix(a.red, b.red)}, ${mix(a.green, b.green)}, ${mix(a.blue, b.blue)}, ${(mix(a.alpha, b.alpha) * fade / 255).toFixed(3)})`;
        let glass = this._color('-diolinux-bar'), solid = this._color('-diolinux-bar-docked'), line = this._color('-diolinux-bar-edge');
        this.actor.set_style(`background-color: ${css(glass, solid)}; border: ${t < 1 ? 1 : 0}px solid ${css(line, line, 1 - t)}; ` +
                             `border-radius: ${Math.round(RADIUS * (1 - t))}px;`);
        if (this.actor.get_next_sibling() !== actor && actor.get_parent() === Main.uiGroup)
            Main.uiGroup.set_child_below_sibling(this.actor, actor);
    }

    // gone: o painel já foi destruído.
    destroy(gone = false) {
        this._stop();
        this._bindings.forEach(b => b.unbind());
        if (!gone) {
            let actor = this.panel.actor;
            this._ids.forEach(id => actor.disconnect(id));
            delete actor.get_transformed_position;
            delete actor.get_transformed_size;
            actor.set_translation(0, 0, 0);
            actor.remove_style_class_name(DOCKED);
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
