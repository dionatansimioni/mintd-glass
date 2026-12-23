// Shaders usados pela extensão. Todos partem de Cinnamon.GLSLEffect, que
// desenha o ator em uma textura e a entrega ao fragment shader. No Muffin o
// sampler dessa textura chama-se cogl_sampler0 (no Mutter seria cogl_sampler).

const GObject = imports.gi.GObject;
const Cinnamon = imports.gi.Cinnamon;

// O GLSLEffect compõe com "cor * alfa", mas a textura já vem multiplicada pelo
// alfa. Sem desfazer isso, tudo que é translúcido escurece.
const UNPREMULTIPLY = `
            if (cogl_color_out.a > 0.0) cogl_color_out.rgb /= cogl_color_out.a;`;

// O Clutter desenha o ator em uma textura 3px maior que ele: 1px à direita e
// embaixo e o resto (2px) à esquerda e em cima; ver "enlarge_for_effects" no
// Clutter. O tamanho real só é conhecido ao pintar.
const END_MARGIN = 1;

const TextureEffect = GObject.registerClass(
class DiolinuxTextureEffect extends Cinnamon.GLSLEffect {
    vfunc_paint_target(...args) {
        let [ok, width, height] = this.get_target_size();
        if (ok && this.last && (width !== this._texW || height !== this._texH || this._dirty)) {
            [this._texW, this._texH, this._dirty] = [width, height, false];
            let { width: w, height: h } = this.last;
            this._setUniforms(width, height, width - w - END_MARGIN, height - h - END_MARGIN);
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
            vec4 sum = texture2D(cogl_sampler0, uv);
            float total = 1.0;
            for (int i = 1; i <= 16; i++) {
                float x = float(i);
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

    _setUniforms(texW, texH, dx, dy) {
        let { sigma, valid } = this.last;
        this.set_uniform_float(this._step, 2, this._horizontal ? [1 / texW, 0] : [0, 1 / texH]);
        this.set_uniform_float(this._sigma, 1, [sigma]);
        this.set_uniform_float(this._valid, 4,
            [(valid[0] + dx + 1) / texW, (valid[1] + dy + 1) / texH,
             (valid[2] + dx - 1) / texW, (valid[3] + dy - 1) / texH]);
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
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(Cinnamon.SnippetHook.FRAGMENT,
            'uniform vec2 actor_size;\nuniform vec4 bounds;\nuniform float radius;\n', `
            vec2 p = cogl_tex_coord_in[0].xy * actor_size;
            if (p.x > bounds.x && p.x < bounds.z && p.y > bounds.y && p.y < bounds.w) {
                vec2 c = clamp(p, bounds.xy + radius, bounds.zw - radius);
                float d = distance(p, c) - radius;
                float keep = clamp(0.5 - d, 0.0, 1.0);
                if (keep < 1.0) {
                    // Continua a sombra da janela para dentro do recorte: usa o
                    // pixel à mesma distância da borda, logo acima ou abaixo.
                    float y = p.y < c.y ? bounds.y - 1.0 - d : bounds.w + 1.0 + d;
                    vec4 shadow = texture2D(cogl_sampler0, vec2(p.x, y) / actor_size);
                    if (y < 2.0 || y > actor_size.y - 2.0) shadow = vec4(0.0);
                    cogl_color_out = mix(shadow, cogl_color_out, keep);
                }
            }${UNPREMULTIPLY}`, false);
    }

    // bounds: [esquerda, topo, direita, base], em pixels do ator.
    update(width, height, bounds, radius) {
        this._store({ width, height, bounds, radius });
    }

    _setUniforms(texW, texH, dx, dy) {
        let { bounds: [l, t, r, b], radius } = this.last;
        this.set_uniform_float(this._size, 2, [texW, texH]);
        this.set_uniform_float(this._bounds, 4, [l + dx, t + dy, r + dx, b + dy]);
        this.set_uniform_float(this._radius, 1, [radius]);
    }
});
