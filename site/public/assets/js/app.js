// Vídeo do YouTube em modo leve: o player só é criado quando o aluno clica.
// O endereço (data-embed) vem do servidor, já validado (ver app/youtube.php).
document.addEventListener('click', (e) => {
  const botao = e.target.closest('[data-yt-play]');
  if (!botao) return;
  const caixa = botao.closest('.video');
  const iframe = document.createElement('iframe');
  iframe.src = caixa.dataset.embed + '&autoplay=1';
  iframe.title = caixa.dataset.titulo;
  iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
  iframe.referrerPolicy = 'strict-origin-when-cross-origin';
  iframe.allowFullscreen = true;
  caixa.replaceChildren(iframe);
  iframe.focus();
});

// Menu do celular: Esc fecha e devolve o foco ao botão "Menu".
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  const aberto = document.querySelector('.menu-movel[open]');
  if (!aberto) return;
  aberto.open = false;
  aberto.querySelector('summary')?.focus();
});

// Depois de uma ação (ex.: marcar como concluída) a página recarrega: leva o foco à mensagem de resultado,
// para quem usa teclado ou leitor de tela não voltar ao início da página.
document.addEventListener('DOMContentLoaded', () => {
  const aviso = document.querySelector('.flash');
  if (!aviso) return;
  aviso.setAttribute('tabindex', '-1');
  aviso.focus({ preventScroll: false });
});

// Questões por área: o app de questões fica em outro endereço e a política de segurança do site só deixa o <form> enviar para o próprio site;
// por isso é o JS que leva à prática (sem JS, o formulário recarrega a página e mostra o botão "Abrir o app de questões").
document.querySelectorAll('form[data-ir-app]').forEach((f) => {
  f.addEventListener('submit', (e) => {
    const base = f.dataset.irApp || '';
    if (!/^https?:\/\//.test(base)) return;
    e.preventDefault();
    const q = new URLSearchParams();
    const areas = [...f.querySelectorAll('input[name="areas[]"]:checked')].map((i) => i.value);
    if (areas.length) q.set('areas', areas.join(','));
    q.set('n', f.querySelector('[name="n"]')?.value || '10');
    if (f.dataset.voltar) q.set('voltar', f.dataset.voltar);
    q.set('titulo', 'Questões por área');
    location.href = base + '?' + q.toString();
  });
});

// Prática de questões: as teclas A a E marcam a alternativa (o formulário continua funcionando sem JavaScript).
document.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) return;
  const botao = document.querySelector(`button.pratica__alt[data-letra="${e.key.toUpperCase()}"]`);
  if (botao) botao.click();
});
