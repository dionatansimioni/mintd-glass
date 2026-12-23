// Abertura de janelas sem salto.
//
// O Cinnamon anima a janela assim que ela aparece e, enquanto isso, o Muffin
// não atualiza a posição dela. No Wayland o lugar definitivo de um diálogo só é
// conhecido alguns quadros depois: ele surgia no canto e pulava para o centro.
// Aqui a janela espera, invisível, até parar de mudar de lugar, e só então é
// animada, sem travar a posição.

const Clutter = imports.gi.Clutter;
const Mainloop = imports.mainloop;
const Main = imports.ui.main;

const FRAME = 16;           // ms entre as verificações
const STEADY = 2;           // verificações iguais seguidas para considerar pronta
const MAX_WAIT = 12;        // depois disso (~200 ms), mostra de qualquer jeito
const DURATION = 150;
const SCALE = 0.95;

var WindowOpener = class {
    constructor() {
        this._waiting = new Map();    // ator -> { source, destroyId }
        this._mapId = global.window_manager.connect_after('map', (wm, actor) => this._onMap(wm, actor));
    }

    // Só entra no lugar da animação padrão; as outras escolhidas pelo usuário
    // e a opção de não animar ficam como estão.
    _onMap(wm, actor) {
        let mapping = Main.wm._mapping;
        if (!mapping || !mapping.has(actor) || Main.wm.desktop_effects_map_type !== 'traditional') return;
        Main.wm._mapWindowDone(wm, actor);    // devolve ao Muffin o controle da posição
        actor.opacity = 0;

        let last = null, steady = 0, tries = 0;
        let source = Mainloop.timeout_add(FRAME, () => {
            if (!actor.meta_window) { this._forget(actor, false); return false; }
            let { x, y, width, height } = actor.meta_window.get_frame_rect();
            let now = [x, y, width, height].join();
            steady = now === last && width > 0 ? steady + 1 : 0;
            last = now;
            // Em (0, 0) o diálogo ainda não foi posicionado.
            let ready = steady >= STEADY && (x || y || !actor.meta_window.get_transient_for());
            if (!ready && ++tries < MAX_WAIT) return true;
            this._forget(actor, false);
            this._animate(actor);
            return false;
        });
        this._waiting.set(actor, { source, destroyId: actor.connect('destroy', () => this._forget(actor)) });
    }

    _forget(actor, running = true) {
        let data = this._waiting.get(actor);
        if (!data) return;
        this._waiting.delete(actor);
        actor.disconnect(data.destroyId);
        if (running) Mainloop.source_remove(data.source);
    }

    _animate(actor) {
        actor.set_pivot_point(0.5, 0.5);
        actor.set_scale(SCALE, SCALE);
        actor.ease({
            opacity: 255, scale_x: 1, scale_y: 1,
            duration: DURATION * Main.wm.window_effect_multiplier,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            // Interrompida por outro efeito (fechar, minimizar), é ele quem termina.
            onComplete: () => actor.set_pivot_point(0, 0),
        });
    }

    destroy() {
        global.window_manager.disconnect(this._mapId);
        [...this._waiting.keys()].forEach(actor => { this._forget(actor); actor.opacity = 255; });
    }
};
