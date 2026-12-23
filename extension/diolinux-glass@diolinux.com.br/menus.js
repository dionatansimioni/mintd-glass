// Menus do painel: afasta das bordas da tela, na mesma medida em que o painel
// flutua, em vez de encostar na lateral.

const Main = imports.ui.main;
const PopupMenu = imports.ui.popupMenu;

const { MARGIN: GAP } = imports.ui.extension.getCurrentExtension().imports.panels;

var MenuSpacer = class {
    constructor() {
        let original = this._original = PopupMenu.PopupMenu.prototype._calculatePosition;
        PopupMenu.PopupMenu.prototype._calculatePosition = function (...args) {
            let [x, y] = original.apply(this, args);
            let monitor = Main.layoutManager.findMonitorForActor(this.sourceActor);
            let [, , width, height] = this.actor.get_preferred_size();
            // A barra encostada ocupa só parte do painel: o menu acompanha.
            Main.panelManager.getPanelsInMonitor(monitor.index).forEach(panel => {
                if (!panel.actor.has_style_class_name('diolinux-docked')) return;
                let { x: px, y: py } = panel.actor, [pw, ph] = panel.actor.get_size();
                if (pw > ph) y = py > monitor.y ? py + GAP - height : py + ph - GAP;
                else x = px > monitor.x ? px + GAP - width : px + pw - GAP;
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
