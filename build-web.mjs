import { cp, copyFile, mkdir } from 'node:fs/promises';

// Chỉ xuất bản các tệp cần cho trình duyệt.
await cp('web', 'dist', { recursive: true });
await mkdir('dist/assets', { recursive: true });
for (const name of ['forest', 'lake', 'title', 'snake_head']) {
  await copyFile(`assets/${name}.png`, `dist/assets/${name}.png`);
}
