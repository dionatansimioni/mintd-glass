const { barAt, reserved, placeMenu } = imports.geometry;

const MONITOR = { x: 0, y: 0, width: 1536, height: 864 };
const PANELS = {
    bottom: { x: 0, y: 800, width: 1536, height: 64, side: 'bottom' },
    top: { x: 0, y: 0, width: 1536, height: 64, side: 'top' },
    left: { x: 0, y: 0, width: 64, height: 864, side: 'left' },
    right: { x: 1472, y: 0, width: 64, height: 864, side: 'right' },
};
const rect = ({ x, y, width, height }) => [x, y, width, height];
const docked = side => ({ side, bar: barAt(PANELS[side], 8, 1).bar });

test('flutuando, a barra fica a 8px de todas as bordas', () => {
    equal(rect(barAt(PANELS.bottom, 8, 0).bar), [8, 808, 1520, 48]);
    equal(rect(barAt(PANELS.right, 8, 0).bar), [1480, 8, 48, 848]);
});
test('encostada, vai de ponta a ponta com a mesma espessura, nos quatro lados', () => {
    let found = Object.fromEntries(Object.keys(PANELS).map(side => [side, rect(docked(side).bar)]));
    equal(found, { bottom: [0, 816, 1536, 48], top: [0, 0, 1536, 48], left: [0, 0, 48, 864], right: [1488, 0, 48, 864] });
});
test('a área reservada é exatamente a da barra encostada', () => {
    for (let side in PANELS) equal(rect(reserved(PANELS[side], 8)), rect(docked(side).bar));
});
test('na transição, a espessura não muda', () => {
    for (let t of [0.25, 0.5, 0.75]) equal(barAt(PANELS.top, 8, t).bar.height, 48);
});
test('o menu guarda a margem até a barra encostada', () => {
    let menu = { x: 0, y: 0, width: 400, height: 300 };
    equal(placeMenu(menu, MONITOR, 8, [docked('bottom')]), [8, 816 - 8 - 300]);
    equal(placeMenu(menu, MONITOR, 8, [docked('top')]), [8, 56]);
    equal(placeMenu(menu, MONITOR, 8, [docked('left')]), [56, 8]);
    equal(placeMenu(menu, MONITOR, 8, [docked('right')]), [1488 - 8 - 400, 8]);
});
test('sem barra encostada, o menu só se afasta das bordas da tela', () => {
    equal(placeMenu({ x: 1300, y: 400, width: 400, height: 300 }, MONITOR, 8, []), [1536 - 408, 400]);
    equal(placeMenu({ x: -20, y: 2000, width: 400, height: 300 }, { x: 1536, y: 100, width: 800, height: 600 }, 8, []), [1544, 392]);
});
test('com a interface em 2x, as medidas dobram juntas', () => {
    let panel = { x: 0, y: 1600, width: 3072, height: 128, side: 'bottom' }, { bar } = barAt(panel, 16, 1);
    let [, y] = placeMenu({ x: 0, y: 0, width: 800, height: 600 }, { x: 0, y: 0, width: 3072, height: 1728 }, 16, [{ side: 'bottom', bar }]);
    equal(bar.y - (y + 600), 16);
});
