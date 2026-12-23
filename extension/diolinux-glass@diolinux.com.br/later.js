// Adia uma ação para logo antes do próximo quadro, uma vez só. Serve para mexer
// na pilha de atores a partir de 'style-changed': nessa hora o Clutter ainda
// percorre os irmãos, e reordená-los o atrapalha.

const Meta = imports.gi.Meta;

var BeforeRedraw = class {
    constructor(action) {
        this._action = action;
        this._id = 0;
    }

    queue() {
        if (this._id) return;
        this._id = Meta.later_add(Meta.LaterType.BEFORE_REDRAW, () => { this._id = 0; this._action(); return false; });
    }

    cancel() {
        if (this._id) Meta.later_remove(this._id);
        this._id = 0;
    }
};
