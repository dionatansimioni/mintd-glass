// Menus do painel: afasta das bordas da tela, na mesma medida em que o painel
// flutua, em vez de encostar na lateral.

const Main = imports.ui.main;
const PopupMenu = imports.ui.popupMenu;

const GAP = 8;    // o mesmo recuo do painel (-diolinux-inset)

var MenuSpacer = class {
    constructor() {
        let original = this._original = PopupMenu.PopupMenu.prototype._calculatePosition;
        PopupMenu.PopupMenu.prototype._calculatePosition = function (...args) {
            let [x, y] = original.apply(this, args);
            let monitor = Main.layoutManager.findMonitorForActor(this.sourceActor);
            let [, , width, height] = this.actor.get_preferred_size();
            // Painel encostado não tem o próprio recuo; o menu precisa dele.
            Main.panelManager.getPanelsInMonitor(monitor.index).forEach(panel => {
                if (!panel.actor.has_style_class_name('diolinux-docked')) return;
                let { x: px, y: py, width: pw, height: ph } = panel.actor;
                if (pw > ph) y = py > monitor.y ? Math.min(y, py - height - GAP) : Math.max(y, py + ph + GAP);
                else x = px > monitor.x ? Math.min(x, px - width - GAP) : Math.max(x, px + pw + GAP);
            });
            let clamp = (v, from, size, length) => Math.max(from + GAP, Math.min(v, from + size - length - GAP));
            return [Math.round(clamp(x, monitor.x, monitor.width, width)),
                    Math.round(clamp(y, monitor.y, monitor.height, height))];
        };
    }

    destroy() {
        PopupMenu.PopupMenu.prototype._calculatePosition = this._original;
    }
};
