"""RẮN SĂN MỒI • Rừng đom đóm

Cài đặt với Python 3.10 trở lên, trong thư mục chứa tệp này
    python -m pip install pygame-ce
    python ran_san_moi.py

Nếu máy đã có pygame 2.x thì chỉ cần chạy lệnh thứ hai.
Trên macOS hoặc Linux có thể thay python bằng python3.

Enter để bắt đầu, WASD hoặc phím mũi tên để đổi hướng.
Trái/phải để chọn chế độ. P tạm dừng, R chơi lại, M bật/tắt âm thanh.
Esc trở về từ màn hình phụ hoặc thoát ở menu chính. Giữ thư mục assets cạnh tệp này.
Táo đỏ 10 điểm, táo vàng 50 điểm. Ăn tiếp trong 4 giây để tăng hệ số đến x5.
Mỗi chế độ lưu kỷ lục riêng trong thư mục cá nhân.
"""

from array import array
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, cos, sin, pi, tau
from pathlib import Path
import random

try:
    import pygame as pg
except ModuleNotFoundError:
    raise SystemExit("Hãy cài Pygame bằng lệnh  python -m pip install pygame-ce")


N, CELL, FPS = 20, 32, 60
SIZE = N * CELL
W, H = 1080, 720
BOARD = pg.Rect(40, 40, SIZE, SIZE)
ASSETS = Path(__file__).resolve().parent / "assets"
BEST_FILE = Path.home() / ".ran_san_moi_best.txt"
BONUS_TIME, COMBO_TIME, ROUND_TIME = 5.0, 4.0, 60.0
UP, DOWN, LEFT, RIGHT = (0, -1), (0, 1), (-1, 0), (1, 0)
DIR = {pg.K_UP: UP, pg.K_w: UP, pg.K_DOWN: DOWN, pg.K_s: DOWN,
       pg.K_LEFT: LEFT, pg.K_a: LEFT, pg.K_RIGHT: RIGHT, pg.K_d: RIGHT}
PHYSICAL_KEYS = {pg.KSCAN_W: pg.K_w, pg.KSCAN_A: pg.K_a,
                 pg.KSCAN_S: pg.K_s, pg.KSCAN_D: pg.K_d,
                 pg.KSCAN_UP: pg.K_UP, pg.KSCAN_LEFT: pg.K_LEFT,
                 pg.KSCAN_DOWN: pg.K_DOWN, pg.KSCAN_RIGHT: pg.K_RIGHT}
START, PLAY, PAUSE, CRASH, OVER, WIN, HELP = range(7)
LIME, JADE = (192, 250, 62), (25, 188, 107)
WHITE, MUTED, INK = (248, 255, 237), (178, 212, 207), (3, 26, 33)
GOLD, PINK, AQUA = (255, 209, 72), (255, 100, 107), (93, 245, 218)
V = pg.Vector2


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def center(cell):
    return V(BOARD.topleft) + V(cell) * CELL + V(CELL / 2, CELL / 2)


class Snake:
    """Đuôi ở bên trái deque, đầu ở bên phải. Mỗi ô chỉ xuất hiện một lần."""

    def __init__(self):
        self.body = deque([(6, 8), (5, 8), (5, 9), (5, 10),
                           (6, 10), (7, 10), (8, 10), (9, 10)])
        self.occupied = set(self.body)
        self.direction = RIGHT
        self.turns = deque()
        self.old_tail = None

    def turn(self, direction):
        """Giữ thứ tự các lần rẽ. Cho phép sửa lệnh chưa đi, không lùi vào cổ."""
        dx, dy = self.turns[-1] if self.turns else self.direction
        if direction == (dx, dy):
            return True
        if direction == (-dx, -dy):
            if not self.turns:
                return False
            # Ví dụ đang sang phải, bấm W rồi S trước nhịp tiếp theo.
            # Cả hai hướng đều vuông góc với hướng trước đó.
            self.turns[-1] = direction
            return True
        self.turns.append(direction)
        return True

    def step(self, apple, bonus, wrap=False):
        """Trả về điểm vừa ăn, hoặc -1 khi va chạm. Mỗi nhịp tốn O(1) trung bình."""
        if self.turns:
            self.direction = self.turns.popleft()
        x, y = self.body[-1]
        dx, dy = self.direction
        head = (x + dx, y + dy)
        if wrap:
            head = (head[0] % N, head[1] % N)
        points = 10 if head == apple else 50 if head == bonus else 0

        # Ô đuôi vừa rời đi là ô hợp lệ nếu rắn không dài thêm.
        self.old_tail = None
        if not points:
            self.old_tail = self.body.popleft()
            self.occupied.remove(self.old_tail)
        if not (0 <= head[0] < N and 0 <= head[1] < N) or head in self.occupied:
            # Khôi phục để hiệu ứng vỡ có đủ các đốt của nhịp cuối.
            if self.old_tail is not None:
                self.body.appendleft(self.old_tail)
                self.occupied.add(self.old_tail)
                self.old_tail = None
            return -1
        self.body.append(head)
        self.occupied.add(head)
        return points

    def positions(self, alpha):
        # Chỉ nội suy khi vẽ. Khi ăn, đuôi đứng yên và đốt mới mọc từ đuôi.
        prev = self.old_tail if self.old_tail is not None else self.body[0]
        for cell in self.body:
            # Đi xuyên tường theo đường ngắn, không nội suy ngang cả bàn.
            delta = V(cell) - prev
            if abs(delta.x) > 1 or abs(delta.y) > 1:
                delta /= 1 - N
            yield center(cell) - delta * CELL * (1 - alpha)
            prev = cell


@dataclass
class Spark:
    pos: V
    velocity: V
    color: tuple
    life: float
    radius: float


class Game:
    def __init__(self, best_file=BEST_FILE):
        self.paths = (best_file, best_file.with_name(best_file.stem + "_60s.txt"))
        self.bests = [self.read_best(path) for path in self.paths]
        self.timed = False
        self.muted = False
        self.sounds = []
        self.reset()
        self.state = START

    @staticmethod
    def read_best(path):
        try:
            return max(0, int(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return 0

    @property
    def best(self):
        return self.bests[self.timed]

    def reset(self):
        self.snake = Snake()
        self.blocked_until = 0.0
        self.score = 0
        self.combo = self.max_combo = self.eaten = 0
        self.combo_left = 0.0
        self.remaining = ROUND_TIME
        self.reason = ""
        self.record = False
        self.state = PLAY
        self.apple, self.bonus = (14, 10), None
        self.bonus_left = 0.0
        self.next_bonus = random.uniform(9, 14)
        self.time = self.crash_time = 0.0
        self.progress = 1.0
        self.sparks, self.labels = [], []

    @property
    def level(self):
        return 1 + self.eaten // 5

    @property
    def speed(self):
        return min(15, (7 if self.timed else 5.5) + 0.7 * (self.level - 1))

    def empty(self, avoid):
        # Chỉ duyệt bàn khi sinh mồi. Không lặp ngẫu nhiên vô hạn lúc gần kín.
        free = [(x, y) for y in range(N) for x in range(N)
                if (x, y) not in self.snake.occupied and (x, y) != avoid]
        return random.choice(free) if free else None

    def burst(self, pos, color, count):
        for _ in range(count):
            angle = random.random() * tau
            velocity = V(cos(angle), sin(angle)) * random.uniform(50, 230)
            self.sparks.append(Spark(V(pos), velocity, random.choice([color, color, WHITE]),
                                     random.uniform(0.28, 0.8), random.uniform(2, 5)))

    def move(self):
        points = self.snake.step(self.apple, self.bonus, self.timed)
        if points < 0:
            self.state = CRASH
            self.sounds.append("crash")
            next_cell = V(self.snake.body[-1]) + self.snake.direction
            wall = not self.timed and not all(0 <= v < N for v in next_cell)
            self.reason = "Chạm tường" if wall else "Cắn vào thân"
            n = len(self.snake.body)
            for i, cell in enumerate(self.snake.body):
                self.burst(center(cell), mix(JADE, LIME, i / (n - 1)), max(2, min(12, 400 // n)))
            return
        if not points:
            return
        self.combo = min(5, self.combo + 1)
        self.combo_left = COMBO_TIME
        self.max_combo = max(self.max_combo, self.combo)
        self.eaten += 1
        self.score += points * self.combo
        self.sounds.append("gold" if points == 50 else self.combo)
        if self.score > self.best:
            self.record = True
            self.bests[self.timed] = self.score
            try:
                self.paths[self.timed].write_text(str(self.best), encoding="utf-8")
            except OSError:
                print("Không ghi được tệp kỷ lục. Điểm vẫn được giữ trong phiên này.")
        pos = center(self.snake.body[-1])
        color = GOLD if points == 50 else LIME
        self.burst(pos, GOLD if points == 50 else PINK, 30)
        self.labels.append((pos, f"+{points * self.combo}", color, self.time))
        if points == 50:
            self.bonus = None
            self.bonus_left = 0
        else:
            self.apple = self.empty(self.bonus)
            if self.apple is None and self.bonus is not None:
                self.apple, self.bonus = self.bonus, None
        if len(self.snake.body) == N * N:
            self.state = WIN
            self.progress = 1
            self.sounds.append("finish")

    def key(self, key):
        confirm = key in (pg.K_RETURN, pg.K_SPACE, pg.K_KP_ENTER)
        if key == pg.K_m:
            self.muted = not self.muted
        elif self.state == HELP:
            if confirm or key in (pg.K_ESCAPE, pg.K_h):
                self.state = START
        elif self.state == START and key == pg.K_h:
            self.state = HELP
        elif self.state == START and key in (pg.K_LEFT, pg.K_a, pg.K_RIGHT, pg.K_d, pg.K_TAB):
            self.timed = not self.timed if key == pg.K_TAB else key in (pg.K_RIGHT, pg.K_d)
        elif key == pg.K_ESCAPE:
            if self.state == PLAY:
                self.state = PAUSE
            elif self.state != START:
                self.state = START
        elif key == pg.K_r or (confirm and self.state in (START, OVER, WIN)):
            self.reset()
            self.sounds.append("start")
        elif (key == pg.K_p or confirm) and self.state in (PLAY, PAUSE):
            self.state = PAUSE if self.state == PLAY else PLAY
        elif self.state == PLAY and key in DIR:
            self.blocked_until = 0.0 if self.snake.turn(DIR[key]) else self.time + 0.85
            return
        else:
            return
        if self.state == PAUSE:
            self.snake.turns.clear()
        if not self.sounds:
            self.sounds.append("tap")

    def update(self, dt):
        if self.state not in (PLAY, CRASH):
            return
        self.time += dt
        for spark in self.sparks:
            spark.life -= dt
            spark.pos += spark.velocity * dt
            spark.velocity *= 0.12 ** dt
            spark.velocity.y += 95 * dt
        self.sparks = [s for s in self.sparks if s.life > 0]
        self.labels = [item for item in self.labels if self.time - item[3] < 0.8]
        if self.state == CRASH:
            self.crash_time += dt
            if self.crash_time >= 0.82:
                self.state = OVER
            return
        if self.timed:
            self.remaining = max(0, self.remaining - dt)
            if self.remaining < 1e-9:
                self.remaining = 0
                self.state, self.reason = OVER, "Hết giờ"
                self.sounds.append("finish")
                return
        self.combo_left = max(0, self.combo_left - dt)
        if self.combo_left < 1e-9:
            self.combo = 0
        if self.bonus is not None:
            self.bonus_left -= dt
            if self.bonus_left <= 1e-9:
                self.bonus = None
        self.next_bonus -= dt
        if self.next_bonus <= 0:
            self.bonus = self.empty(self.apple)
            self.bonus_left = BONUS_TIME
            self.next_bonus = random.uniform(13, 20)
        # Tách nhịp logic khỏi tốc độ vẽ, giữ lại phần thời gian dư.
        self.progress += dt * self.speed
        while self.progress >= 1 and self.state == PLAY:
            self.progress -= 1
            self.move()


# Các hình được dựng bằng Pygame. Lưu lại những hình dùng nhiều lần để giảm tải.
@lru_cache(maxsize=60)
def font(size, heavy=False):
    names = "segoeuiblack,arialblack,dejavusans" if heavy else "segoeui,arial,dejavusans"
    return pg.font.Font(pg.font.match_font(names, bold=True), size)


def stamp(surface, picture, pos, blend=0):
    rect = picture.get_rect(center=(round(pos[0]), round(pos[1])))
    surface.blit(picture, rect, special_flags=blend)


def text(surface, label, size, color, pos, heavy=False):
    stamp(surface, font(size, heavy).render(label, True, color), pos)


@lru_cache(maxsize=128)
def halo(radius, color):
    img = pg.Surface((2 * radius, 2 * radius))
    for r in range(radius, 0, -1):
        power = (1 - r / radius) ** 2
        pg.draw.circle(img, mix((0, 0, 0), color, power), (radius, radius), r)
    return img


def glow(surface, pos, radius, color):
    stamp(surface, halo(radius, color), pos, pg.BLEND_RGB_ADD)


def star(surface, x, y, r, color):
    points = [(x + cos(i * pi / 4) * (r if i % 2 == 0 else r * 0.26),
               y + sin(i * pi / 4) * (r if i % 2 == 0 else r * 0.26)) for i in range(8)]
    pg.draw.polygon(surface, color, points)


@lru_cache(maxsize=48)
def fruit(size, golden):
    # Vẽ táo ở độ phân giải lớn rồi thu nhỏ để làm mịn viền.
    img = pg.Surface((128, 128), pg.SRCALPHA)
    base, bright = ((218, 113, 6), (255, 232, 70)) if golden else ((185, 11, 68), (255, 67, 88))
    pg.draw.line(img, (255, 196, 135), (64, 50), (55, 19), 7)
    pg.draw.ellipse(img, (36, 247, 161), (65, 10, 35, 19))
    pg.draw.line(img, (20, 147, 117), (63, 31), (90, 17), 3)
    for i in range(20):
        c = mix(base, bright, i / 19)
        for x in (46, 82):
            pg.draw.ellipse(img, c, (x - 34 + i // 2, 35 + i // 4, 68 - i, 83 - i))
        pg.draw.circle(img, c, (64, 76 - i // 2), 37 - i // 3)
    pg.draw.ellipse(img, (255, 247, 215), (27, 49, 12, 20))
    pg.draw.circle(img, WHITE, (44, 45), 4)
    if golden:
        star(img, 85, 76, 22, WHITE)
    return pg.transform.smoothscale(img, (size, size))


def draw_apple(surface, pos, t, size=30, golden=False):
    pulse = sin(t * 4.5)
    tint = (165, 92, 0) if golden else (153, 10, 43)
    glow(surface, pos, int(size * 1.65), tint)
    stamp(surface, fruit(round(size * (1 + 0.055 * pulse)), golden), pos)


@lru_cache(maxsize=2)
def face_sprite(size):
    return picture("snake_head.png", (size, size))


@lru_cache(maxsize=6)
def snake_head(direction=DOWN, size=58):
    # Mặt luôn hướng ra màn hình, nghiêng nhẹ về bên đang bơi.
    face = face_sprite(size)
    return pg.transform.rotozoom(face, direction[0] * 14, 1) if direction[0] else face


@lru_cache(maxsize=24)
def scale_ring(radius):
    """Vẽ đốt có vân vảy ở độ phân giải cao, dùng lại suốt ván."""
    size = 160
    tile = pg.Surface((size, size), pg.SRCALPHA)
    pg.draw.circle(tile, (4, 21, 26), (80, 80), 80)
    pg.draw.circle(tile, (113, 196, 33), (80, 80), 75)
    pg.draw.circle(tile, (17, 68, 19), (80, 81), 72)
    colors = [(14, 69, 39), (62, 131, 8), (148, 210, 0), (218, 251, 35)]
    for i in range(60):
        f = i / 60
        k = i // 20
        c = mix(colors[k], colors[k+1], i % 20 / 20)
        pg.draw.circle(tile, c, (round(80-21*f), round(81-33*f)), round(72-56*f))
    # Các vảy xếp lệch nhau, nổi lên ở mặt đón sáng.
    pattern = pg.Surface(tile.get_size(), pg.SRCALPHA)
    for j in range(8):
        for i in range(7):
            x, y = 12 + 23*i + (j % 2)*11, 17 + j*17
            if (x-80)**2 + (y-80)**2 < 61**2:
                pg.draw.polygon(pattern, (12, 68, 12, 78),
                                [(x-12,y), (x,y+8), (x+11,y), (x,y+13)])
                pg.draw.ellipse(pattern, (252, 255, 138, 55), (x-8,y-5,16,10))
    tile.blit(pattern, (0, 0))
    pg.draw.arc(tile, (232, 255, 136), (9, 9, 140, 140), 1.9, 2.87, 4)
    pg.draw.ellipse(tile, (248, 255, 192), (31, 34, 13, 9))
    pg.draw.arc(tile, (66, 154, 124), (10, 11, 141, 141), 4.4, 5.45, 4)
    return pg.transform.smoothscale(tile, (2*radius, 2*radius))


def gradient(surface, top, bottom):
    for y in range(surface.get_height()):
        c = mix(top, bottom, y / (surface.get_height() - 1))
        pg.draw.line(surface, c, (0, y), (surface.get_width(), y))


def trophy(surface, x, y, color):
    for dx in (-14, 2):
        pg.draw.ellipse(surface, color, (x + dx, y - 8, 12, 13), 2)
    pg.draw.rect(surface, color, (x - 9, y - 10, 18, 16), border_bottom_left_radius=8,
                 border_bottom_right_radius=8)
    pg.draw.rect(surface, color, (x - 2, y + 3, 4, 8))
    pg.draw.rect(surface, color, (x - 8, y + 10, 16, 3), border_radius=1)
    star(surface, x, y - 3, 5, (255, 250, 204))


def spine(snake, progress):
    # Trải đường đi qua biên thành đường liên tục trước khi bo tròn các góc.
    points = []
    for p in snake.positions(progress):
        if points:
            p.x += round((points[-1].x - p.x) / SIZE) * SIZE
            p.y += round((points[-1].y - p.y) / SIZE) * SIZE
        points.append(p)
    # Bo góc rộng khi đường thoáng, thu hẹp chỗ rắn gập sát vào mình.
    smooth = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        bend = max(0, min(0.43, a.distance_to(c)/CELL - 1))
        smooth.append(b.lerp((a+c)/2, bend))
    smooth.append(points[-1])
    # Nối các trung điểm bằng đường cong Bézier.
    start = smooth[0]
    for i, middle in enumerate(smooth):
        end = middle.lerp(smooth[i+1], 0.5) if i+1 < len(smooth) else middle
        steps = 2 if i == 0 or i == len(smooth)-1 else 3
        for j in range(steps):
            t = j / steps
            yield start.lerp(middle, t).lerp(middle.lerp(end, t), t)
        start = end
    yield points[-1]


def copies_at_edge(p, wrap, padding):
    if not wrap:
        yield p
        return
    x = (p.x - BOARD.left) % SIZE + BOARD.left
    y = (p.y - BOARD.top) % SIZE + BOARD.top
    dx = SIZE if x < BOARD.left + padding else -SIZE if x > BOARD.right - padding else 0
    dy = SIZE if y < BOARD.top + padding else -SIZE if y > BOARD.bottom - padding else 0
    for xx in (x, x + dx) if dx else (x,):
        for yy in (y, y + dy) if dy else (y,):
            yield V(xx, yy)


def draw_snake(surface, game):
    path = list(spine(game.snake, game.progress))
    rings = []
    for i, p in enumerate(path[:-1]):
        radius = min(15, 6 + i)
        for pos in copies_at_edge(p, game.timed, 37):
            if i % 2 == 0:
                glow(surface, pos, 37, (6, 32, 39))
            rings.append((pos, radius))
    for pos, radius in rings:
        pg.draw.circle(surface, (3, 13, 33), pos + (0, 4), radius + 1)
    for pos, r in rings:
        stamp(surface, scale_ring(r), pos)
    d = V(game.snake.direction)
    face = snake_head(game.snake.direction)
    if not game.timed:
        surface.set_clip(BOARD.inflate(24, 24))
    for p in copies_at_edge(path[-1], game.timed, 43):
        glow(surface, p, 48, (21, 57, 23))
        pg.draw.circle(surface, (2, 13, 32), p + (0, 3), 27)
        stamp(surface, face, p)
        # Mũi tên nằm phía trước đầu rắn, kể cả khi qua biên.
        tip = p + d * (38 + 1.5*sin(7*game.time))
        side = d.rotate(90) * 7
        arrow = [tip - d*8 - side, tip, tip - d*8 + side]
        pg.draw.lines(surface, INK, False, arrow, 6)
        pg.draw.lines(surface, LIME, False, arrow, 3)
    surface.set_clip(BOARD)


class Audio:
    """Tổng hợp tiếng chuông ngắn khi khởi động. Vẫn chơi được nếu máy thiếu loa."""

    def __init__(self):
        self.bank = {}
        try:
            pg.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
        except pg.error:
            return
        notes = {"tap": (720,), "start": (523, 659, 784), "gold": (988, 1319, 1568),
                 "crash": (330, 247, 165, 110), "finish": (523, 659, 784, 1047)}
        notes.update(enumerate([(523,), (659,), (784,), (988,), (1175, 1568)], 1))
        rate, _, channels = pg.mixer.get_init()
        for key, chord in notes.items():
            samples = array("h")
            duration = 0.055 if key == "tap" else 0.1
            length = int(rate * duration)
            for hz in chord:
                for i in range(length):
                    a = tau * hz * i / rate
                    envelope = min(1, i / 140) * (1 - i / length) ** 2
                    value = int(7800 * envelope * (sin(a) + 0.18 * sin(a * 2)))
                    for _ in range(channels):
                        samples.append(value)
            self.bank[key] = pg.mixer.Sound(buffer=samples)

    def play(self, game):
        if self.bank:
            if game.muted and game.sounds:
                pg.mixer.stop()
            elif not game.muted:
                for key in game.sounds:
                    self.bank[key].play()
        game.sounds.clear()


# Các vùng bấm dùng chung cho cả vẽ giao diện và xử lý chuột.
CLASSIC = pg.Rect(74, 388, 177, 50)
TIMED = CLASSIC.move(181, 0)
BEGIN = pg.Rect(70, 501, 366, 74)
SOUND = pg.Rect(997, 28, 52, 52)
GUIDE = SOUND.move(-66, 0)
CLOSE = pg.Rect(380, 528, 320, 66)
PAUSE_BTN = pg.Rect(979, 48, 48, 48)
AUDIO_BTN = PAUSE_BTN.move(-60, 0)
PAD = [(pg.Rect(796, 518, 38, 38), pg.K_w),
       (pg.Rect(751, 561, 38, 38), pg.K_a),
       (pg.Rect(796, 561, 38, 38), pg.K_s),
       (pg.Rect(841, 561, 38, 38), pg.K_d)]
CONTINUE = pg.Rect(188, 391, 344, 66)
HOME = pg.Rect(222, 479, 276, 46)
PANEL = (6, 44, 51)
LINE = (56, 113, 112)


def buttons(state):
    if state == START:
        return [(CLASSIC, pg.K_LEFT), (TIMED, pg.K_RIGHT), (BEGIN, pg.K_RETURN),
                (SOUND, pg.K_m), (GUIDE, pg.K_h)]
    if state == HELP:
        return [(CLOSE, pg.K_h)]
    items = [(AUDIO_BTN, pg.K_m)]
    if state == PLAY:
        items.extend(PAD)
    if state in (PLAY, PAUSE):
        items.append((PAUSE_BTN, pg.K_p))
    elif state in (OVER, WIN):
        items.append((PAUSE_BTN, pg.K_RETURN))
    if state in (PAUSE, OVER, WIN):
        items.extend([(CONTINUE, pg.K_RETURN), (HOME, pg.K_ESCAPE)])
    return items


def hit(state, pos):
    if pos is not None:
        for area, key in buttons(state):
            if area.collidepoint(pos):
                return key
    return None


def panel(s, area, fill=PANEL, edge=LINE, r=20):
    pg.draw.rect(s, INK, area.move(0, 4), border_radius=r)
    pg.draw.rect(s, fill, area, border_radius=r)
    pg.draw.rect(s, edge, area, 2, border_radius=r)


def keycap(s, x, y, key, width):
    box = pg.Rect(0, 0, width, 28)
    box.center = x, y
    pg.draw.rect(s, (14, 54, 63), box, border_radius=7)
    pg.draw.rect(s, (99, 154, 152), box, 1, border_radius=7)
    text(s, key, 14, WHITE, box.center, True)


@lru_cache(maxsize=8)
def button_face(size, hover):
    w, h = size
    img = pg.Surface((w, h + 6), pg.SRCALPHA)
    box = pg.Rect(0, 0, w, h)
    pg.draw.rect(img, (21, 91, 44), box.move(0, 6), border_radius=24)
    pg.draw.rect(img, (74, 161, 34), box.move(0, 4), border_radius=24)
    pg.draw.rect(img, WHITE, box, border_radius=24)
    face = pg.Surface((w, h))
    gradient(face, (242, 255, 140) if hover else (219, 255, 97),
             LIME if hover else (136, 230, 45))
    img.blit(face, (0, 0), special_flags=pg.BLEND_RGB_MULT)
    pg.draw.rect(img, (233, 255, 148), box, 2, border_radius=24)
    pg.draw.line(img, WHITE, (25, 2), (w - 26, 2), 2)
    return img


def action(s, rect, label, key, hover):
    box = rect.move(0, -3 if hover else 0)
    s.blit(button_face(box.size, hover), box)
    x, y = box.left + 32, box.centery
    dark = (14, 64, 36)
    pg.draw.polygon(s, dark, [(x, y - 13), (x + 20, y), (x, y + 13)])
    text(s, label, 27, dark, (box.centerx - 17, y - 2), True)
    badge = pg.Rect(box.right - 84, y - 15, 64, 30)
    pg.draw.rect(s, (81, 157, 44), badge, 2, border_radius=8)
    text(s, key, 14, dark, badge.center, True)


def icon(s, box, glyph, hover):
    x, y = box.center
    r = box.w // 2
    panel(s, box, (20, 85, 80) if hover else PANEL, LIME if hover else LINE, r)
    c = WHITE if not hover else LIME
    if glyph == "?":
        text(s, "?", 30, c, (x, y - 2), True)
    elif glyph == "pause":
        for dx in (-9, 3):
            pg.draw.rect(s, c, (x + dx, y - 10, 6, 20), border_radius=2)
    elif glyph == "play":
        pg.draw.polygon(s, c, [(x - 6, y - 10), (x + 10, y), (x - 6, y + 10)])
    else:
        pg.draw.polygon(s, c, [(x - 13, y - 5), (x - 8, y - 5), (x - 1, y - 11),
                               (x - 1, y + 11), (x - 8, y + 5), (x - 13, y + 5)])
        if glyph == "off":
            for sign in (-1, 1):
                pg.draw.line(s, PINK, (x + 4, y + sign * 5), (x + 13, y - sign * 5), 3)
        else:
            for r in (8, 14):
                pg.draw.arc(s, c, (x-r, y-r, 2*r, 2*r), -0.8, 0.8, 3)


def mode_icon(s, x, y, timed, c):
    if timed:
        pg.draw.circle(s, c, (x, y+1), 10, 2)
        pg.draw.line(s, c, (x-3, y-12), (x+3, y-12), 3)
        pg.draw.lines(s, c, False, [(x, y-5), (x, y+1), (x+4, y+3)], 2)
    else:
        # Tay cầm.
        pg.draw.rect(s, c, (x-13, y-9, 27, 18), 2, border_radius=8)
        pg.draw.line(s, c, (x-9, y), (x-3, y), 2)
        pg.draw.line(s, c, (x-6, y-3), (x-6, y+3), 2)
        for dx, dy in ((5, 2), (9, -2)):
            pg.draw.circle(s, c, (x+dx, y+dy), 2)


def meter(s, x, y, width, fraction, color):
    pg.draw.rect(s, (24, 81, 83), (x, y, width, 9), border_radius=5)
    if fraction > 0:
        pg.draw.rect(s, color, (x, y, max(3, round(width * fraction)), 9), border_radius=5)


def picture(name, size):
    img = pg.image.load(str(ASSETS / name))
    return pg.transform.smoothscale(img, size)


def arena():
    """Nền lục giác có ánh sáng xanh, dựng một lần lúc mở game."""
    grid = pg.Surface((SIZE, SIZE))
    gradient(grid, (9, 19, 52), (12, 42, 84))
    glow(grid, (500, 107), 410, (18, 12, 38))
    glow(grid, (185, 405), 410, (0, 25, 41))
    mesh = pg.Surface((SIZE*3, SIZE*3))
    for i in range(-1, N + 1):
        x = (i * CELL + CELL//2)*3
        for j in range(-1, N + 1):
            y = (j*CELL + (i % 2)*CELL//2)*3
            # Ba cạnh còn lại do ô bên cạnh vẽ.
            edge = [(x-CELL, y-CELL*1.5), (x+CELL, y-CELL*1.5),
                    (x+2*CELL, y), (x+CELL, y+CELL*1.5)]
            for width, color in ((16, (1, 9, 22)), (8, (0, 20, 46)), (4, (29, 132, 191))):
                pg.draw.lines(mesh, color, False, edge, width)
    mesh = pg.transform.smoothscale(mesh, grid.get_size())
    light = pg.Surface(grid.get_size())
    gradient(light, (65, 62, 68), (144, 138, 152))
    glow(light, (SIZE//2, SIZE//2), 340, (65, 64, 78))
    mesh.blit(light, (0, 0), special_flags=pg.BLEND_RGB_MULT)
    grid.blit(mesh, (0, 0), special_flags=pg.BLEND_RGB_ADD)
    return grid


class Renderer:
    def __init__(self):
        self.canvas = pg.Surface((W, H))
        self.cover = picture("forest.png", (W, H))
        self.title = picture("title.png", (425, 258))
        # Nạp trước để lượt điều khiển đầu tiên không chờ đọc ảnh trên ổ đĩa.
        face_sprite(58)
        self.field = self.make_field()
        self.shade = pg.Surface(BOARD.size, pg.SRCALPHA)
        self.shade.fill((1, 16, 24, 169))
        self.dimmer = pg.Surface((W, H), pg.SRCALPHA)
        self.dimmer.fill((1, 16, 24, 184))
        rng = random.Random(117)
        self.flies = [(rng.randrange(450, W), rng.randrange(80, H), rng.random()*tau)
                      for _ in range(24)]
        self.glints = [(center((x, rng.randrange(N))) - (CELL/3, (x % 2)*CELL/2),
                        rng.random()*tau) for x in range(N)]

    def intro(self, game, t, hover):
        s = self.canvas
        s.blit(self.cover, (0, 0))
        for x, y, a in self.flies:
            p = V(x + 20*sin(a + t*0.45), y + 17*cos(t*0.63 + 2*a))
            power = sin(t*1.6 + a*4)
            if power > 0:
                glow(s, p, 16, mix((0, 0, 0), (140, 99, 7), power))
                pg.draw.circle(s, (255, 247, 122), p, 1 + round(power))
        stamp(s, self.title, (253, 181 + 3*sin(1.8*t)))
        for x, y, delay in ((78, 117, 0), (431, 244, 2), (612, 341, 4)):
            star(s, x, y, 4 + 4*sin(3*t + delay), WHITE)
        icon(s, SOUND, "off" if game.muted else "on", hover == pg.K_m)
        icon(s, GUIDE, "?", hover == pg.K_h)
        trophy(s, 177, 346, GOLD)
        text(s, "Kỷ lục", 20, WHITE, (228, 345))
        text(s, f"{game.best:04d}", 23, GOLD, (305, 345), True)
        panel(s, CLASSIC.union(TIMED).inflate(10, 10), INK, LINE, 19)
        for box, key, label, timed in ((CLASSIC, pg.K_LEFT, "Cổ điển", False),
                                        (TIMED, pg.K_RIGHT, "60 giây", True)):
            active = timed == game.timed
            c = INK if active else WHITE
            if active or hover == key:
                pg.draw.rect(s, AQUA if active else PANEL, box, border_radius=14)
            mode_icon(s, box.left + 38, box.centery, timed, c)
            text(s, label, 21, c, (box.centerx + 17, box.centery-2), True)
        hint = "Xuyên tường, đua điểm trong 60 giây" if game.timed else "Tránh tường và đừng cắn vào thân!"
        text(s, hint, 18, MUTED, (253, 466))
        action(s, BEGIN, "CHƠI NGAY", "ENTER", hover == pg.K_RETURN)
        keycap(s, 151, 646, "WASD", 66)
        text(s, "hoặc phím mũi tên", 18, WHITE, (281, 645))
        if game.state == HELP:
            self.guide(hover)

    def guide(self, hover):
        s = self.canvas
        s.blit(self.dimmer, (0, 0))
        panel(s, pg.Rect(254, 72, 572, 574), PANEL, (76, 170, 144), 32)
        text(s, "CÁCH CHƠI", 36, LIME, (540, 130), True)
        text(s, "WASD hoặc phím mũi tên để rẽ từng góc 90°.", 19, WHITE, (540, 189))
        text(s, "Ăn táo để dài thêm. Cứ 5 quả, rắn sẽ tăng tốc.", 19, WHITE, (540, 222))
        for x, golden, label in ((404, False, "+10 điểm"), (616, True, "+50 điểm")):
            stamp(s, fruit(47, golden), (x-39, 283))
            text(s, label, 22, GOLD if golden else WHITE, (x+43, 282), True)
        for i, line in enumerate(("Táo vàng biến mất sau 5 giây.",
                                  "Ăn tiếp trong 4 giây để nhân điểm, tối đa ×5.",
                                  "Chỉ chế độ 60 giây cho phép xuyên tường.",
                                  "Cắn vào thân sẽ kết thúc ván chơi.")):
            text(s, line, 19, MUTED, (540, 339 + i*32))
        for x, k, label in ((339, "P", "Tạm dừng"), (503, "R", "Chơi lại"), (645, "M", "Âm thanh")):
            keycap(s, x, 481, k, 29)
            text(s, label, 16, WHITE, (x+66, 480))
        action(s, CLOSE, "ĐÃ HIỂU", "ENTER", hover == pg.K_h)

    def make_field(self):
        bg = pg.Surface((W, H))
        bg.blit(picture("lake.png", (W, H)), (0, 0))
        bg.fill((142, 170, 229), special_flags=pg.BLEND_RGB_MULT)
        panel(bg, BOARD.inflate(24, 24), (12, 31, 70), (39, 131, 178), 19)
        pg.draw.rect(bg, (51, 191, 250), BOARD.inflate(6, 6), 2, border_radius=6)
        bg.blit(arena(), BOARD)
        panel(bg, pg.Rect(722, 28, 326, 664), (8, 25, 54), (43, 120, 167), 29)
        for y in (113, 297, 495):
            pg.draw.line(bg, (28, 63, 99), (746, y), (1023, y), 2)
        glow(bg, (811, 190), 100, (7, 43, 39))
        stamp(bg, snake_head(size=106), (811, 189))
        text(bg, "ĐIỂM", 17, MUTED, (945, 151), True)
        trophy(bg, 792, 260, GOLD)
        text(bg, "Kỷ lục", 19, WHITE, (850, 259))
        return bg

    def dashboard(self, game, hover):
        s = self.canvas
        mode_icon(s, 765, 72, game.timed, AQUA)
        text(s, "60 giây" if game.timed else "Cổ điển", 23, WHITE, (843, 70), True)
        icon(s, AUDIO_BTN, "off" if game.muted else "on", hover == pg.K_m)
        if game.state != CRASH:
            icon(s, PAUSE_BTN, "pause" if game.state == PLAY else "play", hover == pg.K_p)
        size = 54 if game.score < 10000 else 43
        if game.labels:
            size += max(0, round(9 - (game.time - game.labels[-1][3]) * 43))
        text(s, f"{game.score:04d}", size, LIME, (945, 196), True)
        text(s, f"{game.best:04d}", 23, GOLD, (958, 258), True)
        if game.timed:
            c = PINK if game.remaining <= 10 else AQUA
            text(s, "Còn lại", 20, WHITE, (783, 334))
            seconds = ceil(game.remaining)
            text(s, f"{seconds//60}:{seconds%60:02d}", 26, c, (988, 332), True)
            meter(s, 750, 366, 270, game.remaining/ROUND_TIME, c)
            pg.draw.rect(s, AQUA, BOARD.inflate(6, 6), 2, border_radius=6)
        else:
            text(s, f"Cấp {game.level}", 21, WHITE, (784, 334), True)
            text(s, f"{game.eaten % 5} / 5", 20, AQUA, (968, 334))
            stamp(s, fruit(25, False), (1011, 334))
            for i in range(5):
                meter(s, 750 + i*55, 366, 50, int(i < game.eaten % 5), AQUA)
        text(s, "Combo", 21, WHITE, (788, 420), True)
        c = GOLD if game.combo >= 5 else LIME if game.combo else MUTED
        text(s, f"×{max(1, game.combo)}", 28, c, (998, 418), True)
        meter(s, 750, 452, 270, game.combo_left/COMBO_TIME, c)
        turns = game.snake.turns
        for box, key in PAD:
            on = DIR[key] == game.snake.direction
            queued = turns and DIR[key] == turns[-1]
            fill = AQUA if queued else LIME if on else (17, 44, 77)
            edge = WHITE if on or queued or key == hover else (53, 99, 143)
            panel(s, box, fill, edge, 10)
            text(s, chr(key).upper(), 19, INK if on or queued else WHITE,
                 (box.centerx, box.centery-1), True)
        if game.time < game.blocked_until:
            text(s, "Muốn quay đầu?", 16, PINK, (954, 540))
            text(s, "Rẽ 90° hai lần", 17, WHITE, (954, 575))
        elif game.bonus is not None:
            draw_apple(s, V(953, 538), game.time, 42, True)
            text(s, f"Còn {game.bonus_left:.1f} giây", 18, GOLD, (953, 580))
        else:
            for y, golden, value in ((537, False, "+10"), (580, True, "+50")):
                stamp(s, fruit(37, golden), (924, y))
                text(s, value, 21, GOLD if golden else WHITE, (980, y-1), True)
        if game.state in (PLAY, PAUSE):
            keycap(s, 764, 644, "P", 30)
            text(s, "Tạm dừng" if game.state == PLAY else "Tiếp tục", 16, MUTED, (831, 643))
        else:
            keycap(s, 773, 644, "ESC", 48)
            text(s, "Menu", 16, MUTED, (837, 643))
        keycap(s, 916, 644, "R", 30)
        text(s, "Chơi lại", 16, MUTED, (974, 643))

    def overlay(self, game, hover):
        s = self.canvas
        s.blit(self.shade, BOARD)
        paused = game.state == PAUSE
        panel(s, pg.Rect(130, 155, 460, 402), PANEL, (82, 172, 135), 30)
        title = {PAUSE: "TẠM DỪNG", OVER: "KẾT THÚC", WIN: "CHIẾN THẮNG"}[game.state]
        if paused:
            info = "60 giây  •  Xuyên tường" if game.timed else "Chế độ cổ điển"
        elif game.record:
            info = "KỶ LỤC MỚI" + ("  •  " + game.reason if game.reason else "")
        else:
            info = game.reason or "Bạn đã lấp đầy bàn chơi!"
        text(s, info, 19, GOLD if game.record and not paused else AQUA, (360, 200), True)
        text(s, title, 44, WHITE, (360, 247), True)
        for x, label, value, color in ((235, "ĐIỂM", game.score, LIME),
                                       (360, "SỐ TÁO", game.eaten, WHITE),
                                       (485, "COMBO MAX", f"×{game.max_combo}", GOLD)):
            text(s, label, 15, MUTED, (x, 309), True)
            text(s, str(value), 28, color, (x, 344), True)
        action(s, CONTINUE, "TIẾP TỤC" if paused else "CHƠI LẠI", "ENTER", hover == pg.K_RETURN)
        text(s, "Về menu   [Esc]", 19, WHITE if hover == pg.K_ESCAPE else MUTED, HOME.center)

    def draw(self, game, t, mouse_pos=None):
        s = self.canvas
        hover = hit(game.state, mouse_pos)
        if game.state in (START, HELP):
            self.intro(game, t, hover)
            return s
        s.blit(self.field, (0, 0))
        self.dashboard(game, hover)
        s.set_clip(BOARD)
        for pos, phase in self.glints:
            power = sin(game.time * 1.5 + phase)
            if power > 0.88:
                glow(s, pos, 19, (2, 35, 51))
                star(s, pos.x, pos.y, (power - 0.88)*55, (152, 233, 255))
        if game.apple is not None:
            draw_apple(s, center(game.apple), game.time, 34)
        if game.bonus is not None:
            p = center(game.bonus)
            draw_apple(s, p, game.time, 32, True)
            ring = pg.Rect(0, 0, 36, 36)
            ring.center = p
            pg.draw.arc(s, GOLD, ring, pi / 2, pi / 2 + tau * game.bonus_left / BONUS_TIME, 2)
        if game.state != CRASH and not (game.state == OVER and game.crash_time):
            draw_snake(s, game)
        for dot in game.sparks:
            r = max(1, round(dot.radius * min(1, dot.life * 3)))
            glow(s, dot.pos, 4*r, (28, 48, 35))
            pg.draw.circle(s, dot.color, dot.pos, r)
        for pos, label, color, start in game.labels:
            age = game.time - start
            x = max(BOARD.left + 36, min(BOARD.right - 36, pos.x))
            y = max(BOARD.top + 17, pos.y - 21 - 70 * age)
            img = font(24, True).render(label, True, color)
            img.set_alpha(min(255, int((0.8 - age) * 650)))
            stamp(s, img, (x, y))
        s.set_clip(None)
        if game.state in (PAUSE, OVER, WIN):
            self.overlay(game, hover)
        if game.state == CRASH:
            shake = max(0, round(8 * (1 - game.crash_time / 0.35)))
            if shake:
                frame = pg.Surface((W, H))
                frame.fill(INK)
                frame.blit(s, (random.randint(-shake, shake), random.randint(-shake, shake)))
                return frame
        return s


class Keyboard:
    """Đọc phím theo vị trí. Chỉ bổ sung cạnh nhấn bị thiếu, không lặp phím giữ."""

    def __init__(self):
        self.held = set()
        self.seen = set()

    def press(self, game, event):
        key = PHYSICAL_KEYS.get(getattr(event, "scancode", None), event.key)
        self.seen.update((event.key, key))
        if not getattr(event, "repeat", False):
            game.key(key)

    def poll(self, game):
        pressed = pg.key.get_pressed()
        now = {key for key in DIR if pressed[key]}
        if game.state == PLAY and pg.key.get_focused():
            for key in DIR:
                if key in now and key not in self.held and key not in self.seen:
                    game.key(key)
        self.held = now
        self.seen.clear()


def enable_dpi_awareness():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main():
    enable_dpi_awareness()
    pg.display.init()
    pg.font.init()
    font.cache_clear()
    pg.display.set_caption("Rắn săn mồi  •  Rừng đom đóm")
    pg.display.set_icon(fruit(48, False))
    sw, sh = pg.display.get_desktop_sizes()[0]
    ratio = min(1, (sw - 40) / W, (sh - 100) / H)
    window = pg.display.set_mode((round(W * ratio), round(H * ratio)), pg.RESIZABLE)
    pg.key.stop_text_input()
    keyboard = Keyboard()
    game, renderer, audio = Game(), Renderer(), Audio()
    clock = pg.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000, 0.1)
        events = pg.event.get()
        viewport = pg.Rect(0, 0, W, H).fit(window.get_rect())
        scale = max(1, viewport.width) / W
        for event in events:
            if event.type == pg.QUIT:
                running = False
            elif event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE and game.state == START:
                    running = False
                else:
                    keyboard.press(game, event)
            elif event.type == pg.WINDOWFOCUSLOST and game.state == PLAY:
                game.key(pg.K_p)
            elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                key = hit(game.state, (V(event.pos) - viewport.topleft) / scale)
                if key is not None:
                    game.key(key)
        keyboard.poll(game)
        game.update(dt)
        audio.play(game)
        mouse = (V(pg.mouse.get_pos()) - viewport.topleft) / scale if pg.mouse.get_focused() else None
        frame = renderer.draw(game, pg.time.get_ticks() / 1000, mouse)
        if viewport.size != (W, H):
            frame = pg.transform.smoothscale(frame, viewport.size)
        window.fill(INK)
        window.blit(frame, viewport)
        pg.display.flip()
    pg.quit()


if __name__ == "__main__":
    main()


