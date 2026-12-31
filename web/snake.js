// Hướng theo chiều kim đồng hồ: lên, phải, xuống, trái.
export const size = 20;
export const vectors = [[0,-1],[1,0],[0,1],[-1,0]];
export const wrap = n => (n + size) % size;
const same = (a,b) => b && a[0] === b[0] && a[1] === b[1];

export class Game {
  constructor(timed) {
    this.timed = timed;
    this.state = 'playing';
    this.body = [[6,8],[5,8],[5,9],[5,10],[6,10],[7,10],[8,10],[9,10]];
    this.direction = 1;
    this.turns = [];
    this.score = this.eaten = this.combo = this.maxCombo = 0;
    this.time = this.comboLeft = this.bonusLeft = this.blocked = 0;
    this.bonus = null;
    this.nextBonus = 9 + Math.random()*5;
    this.apple = [14,10];
    this.progress = 1;
    this.remaining = 60;
    this.reason = '';
    this.record = false;
    this.events = [];
  }

  get level() { return 1 + Math.floor(this.eaten/5); }
  get speed() { return Math.min(15, (this.timed ? 7 : 5.5) + (this.level-1)*0.7); }

  turn(dir) {
    if (this.state !== 'playing') return;
    const last = this.turns.at(-1) ?? this.direction;
    this.blocked = 0;
    if (dir === last) return;
    if (Math.abs(dir - last) === 2) {
      if (this.turns.length) this.turns[this.turns.length-1] = dir;
      else this.blocked = .85;
    } else this.turns.push(dir);
  }

  pause() {
    if (this.state === 'playing') {
      this.turns.length = 0;
      this.state = 'paused';
    } else if (this.state === 'paused') this.state = 'playing';
  }

  empty(avoid) {
    const cells = new Set(this.body.map(([x,y]) => y*size+x));
    if (avoid) cells.add(avoid[1]*size+avoid[0]);
    const free = [];
    for (let i=0; i<size*size; i++) if (!cells.has(i)) free.push(i);
    if (!free.length) return null;
    const n = free[Math.floor(Math.random()*free.length)];
    return [n%size, Math.floor(n/size)];
  }

  move() {
    this.direction = this.turns.shift() ?? this.direction;
    let head = this.body.at(-1).map((n,i) => n + vectors[this.direction][i]);
    if (this.timed) head = head.map(wrap);
    const points = same(head,this.apple) ? 10 : same(head,this.bonus) ? 50 : 0;
    const wall = head.some(n => n<0 || n>=size);
    if (wall || this.body.some((p,i) => (i || points) && same(p,head))) {
      this.reason = wall ? 'Chạm tường' : 'Cắn vào thân';
      this.state = 'crash';
      this.crashAt = this.time;
      this.events.push({type:'crash'});
      return;
    }
    this.tail = points ? this.body[0] : this.body.shift();
    this.body.push(head);
    if (!points) return;
    this.combo = Math.min(5,this.combo+1);
    this.maxCombo = Math.max(this.combo,this.maxCombo);
    this.comboLeft = 4;
    this.eaten++;
    this.score += points*this.combo;
    this.events.push({type:'eat', head, golden:points===50, points:points*this.combo});
    if (points === 50) {
      this.bonus = null;
      this.bonusLeft = 0;
    } else {
      this.apple = this.empty(this.bonus);
      if (!this.apple && this.bonus) {
        this.apple = this.bonus;
        this.bonus = null;
      }
    }
    if (this.body.length === size*size) {
      this.state = 'win';
      this.progress = 1;
      this.reason = 'Bạn đã lấp đầy bàn chơi!';
    }
  }

  update(dt) {
    if (this.state === 'crash') {
      this.time += dt;
      if (this.time - this.crashAt >= .82) this.state = 'over';
      return;
    }
    if (this.state !== 'playing') return;
    this.time += dt;
    if (this.timed) {
      this.remaining = Math.max(0,60-this.time);
      if (this.remaining < 1e-8) {
        this.remaining = 0;
        this.reason = 'Hết giờ';
        this.state = 'over';
        return;
      }
    }
    this.blocked = Math.max(0,this.blocked-dt);
    this.comboLeft = Math.max(0,this.comboLeft-dt);
    if (this.comboLeft < 1e-8) this.combo = 0;
    if (this.bonus && (this.bonusLeft -= dt) < 1e-8) this.bonus = null;
    if ((this.nextBonus -= dt) <= 0) {
      this.bonus = this.empty(this.apple);
      this.bonusLeft = 5;
      this.nextBonus = 13+Math.random()*7;
    }
    this.progress += dt*this.speed;
    while (this.progress >= 1 && this.state === 'playing') {
      this.progress--;
      this.move();
    }
  }
}
