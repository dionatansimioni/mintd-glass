const { WindowShapes } = imports.shape;

// Janela de 400x300 com sombra de 20px, e 30px embaixo.
const win = (extra = {}) => ({
    get_frame_rect: () => ({ x: 120, y: 70, width: 400, height: 300 }),
    get_buffer_rect: () => ({ x: 100, y: 50, width: 440, height: 350 }),
    is_fullscreen: () => false, maximized_horizontally: false, maximized_vertically: false, ...extra });
const shapes = (cornerRadius = 12, corners = true) => new WindowShapes({ corners, cornerRadius });

test('o contorno desconta a sombra', () => equal(shapes().of(win()), { bounds: [20, 20, 420, 320], radius: 12 }));
test('maximizada, meia tela ou tela cheia fica reta', () => {
    for (let state of [{ maximized_horizontally: true }, { maximized_vertically: true }, { is_fullscreen: () => true }])
        equal(shapes().of(win(state)).radius, 0);
});
test('cantos desligados deixam tudo reto, menos os menus dos apps', () => {
    let off = shapes(12, false);
    equal([off.of(win()).radius, off.ofThumbnail(win(), 220).radius, off.ofPopup(win()).radius], [0, 0, 12]);
});
test('a miniatura reduz contorno e raio na mesma proporção', () =>
    equal(shapes(24).ofThumbnail(win(), 220), { bounds: [10, 10, 210, 160], radius: 12 }));
test('o raio da miniatura tem mínimo de 7, nunca maior que o escolhido', () => {
    equal(shapes(12).ofThumbnail(win(), 110).radius, 7);
    equal(shapes(4).ofThumbnail(win(), 110).radius, 4);
    equal(shapes(12).ofThumbnail(win(), 110, 2).radius, 14);
});
test('a miniatura de uma janela maximizada continua arredondada', () =>
    equal(shapes(24).ofThumbnail(win({ maximized_horizontally: true }), 220).radius, 12));
