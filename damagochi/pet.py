from __future__ import annotations

import random
import tkinter as tk

from PIL import ImageTk

from .constants import (
    BEHAVIOR_CLIMB_LEFT,
    BEHAVIOR_CLIMB_RIGHT,
    BEHAVIOR_FALL,
    BEHAVIOR_FOLLOW_MOUSE,
    BEHAVIOR_FOLLOW_PET,
    BEHAVIOR_HANG,
    BEHAVIOR_JUMP,
    BEHAVIOR_REST,
    BEHAVIOR_WALK,
    CLIMB_BEHAVIORS,
    GROUND_MARGIN,
    MAX_SPEED,
    MIN_PETS,
    MIN_SPEED,
    PET_FOOT_Y,
    SPEECH_PHRASES,
    SURFACE_REFRESH_TICKS,
    TICK_MS,
    TRANSPARENT_COLOR,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .models import CharacterImage, Surface
from .winapi import get_window_surfaces, get_work_area


class PetWindow(tk.Toplevel):
    def __init__(self, app: "DamagochiApp", pet_id: int) -> None:
        super().__init__(app)
        self.app = app
        self.pet_id = pet_id
        self.character_index = pet_id - 1
        self.facing = random.choice((-1, 1))
        self.velocity_x = self.app.speed_var.get()
        self.behavior = BEHAVIOR_WALK
        self.behavior_ticks = 0
        self.climb_direction = -1
        self.vertical_velocity = 0
        self.jump_origin_y = 0
        self.follow_target: PetWindow | None = None
        self.landing_ticks = 0

        self.walk_frame = random.randrange(48)
        self.surface_refresh_counter = random.randrange(SURFACE_REFRESH_TICKS)
        self.surfaces: list[Surface] = []

        self.drag_offset_x = 0
        self.drag_offset_y = 0
        self.is_dragging = False
        self.is_sleeping = False

        self.interaction_ticks = 0
        self.interaction_cooldown = random.randrange(8)
        self.pause_ticks = 0
        self.feed_heart_ticks = 0
        self.speech_ticks = 0
        self.speech_text = ""
        self.pet_cooldown = random.randrange(20)

        self.screen_width = self.winfo_screenwidth()
        self.screen_height = self.winfo_screenheight()
        self.pos_x = random.randint(40, max(40, self.screen_width - WINDOW_WIDTH - 40))
        self.pos_y = self._ground_top() - PET_FOOT_Y

        self._configure_window()
        self._build_canvas()
        self._build_menu()
        self._bind_events()
        self._refresh_surfaces()
        self._move_window()
        self._tick()

    # Setup
    def _configure_window(self) -> None:
        self.title("Damagochi")
        self.overrideredirect(True)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.configure(bg=TRANSPARENT_COLOR)

    def _build_canvas(self) -> None:
        self.canvas = tk.Canvas(
            self,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

    def _build_menu(self) -> None:
        self.menu = tk.Menu(self, tearoff=0)
        self.character_menu = tk.Menu(self.menu, tearoff=0)
        self.menu.add_cascade(label="Characters", menu=self.character_menu)
        self.menu.add_command(label="Add Image...", command=self.app.add_image)
        self.menu.add_command(label="Delete Current Image", command=self._delete_current_character)
        self.menu.add_command(label="Reload Images", command=self._reload_images)
        self.menu.add_separator()
        if self.app.settings_menu_icon:
            self.menu.add_command(
                label="Settings...",
                image=self.app.settings_menu_icon,
                compound="left",
                command=self.app.show_settings,
            )
        else:
            self.menu.add_command(label="Settings...", command=self.app.show_settings)
        self.menu.add_command(label="Feed", command=lambda: self._run_action("Feed"))
        self.menu.add_command(label="Play", command=lambda: self._run_action("Play"))
        self.menu.add_command(label="Come Here", command=self._come_here)
        self.menu.add_command(label="Sleep / Wake", command=self._toggle_sleep)
        self.menu.add_separator()
        self.menu.add_command(label="Close This Pet", command=self._close_this_from_menu)
        self.menu.add_command(label="Exit All", command=self.app.quit_all)
        self._refresh_character_menu()

    def _bind_events(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Button-3>", self._open_menu)
        self.canvas.bind("<Double-Button-1>", lambda _event: self._next_character())
        self.canvas.bind("<Enter>", lambda _event: self._pet_hover())

    # Main loop
    def _tick(self) -> None:
        if not self.winfo_exists():
            return

        self._tick_effects()
        if self.pause_ticks > 0:
            self.pause_ticks -= 1
        elif self.feed_heart_ticks > 0 and self.behavior != BEHAVIOR_FALL:
            pass
        elif not self.is_dragging and not self.is_sleeping:
            self._step_behavior()

        self.walk_frame = (self.walk_frame + 1) % 48
        self.surface_refresh_counter = (self.surface_refresh_counter + 1) % SURFACE_REFRESH_TICKS
        if self.surface_refresh_counter == 0:
            self._refresh_surfaces()
        self._check_pet_interaction()
        self._draw()
        self.after(TICK_MS, self._tick)

    def _tick_effects(self) -> None:
        self.interaction_ticks = max(0, self.interaction_ticks - 1)
        self.feed_heart_ticks = max(0, self.feed_heart_ticks - 1)
        self.speech_ticks = max(0, self.speech_ticks - 1)
        self.pet_cooldown = max(0, self.pet_cooldown - 1)
        self.landing_ticks = max(0, self.landing_ticks - 1)

        if (
            self.behavior == BEHAVIOR_WALK
            and not self.is_dragging
            and not self.is_sleeping
            and self.speech_ticks == 0
            and random.random() < 0.002
        ):
            self._show_random_speech()

    # Behaviors
    def _step_behavior(self) -> None:
        handlers = {
            BEHAVIOR_REST: self._rest,
            BEHAVIOR_JUMP: self._jump,
            BEHAVIOR_FALL: self._fall,
            BEHAVIOR_HANG: self._hang,
            BEHAVIOR_FOLLOW_MOUSE: self._follow_mouse,
            BEHAVIOR_FOLLOW_PET: self._follow_pet,
            BEHAVIOR_CLIMB_LEFT: self._climb_side,
            BEHAVIOR_CLIMB_RIGHT: self._climb_side,
        }
        handlers.get(self.behavior, self._walk)()

    def _walk(self) -> None:
        if random.random() < 0.002:
            self._start_rest()
            return
        if random.random() < 0.0015:
            self._start_jump()
            return
        if random.random() < 0.0015 and len(self.app.pets) > 1:
            self._start_follow_pet()
            return

        self.pos_x += self.velocity_x * self.facing
        self._handle_horizontal_edges()
        self._follow_surface()
        self._maybe_hang_from_window()
        self._move_window()

    def _handle_horizontal_edges(self) -> None:
        left_limit, right_limit = self._window_x_limits_for_image()
        if self.pos_x <= left_limit:
            self.pos_x = left_limit
            if random.random() < 0.45:
                self._start_climbing(BEHAVIOR_CLIMB_LEFT)
                return
            self.facing = 1
        elif self.pos_x >= right_limit:
            self.pos_x = right_limit
            if random.random() < 0.45:
                self._start_climbing(BEHAVIOR_CLIMB_RIGHT)
                return
            self.facing = -1

        if random.random() < 0.006:
            self.facing *= -1

    def _start_rest(self) -> None:
        self.behavior = BEHAVIOR_REST
        self.behavior_ticks = random.randint(50, 100)

    def _rest(self) -> None:
        self.behavior_ticks -= 1
        if self.behavior_ticks <= 0:
            self.behavior = BEHAVIOR_WALK
        self._move_window()

    def _start_jump(self) -> None:
        self.behavior = BEHAVIOR_JUMP
        self.behavior_ticks = 16
        self.jump_origin_y = self.pos_y

    def _jump(self) -> None:
        elapsed = 16 - self.behavior_ticks
        height = max(0, 18 - abs(8 - elapsed) * 3)
        self.pos_y = self._clamp_y(self.jump_origin_y - height)
        self.behavior_ticks -= 1
        if self.behavior_ticks <= 0:
            self.pos_y = self.jump_origin_y
            self.behavior = BEHAVIOR_WALK
        self._move_window()

    def _start_fall(self) -> None:
        self.behavior = BEHAVIOR_FALL
        self.vertical_velocity = 4

    def _fall(self) -> None:
        target_y = self._clamp_y(self._find_surface_under_pet().top - PET_FOOT_Y)
        self.vertical_velocity = min(24, self.vertical_velocity + 2)
        self.pos_y += self.vertical_velocity
        if self.pos_y >= target_y:
            self.pos_y = target_y
            self.vertical_velocity = 0
            self.behavior = BEHAVIOR_WALK
            self.landing_ticks = 10
        self._move_window()

    def _maybe_hang_from_window(self) -> None:
        if random.random() >= 0.0015:
            return
        current_feet_y = self.pos_y + PET_FOOT_Y
        for surface in self.surfaces:
            if (
                surface.title != "Taskbar"
                and abs(surface.top - current_feet_y) <= 4
                and surface.left <= self.pos_x + WINDOW_WIDTH // 2 <= surface.right
            ):
                self.behavior = BEHAVIOR_HANG
                self.behavior_ticks = random.randint(16, 30)
                self.pos_y = self._clamp_y(surface.top - PET_FOOT_Y + 10)
                return

    def _hang(self) -> None:
        self.behavior_ticks -= 1
        if self.behavior_ticks <= 0:
            self.behavior = BEHAVIOR_WALK
            self.pos_y = self._ground_top() - PET_FOOT_Y
        self._move_window()

    def _start_climbing(self, behavior: str) -> None:
        self.behavior = behavior
        self.climb_direction = -1
        left_limit, right_limit = self._window_x_limits_for_image()
        self.pos_x = left_limit if behavior == BEHAVIOR_CLIMB_LEFT else right_limit
        self._move_window()

    def _climb_side(self) -> None:
        left_limit, right_limit = self._window_x_limits_for_image()
        self.pos_x = left_limit if self.behavior == BEHAVIOR_CLIMB_LEFT else right_limit
        self.pos_y += self.climb_direction * max(1, self.velocity_x)

        bottom_limit = self._ground_top() - PET_FOOT_Y
        if self.climb_direction < 0 and self.pos_y <= 4:
            self.pos_y = 0
            self.climb_direction = 1
        elif self.pos_y >= bottom_limit:
            self.pos_y = bottom_limit
            self._stop_climbing()
            return

        if self.climb_direction < 0 and random.random() < 0.004:
            self.climb_direction = 1
        self._move_window()

    def _stop_climbing(self) -> None:
        self.facing = 1 if self.behavior == BEHAVIOR_CLIMB_LEFT else -1
        self.behavior = BEHAVIOR_WALK
        self._move_window()

    def _come_here(self) -> None:
        self.behavior = BEHAVIOR_FOLLOW_MOUSE
        self.behavior_ticks = 90
        self.is_sleeping = False

    def _follow_mouse(self) -> None:
        target_x = self.winfo_pointerx() - WINDOW_WIDTH // 2
        self._move_toward_x(target_x)
        self._follow_surface()
        self.behavior_ticks -= 1
        if self.behavior_ticks <= 0 or abs(self.pos_x - target_x) < 8:
            self.behavior = BEHAVIOR_WALK
        self._move_window()

    def _start_follow_pet(self) -> None:
        candidates = [pet for pet in self.app.pets if pet is not self and not pet.is_dragging]
        if not candidates:
            return
        self.follow_target = min(candidates, key=lambda pet: abs(pet.pos_x - self.pos_x))
        self.behavior = BEHAVIOR_FOLLOW_PET
        self.behavior_ticks = random.randint(45, 90)

    def _follow_pet(self) -> None:
        if not self.follow_target or not self.follow_target.winfo_exists():
            self.behavior = BEHAVIOR_WALK
            return
        target_x = self.follow_target.pos_x
        self._move_toward_x(target_x)
        self._follow_surface()
        self.behavior_ticks -= 1
        if self.behavior_ticks <= 0 or abs(self.pos_x - target_x) < 20:
            self.behavior = BEHAVIOR_WALK
            self.follow_target = None
        self._move_window()

    def _move_toward_x(self, target_x: float) -> None:
        if abs(self.pos_x - target_x) < self.velocity_x:
            return
        self.facing = 1 if target_x > self.pos_x else -1
        self.pos_x += self.velocity_x * self.facing

    # World and collision
    def apply_speed(self) -> None:
        self.velocity_x = max(MIN_SPEED, min(MAX_SPEED, self.app.speed_var.get()))

    def _refresh_surfaces(self) -> None:
        try:
            self.app.work_area = get_work_area(self.screen_width, self.screen_height)
            self.surfaces = get_window_surfaces(self.screen_width, self.screen_height)
        except (AttributeError, OSError):
            self.surfaces = []

    def _follow_surface(self) -> None:
        target_y = self._clamp_y(self._find_surface_under_pet().top - PET_FOOT_Y)
        if abs(self.pos_y - target_y) <= 3:
            self.pos_y = target_y
        elif self.pos_y < target_y:
            self.pos_y += min(10, target_y - self.pos_y)
        else:
            self.pos_y = self._ground_top() - PET_FOOT_Y

    def _find_surface_under_pet(self) -> Surface:
        center_x = int(self.pos_x + WINDOW_WIDTH // 2)
        ground = Surface(0, self.screen_width, self._ground_top(), "Taskbar")
        candidates = [
            surface
            for surface in self.surfaces
            if surface.left + 10 <= center_x <= surface.right - 10
        ]
        if not candidates:
            return ground

        current_feet_y = self.pos_y + PET_FOOT_Y
        reachable = [
            surface
            for surface in candidates
            if abs(surface.top - current_feet_y) <= 12 and surface.top < self._ground_top() - 20
        ]
        if not reachable:
            return ground
        return min(reachable, key=lambda surface: abs(surface.top - current_feet_y))

    def _check_pet_interaction(self) -> None:
        self.interaction_cooldown = max(0, self.interaction_cooldown - 1)
        if self.interaction_cooldown > 0 or self.is_dragging:
            return
        for other in self.app.pets:
            if other is self or other.is_dragging:
                continue
            if self._is_near(other):
                self._interact_with(other)
                break

    def _is_near(self, other: "PetWindow") -> bool:
        left, top, right, bottom = self._image_screen_bounds()
        other_left, other_top, other_right, other_bottom = other._image_screen_bounds()
        padding = 10
        return (
            left - padding < other_right
            and right + padding > other_left
            and top - padding < other_bottom
            and bottom + padding > other_top
        )

    def _interact_with(self, other: "PetWindow") -> None:
        self.interaction_ticks = 36
        other.interaction_ticks = 36
        self.interaction_cooldown = 48
        other.interaction_cooldown = 48
        self.pause_ticks = 14
        other.pause_ticks = 14

        if self.pos_x <= other.pos_x:
            self.facing = -1
            other.facing = 1
            self.pos_x -= 6
            other.pos_x += 6
        else:
            self.facing = 1
            other.facing = -1
            self.pos_x += 6
            other.pos_x -= 6

        self.is_sleeping = False
        other.is_sleeping = False
        self._move_window()
        other._move_window()

    # Geometry
    def _move_window(self) -> None:
        self._clamp_position()
        self.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")

    def _clamp_position(self) -> None:
        left_limit, right_limit = self._window_x_limits_for_image()
        self.pos_x = min(max(self.pos_x, left_limit), right_limit)
        self.pos_y = self._clamp_y(self.pos_y)

    def _clamp_y(self, value: float) -> float:
        return min(max(value, 0), self.screen_height - WINDOW_HEIGHT)

    def _ground_top(self) -> int:
        work_bottom = self.app.work_area.bottom
        if 0 < work_bottom < self.screen_height:
            return work_bottom
        return self.screen_height - GROUND_MARGIN

    def _current_visual_size(self) -> tuple[int, int]:
        if not self.app.characters:
            return 60, 92
        character = self.app.characters[self.character_index % len(self.app.characters)]
        image = self._current_pose_image(character)
        return image.width(), image.height()

    def _window_x_limits_for_image(self) -> tuple[int, int]:
        image_width, _ = self._current_visual_size()
        image_left_offset = WINDOW_WIDTH // 2 - image_width // 2
        image_right_offset = WINDOW_WIDTH // 2 + (image_width + 1) // 2
        return -image_left_offset, self.screen_width - image_right_offset

    def _image_screen_bounds(self) -> tuple[float, float, float, float]:
        image_width, image_height = self._current_visual_size()
        image_left = self.pos_x + WINDOW_WIDTH // 2 - image_width // 2
        image_top = self.pos_y + PET_FOOT_Y - image_height
        return image_left, image_top, image_left + image_width, image_top + image_height

    # Rendering
    def _draw(self) -> None:
        self.canvas.delete("all")
        if self.app.characters:
            self._draw_current_image()
        else:
            self._draw_placeholder()

    def _draw_current_image(self) -> None:
        character = self.app.characters[self.character_index % len(self.app.characters)]
        image = self._current_pose_image(character)
        sway, climb_lift = self._image_offsets()
        center_y = PET_FOOT_Y - image.height() // 2
        self.canvas.create_image(WINDOW_WIDTH // 2 + sway, center_y + climb_lift, image=image, anchor="center")
        self._draw_animation_effect()

    def _image_offsets(self) -> tuple[int, int]:
        if self.is_sleeping:
            return 0, 0
        if self.is_dragging:
            phase = self.walk_frame % 12
            return (-1 if phase < 6 else 1), -1 if phase in (2, 3, 8, 9) else 0
        if self.landing_ticks > 0:
            squash = -1 if self.landing_ticks > 6 else 1 if self.landing_ticks > 3 else 0
            return 0, squash
        if self.behavior in CLIMB_BEHAVIORS:
            phase = self.walk_frame % 16
            sway = -2 if phase < 8 else 2
            climb_lift = -1 if phase in (2, 3, 10, 11) else 1 if phase in (6, 7, 14, 15) else 0
            return sway, climb_lift
        phase = self.walk_frame % 24
        return (-2 if phase < 8 else 0 if phase < 16 else 2), 0

    def _current_pose_image(self, character: CharacterImage) -> ImageTk.PhotoImage:
        return character.image_for(
            self._current_pose_name(),
            self.facing,
            use_back=self.behavior in CLIMB_BEHAVIORS,
            frame=self.walk_frame // 2,
        )

    def _current_pose_name(self) -> str:
        if self.is_sleeping:
            return "sleep"
        if self.is_dragging:
            return "drag"
        if self.feed_heart_ticks > 0:
            return "feed"
        if self.interaction_ticks > 0:
            return "interact"
        if self.behavior in CLIMB_BEHAVIORS:
            return "climb"
        if self.behavior == BEHAVIOR_REST:
            return "rest"
        if self.behavior == BEHAVIOR_JUMP:
            return "jump"
        if self.behavior == BEHAVIOR_FALL:
            return "fall"
        if self.behavior == BEHAVIOR_HANG:
            return "hang"
        if self.behavior in {BEHAVIOR_FOLLOW_MOUSE, BEHAVIOR_FOLLOW_PET}:
            return "follow"
        return "walk"

    def _has_pose_image(self, pose: str) -> bool:
        if not self.app.characters:
            return False
        character = self.app.characters[self.character_index % len(self.app.characters)]
        return pose in character.pose_images

    def _draw_placeholder(self) -> None:
        y = PET_FOOT_Y - 92
        phase = self.walk_frame % 24
        sway = 0 if self.is_sleeping else (-2 if phase < 8 else 0 if phase < 16 else 2)
        x = sway
        self.canvas.create_oval(34 + x, y, 94 + x, y + 60, fill="#f4bf7e", outline="#6c4d34", width=3)
        self.canvas.create_polygon(42 + x, y + 10, 56 + x, y - 8, 62 + x, y + 16, fill="#f4bf7e", outline="#6c4d34", width=3)
        self.canvas.create_polygon(70 + x, y + 16, 76 + x, y - 8, 90 + x, y + 10, fill="#f4bf7e", outline="#6c4d34", width=3)
        self.canvas.create_oval(49 + x, y + 27, 58 + x, y + 36, fill="#2f2924", outline="")
        self.canvas.create_oval(73 + x, y + 27, 82 + x, y + 36, fill="#2f2924", outline="")
        self.canvas.create_arc(52 + x, y + 39, 80 + x, y + 56, start=200, extent=140, style="arc", outline="#6b3a30", width=2)
        self.canvas.create_oval(44 + x, y + 60, 84 + x, y + 92, fill="#78a55a", outline="#465d35", width=3)
        self._draw_animation_effect()

    def _draw_animation_effect(self) -> None:
        scale = self._effect_scale()
        anchor_x, image_top = self._effect_anchor()
        if self.speech_ticks > 0:
            self._draw_speech_bubble(scale, anchor_x, image_top)
        if self.feed_heart_ticks > 0:
            lift = (24 - self.feed_heart_ticks) // 2
            heart_x = anchor_x + int(18 * scale)
            heart_y = image_top - int(12 * scale) - lift
            if self.speech_ticks > 0:
                heart_y = image_top - int(56 * scale) - lift
            heart_y = max(int(8 * scale), heart_y)
            self._draw_heart(heart_x, heart_y, scale)
        if self.interaction_ticks > 0:
            if not self._has_pose_image("interact"):
                lift = (36 - self.interaction_ticks) // 4
                heart_y = max(int(8 * scale), image_top - int(18 * scale) - lift)
                self._draw_heart(anchor_x, heart_y, scale)
            return
        if self.is_sleeping:
            offset = (self.walk_frame // 10) % 3
            self.canvas.create_text(94, 30 - offset, text="Z", fill="#4b617d", font=("Arial", 10, "bold"))
            self.canvas.create_text(106, 20 - offset, text="z", fill="#4b617d", font=("Arial", 8, "bold"))

    def _effect_scale(self) -> float:
        if not self.app.characters:
            return 1.0
        character = self.app.characters[self.character_index % len(self.app.characters)]
        image = self._current_pose_image(character)
        return max(0.6, min(1.0, image.height() / 70.0))

    def _effect_anchor(self) -> tuple[int, int]:
        image_width, image_height = self._current_visual_size()
        image_top = PET_FOOT_Y - image_height
        anchor_x = WINDOW_WIDTH // 2 + image_width // 8
        return anchor_x, image_top

    def _draw_heart(self, x: int, y: int, scale: float = 1.0) -> None:
        fill = "#ff5ca8"
        block = max(1, int(2 * scale))
        pattern = ("01100110", "11111111", "11111111", "01111110", "00111100", "00011000")
        start_x = x - (len(pattern[0]) * block) // 2
        start_y = y - (len(pattern) * block) // 2
        for row, line in enumerate(pattern):
            for col, value in enumerate(line):
                if value == "1":
                    x1 = start_x + col * block
                    y1 = start_y + row * block
                    self.canvas.create_rectangle(x1, y1, x1 + block, y1 + block, fill=fill, outline=fill)

    def _draw_speech_bubble(self, scale: float = 1.0, anchor_x: int = 64, image_top: int = 0) -> None:
        text = self._speech_display_text(self.speech_text or random.choice(SPEECH_PHRASES))
        lift = (48 - self.speech_ticks) // 4
        width = int(82 * scale)
        height = int(38 * scale)
        x_center = min(max(anchor_x, width // 2 + 4), WINDOW_WIDTH - width // 2 - 4)
        tail_height = int(12 * scale)
        gap = max(3, int(4 * scale))
        y_top = max(4, image_top - height - tail_height - gap - lift)
        x1, y1, x2, y2 = x_center - width // 2, y_top, x_center + width // 2, y_top + height
        tail_x = min(max(anchor_x - int(8 * scale), x1 + int(12 * scale)), x2 - int(12 * scale))
        tail_points = (
            tail_x - int(6 * scale),
            y2 - int(2 * scale),
            tail_x + int(7 * scale),
            y2 - int(1 * scale),
            tail_x - int(2 * scale),
            y2 + tail_height,
        )
        self.canvas.create_polygon(tail_points, fill="#ffffff", outline="")
        self.canvas.create_oval(x1, y1, x2, y2, fill="#ffffff", outline="")
        self.canvas.create_text(
            x_center,
            y1 + height // 2,
            text=text,
            fill="#2f2924",
            font=("Arial", max(7, int(8 * scale)), "bold"),
            width=max(48, int(62 * scale)),
            justify="center",
        )

    def _speech_display_text(self, text: str) -> str:
        if " " in text:
            return text.replace(" ", "\n", 1)
        if len(text) > 4:
            return f"{text[:4]}\n{text[4:]}"
        return text

    # UI callbacks
    def _refresh_character_menu(self) -> None:
        self.character_menu.delete(0, "end")
        if not self.app.characters:
            self.character_menu.add_command(label="No images", state="disabled")
            return
        for index, character in enumerate(self.app.characters):
            self.character_menu.add_command(
                label=f"{index + 1}. {character.name}",
                command=lambda selected=index: self._set_character(selected),
            )

    def _set_character(self, index: int) -> None:
        if self.app.characters:
            self.character_index = index
            self._draw()

    def _next_character(self) -> None:
        if self.app.characters:
            self._set_character((self.character_index + 1) % len(self.app.characters))

    def _reload_images(self) -> None:
        self.app.load_characters()
        self._refresh_character_menu()

    def _delete_current_character(self) -> None:
        if not self.app.characters:
            return
        character = self.app.characters[self.character_index % len(self.app.characters)]
        self.app.delete_character(character)

    def on_characters_reloaded(self) -> None:
        if self.app.characters:
            self.character_index %= len(self.app.characters)
        else:
            self.character_index = 0
        self._refresh_character_menu()
        self._draw()

    def _run_action(self, action: str) -> None:
        self.is_sleeping = action == "Sleep"
        if action == "Feed":
            self._show_feed_heart()
        self._draw()

    def _show_feed_heart(self) -> None:
        self.is_sleeping = False
        self.feed_heart_ticks = 24
        self.speech_ticks = 0

    def _show_random_speech(self) -> None:
        self.is_sleeping = False
        self.speech_text = random.choice(SPEECH_PHRASES)
        self.speech_ticks = 48
        self.feed_heart_ticks = 0

    def _click_reaction(self) -> None:
        if self.is_sleeping:
            return
        if random.random() < 0.5:
            self._show_feed_heart()
        else:
            self._show_random_speech()
        self._draw()

    def _pet_hover(self) -> None:
        if self.pet_cooldown > 0 or self.is_dragging or self.is_sleeping:
            return
        self.pet_cooldown = 24
        self._show_feed_heart()

    def _toggle_sleep(self) -> None:
        self.is_sleeping = not self.is_sleeping
        self._draw()

    def _open_menu(self, event: tk.Event) -> None:
        self.menu.tk_popup(event.x_root, event.y_root)

    def _start_drag(self, event: tk.Event) -> None:
        self.is_dragging = True
        self.drag_offset_x = event.x
        self.drag_offset_y = event.y
        self._click_reaction()

    def _drag(self, event: tk.Event) -> None:
        self.pos_x = event.x_root - self.drag_offset_x
        self.pos_y = event.y_root - self.drag_offset_y
        self._move_window()

    def _end_drag(self, _event: tk.Event) -> None:
        self.is_dragging = False
        self.behavior = BEHAVIOR_WALK
        self._start_fall()
        self._move_window()

    def _close_this_from_menu(self) -> None:
        if len(self.app.pets) <= MIN_PETS:
            return
        self.app.pets.remove(self)
        self.app.pet_count_var.set(len(self.app.pets))
        self.close()

    def close(self) -> None:
        self.destroy()


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import DamagochiApp
