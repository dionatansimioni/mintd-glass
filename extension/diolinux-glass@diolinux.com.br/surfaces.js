// Uma janela Wayland pode ter várias superfícies irmãs: a principal e as que o
// app usa para conteúdo acelerado (Firefox, vídeo) ou popovers do GTK3.

function surfacesOf(windowActor) {
    return windowActor.get_children().filter(c => c.toString().includes('MetaSurfaceActor'));
}

// Chama callback quando uma superfície surge, some ou muda de tamanho/posição.
var SurfaceWatcher = class {
    constructor(windowActor, callback) {
        this._actor = windowActor;
        this._callback = callback;
        this._watched = new Map();   // superfície -> ids
        this._ids = [windowActor.connect('actor-added', () => this._scan()),
                     windowActor.connect('actor-removed', (a, child) => { this._forget(child); callback(); })];
        this._scan(true);
    }

    _scan(quiet = false) {
        let before = this._watched.size;
        surfacesOf(this._actor).forEach(s => {
            if (this._watched.has(s)) return;
            this._watched.set(s, ['notify::allocation', 'notify::visible'].map(sig => s.connect(sig, () => this._callback())));
        });
        if (!quiet && this._watched.size !== before) this._callback();
    }

    _forget(child) {
        let ids = this._watched.get(child);
        this._watched.delete(child);
        if (ids) ids.forEach(id => child.disconnect(id));
    }

    destroy(targetGone = false) {
        if (!targetGone) {
            this._ids.forEach(id => this._actor.disconnect(id));
            [...this._watched.keys()].forEach(s => this._forget(s));
        }
        this._watched.clear();
    }
};
