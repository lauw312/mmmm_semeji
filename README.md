# Damagochi

Shimeji-style Windows desktop pet prototype.

## Run

```powershell
python main.py
```

## Controls

- Left drag: move the character
- Left double-click: switch to the next image
- Right-click: open menu
- Right-click `Settings...`: set how many pets are on screen
- Settings `Image size`: resize the character images
- Settings `Move speed`: control walking speed
- Settings `Apply`: apply pet count, image size, and speed

## Images

During development, character images are stored in:

```text
assets/characters
```

For the packaged exe, extra character images are stored next to the exe:

```text
Damagochi.exe
assets/characters
```

The exe includes the default characters. If `assets/characters` exists next to the exe, those images are loaded together with the bundled defaults. Files next to the exe override bundled files with the same name.

The app supports up to 10 selectable base characters. Use the right-click menu and choose `Add Image...`, or place supported files in `assets/characters` manually and choose `Reload Images`.

To delete an added character, right-click the pet and choose `Delete Current Image`. Built-in bundled characters cannot be deleted from the app.

Supported formats:

- PNG
- GIF
- JPG/JPEG
- WebP
- BMP
- PPM
- PGM

Optional direction images:

- `character_left.png`: used when walking left
- `character_right.png`: used when walking right
- `character_back.png`: used while climbing screen edges

If left/right files are missing, the app auto-flips the base image with Pillow.

Optional per-motion images can be managed per character with the same base name:

- `character_walk.png`
- `character_rest.png`
- `character_jump.png`
- `character_fall.png`
- `character_hang.png`
- `character_climb.png`
- `character_sleep.png`
- `character_feed.png`
- `character_interact.png`
- `character_follow.png`
- `character_drag.png`

Each motion can also have directional variants, such as `character_walk_left.png`, `character_walk_right.png`, or `character_climb_back.png`.

Numbered animation frames are also supported. Numbered frames override the single motion image for that motion:

```text
character_walk_1.png
character_walk_2.png
character_walk_3.png
```

Directional animation frames use the direction before the frame number:

```text
character_walk_left_1.png
character_walk_left_2.png
character_walk_right_1.png
character_walk_right_2.png
character_climb_back_1.png
character_climb_back_2.png
```

Up to 24 frames are loaded per motion/direction. If left frames are missing, the app mirrors the right/default frames.

Example character set:

```text
yejun6.png
yejun6_back.png
yejun6_rest.png
yejun6_feed.png
yejun6_walk_1.png
yejun6_walk_2.png
yejun6_walk_left_1.png
yejun6_walk_right_1.png
```

The base image is the file without a variant suffix, such as `yejun6.png`. Variant files must use the exact same base filename before the suffix.

Safety limits for added images:

- Maximum file size: 8 MB
- Maximum pixels: 4,000,000

## Current Features

- Borderless transparent always-on-top character window
- Smaller desktop character window
- Slower walking animation with bobbing, sway, and sleep effect
- Walks on the taskbar edge when the Windows taskbar is at the bottom
- Walks on the desktop and can climb onto the top edge of visible Windows windows
- Can climb up and down the left or right screen edge with a climbing motion
- Movement is clamped inside the visible screen
- Pets switch to `character_interact.png` and turn away when they get close
- Auto-flips images for left/right walking with Pillow
- Optional back-view image while climbing screen edges
- Up to 10 selectable character images
- Settings window can spawn 1 to 10 pets
- Default image size is 70x70 at 100%
- Settings window can resize character images from 50% to 200%
- Default movement speed is 4
- Settings window can control movement speed from 1 to 5
- Pressing `Apply` sets the number of pets to `Number of pets`
- No visible name/status labels around the image
- No floor shadow under the image
- Basic actions: `Feed`, `Play`, `Sleep / Wake`

## Code Layout

- `main.py`: app entry point
- `damagochi/app.py`: settings window and app-level pet/image management
- `damagochi/pet.py`: desktop pet window, movement, interaction, rendering
- `damagochi/assets.py`: character and motion image loading
- `damagochi/winapi.py`: Windows work area and visible window detection
- `damagochi/models.py`: shared data models
- `damagochi/constants.py`: shared constants
