from pathlib import Path
import sys


def _user_image_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "assets" / "characters"
    return Path(__file__).resolve().parent.parent / "assets" / "characters"


def _asset_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parent.parent / "assets"


def _bundled_image_dir() -> Path | None:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets" / "characters"
    return None


TRANSPARENT_COLOR = "#ff00ff"
WINDOW_WIDTH = 128
WINDOW_HEIGHT = 196
GROUND_MARGIN = 50
TICK_MS = 80

MAX_IMAGES = 10
MAX_IMAGE_FILE_SIZE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 4_000_000
MAX_ANIMATION_FRAMES = 24
MIN_PETS = 1
MAX_PETS = 10

BASE_IMAGE_MAX_WIDTH = 70
BASE_IMAGE_MAX_HEIGHT = 70
MIN_IMAGE_SIZE_PERCENT = 50
MAX_IMAGE_SIZE_PERCENT = 200
MIN_SPEED = 1
MAX_SPEED = 5

IMAGE_DIR = _user_image_dir()
ASSET_DIR = _asset_dir()
SETTINGS_ICON_PATH = ASSET_DIR / "ui" / "settings_icon.png"
BUNDLED_IMAGE_DIR = _bundled_image_dir()
SUPPORTED_IMAGE_TYPES = {".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp", ".ppm", ".pgm"}
ALPHA_OPAQUE_THRESHOLD = 24

PET_FOOT_Y = 174
SURFACE_REFRESH_TICKS = 25
SPI_GETWORKAREA = 0x0030

BEHAVIOR_WALK = "walk"
BEHAVIOR_CLIMB_LEFT = "climb_left"
BEHAVIOR_CLIMB_RIGHT = "climb_right"
BEHAVIOR_REST = "rest"
BEHAVIOR_JUMP = "jump"
BEHAVIOR_FALL = "fall"
BEHAVIOR_HANG = "hang"
BEHAVIOR_FOLLOW_MOUSE = "follow_mouse"
BEHAVIOR_FOLLOW_PET = "follow_pet"

CLIMB_BEHAVIORS = {BEHAVIOR_CLIMB_LEFT, BEHAVIOR_CLIMB_RIGHT}

POSE_NAMES = (
    "walk",
    "rest",
    "jump",
    "fall",
    "hang",
    "climb",
    "sleep",
    "feed",
    "interact",
    "follow",
    "drag",
)

SPEECH_PHRASES = (
    "\u3141\u3141\u3141\u3141",
    "\u3141\u3141\u3141",
    "\u3141\u3141\u3141\u3141 \u3141\u3141\u3141",
    "\u3141 \u3141\u3141\u3141",
)
