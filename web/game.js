import { Game, size, vectors } from './snake.js';

const $ = id => document.getElementById(id);
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const cell = canvas.width / size;
const images = {};
const popup = $('popup');
const pad = [...document.querySelectorAll('[data-dir]')];
let game, timed = false, muted = false, audio, swipe, last = 0;
let particles = [], labels = [];

function read(key) {
  try { return Number(localStorage.getItem(key)) || 0; } catch { return 0; }
}
function save(key, value) {
  try { localStorage.setItem(key, String(value)); } catch { /* Vẫn chơi được ở chế độ riêng tư. */ }
}
const bests = [read('ran.classic'),read('ran.60')];
const format = n => String(n).padStart(4,'0');
const best = () => format(bests[Number(timed)]);
function sound(...notes) {
  if (muted || !window.AudioContext) return;
  audio ??= new AudioContext();
  if (audio.state === 'suspended') audio.resume();
  notes.forEach((hz,i) => {
    const start = audio.currentTime + i*.09;
    const osc = audio.createOscillator(), vol = audio.createGain();
    osc.frequency.value = hz;
    vol.gain.setValueAtTime(0,start);
    vol.gain.linearRampToValueAtTime(.16,start+.008);
    vol.gain.exponentialRampToValueAtTime(.001,start+.14);
    osc.connect(vol).connect(audio.destination);
    osc.start(start);
    osc.stop(start+.15);
  });
}

function selectMode(value) {
  timed = value;
  $('normal').setAttribute('aria-pressed',!value);
  $('rush').setAttribute('aria-pressed',value);
  $('hint').textContent = timed ? 'Xuyên tường, đua điểm trong 60 giây' : 'Tránh tường và đừng cắn vào thân!';
  $('menu-best').textContent = best();
}

function start() {
  if ($('start').disabled) return;
  popup.close();
  game = new Game(timed);
  labels = [];
  particles = [];
  swipe = null;
  $('menu').hidden = true;
  $('field').hidden = false;
  $('mode').textContent = timed ? '60 giây' : 'Cổ điển';
  $('mode-icon').setAttribute('href', timed ? '#timer' : '#classic');
  canvas.style.outlineColor = timed ? '#64f4db' : '#3cc6f9';
  last = performance.now();
  sound(523,659,784);
}

function home() {
  popup.close();
  game = null;
  $('menu').hidden = false;
  $('field').hidden = true;
  selectMode(timed);
}

function dialog() {
  const help = !game, paused = game?.state === 'paused';
  $('guide').hidden = !help;
  $('summary').hidden = help;
  $('back').hidden = help;
  $('reason').textContent = help ? '' : paused ? $('mode').textContent :
    (game.record ? 'KỶ LỤC MỚI • ' : '') + game.reason;
  $('heading').textContent = help ? 'Cách chơi' : paused ? 'Tạm dừng' :
    game.state === 'win' ? 'Chiến thắng' : 'Kết thúc';
  $('confirm').textContent = help ? 'Đã hiểu' : paused ? 'Tiếp tục' : 'Chơi lại';
  if (!help) {
    $('total').textContent = game.score;
    $('eaten').textContent = game.eaten;
    $('max').textContent = '×'+game.maxCombo;
  }
  if (!popup.open) popup.showModal();
}

function pause() {
  if (!['playing','paused'].includes(game?.state)) return;
  game.pause();
  swipe = null;
  if (game.state === 'paused') dialog();
  else { popup.close(); last = performance.now(); }
}
function toggleAudio() {
  muted = !muted;
  document.querySelectorAll('.audio').forEach(btn => {
    btn.querySelector('use').setAttribute('href',muted ? '#mute' : '#sound');
    btn.setAttribute('aria-label',muted ? 'Bật âm thanh' : 'Tắt âm thanh');
  });
  sound(720);
}
$('normal').onclick = () => selectMode(false);
$('rush').onclick = () => selectMode(true);
$('help').onclick = dialog;
$('stop').onclick = pause;
$('start').onclick = $('retry').onclick = start;
$('confirm').onclick = () => !game ? home() : game.state === 'paused' ? pause() : start();
$('home').onclick = $('back').onclick = home;
popup.oncancel = e => { e.preventDefault(); home(); };
document.querySelectorAll('.audio').forEach(b => b.onclick = toggleAudio);
for (const b of pad) {
  b.onpointerdown = e => { e.preventDefault(); game?.turn(Number(b.dataset.dir)); };
  b.onclick = e => { if (e.detail === 0) game?.turn(Number(b.dataset.dir)); };
}

const keys = {KeyW:0,KeyD:1,KeyS:2,KeyA:3,ArrowUp:0,ArrowRight:1,ArrowDown:2,ArrowLeft:3};
window.addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const key = e.code, dir = keys[key];
  const confirm = ['Enter','NumpadEnter','Space'].includes(key);
  if (confirm && document.activeElement.matches('button:focus-visible:not(.modes button)')) return;
  if (dir === undefined && !confirm && !['Escape','KeyR','KeyP','KeyH','KeyM'].includes(key)) return;
  e.preventDefault();
  if (e.repeat) return;
  if (key === 'KeyM') toggleAudio();
  else if (key === 'Escape') game?.state === 'playing' ? pause() : home();
  else if (!game && popup.open) { if (confirm || key === 'KeyH') home(); }
  else if (key === 'KeyR') start();
  else if (confirm && game?.state !== 'crash') {
    if (['playing','paused'].includes(game?.state)) pause(); else start();
  }
  else if (key === 'KeyP') pause();
  else if (!game && key === 'KeyH') dialog();
  else if (dir !== undefined) {
    if (game) game.turn(dir);
    else if (dir%2) selectMode(dir === 1);
  }
});
const autoPause = () => { if (game?.state === 'playing') pause(); };
window.addEventListener('blur',autoPause);
document.addEventListener('visibilitychange',() => { if (document.hidden) autoPause(); });
canvas.onpointerdown = e => {
  if (!e.isPrimary) return;
  canvas.setPointerCapture(e.pointerId);
  swipe = [e.clientX,e.clientY];
};
canvas.onpointermove = e => {
  if (!swipe || !e.isPrimary) return;
  const x = e.clientX-swipe[0], y = e.clientY-swipe[1];
  if (Math.max(Math.abs(x),Math.abs(y)) < 16) return;
  game?.turn(Math.abs(x)>Math.abs(y) ? x>0 ? 1 : 3 : y>0 ? 2 : 0);
  swipe = [e.clientX,e.clientY];
};
canvas.onpointerup = canvas.onpointercancel = () => { swipe = null; };

function hud(g) {
  $('score').textContent = format(g.score);
  $('best').textContent = best();
  $('level').textContent = timed ? 'Còn lại' : 'Cấp '+g.level;
  const secs = Math.ceil(g.remaining);
  $('count').textContent = timed ? Math.floor(secs/60)+':'+String(secs%60).padStart(2,'0') : g.eaten%5+' / 5';
  $('count').style.color = timed && secs<=10 ? '#ff7c7c' : '';
  $('progress').style.transform = 'scaleX('+(timed ? g.remaining/60 : g.eaten%5/5)+')';
  $('combo').textContent = '×'+Math.max(1,g.combo);
  $('chain').style.transform = 'scaleX('+g.comboLeft/4+')';
  $('blocked').hidden = !g.blocked;
  $('rewards').hidden = !!g.blocked;
  $('gold').textContent = g.bonus ? g.bonusLeft.toFixed(1)+'s' : '+50';
  for (const b of pad) {
    b.classList.toggle('active',+b.dataset.dir === g.direction);
    b.classList.toggle('queued',+b.dataset.dir === g.turns.at(-1));
  }
}

function burst([x,y],color,count) {
  for (let i=0;i<count;i++) {
    const angle = Math.random()*Math.PI*2;
    particles.push({x:(x+.5)*cell,y:(y+.5)*cell,angle,color,at:game.time,
      life:.3+Math.random()*.48,speed:50+Math.random()*130});
  }
}
function effects(g) {
  for (const e of g.events) {
    if (e.type === 'crash') {
      sound(330,247,165,110);
      for (const pos of g.body) burst(pos,'#b6fa4a',Math.min(10,Math.ceil(400/g.body.length)));
    } else {
      if (g.score > bests[+timed]) {
        g.record = true;
        bests[+timed] = g.score;
        save(timed ? 'ran.60' : 'ran.classic',g.score);
      }
      if (e.golden) sound(988,1319,1568);
      else sound([0,523,659,784,988,1175][g.combo]);
      burst(e.head,e.golden ? '#ffcf55' : '#ff6680',24);
      labels.push({...e, at:g.time});
    }
  }
  g.events.length = 0;
}

function sprite(img,x,y,w) { ctx.drawImage(img,x-w/2,y-w/2,w,w); }
function fruit([i,j],golden=false) {
  const x=(i+.5)*cell, y=(j+.5)*cell;
  ctx.save();
  ctx.shadowColor = golden ? 'gold' : '#ff315c';
  ctx.shadowBlur = 22;
  sprite(golden ? images.gold : images.apple,x,y,34+2*Math.sin(game.time*4.5));
  if (golden) {
    ctx.beginPath();
    ctx.arc(x,y,18,-Math.PI/2,Math.PI*(game.bonusLeft*.4-.5));
    ctx.strokeStyle = 'gold';
    ctx.lineWidth = 2;
    ctx.stroke();
  }
  ctx.restore();
}
const mix = (a,b,t) => a.map((v,i)=>v+(b[i]-v)*t);
const delta = n => n - Math.round(n/size)*size;

function drawSnake(g) {
  // Trải đường đi qua biên trước khi bo góc.
  const path = [];
  g.body.forEach((p,i) => {
    const prev = i ? g.body[i-1] : g.tail ?? p;
    const point = p.map((v,k) => {
      const pos = v + .5 - delta(v-prev[k])*(1-g.progress);
      return i ? path[i-1][k]+delta(pos-path[i-1][k]) : pos;
    });
    path.push(point);
  });
  const smooth = path.map((p,i) => {
    if (!i || i === path.length-1) return p;
    return mix(p,mix(path[i-1],path[i+1],.5),.36);
  });
  function at([px,py],draw) {
    if (!g.timed) return draw(px*cell,py*cell);
    const x=((px%size+size)%size)*cell, y=((py%size+size)%size)*cell;
    const dx = x<45 ? 640 : x>595 ? -640 : 0;
    const dy = y<45 ? 640 : y>595 ? -640 : 0;
    draw(x,y);
    if (dx) draw(x+dx,y);
    if (dy) draw(x,y+dy);
    if (dx && dy) draw(x+dx,y+dy);
  }
  let prev = smooth[0], r = 6;
  for (let i=0; i<smooth.length; i++) {
    const p=smooth[i], end=mix(p,smooth[i+1] ?? p,.5);
    const steps = !i || i===smooth.length-1 ? 2 : 3;
    for (let j=0; j<steps; j++) {
      const t = j/steps;
      const point=mix(mix(prev,p,t),mix(p,end,t),t);
      at(point,(x,y)=>sprite(images.ring,x,y,r*2));
      r = Math.min(15,r+1);
    }
    prev=end;
  }
  at(path.at(-1),(x,y)=>{
    const [dx,dy]=vectors[g.direction];
    ctx.save();
    ctx.translate(x,y);
    ctx.rotate(-dx*.24);
    sprite(images.head,0,0,58);
    ctx.rotate(dx*.24+Math.atan2(dy,dx));
    ctx.beginPath();
    ctx.moveTo(30,-7); ctx.lineTo(38,0); ctx.lineTo(30,7);
    ctx.lineWidth=6; ctx.strokeStyle='#031724'; ctx.stroke();
    ctx.lineWidth=3; ctx.strokeStyle='#bef743'; ctx.stroke();
    ctx.restore();
  });
}

function draw(g) {
  ctx.clearRect(0,0,640,640);
  if (g.apple) fruit(g.apple);
  if (g.bonus) fruit(g.bonus,true);
  if (g.crashAt === undefined) drawSnake(g);
  particles = particles.filter(p=>g.time-p.at<p.life);
  for (const p of particles) {
    const t=g.time-p.at, dist=t*p.speed;
    ctx.fillStyle=p.color;
    ctx.beginPath();
    ctx.arc(p.x+Math.cos(p.angle)*dist,p.y+Math.sin(p.angle)*dist+45*t*t,4*(1-t/p.life),0,2*Math.PI);
    ctx.fill();
  }
  labels = labels.filter(l=>g.time-l.at<.8);
  for (const l of labels) {
    const t=g.time-l.at;
    ctx.font='900 24px "Segoe UI",sans-serif';
    ctx.textAlign='center';
    ctx.fillStyle=l.golden?'gold':'#c3ff41';
    ctx.globalAlpha=Math.min(1,(.8-t)*3);
    ctx.fillText('+'+l.points,Math.max(36,Math.min(604,(l.head[0]+.5)*cell)),Math.max(24,l.head[1]*cell-70*t));
    ctx.globalAlpha=1;
  }
}
function frame(now) {
  if (game && ['playing','crash'].includes(game.state)) {
    game.update(Math.max(0,Math.min(.1,(now-last)/1000)));
    effects(game);
    draw(game);
    hud(game);
    if (game.state === 'over' || game.state === 'win') {
      if (!game.crashAt) sound(523,659,784,1047);
      dialog();
    }
  }
  last=now;
  requestAnimationFrame(frame);
}

for (let i=0;i<18;i++) {
  const fly=document.createElement('i');
  fly.style.left=46+Math.random()*52+'%';
  fly.style.top=14+Math.random()*84+'%';
  fly.style.animationDelay=-Math.random()*5+'s';
  $('menu').append(fly);
}
selectMode(false);
const sprites = {head:'assets/snake_head.png',apple:'apple.png',gold:'gold.png',ring:'ring.png'};
Promise.all(Object.entries(sprites).map(async ([name,src])=>{
  const img = new Image();
  img.src=src;
  await img.decode();
  images[name]=img;
})).then(()=>{
  $('start').disabled=false;
  $('start').querySelector('span').textContent='Chơi ngay';
  requestAnimationFrame(frame);
}).catch(()=>{ $('hint').textContent='Không tải được hình ảnh. Hãy tải lại trang.'; });
