// Shaders usados pela extensão. Todos partem de Cinnamon.GLSLEffect, que
// desenha o ator em uma textura e a entrega ao fragment shader. No Muffin o
// sampler dessa textura chama-se cogl_sampler0 (no Mutter seria cogl_sampler).

const GObject = imports.gi.GObject;
const Cinnamon = imports.gi.Cinnamon;

// O GLSLEffect compõe com "cor * alfa", mas a textura já vem multiplicada pelo
// alfa. Sem desfazer isso, tudo que é translúcido escurece.
const UNPREMULTIPLY = `
            if (cogl_color_out.a > 0.0) cogl_color_out.rgb /= cogl_color_out.a;`;

// O Clutter desenha o ator em uma textura 3px maior que ele: 2px à esquerda e
// em cima, 1px à direita e embaixo ("enlarge_for_effects"). Em telas com
// escala, tudo isso é multiplicado (125% é desenhado a 2x e depois reduzido).
const START_MARGIN = 2;
const EXTRA = 3;

const TextureEffect = GObject.registerClass(
class DiolinuxTextureEffect extends Cinnamon.GLSLEffect {
    vfunc_paint_target(...args) {
        let [ok, width, height] = this.get_target_size();
        if (ok && this.last && (width !== this._texW || height !== this._texH || this._dirty)) {
            [this._texW, this._texH, this._dirty] = [width, height, false];
            this._setUniforms(width, height, width / (this.last.width + EXTRA));
        }
        super.vfunc_paint_target(...args);
    }

    _store(values) {
        this.last = values;    // também lido pelos testes
        this._dirty = true;
        this.queue_repaint();
    }
});

// Um eixo do desfoque gaussiano; dois em sequência (H e V) formam o blur.
var BlurPass = GObject.registerClass(
class DiolinuxBlurPass extends TextureEffect {
    _init(horizontal) {
        super._init();
        this._step = this.get_uniform_location('blur_step');
        this._sigma = this.get_uniform_location('blur_sigma');
        this._valid = this.get_uniform_location('blur_valid');
        this._horizontal = horizontal;
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(Cinnamon.SnippetHook.FRAGMENT,
            'uniform vec2 blur_step;\nuniform float blur_sigma;\nuniform vec4 blur_valid;\n', `
            vec2 uv = cogl_tex_coord_in[0].xy;
            vec4 sum = vec4(0.0);
            float total = 0.0;
            for (int i = 1; i <= 16; i++) {
                // Em telas com escala o passo é de 2 pixels da textura. Ler entre
                // dois deles faz a placa misturá-los; ler no centro ignoraria um
                // a cada dois, e textos ao fundo virariam listras.
                float x = float(i) - 0.75;
                if (x > 2.6 * blur_sigma) break;    // daqui em diante o peso é desprezível
                float w = exp(-0.5 * x * x / (blur_sigma * blur_sigma));
                sum += w * texture2D(cogl_sampler0, clamp(uv + blur_step * x, blur_valid.xy, blur_valid.zw));
                sum += w * texture2D(cogl_sampler0, clamp(uv - blur_step * x, blur_valid.xy, blur_valid.zw));
                total += 2.0 * w;
            }
            cogl_color_out = sum / total;
            // O alfa menor que 1 deixaria ver o original nítido atrás do blur.
            cogl_color_out.a = 1.0;`, true);
    }

    // sigma: desvio padrão, em pixels do ator; valid: [esq., topo, dir., base]
    // do que está dentro da tela. Fora dela não há imagem, e misturar esse
    // vazio escureceria o blur junto às bordas.
    update(width, height, sigma, valid) {
        this._store({ width, height, sigma, valid });
    }

    // scale: pixels da textura por pixel do ator.
    _setUniforms(texW, texH, scale) {
        let { sigma, valid } = this.last;
        let edge = (v, margin) => (v + START_MARGIN + margin) * scale;
        this.set_uniform_float(this._step, 2, this._horizontal ? [scale / texW, 0] : [0, scale / texH]);
        this.set_uniform_float(this._sigma, 1, [sigma]);
        this.set_uniform_float(this._valid, 4,
            [edge(valid[0], 1) / texW, edge(valid[1], 1) / texH,
             edge(valid[2], -1) / texW, edge(valid[3], -1) / texH]);
    }
});

// Último passo do blur: amplia a imagem reduzida até a tela e recorta os cantos.
// Só ele roda em resolução cheia, e lê um único ponto por pixel.
var GlassPass = GObject.registerClass(
class DiolinuxGlassPass extends TextureEffect {
    _init() {
        super._init();
        this._map = this.get_uniform_location('glass_map');
        this._size = this.get_uniform_location('glass_size');
        this._radius = this.get_uniform_location('glass_radius');
        this._unit = this.get_uniform_location('glass_unit');
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(Cinnamon.SnippetHook.FRAGMENT,
            'uniform vec4 glass_map;\nuniform vec2 glass_size;\nuniform float glass_radius;\nuniform float glass_unit;\n', `
            vec2 uv = cogl_tex_coord_in[0].xy;
            vec2 p = uv * glass_map.xy - glass_map.zw;
            vec2 q = abs(p - glass_size * 0.5) - glass_size * 0.5 + glass_radius;
            // O min() dá a distância por dentro; sem ele, com raio 0 o interior
            // inteiro contaria como borda e o vidro sairia meio transparente.
            float d = min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - glass_radius;
            cogl_color_out = vec4(texture2D(cogl_sampler0, uv).rgb, clamp(0.5 - d * glass_unit, 0.0, 1.0));`, true);
    }

    // width, height: do ator reduzido; reduction: quantas vezes foi reduzido;
    // pad: margem dele; size: [largura, altura] do vidro na tela.
    update(width, height, reduction, pad, size, radius) {
        this._store({ width, height, reduction, pad, size, radius });
    }

    _setUniforms(texW, texH, scale) {
        let { reduction, pad, size, radius } = this.last;
        let offset = (START_MARGIN + pad) * reduction;
        this.set_uniform_float(this._map, 4, [texW / scale * reduction, texH / scale * reduction, offset, offset]);
        this.set_uniform_float(this._size, 2, size);
        this.set_uniform_float(this._radius, 1, [radius]);
        this.set_uniform_float(this._unit, 1, [scale]);
    }
});

// Recorta os pixels que estão dentro de `bounds`, mas fora da curva dos cantos. O que está fora de `bounds` (sombra CSD) fica intacto.
var RoundedCorners = GObject.registerClass(
class DiolinuxRoundedCorners extends TextureEffect {
    _init() {
        super._init();
        this._size = this.get_uniform_location('actor_size');
        this._bounds = this.get_uniform_location('bounds');
        this._radius = this.get_uniform_location('radius');
        this._unit = this.get_uniform_location('unit');    // 1px lógico, em pixels da textura
    }

    // Nas cópias não: no blur o recorte não se nota e custaria uma textura em
    // tamanho cheio; nas miniaturas tiraria nitidez (ver thumbnails.js).
    vfunc_paint(...args) {
        if (this.actor.is_in_clone_paint()) this.actor.continue_paint(args[args.length - 2]);
        else super.vfunc_paint(...args);
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(Cinnamon.SnippetHook.FRAGMENT,
            'uniform vec2 actor_size;\nuniform vec4 bounds;\nuniform float radius;\nuniform float unit;\n', `
            vec2 p = cogl_tex_coord_in[0].xy * actor_size;
            // Só as quatro quinas interessam, com 1px a mais: há apps que
            // contornam a janela com uma linha de quina reta.
            vec2 c = clamp(p, bounds.xy + radius, bounds.zw - radius);
            vec2 o = max(bounds.xy - p, p - bounds.zw);
            if (p.x != c.x && p.y != c.y && max(o.x, o.y) < 1.5 * unit) {
                float d = distance(p, c) - radius;
                float keep = clamp(0.5 - d, 0.0, 1.0);
                if (keep < 1.0) {
                    // Continua a sombra da janela para dentro do recorte: usa os
                    // pixels à mesma distância da borda vertical e da horizontal,
                    // na proporção do ângulo, já que a sombra é mais forte embaixo.
                    vec2 n = normalize(p - c);
                    float out_by = 2.0 * unit + d;
                    float y = p.y < c.y ? bounds.y - out_by : bounds.w + out_by;
                    float x = p.x < c.x ? bounds.x - out_by : bounds.z + out_by;
                    vec4 vertical = texture2D(cogl_sampler0, vec2(c.x, y) / actor_size);
                    vec4 horizontal = texture2D(cogl_sampler0, vec2(x, c.y) / actor_size);
                    if (y < 2.0 * unit || y > actor_size.y - 2.0 * unit) vertical = vec4(0.0);
                    if (x < 2.0 * unit || x > actor_size.x - 2.0 * unit) horizontal = vec4(0.0);
                    vec4 shadow = mix(horizontal, vertical, n.y * n.y);
                    cogl_color_out = mix(shadow, cogl_color_out, keep);
                }
            }${UNPREMULTIPLY}`, false);
    }

    // bounds: [esquerda, topo, direita, base], em pixels do ator.
    update(width, height, bounds, radius) {
        this._store({ width, height, bounds, radius });
    }

    _setUniforms(texW, texH, scale) {
        let { bounds, radius } = this.last;
        this.set_uniform_float(this._size, 2, [texW, texH]);
        this.set_uniform_float(this._bounds, 4, bounds.map(v => (v + START_MARGIN) * scale));
        this.set_uniform_float(this._radius, 1, [radius * scale]);
        this.set_uniform_float(this._unit, 1, [scale]);
    }
});
