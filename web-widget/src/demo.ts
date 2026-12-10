import './element';
import type { WmCsWidget } from './element';

const widget = document.querySelector<WmCsWidget>('wm-cs-widget');
if (!widget) throw new Error('wm-cs-widget not found');

const themeBtn = document.getElementById('theme');
const toggleBtn = document.getElementById('toggle');
if (!themeBtn || !toggleBtn) throw new Error('demo controls missing');

let alt = false;
themeBtn.addEventListener('click', () => {
  alt = !alt;
  widget.style.setProperty('--wmcs-primary', alt ? '#0f766e' : '#0b6bcb');
});

toggleBtn.addEventListener('click', () => {
  widget.open = !widget.open;
});