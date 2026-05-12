from __future__ import annotations

import ctypes
from dataclasses import dataclass
from pathlib import Path

from PIL import ImageTk

PoseImages = dict[str, list[ImageTk.PhotoImage]]


@dataclass(frozen=True)
class Surface:
    left: int
    right: int
    top: int
    title: str


@dataclass(frozen=True)
class WorkArea:
    left: int
    top: int
    right: int
    bottom: int


class RECT(ctypes.Structure):
    _fields_ = (
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    )


class CharacterImage:
    def __init__(
        self,
        path: Path,
        right_image: ImageTk.PhotoImage,
        left_image: ImageTk.PhotoImage,
        back_image: ImageTk.PhotoImage,
        pose_images: dict[str, PoseImages],
    ) -> None:
        self.path = path
        self.name = path.stem
        self.right_image = right_image
        self.left_image = left_image
        self.back_image = back_image
        self.pose_images = pose_images

    @property
    def width(self) -> int:
        return max(self.right_image.width(), self.left_image.width(), self.back_image.width())

    @property
    def height(self) -> int:
        return max(self.right_image.height(), self.left_image.height(), self.back_image.height())

    def image_for(
        self,
        pose: str,
        facing: int,
        use_back: bool = False,
        frame: int = 0,
    ) -> ImageTk.PhotoImage:
        pose_set = self.pose_images.get(pose)
        if not pose_set and pose == "sleep":
            pose_set = self.pose_images.get("rest")
        if pose_set:
            frames = self._frames_for_pose(pose_set, facing, use_back)
            if frames:
                return frames[frame % len(frames)]

        if use_back:
            return self.back_image
        if facing < 0:
            return self.left_image
        return self.right_image

    def _frames_for_pose(
        self,
        pose_set: PoseImages,
        facing: int,
        use_back: bool,
    ) -> list[ImageTk.PhotoImage] | None:
        if use_back and "back" in pose_set:
            return pose_set["back"]
        if facing < 0 and "left" in pose_set:
            return pose_set["left"]
        if facing >= 0 and "right" in pose_set:
            return pose_set["right"]
        return pose_set.get("right")
