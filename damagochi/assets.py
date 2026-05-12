from __future__ import annotations

import tkinter as tk
from pathlib import Path

from PIL import Image, ImageOps, ImageTk

from .constants import (
    ALPHA_OPAQUE_THRESHOLD,
    BUNDLED_IMAGE_DIR,
    IMAGE_DIR,
    MAX_ANIMATION_FRAMES,
    MAX_IMAGE_FILE_SIZE_BYTES,
    MAX_IMAGE_PIXELS,
    MAX_IMAGES,
    POSE_NAMES,
    SUPPORTED_IMAGE_TYPES,
)
from .models import CharacterImage, PoseImages


class CharacterLoader:
    def __init__(self, master: tk.Misc) -> None:
        self.master = master

    def load(self, max_width: int, max_height: int) -> list[CharacterImage]:
        files = self._character_files()[:MAX_IMAGES]

        loaded: list[CharacterImage] = []
        for path in files:
            try:
                loaded.append(self._load_character_set(path, max_width, max_height))
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
        return loaded

    def _character_files(self) -> list[Path]:
        files_by_name: dict[str, Path] = {}
        for image_dir in self._image_dirs():
            for path in sorted(image_dir.iterdir()):
                if (
                    path.is_file()
                    and path.suffix.lower() in SUPPORTED_IMAGE_TYPES
                    and not self._is_variant(path)
                ):
                    files_by_name[path.name.lower()] = path
        return list(files_by_name.values())

    def _image_dirs(self) -> list[Path]:
        dirs: list[Path] = []
        if BUNDLED_IMAGE_DIR and BUNDLED_IMAGE_DIR.exists():
            dirs.append(BUNDLED_IMAGE_DIR)
        if IMAGE_DIR.exists():
            dirs.append(IMAGE_DIR)
        return dirs

    def _is_variant(self, path: Path) -> bool:
        stem = path.stem.lower()
        suffixes = ["_left", "_right", "_back"]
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
        return stem.endswith(tuple(suffixes))

    def _load_character_set(self, path: Path, max_width: int, max_height: int) -> CharacterImage:
        right_path = self._variant_path(path, "right") or path
        left_path = self._variant_path(path, "left")
        back_path = self._variant_path(path, "back")

        right_pil = self._open_fit_image(right_path, max_width, max_height)
        left_pil = (
            self._open_fit_image(left_path, max_width, max_height)
            if left_path
            else ImageOps.mirror(right_pil)
        )
        back_pil = (
            self._open_fit_image(back_path, max_width, max_height)
            if back_path
            else right_pil
        )

        return CharacterImage(
            path=path,
            right_image=ImageTk.PhotoImage(right_pil, master=self.master),
            left_image=ImageTk.PhotoImage(left_pil, master=self.master),
            back_image=ImageTk.PhotoImage(back_pil, master=self.master),
            pose_images=self._load_pose_images(path, max_width, max_height),
        )

    def _load_pose_images(
        self,
        path: Path,
        max_width: int,
        max_height: int,
    ) -> dict[str, PoseImages]:
        pose_images: dict[str, PoseImages] = {}
        for pose in POSE_NAMES:
            right_paths = self._variant_paths(path, pose)
            specific_right_paths = self._variant_paths(path, f"{pose}_right")
            if specific_right_paths:
                right_paths = specific_right_paths
            left_paths = self._variant_paths(path, f"{pose}_left")
            back_paths = self._variant_paths(path, f"{pose}_back")
            if not any((right_paths, left_paths, back_paths)):
                continue

            images: PoseImages = {}
            right_pils: list[Image.Image] = []
            if right_paths:
                right_pils = [self._open_fit_image(frame_path, max_width, max_height) for frame_path in right_paths]
                images["right"] = [ImageTk.PhotoImage(frame, master=self.master) for frame in right_pils]
            if left_paths:
                left_pils = [self._open_fit_image(frame_path, max_width, max_height) for frame_path in left_paths]
                images["left"] = [ImageTk.PhotoImage(frame, master=self.master) for frame in left_pils]
            elif right_pils:
                images["left"] = [ImageTk.PhotoImage(ImageOps.mirror(frame), master=self.master) for frame in right_pils]
            if back_paths:
                back_pils = [self._open_fit_image(frame_path, max_width, max_height) for frame_path in back_paths]
                images["back"] = [ImageTk.PhotoImage(frame, master=self.master) for frame in back_pils]
            elif right_pils:
                images["back"] = images["right"]
            pose_images[pose] = images
        return pose_images

    def _variant_path(self, path: Path, suffix: str) -> Path | None:
        candidate = path.with_name(f"{path.stem}_{suffix}{path.suffix}")
        return candidate if candidate.exists() else None

    def _variant_paths(self, path: Path, suffix: str) -> list[Path]:
        numbered_paths = [
            candidate
            for frame in range(1, MAX_ANIMATION_FRAMES + 1)
            if (candidate := path.with_name(f"{path.stem}_{suffix}_{frame}{path.suffix}")).exists()
        ]
        if numbered_paths:
            return numbered_paths
        single_path = self._variant_path(path, suffix)
        return [single_path] if single_path else []

    def _open_fit_image(self, path: Path, max_width: int, max_height: int) -> Image.Image:
        if path.stat().st_size > MAX_IMAGE_FILE_SIZE_BYTES:
            raise ValueError("image file is too large")

        with Image.open(path) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                raise ValueError("image dimensions are too large")
            image.load()
            return self._fit_image(image.convert("RGBA"), max_width, max_height)

    def _fit_image(self, image: Image.Image, max_width: int, max_height: int) -> Image.Image:
        image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        return self._remove_alpha_fringe(image.copy())

    def _remove_alpha_fringe(self, image: Image.Image) -> Image.Image:
        if image.mode != "RGBA":
            return image
        red, green, blue, alpha = image.split()
        # The transparent top-level window uses a chroma key, so keep the mask
        # binary while preserving low-alpha outline pixels created by resizing.
        alpha = alpha.point(lambda value: 255 if value >= ALPHA_OPAQUE_THRESHOLD else 0)
        image = Image.merge("RGBA", (red, green, blue, alpha))
        image.putalpha(alpha)
        return image
