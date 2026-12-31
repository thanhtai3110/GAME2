import { copyFile, mkdir, rm } from 'node:fs/promises';

// Chỉ xuất bản các tệp cần cho trình duyệt.
await rm('dist', { recursive: true, force: true });
await mkdir('dist/assets', { recursive: true });
for (const file of ['index.html', 'game.css', 'game.js', 'snake.js', 'apple.png', 'board.png', 'gold.png', 'ring.png']) {
  await copyFile(file, `dist/${file}`);
}
for (const name of ['forest', 'lake', 'title', 'snake_head']) {
  await copyFile(`assets/${name}.png`, `dist/assets/${name}.png`);
}
