// Blur do que está atrás de um ator.
//
// O Muffin não oferece "blur behind". Aqui, um ator colocado logo abaixo do
// alvo contém um clone da cena, reduzido e desfocado:
//     frame > reduced (reduzido; blur H, blur V, ampliação com cantos) > fonte

const Clutter = imports.gi.Clutter;
const GObject = imports.gi.GObject;
const Main = imports.ui.main;
const Me = imports.ui.extension.getCurrentExtension();
const { BlurPass, GlassPass } = Me.imports.effects;
const { BeforeRedraw } = Me.imports.later;
const { surfacesOf } = Me.imports.surfaces;

const REDUCTION = 4;    // reduzir antes de desfocar custa ~1/16 dos pixels
const MARGIN = 64;      // sobra em volta, em pixels da tela, para a borda não escurecer

// Telas com escala são desenhadas em 2x ou mais; reduzir na mesma proporção
// mantém o custo sem perda visível em uma imagem desfocada.
function reductionFor(actor) {
    return REDUCTION * Math.max(1, Math.ceil(actor.get_resource_scale() || 1));
}

// Retângulo desfocado, sem saber quem é o alvo.
class BlurSurface {
    // source: ator que cobre o palco e será reduzido e desfocado
    constructor(source, radius) {
        this.frame = new Clutter.Actor({ name: 'diolinux-blur', clip_to_allocation: true, reactive: false });

        this._reduced = new Clutter.Actor({ clip_to_allocation: true });
        this._passes = [new BlurPass(true), new BlurPass(false)];
        this._glass = new GlassPass();
        // O primeiro efeito é o mais externo, ou seja, o último a desenhar.
        [this._glass, ...this._passes].forEach(e => this._reduced.add_effect(e));

        this._source = source;
        this._reduced.add_child(source);
        this.frame.add_child(this._reduced);
        this.radius = radius;
        this.frame.connect('resource-scale-changed', () => { if (this._last) this.place(...this._last); });
    }

    // Posição no pai (x, y), tamanho e posição correspondente no palco.
    place(x, y, w, h, stageX, stageY, cornerRadius) {
        this._last = [x, y, w, h, stageX, stageY, cornerRadius];
        this.frame.set_position(x, y);
        this.frame.set_size(w, h);
        let scale = reductionFor(this.frame), pad = MARGIN / scale;
        let rw = Math.ceil(w / scale) + 2 * pad, rh = Math.ceil(h / scale) + 2 * pad;
        let sx = pad - stageX / scale, sy = pad - stageY / scale;
        this._reduced.set_scale(scale, scale);
        this._reduced.set_size(rw, rh);
        this._reduced.set_position(-MARGIN, -MARGIN);
        this._source.set_scale(1 / scale, 1 / scale);
        this._source.set_position(sx, sy);
        let valid = [Math.max(0, sx), Math.max(0, sy),
                     Math.min(rw, sx + global.stage.width / scale), Math.min(rh, sy + global.stage.height / scale)];
        this._passes.forEach(p => p.update(rw, rh, this.radius / scale, valid));
        this._glass.update(rw, rh, scale, pad, [w, h], cornerRadius);
    }
}

// Blur atrás da barra do painel e dos menus: mostra janelas e wallpaper.
var BlurBehind = class {
    // hidden: função que diz se o alvo está opaco; o blur atrás dele seria perdido.
    constructor(target, radius, hidden = () => false) {
        this.target = target;
        this._hidden = hidden;
        this._surface = new BlurSurface(new Clutter.Clone({ source: global.window_group }), radius);
        this.frame = this._surface.frame;
        this._ids = ['notify::allocation', 'notify::visible', 'notify::opacity',
                     'notify::translation-x', 'notify::translation-y']
            .map(sig => target.connect(sig, () => this.sync()));
        this._styled = new BeforeRedraw(() => this.sync());
        this._ids.push(target.connect('style-changed', () => this._styled.queue()));
        this._ids.push(target.connect('parent-set', () => this._restack()));
        this._restack();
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
        this.frame.visible = t.visible && w > 0 && h > 0 && !this._hidden();
        if (!this.frame.visible) return;
        // O Cinnamon reordena o menu na pilha ao abri-lo; acompanhar.
        if (this.frame.get_next_sibling() !== t) this._restack();

        let node = t.get_theme_node ? t.peek_theme_node() : null;
        let { x1: x, y1: y } = box;
        this.frame.opacity = t.opacity;
        this.frame.set_translation(t.translation_x, t.translation_y, 0);
        this._surface.place(x, y, w, h,
                            x + t.translation_x, y + t.translation_y,
                            this._cornerRadius(node));
    }

    // Nas miniaturas da lista de janelas, quem tem a forma é a caixa interna.
    _cornerRadius(node) {
        let radius = node ? node.get_border_radius(0) : 0;
        for (let a = this.target.get_first_child(); !radius && a && a.get_theme_node && a.get_stage(); a = a.get_first_child()) {
            radius = a.get_theme_node().get_border_radius(0);
            if (a.get_n_children() !== 1) break;
        }
        return radius;
    }

    // targetGone: o alvo já foi destruído e seus sinais não existem mais.
    destroy(targetGone = false) {
        if (!targetGone) this._ids.forEach(id => this.target.disconnect(id));
        this._ids = [];
        this._styled.cancel();
        this.frame.destroy();
    }
};

// Cópia viva de uma janela, para a cena que outra janela desfoca. Clona só as
// superfícies: o blur da própria janela copiada fica de fora, senão cada nível
// da pilha redesenharia todos os que estão abaixo dele.
class WindowLayer {
    constructor(source) {
        this._source = source;
        this.actor = new Clutter.Actor();
        this._clones = [];
        // Segue a janela inclusive nas animações de abrir, fechar e minimizar.
        this._bindings = ['x', 'y', 'width', 'height', 'scale-x', 'scale-y', 'pivot-point',
                          'translation-x', 'translation-y', 'opacity', 'visible']
            .map(prop => source.bind_property(prop, this.actor, prop, GObject.BindingFlags.SYNC_CREATE));
    }

    // Janela que não cruza a área desfocada não é desenhada nem causa redesenho.
    sync(area) {
        let surfaces = surfacesOf(this._source);
        while (this._clones.length > surfaces.length) this._clones.pop().destroy();
        while (this._clones.length < surfaces.length) {
            let clone = new Clutter.Clone();
            this._clones.push(clone);
            this.actor.add_child(clone);
        }
        let { x, y, width, height } = this._source;
        let near = x < area.x + area.width && x + width > area.x &&
                   y < area.y + area.height && y + height > area.y;
        surfaces.forEach((surface, i) => {
            let clone = this._clones[i];
            if (clone.source !== surface) clone.source = surface;
            clone.set_position(surface.x, surface.y);
            clone.visible = near && surface.visible;
        });
    }

    destroy() {
        this._bindings.forEach(b => b.unbind());
        this.actor.destroy();
    }
}

// Blur atrás de janelas translúcidas: wallpaper e as janelas que estão abaixo.
var WindowBlur = class {
    // shape: função que devolve a forma atual da janela (ver shape.js). Quem cria
    // o blur chama sync() quando ela muda de tamanho; aqui só se segue a posição.
    constructor(actor, radius, shape) {
        this._actor = actor;
        this._win = actor.meta_window;
        this._shape = shape;
        this._layers = new Map();   // MetaWindowActor -> WindowLayer
        this._scene = new Clutter.Actor();
        this._scene.add_child(Main.createFullScreenBackground());
        this._surface = new BlurSurface(this._scene, radius);
        actor.insert_child_at_index(this._surface.frame, 0);
        // Quando o app cria ou remove uma superfície, o Muffin renumera todas a
        // partir do zero e empurra o blur para cima delas. Espera ele terminar.
        this._lower = new BeforeRedraw(() => actor.set_child_at_index(this._surface.frame, 0));
        this._orderId = actor.connect('notify::first-child', () => {
            if (!this._closed && actor.get_first_child() !== this._surface.frame) this._lower.queue();
        });
        this._movedId = this._win.connect('position-changed', () => this.sync());
        this.restack();
    }

    // Refaz a lista de janelas abaixo desta, da mais funda para a mais próxima.
    restack() {
        let all = global.get_window_actors();
        let below = all.slice(0, Math.max(0, all.indexOf(this._actor)));
        this._layers.forEach((layer, source) => {
            if (below.includes(source)) return;
            layer.destroy();
            this._layers.delete(source);
        });
        below.forEach((source, i) => {
            let layer = this._layers.get(source);
            if (!layer) {
                layer = new WindowLayer(source);
                this._layers.set(source, layer);
                this._scene.add_child(layer.actor);
            }
            this._scene.set_child_at_index(layer.actor, i + 1);    // 0 é o wallpaper
        });
        this.sync();
    }

    // Uma janela abaixo mudou de lugar, de tamanho ou de superfície.
    syncLayer(source) {
        let layer = this._layers.get(source);
        if (layer) layer.sync(this._win.get_frame_rect());
    }

    // A janela copiada vai ser destruída.
    dropLayer(source) {
        let layer = this._layers.get(source);
        if (!layer) return;
        layer.destroy();
        this._layers.delete(source);
    }

    sync() {
        let f = this._win.get_frame_rect(), { bounds: [x, y], radius } = this._shape();
        if (f.width <= 0 || f.height <= 0) return;
        this._surface.place(x, y, f.width, f.height, f.x, f.y, radius);
        this._layers.forEach(layer => layer.sync(f));
    }

    destroy(targetGone = false) {
        this._win.disconnect(this._movedId);
        this._closed = true;    // ao morrer, a janela ainda perde as superfícies uma a uma
        this._lower.cancel();
        this._layers.forEach(layer => layer.destroy());
        this._layers.clear();
        if (targetGone) return;    // o frame é filho da janela e morre com ela
        this._actor.disconnect(this._orderId);
        this._surface.frame.destroy();
    }
};
