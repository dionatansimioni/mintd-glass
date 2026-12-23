// Shaders usados pela extensão. Todos partem de Cinnamon.GLSLEffect, que
// desenha o ator em uma textura e a entrega ao fragment shader. No Muffin o
// sampler dessa textura chama-se cogl_sampler0 (no Mutter seria cogl_sampler).

const GObject = imports.gi.GObject;
const Cinnamon = imports.gi.Cinnamon;

// Um eixo do desfoque gaussiano; dois em sequência (H e V) formam o blur.
var BlurPass = GObject.registerClass(
class DiolinuxBlurPass extends Cinnamon.GLSLEffect {
    _init(horizontal) {
        super._init();
        this._step = this.get_uniform_location('blur_step');
        this._sigma = this.get_uniform_location('blur_sigma');
        this._horizontal = horizontal;
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(Cinnamon.SnippetHook.FRAGMENT,
            'uniform vec2 blur_step;\nuniform float blur_sigma;\n', `
            vec2 uv = cogl_tex_coord_in[0].xy;
            vec4 sum = texture2D(cogl_sampler0, uv);
            float total = 1.0;
            for (int i = 1; i <= 16; i++) {
                float x = float(i);
                float w = exp(-0.5 * x * x / (blur_sigma * blur_sigma));
                sum += w * texture2D(cogl_sampler0, uv + blur_step * x);
                sum += w * texture2D(cogl_sampler0, uv - blur_step * x);
                total += 2.0 * w;
            }
            cogl_color_out = sum / total;
            // Sobre janelas translúcidas o alfa sai menor que 1 e deixaria ver
            // o original nítido por trás do blur.
            cogl_color_out.a = 1.0;`, true);
    }

    // width/height: tamanho da textura; sigma: desvio padrão, em pixels dela.
    update(width, height, sigma) {
        this.set_uniform_float(this._step, 2,
            this._horizontal ? [1 / width, 0] : [0, 1 / height]);
        this.set_uniform_float(this._sigma, 1, [sigma]);
        this.queue_repaint();
    }
});

// Recorta os pixels que estão dentro de `bounds`, mas fora da curva dos cantos. O que está fora de `bounds` (sombra CSD) fica intacto.
var RoundedCorners = GObject.registerClass(
class DiolinuxRoundedCorners extends Cinnamon.GLSLEffect {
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
                    if (y < 0.0 || y > actor_size.y) shadow = vec4(0.0);
                    cogl_color_out = mix(shadow, cogl_color_out, keep);
                }
            }`, false);
    }

    // bounds: [esquerda, topo, direita, base], em pixels do ator.
    update(width, height, bounds, radius) {
        this.last = { width, height, bounds, radius };   // lido pelos testes
        this.set_uniform_float(this._size, 2, [width, height]);
        this.set_uniform_float(this._bounds, 4, bounds);
        this.set_uniform_float(this._radius, 1, [radius]);
        this.queue_repaint();
    }
});
