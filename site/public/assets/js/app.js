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
