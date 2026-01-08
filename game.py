# snake_final_with_fruit_png_style.py
import pygame
import sys
import random
import numpy as np
from math import sin, pi

# ---------------------------
# Inisialisasi
# ---------------------------
pygame.init()
try:
    pygame.mixer.init()
except Exception:
    pass

# GRID / UI
CELL = 24                 # ukuran cell (pixel)
GRID_W = 28               # lebar grid (cells)
GRID_H = 24               # tinggi grid (cells)
WIDTH = CELL * GRID_W
HEIGHT = CELL * GRID_H

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Snake Alam - Rainbow Snake + Fruits + Purple Stones")
clock = pygame.time.Clock()

# Fonts
FONT = pygame.font.SysFont("arial", 18)
FONT_BIG = pygame.font.SysFont("arial", 44, bold=True)

# Colors
WHITE = (255,255,255)
BLACK = (0,0,0)
BG_BASE = (70,150,70)
GRASS_MAIN = (45,120,45)
GRASS_DARK = (18,70,18)
WOOD = (150,90,40)
WOOD_DARK = (95,60,30)
STONE_PURPLE = (160,70,200)
STONE_PURPLE_DARK = (120,40,160)

# Fruit colors (used as backup)
FRUIT_COLORS = [(220,40,40),(255,210,40),(255,140,0),(160,40,180)]
FRUIT_SPECIAL_COLOR = (255,200,30)

# Sound generation helper (sine/tones)
SR = 22050
def make_tone(freq, ms=120, wave='sine', vol=0.4):
    n = int(SR * ms / 1000)
    if n <= 0:
        n = 1
    t = np.linspace(0, ms/1000, n, False)
    if wave == 'sine':
        sig = np.sin(2*np.pi*freq*t)
    elif wave == 'square':
        sig = np.sign(np.sin(2*np.pi*freq*t))
    else:
        sig = np.sin(2*np.pi*freq*t)
    # short envelope
    env = np.ones_like(sig)
    a = int(0.01 * SR)
    d = int(0.05 * SR)
    if n > a + d:
        env[:a] = np.linspace(0,1,a)
        env[-d:] = np.linspace(1,0,d)
    data = np.int16(sig * env * vol * 32767)
    stereo = np.column_stack((data,data))
    try:
        return pygame.sndarray.make_sound(stereo)
    except Exception:
        return None

SFX_EAT = make_tone(900, 90, 'sine', 0.5)
SFX_SPECIAL = make_tone(1200, 140, 'square', 0.6)
SFX_GAMEOVER = make_tone(160, 700, 'sine', 0.6)
SFX_MOVE = make_tone(650, 30, 'sine', 0.08)

# Background loop (simple)
def make_bg_loop():
    parts = []
    freqs = [440,523,659,587]
    for f in freqs:
        n = int(SR * 0.16)
        t = np.linspace(0, 0.16, n, False)
        sig = 0.5*np.sin(2*np.pi*f*t) + 0.15*np.sin(2*np.pi*(2*f)*t)
        env = np.exp(-3*t)
        arr = np.int16(sig * env * 32767 * 0.18)
        parts.append(arr)
    song = np.concatenate(parts)
    silent = np.zeros(int(SR*0.06), dtype=np.int16)
    seq = np.concatenate((song, silent, song//2, silent))
    stereo = np.column_stack((seq, seq))
    try:
        return pygame.sndarray.make_sound(stereo)
    except Exception:
        return None

BG_MUSIC = make_bg_loop()
if BG_MUSIC:
    try:
        BG_MUSIC.set_volume(0.2)
        pygame.mixer.Channel(6).play(BG_MUSIC, loops=-1)
    except Exception:
        pass

MUTED = False
def safe_play(snd):
    if MUTED or snd is None: return
    try: snd.play()
    except: pass

def toggle_mute():
    global MUTED
    MUTED = not MUTED
    if MUTED:
        try: pygame.mixer.pause()
        except: pass
    else:
        try: pygame.mixer.unpause()
        except: pass

# ---------------------------
# Utilities: spawn safe pos
# ---------------------------
def inside_grid(p):
    x,y = p
    return 0 <= x < GRID_W and 0 <= y < GRID_H

def safe_spawn(walls, forbidden, start_area):
    while True:
        x = random.randint(2, GRID_W-3)
        y = random.randint(2, GRID_H-3)
        if (x,y) in walls: continue
        if (x,y) in forbidden: continue
        if (x,y) in start_area: continue
        return (x,y)

# ---------------------------
# Animated grass blades (border)
# ---------------------------
grass_blades = []
for i in range(GRID_W):
    grass_blades.append(('top', i, random.random()*2*pi))
for j in range(GRID_H):
    grass_blades.append(('left', j, random.random()*2*pi))

def draw_animated_grass(t):
    # gradient background
    for yy in range(HEIGHT):
        shade = BG_BASE[1] - int(20 * (yy / HEIGHT))
        col = (max(20,BG_BASE[0]-10), max(40,shade), max(20,BG_BASE[2]-10))
        pygame.draw.line(screen, col, (0,yy), (WIDTH,yy))
    amp = 3
    speed = 2.1
    for typ, idx, phase in grass_blades:
        ph = phase + t*speed
        sway = int(amp * sin(ph))
        if typ == 'top':
            x = idx*CELL + CELL//2
            pygame.draw.line(screen, GRASS_MAIN, (x,0), (x+sway, CELL//2+2), 2)
        else:
            y = idx*CELL + CELL//2
            pygame.draw.line(screen, GRASS_MAIN, (0,y), (CELL//2+2, y+sway), 2)
    # draw border rects to cover gaps
    pygame.draw.rect(screen, GRASS_MAIN, (0,0, WIDTH, CELL))
    pygame.draw.rect(screen, GRASS_MAIN, (0, HEIGHT-CELL, WIDTH, CELL))
    pygame.draw.rect(screen, GRASS_MAIN, (0,0, CELL, HEIGHT))
    pygame.draw.rect(screen, GRASS_MAIN, (WIDTH-CELL,0, CELL, HEIGHT))

# ---------------------------
# Obstacles (wood beams and purple stones)
# ---------------------------
def make_obstacles(level):
    walls = set()
    # border
    for x in range(GRID_W):
        walls.add((x,0)); walls.add((x, GRID_H-1))
    for y in range(GRID_H):
        walls.add((0,y)); walls.add((GRID_W-1, y))
    # wooden beams center pattern
    for x in range(6, GRID_W-6, 4):
        walls.add((x, GRID_H//2))
    for y in range(4, GRID_H-4, 6):
        walls.add((GRID_W//2, y))
    if level == "HARD":
        for _ in range(15):
            walls.add((random.randint(2, GRID_W-3), random.randint(2, GRID_H-3)))
    return walls

def draw_obstacles(walls):
    for (x,y) in walls:
        rect = pygame.Rect(x*CELL, y*CELL, CELL, CELL)
        if x==0 or y==0 or x==GRID_W-1 or y==GRID_H-1:
            # border texture
            for _ in range(2):
                gx = rect.x + random.randint(2, CELL-4)
                gy1 = rect.y + random.randint(2, 6)
                gy2 = gy1 + random.randint(4,10)
                pygame.draw.line(screen, GRASS_DARK, (gx, gy1), (gx, gy2), 2)
            pygame.draw.rect(screen, (20,80,20), rect, 1)
        else:
            pygame.draw.rect(screen, WOOD, rect)
            for _ in range(2):
                gx = rect.x + random.randint(3, CELL-4)
                pygame.draw.line(screen, WOOD_DARK, (gx, rect.y+2), (gx, rect.y+CELL-2), 2)
            if random.random() < 0.25:
                pygame.draw.circle(screen, WOOD_DARK, rect.center, CELL//4, 1)
            pygame.draw.rect(screen, BLACK, rect, 1)

# ---------------------------
# Generate 7 purple round stones
# ---------------------------
def generate_purple_stones(walls, start_area, count=7):
    stones = set()
    while len(stones) < count:
        pos = (random.randint(2, GRID_W-3), random.randint(2, GRID_H-3))
        if pos in walls or pos in stones or pos in start_area:
            continue
        stones.add(pos)
    return stones

def draw_stones(stones):
    for (x,y) in stones:
        cx = x*CELL + CELL//2
        cy = y*CELL + CELL//2
        r = CELL//2 - 4
        pygame.draw.circle(screen, STONE_PURPLE, (cx,cy), r)
        pygame.draw.circle(screen, STONE_PURPLE_DARK, (cx,cy), r, 2)

# ---------------------------
# Fruit sprites (drawn programmatically as "PNG-like")
# ---------------------------
def make_fruit_surfaces(cell_px):
    # returns dict of surfaces: 'apple','banana','orange','grapes'
    S = {}
    # apple
    s = pygame.Surface((cell_px,cell_px), pygame.SRCALPHA)
    s.fill((0,0,0,0))
    pygame.draw.circle(s, (200,30,30), (cell_px//2, cell_px//2), int(cell_px*0.38))
    pygame.draw.ellipse(s, (30,120,30), (cell_px//2 + int(cell_px*0.14), cell_px//2 - int(cell_px*0.5), int(cell_px*0.35), int(cell_px*0.25)))
    pygame.draw.circle(s, (255,120,120), (cell_px//2 - int(cell_px*0.14), cell_px//2 - int(cell_px*0.14)), int(cell_px*0.12))
    S['apple'] = s

    # banana (curved)
    s = pygame.Surface((cell_px,cell_px), pygame.SRCALPHA); s.fill((0,0,0,0))
    pygame.draw.ellipse(s, (255,220,60), (int(cell_px*0.08), int(cell_px*0.22), int(cell_px*0.84), int(cell_px*0.5)))
    pygame.draw.ellipse(s, (220,180,40), (int(cell_px*0.12), int(cell_px*0.28), int(cell_px*0.76), int(cell_px*0.42)), 2)
    S['banana'] = s

    # orange
    s = pygame.Surface((cell_px,cell_px), pygame.SRCALPHA); s.fill((0,0,0,0))
    pygame.draw.circle(s, (255,140,0), (cell_px//2, cell_px//2), int(cell_px*0.36))
    for i in range(6):
        ang = i*(2*pi/6)
        x = int(cell_px//2 + (cell_px*0.28)*np.cos(ang))
        y = int(cell_px//2 + (cell_px*0.28)*np.sin(ang))
        pygame.draw.line(s, (255,100,0), (cell_px//2, cell_px//2), (x,y), 2)
    pygame.draw.circle(s, (255,200,120), (cell_px//2 - int(cell_px*0.14), cell_px//2 - int(cell_px*0.14)), int(cell_px*0.12))
    S['orange'] = s

    # grapes
    s = pygame.Surface((cell_px,cell_px), pygame.SRCALPHA); s.fill((0,0,0,0))
    centers = [(cell_px//2, cell_px//2 - int(cell_px*0.12)),
               (cell_px//2 - int(cell_px*0.18), cell_px//2 + int(cell_px*0.02)),
               (cell_px//2 + int(cell_px*0.18), cell_px//2 + int(cell_px*0.02)),
               (cell_px//2 - int(cell_px*0.08), cell_px//2 + int(cell_px*0.22)),
               (cell_px//2 + int(cell_px*0.08), cell_px//2 + int(cell_px*0.22)),
               (cell_px//2, cell_px//2 + int(cell_px*0.34))]
    for (cx,cy) in centers:
        pygame.draw.circle(s, (160,40,180), (cx,cy), int(cell_px*0.12))
    pygame.draw.rect(s, (40,120,40), (cell_px//2 - 3, cell_px//2 - int(cell_px*0.48), 6, int(cell_px*0.34)))
    S['grapes'] = s

    return S

FRUIT_SURFACES = make_fruit_surfaces(CELL)

FRUIT_KEYS = ['apple','banana','orange','grapes']
SPECIAL_KEY = 'special'  # draw special as gold circle (no sprite needed)

# ---------------------------
# Snake drawing: rainbow gradient per segment
# ---------------------------
RAINBOW = [
    (255,40,40),   # red
    (255,170,0),   # orange
    (255,220,40),  # yellow
    (80,200,50),   # green
    (40,160,200),  # cyan/blue
    (120,80,200)   # purple
]

def color_for_index(idx, total):
    # smooth gradient: map idx to rainbow list interpolated
    if total <= 1:
        return RAINBOW[0]
    pos = (idx / (total-1)) * (len(RAINBOW)-1)
    i = int(pos)
    frac = pos - i
    c1 = RAINBOW[i]
    c2 = RAINBOW[min(i+1, len(RAINBOW)-1)]
    r = int(c1[0] + (c2[0]-c1[0])*frac)
    g = int(c1[1] + (c2[1]-c1[1])*frac)
    b = int(c1[2] + (c2[2]-c1[2])*frac)
    return (r,g,b)

def draw_snake(snake, direction):
    total = len(snake)
    for i, (x,y) in enumerate(snake):
        cx = x*CELL + CELL//2
        cy = y*CELL + CELL//2
        if i == 0:
            # head circle with eyes
            pygame.draw.circle(screen, (30,200,30), (cx,cy), CELL//2)
            # eyes depending on direction
            if direction == (1,0):
                eye1 = (cx+6, cy-6); eye2 = (cx+6, cy+4)
            elif direction == (-1,0):
                eye1 = (cx-6, cy-6); eye2 = (cx-6, cy+4)
            elif direction == (0,-1):
                eye1 = (cx-6, cy-8); eye2 = (cx+6, cy-8)
            else:
                eye1 = (cx-6, cy+8); eye2 = (cx+6, cy+8)
            pygame.draw.circle(screen, WHITE, eye1, 3); pygame.draw.circle(screen, WHITE, eye2, 3)
            pygame.draw.circle(screen, BLACK, eye1, 1); pygame.draw.circle(screen, BLACK, eye2, 1)
        else:
            color = color_for_index(i, total)
            rect = pygame.Rect(x*CELL, y*CELL, CELL, CELL)
            pygame.draw.rect(screen, color, rect)
            pygame.draw.rect(screen, BLACK, rect, 1)

# ---------------------------
# Fruit placement & sprites
# ---------------------------
def spawn_fruit(walls, stones, snake, start_area, special=False):
    forbidden = set(walls) | set(stones) | set(snake)
    pos = safe_spawn(walls, forbidden, start_area)
    if special:
        return (pos, SPECIAL_KEY)
    else:
        key = random.choice(FRUIT_KEYS)
        return (pos, key)

def draw_fruit(cell, key):
    x,y = cell
    cx = x*CELL
    cy = y*CELL
    if key == SPECIAL_KEY:
        pygame.draw.circle(screen, FRUIT_SPECIAL_COLOR, (cx+CELL//2, cy+CELL//2), CELL//2-3)
        pygame.draw.circle(screen, BLACK, (cx+CELL//2, cy+CELL//2), CELL//2-3, 1)
    else:
        surf = FRUIT_SURFACES.get(key)
        if surf:
            # center-blit scaled if needed
            s = pygame.transform.smoothscale(surf, (CELL-4, CELL-4))
            screen.blit(s, (cx+2, cy+2))
        else:
            pygame.draw.circle(screen, (255,0,0), (cx+CELL//2, cy+CELL//2), CELL//2-3)

# ---------------------------
# Start menu & Game Over menu
# ---------------------------
def text_centered(surface, text, font, color, y):
    s = font.render(text, True, color)
    x = (WIDTH - s.get_width())//2
    surface.blit(s, (x,y))

def start_menu():
    while True:
        t = pygame.time.get_ticks()/1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.MOUSEBUTTONDOWN:
                mx,my = pygame.mouse.get_pos()
                if 110 < mx < 270 and 360 < my < 410:
                    return "EASY"
                if 330 < mx < 490 and 360 < my < 410:
                    return "HARD"
                if 20 < mx < 60 and 20 < my < 40:
                    toggle_mute()

            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_1:
                    return "EASY"
                if ev.key == pygame.K_2:
                    return "HARD"

        screen.fill(BG_BASE)
        draw_animated_grass(t)
        text_centered(screen, "SNAKE ALAM (RAINBOW)", FONT_BIG, WHITE, 120)
        text_centered(screen, "Tekan 1 = Easy  |  2 = Hard  |  Atau klik tombol", FONT, WHITE, 200)
        # easy button
        pygame.draw.rect(screen, (80,170,80), (110,360,160,50)); pygame.draw.rect(screen, BLACK, (110,360,160,50), 2)
        screen.blit(FONT.render("EASY (Santai)", True, BLACK), (120,372))
        # hard button
        pygame.draw.rect(screen, (200,80,80), (330,360,160,50)); pygame.draw.rect(screen, BLACK, (330,360,160,50), 2)
        screen.blit(FONT.render("HARD (Cepat)", True, BLACK), (340,372))
        # mute box
        pygame.draw.rect(screen, (230,230,230), (20,20,40,24))
        screen.blit(FONT.render("M" if MUTED else "♪", True, BLACK), (30,22))
        text_centered(screen, "P = Pause, M = Mute", FONT, WHITE, HEIGHT-40)
        pygame.display.flip()
        clock.tick(30)

def game_over_menu(score):
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.MOUSEBUTTONDOWN:
                mx,my = pygame.mouse.get_pos()
                if (WIDTH//2 - 100) < mx < (WIDTH//2 + 100) and (HEIGHT//2 + 50) < my < (HEIGHT//2 + 110):
                    return
        screen.fill(BG_BASE)
        draw_animated_grass(pygame.time.get_ticks()/1000.0)
        text_centered(screen, "GAME OVER", FONT_BIG, WHITE, HEIGHT//2 - 120)
        text_centered(screen, f"Score: {score}", FONT_BIG, WHITE, HEIGHT//2 - 40)
        pygame.draw.rect(screen, (80,180,80), (WIDTH//2 - 100, HEIGHT//2 + 50, 200, 60))
        pygame.draw.rect(screen, BLACK, (WIDTH//2 - 100, HEIGHT//2 + 50, 200, 60), 2)
        text_centered(screen, "Klik untuk Restart", FONT, BLACK, HEIGHT//2 + 66)
        pygame.display.flip()
        clock.tick(30)

# ---------------------------
# Main game runtime (returns score)
# ---------------------------
def run_game(level):
    global MUTED
    walls = make_obstacles(level)
    start_area = set((x,y) for x in range(2,6) for y in range(2,6))
    # snake start (safe area)
    snake = [(4,4),(3,4),(2,4)]
    direction = (1,0)
    pending = direction

    # stones - exactly 7 purple stones
    stones = generate_purple_stones(walls, start_area, 7)

    # spawn first fruit
    normal_eaten = 0
    fruit_is_special = False
    fruit_cell, fruit_key = spawn_fruit(walls, stones, snake, start_area, special=False)

    score = 0
    paused = False
    tick_acc = 0.0

    # speed dynamics
    base_speed = 5 if level == "EASY" else 8
    # additional: also increase slowly over time (tiny)
    time_accum = 0.0
    MAX_SPEED = 24

    while True:
        dt = clock.tick(60) / 1000.0
        tick_acc += dt
        time_accum += dt

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_p:
                    paused = not paused
                if ev.key == pygame.K_m:
                    toggle_mute()
                if ev.key == pygame.K_UP and pending != (0,1):
                    pending = (0,-1); safe_play(SFX_MOVE)
                if ev.key == pygame.K_DOWN and pending != (0,-1):
                    pending = (0,1); safe_play(SFX_MOVE)
                if ev.key == pygame.K_LEFT and pending != (1,0):
                    pending = (-1,0); safe_play(SFX_MOVE)
                if ev.key == pygame.K_RIGHT and pending != (-1,0):
                    pending = (1,0); safe_play(SFX_MOVE)

        if paused:
            # render paused screen
            screen.fill(BG_BASE)
            draw_animated_grass(pygame.time.get_ticks()/1000.0)
            draw_obstacles(walls)
            draw_stones(stones)
            draw_snake(snake, direction)
            draw_fruit(fruit_cell, fruit_key)
            text_centered(screen, "PAUSED", FONT_BIG, WHITE, HEIGHT//2 - 40)
            text_centered(screen, "Tekan P untuk lanjut", FONT, WHITE, HEIGHT//2 + 10)
            pygame.display.flip()
            continue

        # dynamic speed: base + floor(score*0.3) + tiny time-based gain
        speed = min(MAX_SPEED, base_speed + (score // 2) + int(time_accum // 8))
        interval = 1.0 / speed
        if tick_acc >= interval:
            tick_acc -= interval
            # commit direction if not reverse
            if (pending[0]*-1, pending[1]*-1) != direction:
                direction = pending
            hx, hy = snake[0]
            nx, ny = hx + direction[0], hy + direction[1]
            new_head = (nx, ny)
            # collisions:
            if new_head in walls or new_head in stones or new_head in snake or not inside_grid(new_head):
                safe_play(SFX_GAMEOVER)
                return score
            snake.insert(0, new_head)
            # eat?
            if new_head == fruit_cell:
                if fruit_is_special:
                    score += 5
                    safe_play(SFX_SPECIAL)
                    normal_eaten = 0
                else:
                    score += 1
                    safe_play(SFX_EAT)
                    normal_eaten += 1
                # spawn next fruit; every 5 normal eaten -> special
                if normal_eaten > 0 and normal_eaten % 5 == 0:
                    fruit_is_special = True
                    fruit_cell, fruit_key = spawn_fruit(walls, stones, snake, start_area, special=True)
                else:
                    fruit_is_special = False
                    fruit_cell, fruit_key = spawn_fruit(walls, stones, snake, start_area, special=False)
            else:
                # normal move
                snake.pop()

        # draw frame
        t = pygame.time.get_ticks()/1000.0
        screen.fill(BG_BASE)
        draw_animated_grass(t)
        draw_obstacles(walls)
        draw_stones(stones)
        draw_snake(snake, direction)
        draw_fruit(fruit_cell, fruit_key)

        # HUD
        screen.blit(FONT.render(f"Score: {score}", True, WHITE), (10,8))
        screen.blit(FONT.render(f"Level: {level}", True, WHITE), (10, 28))
        screen.blit(FONT.render("P=Pause  M=Mute", True, WHITE), (WIDTH - 160, 8))

        pygame.display.flip()

# ---------------------------
# Small wrapper start -> play -> gameover
# ---------------------------
def main_loop():
    while True:
        level = start_menu()
        score = run_game(level)
        game_over_menu(score)

# run
if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt:
        pygame.quit()
        sys.exit()
