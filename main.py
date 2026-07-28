import pygame
import random
import sys

# =============================================================================
# GLOBAL CONSTANTS & CONFIGURATION
# =============================================================================
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 300
FPS = 60

# Palette matching Google Chrome's monochrome offline page
COLOR_BG = (247, 247, 247)
COLOR_DARK = (83, 83, 83)
COLOR_LIGHT_GRAY = (200, 200, 200)

GROUND_Y = 230


# =============================================================================
# CLASS: DINO (Player Character & Physics)
# =============================================================================
class Dino:
    """
    Handles player physics, state transitions (Stand, Duck, Jump),
    and procedural pixel rendering.
    """
    def __init__(self):
        # Physics Parameters
        self.x = 50
        self.ground_y = GROUND_Y
        self.y = self.ground_y
        self.velocity_y = 0.0
        self.gravity = 0.8
        self.jump_strength = -13.0

        # Dimensions
        self.width_normal = 40
        self.height_normal = 44
        self.width_duck = 55
        self.height_duck = 26

        # State Flags
        self.is_jumping = False
        self.is_ducking = False

        # Collision Box
        self.rect = pygame.Rect(self.x, self.y - self.height_normal, self.width_normal, self.height_normal)

    def jump(self):
        if not self.is_jumping and not self.is_ducking:
            self.is_jumping = True
            self.velocity_y = self.jump_strength

    def duck(self, state: bool):
        if not self.is_jumping:
            self.is_ducking = state

    def update(self):
        # Physics Step
        if self.is_jumping:
            self.velocity_y += self.gravity
            self.y += self.velocity_y

            # Ground landing collision check
            if self.y >= self.ground_y:
                self.y = self.ground_y
                self.velocity_y = 0.0
                self.is_jumping = False

        # Update bounding box dimensions depending on pose (O(1) updates)
        if self.is_ducking and not self.is_jumping:
            curr_w = self.width_duck
            curr_h = self.height_duck
        else:
            curr_w = self.width_normal
            curr_h = self.height_normal

        self.rect.width = curr_w
        self.rect.height = curr_h
        self.rect.x = self.x
        self.rect.y = int(self.y - curr_h)

    def draw(self, surface):
        """Draws procedural vector T-Rex matching the classic retro style."""
        r = self.rect
        # Base Body / Head / Legs
        if self.is_ducking and not self.is_jumping:
            # Ducked body layout
            pygame.draw.rect(surface, COLOR_DARK, r)
            # Snout extension
            pygame.draw.rect(surface, COLOR_DARK, (r.x + r.width, r.y + 4, 12, 12))
            # Eye cutout
            pygame.draw.rect(surface, COLOR_BG, (r.x + r.width + 4, r.y + 6, 3, 3))
        else:
            # Main torso
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 6, r.y + 16, 26, 22))
            # Head
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 18, r.y, 22, 18))
            # Snout
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 28, r.y + 4, 12, 10))
            # Eye cutout
            pygame.draw.rect(surface, COLOR_BG, (r.x + 24, r.y + 4, 3, 3))
            # Tail
            pygame.draw.rect(surface, COLOR_DARK, (r.x, r.y + 18, 8, 10))
            # Legs
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 10, r.y + 38, 6, 6))
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 24, r.y + 38, 6, 6))


# =============================================================================
# CLASS: OBSTACLE & OBJECT POOL MANAGER
# =============================================================================
class Obstacle:
    """Represents a Cactus or Pterodactyl obstacle."""
    def __init__(self):
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.type = "cactus_small"  # "cactus_small", "cactus_large", "bird"
        self.active = False

    def reset(self, obstacle_type: str, x: int):
        self.type = obstacle_type
        self.active = True

        if obstacle_type == "cactus_small":
            w, h = 20, 38
            y = GROUND_Y - h
        elif obstacle_type == "cactus_large":
            w, h = 32, 50
            y = GROUND_Y - h
        elif obstacle_type == "bird_low":  # Requires Jump
            w, h = 34, 24
            y = GROUND_Y - 32
        elif obstacle_type == "bird_high":  # Requires Duck
            w, h = 34, 24
            y = GROUND_Y - 60
        else:
            w, h = 20, 38
            y = GROUND_Y - h

        self.rect = pygame.Rect(x, y, w, h)

    def update(self, speed: float):
        if self.active:
            self.rect.x -= int(speed)
            # Memory recycling condition: prune when completely off-screen
            if self.rect.right < 0:
                self.active = False

    def draw(self, surface):
        if not self.active:
            return

        r = self.rect
        if "cactus" in self.type:
            # Main trunk
            pygame.draw.rect(surface, COLOR_DARK, r)
            # Arms
            arm_h = 12
            pygame.draw.rect(surface, COLOR_DARK, (r.x - 4, r.y + 8, 4, arm_h))
            pygame.draw.rect(surface, COLOR_DARK, (r.x + r.width, r.y + 12, 4, arm_h))
        else:
            # Bird Body & Wings
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 8, r.y + 6, 20, 12))
            # Head & Beak
            pygame.draw.rect(surface, COLOR_DARK, (r.x, r.y + 8, 8, 8))
            # Wings
            pygame.draw.rect(surface, COLOR_DARK, (r.x + 14, r.y - 6, 6, 12))


class ObstacleManager:
    """
    Handles obstacle pooling, dynamic spawn rates, and movement.
    Maintains O(1) frame update operations by recycling objects.
    """
    def __init__(self, pool_size: int = 10):
        # Pre-allocated Object Pool to prevent GC pauses
        self.pool = [Obstacle() for _ in range(pool_size)]
        self.min_spawn_distance = 280
        self.spawn_timer = 0

    def get_inactive_obstacle(self):
        for obs in self.pool:
            if not obs.active:
                return obs
        return None

    def update(self, game_speed: float):
        self.spawn_timer += game_speed

        # Spawn logic with dynamic randomized spacing
        if self.spawn_timer > self.min_spawn_distance:
            if random.random() < 0.6:
                obs = self.get_inactive_obstacle()
                if obs:
                    obs_type = random.choice([
                        "cactus_small", "cactus_large", 
                        "cactus_small", "bird_low", "bird_high"
                    ])
                    obs.reset(obs_type, SCREEN_WIDTH + random.randint(0, 80))
                    self.spawn_timer = random.randint(-40, 20)

        # Update active obstacles
        for obs in self.pool:
            if obs.active:
                obs.update(game_speed)

    def draw(self, surface):
        for obs in self.pool:
            if obs.active:
                obs.draw(surface)

    def get_active_obstacles(self):
        return [obs for obs in self.pool if obs.active]

    def reset(self):
        for obs in self.pool:
            obs.active = False
        self.spawn_timer = 0


# =============================================================================
# CLASS: GREEDY BOT (AI Agent)
# =============================================================================
class GreedyBot:
    """
    Automated decision-making agent using a local Greedy Algorithm Strategy.
    
    Algorithmic Principle:
      Evaluates ONLY the immediate upcoming obstacle (O_next) at each frame.
      Calculates reaction distance threshold: D_safe = v_game * reaction_factor.
      If X_dist < D_safe, executes optimal instantaneous state change without 
      path-planning or lookahead trees.
    """
    def __init__(self):
        self.enabled = False
        self.reaction_factor = 14.5  # Tuned multiplier based on jump physics

    def decide_action(self, dino: Dino, obstacles: list, game_speed: float):
        if not self.enabled:
            return

        # 1. Locate the nearest upcoming obstacle in front of Dino
        upcoming = []
        for obs in obstacles:
            if obs.rect.right > dino.rect.left:
                upcoming.append(obs)

        if not upcoming:
            dino.duck(False)
            return

        # Sort to find the absolute nearest obstacle O_next
        upcoming.sort(key=lambda o: o.rect.left)
        target = upcoming[0]

        # 2. Compute spatial distance X_dist
        dist = target.rect.left - dino.rect.right

        # 3. Dynamic reaction threshold D_safe
        d_safe = game_speed * self.reaction_factor

        # 4. Immediate Decision Matrix
        if dist <= d_safe:
            if target.type == "bird_high":
                # High obstacle -> Duck immediately
                dino.duck(True)
            else:
                # Ground level or low flying obstacle -> Jump immediately
                dino.duck(False)
                dino.jump()
        else:
            # Release duck if threat passed
            dino.duck(False)


# =============================================================================
# CLASS: BACKGROUND & PARALLAX MANAGER
# =============================================================================
class BackgroundManager:
    """Manages ground recycling and background parallax clouds."""
    def __init__(self):
        self.ground_x = 0
        self.clouds = [{"x": random.randint(0, SCREEN_WIDTH), "y": random.randint(30, 100)} for _ in range(3)]

    def update(self, game_speed: float):
        # Ground movement & infinite recycling loop
        self.ground_x -= game_speed
        if self.ground_x <= -SCREEN_WIDTH:
            self.ground_x = 0

        # Cloud movement (Parallax at 15% game speed)
        for cloud in self.clouds:
            cloud["x"] -= game_speed * 0.15
            if cloud["x"] < -40:
                cloud["x"] = SCREEN_WIDTH + random.randint(10, 100)
                cloud["y"] = random.randint(30, 100)

    def draw(self, surface):
        # Draw ground line
        pygame.draw.line(surface, COLOR_DARK, (self.ground_x, GROUND_Y), (self.ground_x + SCREEN_WIDTH * 2, GROUND_Y), 2)

        # Draw decorative ground bumps
        bump_spacing = 60
        for i in range(0, SCREEN_WIDTH * 2, bump_spacing):
            x = self.ground_x + i
            if 0 <= x <= SCREEN_WIDTH:
                pygame.draw.line(surface, COLOR_DARK, (x, GROUND_Y + 3), (x + 4, GROUND_Y + 3), 1)

        # Draw clouds
        for cloud in self.clouds:
            x, y = cloud["x"], cloud["y"]
            pygame.draw.rect(surface, COLOR_LIGHT_GRAY, (x, y, 36, 10))
            pygame.draw.rect(surface, COLOR_LIGHT_GRAY, (x + 8, y - 6, 16, 6))


# =============================================================================
# CLASS: GAME MANAGER (Loop, State & Score Controller)
# =============================================================================
class GameManager:
    """Controls main loop, state transitions, difficulty scaling, and rendering."""
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Chrome T-Rex Infinite Runner (Greedy AI Integrated)")
        
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("monospace", 16, bold=True)

        # Architecture Subsystems
        self.dino = Dino()
        self.obstacle_manager = ObstacleManager()
        self.bg_manager = BackgroundManager()
        self.ai_agent = GreedyBot()

        # Game State
        self.state = "MENU"  # "MENU", "PLAYING", "GAMEOVER"
        self.score = 0.0
        self.high_score = 0
        self.base_speed = 7.0
        self.game_speed = self.base_speed

    def reset_game(self):
        self.dino = Dino()
        self.obstacle_manager.reset()
        self.score = 0.0
        self.game_speed = self.base_speed
        self.state = "PLAYING"

    def handle_input(self):
        keys = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                # Toggle Greedy AI Mode with 'A' Key
                if event.key == pygame.K_a:
                    self.ai_agent.enabled = not self.ai_agent.enabled

                if self.state in ["MENU", "GAMEOVER"]:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_r):
                        self.reset_game()

        # Manual controls (when AI is disabled)
        if self.state == "PLAYING" and not self.ai_agent.enabled:
            if keys[pygame.K_SPACE] or keys[pygame.K_UP]:
                self.dino.jump()

            if keys[pygame.K_DOWN]:
                self.dino.duck(True)
            else:
                self.dino.duck(False)

    def check_collisions(self) -> bool:
        """O(1) Axis-Aligned Bounding Box (AABB) collision detection."""
        for obs in self.obstacle_manager.get_active_obstacles():
            if self.dino.rect.colliderect(obs.rect):
                return True
        return False

    def update(self):
        if self.state != "PLAYING":
            return

        # 1. Dynamic Difficulty Scaling
        self.score += 0.15
        self.game_speed = self.base_speed + (self.score / 200.0)

        # 2. Subsystem Updates
        self.bg_manager.update(self.game_speed)
        
        # Greedy AI evaluation step
        if self.ai_agent.enabled:
            self.ai_agent.decide_action(
                self.dino, 
                self.obstacle_manager.get_active_obstacles(), 
                self.game_speed
            )

        self.dino.update()
        self.obstacle_manager.update(self.game_speed)

        # 3. Collision Check
        if self.check_collisions():
            self.state = "GAMEOVER"
            if int(self.score) > self.high_score:
                self.high_score = int(self.score)

    def draw_ui(self):
        # Format Score matching Chrome format: "HI 00383 00040"
        score_str = f"HI {int(self.high_score):05d} {int(self.score):05d}"
        score_surface = self.font.render(score_str, True, COLOR_DARK)
        self.screen.blit(score_surface, (SCREEN_WIDTH - 200, 20))

        # Mode Indicator Tag
        ai_status = "AI AUTO-PLAY [ON]" if self.ai_agent.enabled else "MANUAL MODE [OFF]"
        mode_color = (0, 150, 0) if self.ai_agent.enabled else (120, 120, 120)
        mode_surface = self.font.render(f"Mode: {ai_status} (Press 'A' to toggle)", True, mode_color)
        self.screen.blit(mode_surface, (20, 20))

        if self.state == "MENU":
            txt = self.font.render("PRESS SPACE / UP ARROW TO START", True, COLOR_DARK)
            self.screen.blit(txt, (SCREEN_WIDTH // 2 - 160, SCREEN_HEIGHT // 2 - 10))

        elif self.state == "GAMEOVER":
            over_txt = self.font.render("G A M E  O V E R", True, COLOR_DARK)
            restart_txt = self.font.render("Press 'R' or Space to Restart", True, COLOR_DARK)
            self.screen.blit(over_txt, (SCREEN_WIDTH // 2 - 80, SCREEN_HEIGHT // 2 - 30))
            self.screen.blit(restart_txt, (SCREEN_WIDTH // 2 - 130, SCREEN_HEIGHT // 2 + 10))

    def render(self):
        self.screen.fill(COLOR_BG)

        self.bg_manager.draw(self.screen)
        self.obstacle_manager.draw(self.screen)
        self.dino.draw(self.screen)
        self.draw_ui()

        pygame.display.flip()

    def run(self):
        """Main game loop capped strictly at 60 FPS."""
        while True:
            self.handle_input()
            self.update()
            self.render()
            self.clock.tick(FPS)


# =============================================================================
# ENTRY POINT
# =============================================================================
if __name__ == "__main__":
    game = GameManager()
    game.run()