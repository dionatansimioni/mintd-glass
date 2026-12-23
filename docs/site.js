// Comparador: arrastar em qualquer ponto da imagem, ou usar as setas do teclado.
for (const box of document.querySelectorAll('.compare')) {
  const range = box.querySelector('input');
  const show = value => {
    range.value = value;
    box.style.setProperty('--pos', `${value}%`);
    box.dataset.side = value < 12 ? 'after' : value > 88 ? 'before' : '';
  };
  const follow = event => {
    const { left, width } = box.getBoundingClientRect();
    show(Math.min(100, Math.max(0, (event.clientX - left) / width * 100)));
  };
  box.addEventListener('pointerdown', event => {
    if (event.button) return;
    box.setPointerCapture(event.pointerId);
    box.classList.add('dragging');
    follow(event);
  });
  box.addEventListener('pointermove', event => box.classList.contains('dragging') && follow(event));
  for (const end of ['pointerup', 'pointercancel']) box.addEventListener(end, () => box.classList.remove('dragging'));
  range.addEventListener('input', () => show(+range.value));
}

// Idioma: o do navegador, até a pessoa escolher outro.
const root = document.documentElement, toggle = document.querySelector('#lang');
const titles = { pt: 'MintD Glass: tema com blur para o Cinnamon', en: 'MintD Glass: a blur theme for Cinnamon' };
const setLang = lang => {
  root.dataset.lang = lang;
  root.lang = lang === 'pt' ? 'pt-BR' : 'en';
  document.title = titles[lang];
  toggle.textContent = lang === 'pt' ? 'English' : 'Português';
  toggle.lang = lang === 'pt' ? 'en-US' : 'pt-BR';
  for (const el of document.querySelectorAll('[data-label-pt]')) el.setAttribute('aria-label', el.dataset[lang === 'pt' ? 'labelPt' : 'labelEn']);
};
let saved = null;
try { saved = localStorage.getItem('lang'); } catch { /* armazenamento bloqueado */ }
setLang(saved || (navigator.language.startsWith('pt') ? 'pt' : 'en'));
toggle.addEventListener('click', () => {
  const lang = root.dataset.lang === 'pt' ? 'en' : 'pt';
  setLang(lang);
  try { localStorage.setItem('lang', lang); } catch { /* idem */ }
});

for (const button of document.querySelectorAll('.cmd button')) {
  button.addEventListener('click', async () => {
    const labels = [...button.children].map(el => el.textContent);
    try {
      await navigator.clipboard.writeText(button.previousElementSibling.textContent.trim());
      button.children[0].textContent = 'Copiado'; button.children[1].textContent = 'Copied';
    } catch {
      getSelection().selectAllChildren(button.previousElementSibling);    // para copiar com Ctrl+C
    }
    setTimeout(() => labels.forEach((text, i) => { button.children[i].textContent = text; }), 1600);
  });
}
