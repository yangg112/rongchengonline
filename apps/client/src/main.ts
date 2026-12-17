import { createGame } from './app/game.js';
import './style.css';

const app = document.querySelector<HTMLElement>('#app');

if (!app) {
  throw new Error('Client root element #app was not found.');
}

createGame(app);
