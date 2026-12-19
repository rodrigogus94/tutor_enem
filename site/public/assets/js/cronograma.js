// Mostra "Montando…" enquanto o cronograma é gerado (a IA pode levar alguns segundos) e evita enviar duas vezes.
(() => {
  const form = document.getElementById('cron-form');
  if (!form) return;
  form.addEventListener('submit', () => {
    const b = document.getElementById('cron-gerar');
    const msg = document.getElementById('cron-espera');
    if (b) b.disabled = true;
    if (msg) msg.hidden = false;
  });
})();
