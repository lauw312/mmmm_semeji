from __future__ import annotations

import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .assets import CharacterLoader
from .constants import (
    BASE_IMAGE_MAX_HEIGHT,
    BASE_IMAGE_MAX_WIDTH,
    IMAGE_DIR,
    MAX_ANIMATION_FRAMES,
    MAX_IMAGE_FILE_SIZE_BYTES,
    MAX_IMAGE_SIZE_PERCENT,
    MAX_IMAGES,
    MAX_IMAGE_PIXELS,
    MAX_PETS,
    MAX_SPEED,
    MIN_IMAGE_SIZE_PERCENT,
    MIN_PETS,
    MIN_SPEED,
    POSE_NAMES,
    SETTINGS_ICON_PATH,
    SUPPORTED_IMAGE_TYPES,
)
from .models import CharacterImage, WorkArea
from .winapi import get_work_area
from PIL import Image, UnidentifiedImageError


class DamagochiApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.withdraw()
        self.title("Damagochi")

        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        self.characters: list[CharacterImage] = []
        self.pets: list["PetWindow"] = []
        self.pet_count_var = tk.IntVar(value=1)
        self.image_size_var = tk.IntVar(value=100)
        self.speed_var = tk.IntVar(value=4)
        self.settings_window: tk.Toplevel | None = None
        self.settings_icon: tk.PhotoImage | None = None
        self.settings_menu_icon: tk.PhotoImage | None = None
        self.screen_width = self.winfo_screenwidth()
        self.screen_height = self.winfo_screenheight()
        self.work_area: WorkArea = get_work_area(self.screen_width, self.screen_height)
        self.loader = CharacterLoader(self)

        self._load_settings_icons()
        self.load_characters()
        self.set_pet_count(1)

    def _load_settings_icons(self) -> None:
        try:
            self.settings_icon = tk.PhotoImage(file=SETTINGS_ICON_PATH)
            self.settings_menu_icon = self.settings_icon.subsample(6, 6)
        except tk.TclError:
            self.settings_icon = None
            self.settings_menu_icon = None

    def load_characters(self) -> None:
        max_width, max_height = self._image_bounds()
        self.characters = self.loader.load(max_width, max_height)
        for pet in self.pets:
            pet.on_characters_reloaded()

    def _image_bounds(self) -> tuple[int, int]:
        percent = max(MIN_IMAGE_SIZE_PERCENT, min(MAX_IMAGE_SIZE_PERCENT, self.image_size_var.get()))
        return (
            min(108, BASE_IMAGE_MAX_WIDTH * percent // 100),
            min(106, BASE_IMAGE_MAX_HEIGHT * percent // 100),
        )

    def set_pet_count(self, count: int) -> None:
        from .pet import PetWindow

        count = max(MIN_PETS, min(MAX_PETS, int(count)))
        self.pet_count_var.set(count)
        while len(self.pets) < count:
            self.pets.append(PetWindow(self, pet_id=len(self.pets) + 1))
        while len(self.pets) > count:
            self.pets.pop().close()

    def apply_settings(self) -> None:
        self.image_size_var.set(max(MIN_IMAGE_SIZE_PERCENT, min(MAX_IMAGE_SIZE_PERCENT, self.image_size_var.get())))
        self.speed_var.set(max(MIN_SPEED, min(MAX_SPEED, self.speed_var.get())))
        self.set_pet_count(self.pet_count_var.get())
        self.load_characters()
        for pet in self.pets:
            pet.apply_speed()

    def add_image(self) -> None:
        self.load_characters()
        if len(self.characters) >= MAX_IMAGES:
            messagebox.showinfo("Damagochi", f"Image limit reached: {MAX_IMAGES}")
            return

        source = filedialog.askopenfilename(
            title="Add character image",
            filetypes=(
                ("Supported images", "*.png *.gif *.jpg *.jpeg *.webp *.bmp *.ppm *.pgm"),
                ("PNG", "*.png"),
                ("JPEG", "*.jpg *.jpeg"),
                ("WebP", "*.webp"),
                ("GIF", "*.gif"),
                ("All files", "*.*"),
            ),
        )
        if not source:
            return

        source_path = Path(source)
        if source_path.suffix.lower() not in SUPPORTED_IMAGE_TYPES:
            messagebox.showerror("Damagochi", "Unsupported image format.")
            return
        if not self._validate_image(source_path):
            return

        shutil.copy2(source_path, self._unique_target_path(source_path))
        self.load_characters()

    def delete_character(self, character: CharacterImage) -> bool:
        try:
            character_path = character.path.resolve()
            image_dir = IMAGE_DIR.resolve()
            character_path.relative_to(image_dir)
        except ValueError:
            messagebox.showinfo("Damagochi", "Built-in characters cannot be deleted.")
            return False

        if not messagebox.askyesno("Damagochi", f"Delete {character.name}?"):
            return False

        deleted = False
        for path in self._character_file_set(character.path):
            try:
                path.unlink()
                deleted = True
            except FileNotFoundError:
                continue
            except OSError:
                messagebox.showerror("Damagochi", f"Could not delete {path.name}.")
                return False

        if deleted:
            self.load_characters()
        return deleted

    def _character_file_set(self, path: Path) -> list[Path]:
        suffixes = ["", "_left", "_right", "_back"]
        for pose in POSE_NAMES:
            suffixes.extend((f"_{pose}", f"_{pose}_left", f"_{pose}_right", f"_{pose}_back"))
            for frame in range(1, MAX_ANIMATION_FRAMES + 1):
                suffixes.extend(
                    (
                        f"_{pose}_{frame}",
                        f"_{pose}_left_{frame}",
                        f"_{pose}_right_{frame}",
                        f"_{pose}_back_{frame}",
                    )
                )
        return [path.with_name(f"{path.stem}{suffix}{path.suffix}") for suffix in suffixes]

    def _validate_image(self, path: Path) -> bool:
        try:
            if path.stat().st_size > MAX_IMAGE_FILE_SIZE_BYTES:
                messagebox.showerror("Damagochi", "Image file is too large.")
                return False
            with Image.open(path) as image:
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    messagebox.showerror("Damagochi", "Image dimensions are too large.")
                    return False
                image.verify()
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
            messagebox.showerror("Damagochi", "Could not read this image safely.")
            return False
        return True

    def _unique_target_path(self, source_path: Path) -> Path:
        base_name = source_path.stem or "character"
        suffix = source_path.suffix.lower()
        candidate = IMAGE_DIR / f"{base_name}{suffix}"
        counter = 2
        while candidate.exists():
            candidate = IMAGE_DIR / f"{base_name}-{counter}{suffix}"
            counter += 1
        return candidate

    def show_settings(self) -> None:
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.lift()
            self.settings_window.focus_force()
            return

        window = tk.Toplevel(self)
        self.settings_window = window
        window.title("Damagochi Settings")
        if self.settings_icon:
            window.iconphoto(False, self.settings_icon)
        window.resizable(False, False)
        window.attributes("-topmost", True)
        window.protocol("WM_DELETE_WINDOW", self._close_settings)

        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)

        self._add_spinbox(frame, "Number of pets", self.pet_count_var, MIN_PETS, MAX_PETS, 0)
        self._add_spinbox(frame, "Image size", self.image_size_var, MIN_IMAGE_SIZE_PERCENT, MAX_IMAGE_SIZE_PERCENT, 1, 5)
        self._add_spinbox(frame, "Move speed", self.speed_var, MIN_SPEED, MAX_SPEED, 2)

        ttk.Label(frame, text=f"Images: {len(self.characters)}/{MAX_IMAGES}").grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(10, 0),
        )

        button_row = ttk.Frame(frame)
        button_row.grid(row=4, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(button_row, text="Apply", command=self.apply_settings).pack(side="left", padx=(0, 6))
        ttk.Button(button_row, text="Close", command=self._close_settings).pack(side="left")

    def _add_spinbox(
        self,
        frame: ttk.Frame,
        label: str,
        variable: tk.IntVar,
        min_value: int,
        max_value: int,
        row: int,
        increment: int = 1,
    ) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=(10 if row else 0, 0))
        spinbox = ttk.Spinbox(
            frame,
            from_=min_value,
            to=max_value,
            increment=increment,
            textvariable=variable,
            width=6,
            justify="center",
        )
        spinbox.grid(row=row, column=1, padx=(12, 0), sticky="e", pady=(10 if row else 0, 0))

    def _close_settings(self) -> None:
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.destroy()
        self.settings_window = None

    def quit_all(self) -> None:
        for pet in list(self.pets):
            pet.close()
        self.pets.clear()
        self.destroy()


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pet import PetWindow
