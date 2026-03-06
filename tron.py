import pygame
import math
import time
import random
import os

# --- 1. SYSTEM SETTINGS ---
WIDTH, HEIGHT = 1200, 600
HALF_W, HALF_H = WIDTH // 2, HEIGHT // 2
FPS = 60
TILE = 100
MAP_SIZE = 15
FOV = math.pi / 3
NUM_RAYS = 120
DELTA_ANGLE = FOV / NUM_RAYS
SCORE_FILE = "tron_high_score.txt"

# --- 2. INITIALIZATION ---
pygame.init()
sc = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()
font_main = pygame.font.SysFont('Courier', 50, bold=True)
font_sub = pygame.font.SysFont('Courier', 24, bold=True)

# --- 3. PROCEDURAL ASSETS ---
def create_assets():
    # Wall Texture
    wall = pygame.Surface((128, 128))
    wall.fill((5, 5, 20))
    pygame.draw.rect(wall, (0, 255, 255), (0, 0, 128, 128), 4)
    for i in range(0, 128, 32):
        pygame.draw.line(wall, (0, 80, 150), (i, 0), (i, 128), 1)
        pygame.draw.line(wall, (0, 80, 150), (0, i), (128, i), 1)
    
    # Hunter Sprite
    hunter = pygame.Surface((128, 128), pygame.SRCALPHA)
    pygame.draw.polygon(hunter, (255, 20, 100), [(64, 10), (110, 110), (18, 110)])
    pygame.draw.circle(hunter, (255, 255, 255), (64, 65), 15)
    
    return wall, hunter

WALL_TEX, HUNTER_TEX = create_assets()

# --- 4. GAME ENGINE OBJECT ---
class GameEngine:
    def __init__(self):
        self.reset()

    def reset(self):
        self.map = [[1 if (i==0 or j==0 or i==14 or j==14) else 0 for i in range(15)] for j in range(15)]
        for _ in range(10): self.map[random.randint(2,12)][random.randint(2,12)] = 1
        
        self.player_pos = [200.0, 200.0]
        self.player_angle = 0.0
        self.health = 100
        self.energy = 100
        self.score = 0
        self.high_score = self.load_score()
        
        # Combo & Velocity
        self.combo = 0
        self.combo_timer = 0
        self.velocity = 0.0
        
        self.hunter_pos = [1000.0, 1000.0]
        self.hunter_alive = True
        self.hunter_health = 1
        self.hunter_last_shot = 0
        self.respawn_timer = 0
        
        self.chronos = False
        self.shield = False
        self.t_scalar = 1.0
        self.firing = False
        self.last_shot = 0
        self.wall_dist = [9999.0 for _ in range(WIDTH)]

    def load_score(self):
        if os.path.exists(SCORE_FILE):
            with open(SCORE_FILE, "r") as f: 
                try: return int(f.read())
                except: return 0
        return 0

    def save_score(self):
        if self.score > self.high_score:
            with open(SCORE_FILE, "w") as f: f.write(str(self.score))

# --- 5. RENDER ENGINE ---
def draw_3d(ge):
    lava_color = (int(40 + 20 * math.sin(time.time() * 2)), 5, 10)
    pygame.draw.rect(sc, (5, 5, 15), (0, 0, WIDTH, HALF_H))
    pygame.draw.rect(sc, lava_color, (0, HALF_H, WIDTH, HALF_H))

    ray_angle = ge.player_angle - FOV / 2
    for i in range(NUM_RAYS):
        sin_a, cos_a = math.sin(ray_angle), math.cos(ray_angle)
        for depth in range(1, 1500, 10):
            x, y = ge.player_pos[0] + depth * cos_a, ge.player_pos[1] + depth * sin_a
            if ge.map[int(y//TILE)][int(x//TILE)] == 1:
                dist = depth * math.cos(ge.player_angle - ray_angle)
                ge.wall_dist[i * (WIDTH//NUM_RAYS)] = dist
                
                proj_h = int((TILE * 800) / (dist + 0.0001))
                offset = int(((x % TILE if abs(cos_a) > abs(sin_a) else y % TILE) / TILE) * 128)
                
                slice = pygame.transform.scale(WALL_TEX.subsurface(offset % 128, 0, 1, 128), (WIDTH//NUM_RAYS, proj_h))
                slice.set_alpha(255 / (1 + dist * dist * 0.00001))
                sc.blit(slice, (i * (WIDTH//NUM_RAYS), HALF_H - proj_h // 2))
                break
        ray_angle += DELTA_ANGLE

def draw_ui(ge):
    # Minimap
    m_tile = 8
    for y, row in enumerate(ge.map):
        for x, val in enumerate(row):
            if val: pygame.draw.rect(sc, (0, 255, 255), (20+x*m_tile, 20+y*m_tile, m_tile-1, m_tile-1))
    
    # Bars
    pygame.draw.rect(sc, (255, 0, 0), (WIDTH-220, 20, ge.health*2, 12))
    pygame.draw.rect(sc, (0, 255, 255), (WIDTH-220, 40, ge.energy*2, 12))
    sc.blit(font_sub.render(f"SCORE: {ge.score}", True, (255, 255, 255)), (WIDTH-220, 60))

    # Combo
    if ge.combo > 1 and time.time() < ge.combo_timer:
        txt = font_main.render(f"{ge.combo}X COMBO", True, (255, 255, 0))
        sc.blit(txt, (HALF_W - 100, 80))

    # Velocity Meter
    ge.velocity = 4.0 * ge.t_scalar
    v_width = int(ge.velocity * 30)
    pygame.draw.rect(sc, (255, 255, 255), (20, HEIGHT - 30, 120, 8), 1)
    pygame.draw.rect(sc, (0, 255, 100), (20, HEIGHT - 30, v_width, 8))
    sc.blit(font_sub.render("VELOCITY", True, (255, 255, 255)), (20, HEIGHT - 60))

# --- 6. CORE GAME LOOP ---
def main():
    ge = GameEngine()
    hunter_flash = 0
    
    while True:
        sc.fill((0, 0, 0))
        dt = clock.tick(FPS) / 16.6
        curr_t = time.time()

        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and curr_t - ge.last_shot > 0.3:
                    ge.firing, ge.last_shot = True, curr_t
                    dx, dy = ge.hunter_pos[0]-ge.player_pos[0], ge.hunter_pos[1]-ge.player_pos[1]
                    gamma = (math.atan2(dy, dx) - ge.player_angle + math.pi) % (2*math.pi) - math.pi
                    if abs(gamma) < 0.12 and ge.hunter_alive:
                        ge.hunter_health -= 1
                        if ge.hunter_health <= 0:
                            ge.hunter_alive = False
                            ge.combo += 1
                            ge.combo_timer = curr_t + 3.0
                            ge.score += (100 * ge.combo)
                            ge.respawn_timer = curr_t + 1.2
                    else: ge.combo = 0 # Miss resets combo
                
                if event.key == pygame.K_LSHIFT:
                    if not ge.chronos and ge.energy > 30: ge.chronos, ge.t_scalar = True, 0.2
                    else: ge.chronos, ge.t_scalar = False, 1.0

        # Movement (Always Forward)
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]: ge.player_angle -= 0.05 * dt
        if keys[pygame.K_RIGHT]: ge.player_angle += 0.05 * dt
        
        move_speed = 4.0 * ge.t_scalar * dt
        nx = ge.player_pos[0] + move_speed * math.cos(ge.player_angle)
        ny = ge.player_pos[1] + move_speed * math.sin(ge.player_angle)
        if ge.map[int(ny//TILE)][int(nx//TILE)] == 0:
            ge.player_pos = [nx, ny]
        else: ge.health -= 0.6 * dt # Wall damage
        
        # Shield (Right Click)
        mouse = pygame.mouse.get_pressed()
        ge.shield = True if mouse[2] and ge.energy > 5 else False

        # Resource Management
        if ge.chronos or ge.shield:
            ge.energy -= 0.8 * dt
            if ge.energy <= 0: ge.chronos, ge.shield, ge.t_scalar = False, False, 1.0
        elif ge.energy < 100: ge.energy += 0.2 * dt
        if curr_t > ge.combo_timer: ge.combo = 0

        # Hunter AI
        if ge.hunter_alive:
            ang = math.atan2(ge.player_pos[1]-ge.hunter_pos[1], ge.player_pos[0]-ge.hunter_pos[0])
            if ge.score >= 500: ang += math.sin(curr_t * 5) * 0.2 # Elite Zig-Zag
            ge.hunter_pos[0] += (2.0 * ge.t_scalar) * math.cos(ang) * dt
            ge.hunter_pos[1] += (2.0 * ge.t_scalar) * math.sin(ang) * dt
            
            if curr_t - ge.hunter_last_shot > (2.0 / ge.t_scalar):
                if not ge.shield:
                    ge.health -= 15; hunter_flash = curr_t
                ge.hunter_last_shot = curr_t
        elif curr_t > ge.respawn_timer:
            ge.hunter_pos = [random.randint(2,12)*TILE, random.randint(2,12)*TILE]
            ge.hunter_alive, ge.hunter_health = True, (2 if ge.score >= 500 else 1)

        # Rendering
        draw_3d(ge)
        if ge.hunter_alive:
            dx, dy = ge.hunter_pos[0]-ge.player_pos[0], ge.hunter_pos[1]-ge.player_pos[1]
            dist = math.sqrt(dx**2 + dy**2)
            gamma = (math.atan2(dy, dx) - ge.player_angle + math.pi) % (2*math.pi) - math.pi
            if abs(gamma) < FOV/1.5:
                screen_x = (gamma/FOV + 0.5) * WIDTH
                sz = int((TILE*900 if ge.score >= 500 else TILE*750)/(dist+0.001))
                if 0 <= int(screen_x) < WIDTH and dist < ge.wall_dist[int(screen_x)//10*10]:
                    sc.blit(pygame.transform.scale(HUNTER_TEX, (sz, sz)), (screen_x-sz//2, HALF_H-sz//2))

        # FX & UI
        if ge.firing:
            pygame.draw.line(sc, (0, 255, 255), (HALF_W, HEIGHT), (HALF_W, HALF_H), 12)
            if curr_t - ge.last_shot > 0.1: ge.firing = False
        if curr_t - hunter_flash < 0.1: sc.fill((100, 0, 0), special_flags=pygame.BLEND_RGB_ADD)
        draw_ui(ge)
        
        if ge.health <= 0:
            ge.save_score()
            sc.fill((0, 0, 0))
            sc.blit(font_main.render("SYSTEM CRASH", True, (255, 0, 0)), (HALF_W-180, HALF_H-30))
            pygame.display.flip(); time.sleep(2); return

        pygame.display.flip()

if __name__ == "__main__":
    while True:
        sc.fill((5, 5, 15))
        sc.blit(font_main.render("NEON OVERDRIVE", True, (0, 255, 255)), (HALF_W-200, 200))
        sc.blit(font_sub.render("SPACE TO INITIALIZE", True, (255, 255, 255)), (HALF_W-135, 300))
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE: main()