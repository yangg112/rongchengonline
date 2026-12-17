import { createGame } from './app/game.js';
import './style.css';

const app = document.querySelector<HTMLElement>('#app');

if (!app) {
  throw new Error('Client root element #app was not found.');
}

void createGame(app).catch((error) => {
  console.error(error);
  app.textContent = '无法启动三维场景，请检查浏览器 WebGL 支持后重试。';
});
