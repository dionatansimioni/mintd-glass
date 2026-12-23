// Menus do painel: afasta das bordas da tela e da barra, na mesma medida em que
// o painel flutua, em vez de encostar.

const Main = imports.ui.main;
const PopupMenu = imports.ui.popupMenu;
const { placeMenu } = imports.ui.extension.getCurrentExtension().imports.geometry;

var MenuSpacer = class {
    // docker: PanelDocker
    constructor(docker) {
        let original = this._original = PopupMenu.PopupMenu.prototype._calculatePosition;
        PopupMenu.PopupMenu.prototype._calculatePosition = function (...args) {
            let [x, y] = original.apply(this, args);
            let monitor = Main.layoutManager.findMonitorForActor(this.sourceActor);
            let [, , width, height] = this.actor.get_preferred_size();
            return placeMenu({ x, y, width, height }, monitor, docker.margin, docker.dockedBars(monitor.index));
        };
    }

    destroy() {
        PopupMenu.PopupMenu.prototype._calculatePosition = this._original;
    }
};
