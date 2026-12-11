const menu = document.getElementById('menu');
menu.addEventListener('click', () =>
  menu.setAttribute('aria-expanded', document.getElementById('nav').classList.toggle('open')));
document.querySelectorAll('[data-confirm]').forEach(f =>
  f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
const input = document.getElementById('image');
if (input) input.addEventListener('change', () => {
  const img = document.getElementById('preview'), file = input.files[0];
  img.hidden = !file;
  if (file) img.src = URL.createObjectURL(file);
});
