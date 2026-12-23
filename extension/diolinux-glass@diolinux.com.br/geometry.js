// Contas do painel flutuante e dos menus que saem dele. As medidas vêm de fora,
// em pixels da tela. Não usa nada do Cinnamon, para ser testado fora dele
// (tests/rules).
//
// O ator do painel é `margin` maior que a barra visível de cada lado:
//     panel: { x, y, width, height, side }, com side 'top', 'bottom', 'left' ou 'right'

const vertical = side => side === 'left' || side === 'right';

// t: 0 = flutuando, 1 = encostada. slide é quanto o painel anda para fora da
// tela; bar, a barra visível, que se alarga até as laterais ao encostar.
var barAt = function (panel, margin, t) {
    let slide = margin * t, along = margin * (1 - t), { side } = panel;
    let dx = side === 'left' ? -slide : side === 'right' ? slide : 0;
    let dy = side === 'top' ? -slide : side === 'bottom' ? slide : 0;
    let [mx, my] = vertical(side) ? [margin, along] : [along, margin];
    return { slide: [dx, dy],
             bar: { x: panel.x + dx + mx, y: panel.y + dy + my,
                    width: Math.max(1, panel.width - 2 * mx), height: Math.max(1, panel.height - 2 * my) } };
};

// Área que as janelas não ocupam: só a espessura da barra, junto à borda da tela.
var reserved = function ({ x, y, width, height, side }, margin) {
    let trim = 2 * margin;
    return { x: x + (side === 'right' ? trim : 0), y: y + (side === 'bottom' ? trim : 0),
             width: width - (vertical(side) ? trim : 0), height: height - (vertical(side) ? 0 : trim) };
};

// Afasta um menu das bordas do monitor e das barras encostadas dele, na mesma
// medida em que o painel flutua. menu: { x, y, width, height }; bars: [{ side, bar }].
var placeMenu = function (menu, monitor, margin, bars) {
    let { x, y, width, height } = menu;
    for (let { side, bar } of bars) {
        if (side === 'top') y = bar.y + bar.height + margin;
        else if (side === 'bottom') y = bar.y - margin - height;
        else if (side === 'left') x = bar.x + bar.width + margin;
        else x = bar.x - margin - width;
    }
    let clamp = (v, from, size, length) => Math.max(from + margin, Math.min(v, from + size - length - margin));
    return [Math.round(clamp(x, monitor.x, monitor.width, width)), Math.round(clamp(y, monitor.y, monitor.height, height))];
};
