import { createGame } from './app/game.js';
import './style.css';

const app = document.querySelector<HTMLElement>('#app');

if (!app) {
  throw new Error('Client root element #app was not found.');
}

const scaleReview = new URLSearchParams(location.search).get('debug') === 'scale';
const startup = scaleReview
  ? import('./renderer/scale-review.js').then(({ createScaleReview }) => createScaleReview(app))
  : createGame(app);

void startup.catch((error: unknown) => {
  console.error(error);
  app.dataset.cityLayout = 'startup-error';
  app.textContent = error instanceof Error ? `无法启动三维场景。 ${error.message}` : '无法启动三维场景。';
});
