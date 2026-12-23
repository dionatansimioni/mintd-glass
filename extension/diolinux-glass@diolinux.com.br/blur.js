// Blur do que está atrás de um ator do Cinnamon (painel, menu, aviso).
//
// O Muffin não oferece "blur behind". Aqui, um ator irmão é colocado logo
// abaixo do alvo e contém um clone das janelas + wallpaper, reduzido e
// desfocado:   frame (cantos) > reduced (1/SCALE, blur H+V) > clone

const Clutter = imports.gi.Clutter;
const Me = imports.ui.extension.getCurrentExtension();
const { BlurPass, RoundedCorners } = Me.imports.effects;

const SCALE = 4;    // reduzir antes de desfocar custa ~1/16 dos pixels
const PAD = 16;     // margem, em pixels reduzidos, para a borda não escurecer

var BlurBehind = class {
    constructor(target, radius) {
        this.target = target;
        this._ids = [];

        this.frame = new Clutter.Actor({ clip_to_allocation: true, reactive: false });
        this._corners = new RoundedCorners();
        this.frame.add_effect(this._corners);

        this._reduced = new Clutter.Actor({ clip_to_allocation: true });
        this._reduced.set_scale(SCALE, SCALE);
        this._passes = [new BlurPass(true), new BlurPass(false)];
        this._passes.forEach(p => this._reduced.add_effect(p));

        this._clone = new Clutter.Clone({ source: global.window_group });
        this._clone.set_scale(1 / SCALE, 1 / SCALE);
        this._reduced.add_child(this._clone);
        this.frame.add_child(this._reduced);

        this.setRadius(radius);
        this._restack();
        for (let sig of ['notify::allocation', 'notify::visible', 'notify::opacity',
                         'notify::translation-x', 'notify::translation-y', 'style-changed'])
            this._ids.push(target.connect(sig, () => this.sync()));
        this._ids.push(target.connect('parent-set', () => this._restack()));
        this.sync();
    }

    setRadius(radius) {
        this._sigma = radius / SCALE;
        this.sync();
    }

    _restack() {
        let parent = this.target.get_parent();
        let old = this.frame.get_parent();
        if (old && old !== parent) old.remove_child(this.frame);
        if (!parent) return;
        if (this.frame.get_parent()) parent.set_child_below_sibling(this.frame, this.target);
        else parent.insert_child_below(this.frame, this.target);
    }

    sync() {
        let t = this.target;
        let box = t.get_allocation_box();
        let [w, h] = [Math.round(box.x2 - box.x1), Math.round(box.y2 - box.y1)];
        this.frame.visible = t.visible && w > 0 && h > 0;
        if (!this.frame.visible) return;
        // O Cinnamon reordena o menu na pilha ao abri-lo; acompanhar.
        if (this.frame.get_next_sibling() !== t) this._restack();

        // A margem do CSS faz parte da alocação, mas não é pintada.
        let node = t.get_theme_node ? t.peek_theme_node() : null;
        let m = side => node ? node.get_margin(side) : 0;
        let [top, right, bottom, left] = [m(0), m(1), m(2), m(3)];
        let x = box.x1 + left, y = box.y1 + top;
        w = Math.max(1, w - left - right);
        h = Math.max(1, h - top - bottom);

        this.frame.opacity = t.opacity;
        this.frame.set_position(x, y);
        this.frame.set_translation(t.translation_x, t.translation_y, 0);
        this.frame.set_size(w, h);

        let rw = Math.ceil(w / SCALE) + 2 * PAD, rh = Math.ceil(h / SCALE) + 2 * PAD;
        this._reduced.set_size(rw, rh);
        this._reduced.set_position(-PAD * SCALE, -PAD * SCALE);
        this._clone.set_position(PAD - (x + t.translation_x) / SCALE,
                                 PAD - (y + t.translation_y) / SCALE);
        this._passes.forEach(p => p.update(rw, rh, this._sigma));
        this._corners.update(w, h, [0, 0, w, h], node ? node.get_border_radius(0) : 0);
    }

    destroy() {
        this._ids.forEach(id => this.target.disconnect(id));
        this._ids = [];
        this.frame.destroy();
    }
};
