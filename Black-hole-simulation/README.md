# Black Hole in Python

A real-time black hole made from numbers and characters. A GPU shader traces light rays bent by gravity around a Schwarzschild black hole with a glowing accretion disk. The result can be shown as smooth graphics or as text characters.

## Files

| File | Purpose |
|---|---|
| `black_hole.py` | Live window and MP4 export of the simulation |
| `requirements.txt` | Python dependencies |

## Requirements

- Python 3.9+
- A GPU/driver with OpenGL 3.3 support

```
pip install -r requirements.txt
```

## Usage

```
python black_hole.py            # live window
python black_hole.py --export   # writes black_hole.mp4 (1280x720, 30 fps, ~44.5 s)
```

### Live controls

| Key | Action |
|---|---|
| Space | Pause |
| A | Switch between characters and smooth |
| Arrow keys | Tilt (up/down) and zoom (left/right) |
| T | Restart the automatic camera tour |
| Esc | Quit |

## How it works

1. Each pixel fires a ray from the camera.
2. The ray is bent toward the black hole in small steps.
3. A ray that falls inside the horizon is black.
4. A ray that crosses the disk picks up colour, brighter and bluer where gas moves toward the camera.
5. Other rays show the starfield.
6. In character mode, the image is split into cells and each cell is drawn as a character chosen by its brightness.

## Customising

- Resolution and length: `W, H, DURATION, FPS` at the top of `black_hole.py`
- Camera path: the `TOUR` list (time, tilt, distance, roll, character amount)
- Character grid size: `vec2(160,60)` in the `POST` shader (more cells means finer text)

## Troubleshooting

- **Window won't open or shader error:** update your graphics driver, or confirm OpenGL 3.3 support.
- **Slow frame rate:** lower `W, H` or the loop limit (`500`) in the scene shader.
- **Headless machine:** `--export` uses an offscreen context, so it needs no display, but OpenGL (EGL or Mesa) must be installed.
