// Encosta o painel na borda quando há uma janela maximizada no monitor dele.
//
// Só alterna a classe "diolinux-docked"; a aparência é decidida pelo tema.

const Main = imports.ui.main;
const Mainloop = imports.mainloop;

const CLASS = 'diolinux-docked';

var PanelDocker = class {
    constructor() {
        this._idle = 0;
        this._windows = new Map();    // MetaWindow -> ids de sinais
        let update = () => this._queue();
        this._ids = [
            [global.window_manager, global.window_manager.connect('map', (wm, actor) => this._track(actor.meta_window))],
            [global.window_manager, global.window_manager.connect('destroy', (wm, actor) => this._untrack(actor.meta_window))],
            [global.window_manager, global.window_manager.connect('minimize', update)],
            [global.window_manager, global.window_manager.connect('unminimize', update)],
            [global.window_manager, global.window_manager.connect('switch-workspace', update)],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', update)],
        ];
        global.get_window_actors().forEach(a => this._track(a.meta_window));
        this._queue();
    }

    _track(win) {
        if (!win || this._windows.has(win)) return;
        this._windows.set(win, ['notify::maximized-horizontally', 'notify::maximized-vertically', 'notify::minimized',
                                'position-changed', 'workspace-changed'].map(s => win.connect(s, () => this._queue())));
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

    _update() {
        let workspace = global.workspace_manager.get_active_workspace();
        let docked = new Set();
        for (let win of this._windows.keys())
            if (win.maximized_horizontally && win.maximized_vertically && !win.minimized && win.located_on_workspace(workspace))
                docked.add(win.get_monitor());
        for (let panel of Main.getPanels()) {
            if (!panel) continue;
            if (docked.has(panel.monitorIndex)) panel.add_style_class_name(CLASS);
            else panel.remove_style_class_name(CLASS);
        }
    }

    destroy() {
        if (this._idle) Mainloop.source_remove(this._idle);
        this._ids.forEach(([obj, id]) => obj.disconnect(id));
        this._windows.forEach((ids, win) => ids.forEach(id => win.disconnect(id)));
        this._windows.clear();
        Main.getPanels().forEach(p => p && p.remove_style_class_name(CLASS));
    }
};
