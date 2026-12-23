// Blur do que está atrás de um ator.
//
// O Muffin não oferece "blur behind". Aqui, um ator colocado logo abaixo do
// alvo contém um clone da cena, reduzido e desfocado:
//     frame (cantos) > reduced (1/SCALE, blur H+V) > clone da fonte

const Clutter = imports.gi.Clutter;
const Main = imports.ui.main;
const Me = imports.ui.extension.getCurrentExtension();
const { BlurPass, RoundedCorners } = Me.imports.effects;

const SCALE = 4;    // reduzir antes de desfocar custa ~1/16 dos pixels
const PAD = 16;     // margem, em pixels reduzidos, para a borda não escurecer

// Retângulo desfocado, sem saber quem é o alvo.
class BlurSurface {
    // source: ator que cobre o palco e será reduzido e desfocado
    constructor(source, radius) {
        this.frame = new Clutter.Actor({ clip_to_allocation: true, reactive: false });
        this._corners = new RoundedCorners();
        this.frame.add_effect(this._corners);

        this._reduced = new Clutter.Actor({ clip_to_allocation: true });
        this._reduced.set_scale(SCALE, SCALE);
        this._passes = [new BlurPass(true), new BlurPass(false)];
        this._passes.forEach(p => this._reduced.add_effect(p));

        this._source = source;
        source.set_scale(1 / SCALE, 1 / SCALE);
        this._reduced.add_child(source);
        this.frame.add_child(this._reduced);
        this.radius = radius;
    }

    // Posição no pai (x, y), tamanho e posição correspondente no palco.
    place(x, y, w, h, stageX, stageY, cornerRadius) {
        this.frame.set_position(x, y);
        this.frame.set_size(w, h);
        let rw = Math.ceil(w / SCALE) + 2 * PAD, rh = Math.ceil(h / SCALE) + 2 * PAD;
        this._reduced.set_size(rw, rh);
        this._reduced.set_position(-PAD * SCALE, -PAD * SCALE);
        this._source.set_position(PAD - stageX / SCALE, PAD - stageY / SCALE);
        let [sx, sy] = [PAD - stageX / SCALE, PAD - stageY / SCALE];
        let valid = [Math.max(0, sx), Math.max(0, sy),
                     Math.min(rw, sx + global.stage.width / SCALE), Math.min(rh, sy + global.stage.height / SCALE)];
        this._passes.forEach(p => p.update(rw, rh, this.radius / SCALE, valid));
        this._corners.update(w, h, [0, 0, w, h], cornerRadius);
    }
}

// Blur atrás de painel e menus: mostra janelas e wallpaper.
var BlurBehind = class {
    constructor(target, radius) {
        this.target = target;
        this._surface = new BlurSurface(new Clutter.Clone({ source: global.window_group }), radius);
        this.frame = this._surface.frame;
        this._ids = ['notify::allocation', 'notify::visible', 'notify::opacity',
                     'notify::translation-x', 'notify::translation-y', 'style-changed']
            .map(sig => target.connect(sig, () => this.sync()));
        this._ids.push(target.connect('parent-set', () => this._restack()));
        this._restack();
        this.sync();
    }

    setRadius(radius) {
        this._surface.radius = radius;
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

        let node = t.get_theme_node ? t.peek_theme_node() : null;
        // O tema pode desenhar o vidro recuado em relação ao ator (painel).
        let length = (name, fallback) => {
            let [found, value] = node ? node.lookup_length(name, false) : [false, 0];
            return found ? value : fallback;
        };
        let inset = length('-diolinux-inset', 0);
        let x = box.x1 + inset, y = box.y1 + inset;
        w = Math.max(1, w - 2 * inset);
        h = Math.max(1, h - 2 * inset);
        this.frame.opacity = t.opacity;
        this.frame.set_translation(t.translation_x, t.translation_y, 0);
        this._surface.place(x, y, w, h,
                            x + t.translation_x, y + t.translation_y,
                            length('-diolinux-radius', node ? node.get_border_radius(0) : 0));
    }

    // targetGone: o alvo já foi destruído e seus sinais não existem mais.
    destroy(targetGone = false) {
        if (!targetGone) this._ids.forEach(id => this.target.disconnect(id));
        this._ids = [];
        this.frame.destroy();
    }
};

// Blur atrás de janelas translúcidas. Mostra só o wallpaper: clonar as janelas
// de dentro de uma delas seria recursivo, e assim o custo fica previsível.
var WindowBlur = class {
    constructor(actor, radius, cornerRadius) {
        this._actor = actor;
        this._win = actor.meta_window;
        this._corner = cornerRadius;
        this._surface = new BlurSurface(Main.createFullScreenBackground(), radius);
        actor.insert_child_at_index(this._surface.frame, 0);
        this._winIds = ['size-changed', 'position-changed'].map(s => this._win.connect(s, () => this.sync()));
        this._actorIds = [actor.connect('notify::allocation', () => this.sync())];
        this.sync();
    }

    setRadius(radius) { this._surface.radius = radius; this.sync(); }
    setCornerRadius(radius) { this._corner = radius; this.sync(); }

    sync() {
        let f = this._win.get_frame_rect(), b = this._win.get_buffer_rect();
        let square = this._win.is_fullscreen() || this._win.maximized_horizontally || this._win.maximized_vertically;
        if (f.width > 0 && f.height > 0)
            this._surface.place(f.x - b.x, f.y - b.y, f.width, f.height, f.x, f.y, square ? 0 : this._corner);
    }

    destroy(targetGone = false) {
        this._winIds.forEach(id => this._win.disconnect(id));
        if (targetGone) return;    // o frame é filho da janela e morre com ela
        this._actorIds.forEach(id => this._actor.disconnect(id));
        this._surface.frame.destroy();
    }
};
