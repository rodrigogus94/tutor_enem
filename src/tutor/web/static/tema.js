// Tema claro/escuro. Carregado no <head>, sem "defer", para o tema certo aparecer já no primeiro desenho da página (sem piscar).
// A escolha fica só neste navegador (localStorage, chave "tema"); sem escolha, vale a preferência do sistema.
(() => {
  const raiz = document.documentElement;
  const chave = 'tema';
  const sistema = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  const guardado = () => { try { const v = localStorage.getItem(chave); return v === 'claro' || v === 'escuro' ? v : null; } catch { return null; } };
  const aplicar = (tema) => {
    raiz.dataset.tema = tema;
    document.querySelectorAll('[data-tema-alternar]').forEach((b) => {
      const escuro = tema === 'escuro';
      const texto = b.querySelector('.tema-btn__texto');
      if (texto) texto.textContent = escuro ? 'Modo claro' : 'Modo escuro';
      b.setAttribute('aria-label', escuro ? 'Mudar para o modo claro' : 'Mudar para o modo escuro');
    });
  };
  const atual = () => guardado() || (sistema && sistema.matches ? 'escuro' : 'claro');
  aplicar(atual());
  document.addEventListener('DOMContentLoaded', () => aplicar(raiz.dataset.tema || atual()));
  document.addEventListener('click', (e) => {
    if (!e.target.closest('[data-tema-alternar]')) return;
    const novo = raiz.dataset.tema === 'escuro' ? 'claro' : 'escuro';
    try { localStorage.setItem(chave, novo); } catch { /* navegação privada: vale só nesta página */ }
    aplicar(novo);
  });
  if (sistema && sistema.addEventListener) {
    sistema.addEventListener('change', () => { if (!guardado()) aplicar(atual()); });
  }
})();
