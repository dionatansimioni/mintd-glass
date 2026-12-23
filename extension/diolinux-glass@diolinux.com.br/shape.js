// Forma da janela: contorno sem a sombra e raio dos cantos, já com as opções do
// usuário. É a única resposta para isso; cantos, blur e miniaturas perguntam aqui.
// Não usa nada do Cinnamon, para ser testado fora dele (tests/rules).

const POPUP_RADIUS = 12;       // menus dos apps; o mesmo de theme/gtk-3.0.css
const MIN_THUMBNAIL = 7;       // menor que isso, o canto some na miniatura

// Contorno em relação à imagem da janela, que inclui a sombra: [esq., topo, dir., base].
function outline(win) {
    let f = win.get_frame_rect(), b = win.get_buffer_rect();
    let x = f.x - b.x, y = f.y - b.y;
    return [x, y, x + f.width, y + f.height];
}

// Encostada nas bordas da tela, a janela fica reta, como se espera.
function touchesEdges(win) {
    return !!(win.is_fullscreen() || win.maximized_horizontally || win.maximized_vertically);
}

var WindowShapes = class {
    // options: { corners: ligados?, cornerRadius }
    constructor({ corners, cornerRadius }) {
        this._radius = corners ? cornerRadius : 0;
    }

    // { bounds, radius } da janela na tela; raio 0 = reta.
    of(win) {
        return { bounds: outline(win), radius: touchesEdges(win) ? 0 : this._radius };
    }

    // Menus e listas dos apps: a forma é a do tema GTK, e não a escolhida.
    ofPopup(win) {
        return { bounds: outline(win), radius: POPUP_RADIUS };
    }

    // A mesma janela reduzida à largura dada. Maximizada também arredonda:
    // a miniatura não encosta em nada.
    ofThumbnail(win, width, uiScale = 1) {
        let k = width / win.get_buffer_rect().width;
        return { bounds: outline(win).map(v => v * k),
                 radius: Math.max(Math.min(MIN_THUMBNAIL, this._radius) * uiScale, this._radius * k) };
    }
};
