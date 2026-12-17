import os
import numpy as np
import bpy


def _save_and_load_rgba(name, rgba_uint8, tex_dir):
    """Save an HxWx4 uint8 numpy array (top-down) to PNG and load/pack in Blender."""
    os.makedirs(tex_dir, exist_ok=True)
    filepath = os.path.join(tex_dir, f"{name}.png")
    h, w, _ = rgba_uint8.shape

    # Blender images are stored bottom-up in float32 [0..1]
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    flipped = np.flipud(rgba_uint8).astype(np.float32) / 255.0
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = filepath
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_qr_sticker(tex_dir):
    """Generate a realistic dark-blue/white QR code sticker matching reference Photo 1."""
    w, h = 256, 384
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :, 3] = 255

    # Dark navy-slate blue background matching reference sticker
    img[:, :, 0] = 52
    img[:, :, 1] = 66
    img[:, :, 2] = 98

    # Subtle rounded border highlight
    img[6:h-6, 6:w-6, 0] = 44
    img[6:h-6, 6:w-6, 1] = 58
    img[6:h-6, 6:w-6, 2] = 90

    # Top tiny text lines (white)
    for row_y, x1, x2 in [(32, 36, 220), (46, 52, 204), (60, 74, 182)]:
        img[row_y:row_y+6, x1:x2, :3] = 225

    # White QR container box in center
    qx0, qy0, qsize = 44, 92, 168
    img[qy0:qy0+qsize, qx0:qx0+qsize, :3] = 246

    # Deterministic 21x21 QR pattern
    rng = np.random.default_rng(42)
    grid = (rng.random((21, 21)) > 0.48).astype(np.uint8)

    # Finder patterns (top-left, top-right, bottom-left)
    def draw_finder(r0, c0):
        grid[r0:r0+7, c0:c0+7] = 1
        grid[r0+1:r0+6, c0+1:c0+6] = 0
        grid[r0+2:r0+5, c0+2:c0+5] = 1

    draw_finder(0, 0)
    draw_finder(0, 14)
    draw_finder(14, 0)
    # Separator white borders
    grid[7, 0:8] = 0
    grid[0:8, 7] = 0
    grid[7, 13:21] = 0
    grid[0:8, 13] = 0
    grid[13, 0:8] = 0
    grid[13:21, 7] = 0

    cell = 7
    pad = 10
    for r in range(21):
        for c in range(21):
            if grid[r, c]:
                y1 = qy0 + pad + r * cell
                x1 = qx0 + pad + c * cell
                img[y1:y1+cell, x1:x1+cell, :3] = 22

    # Bottom white text lines & small white logo dot
    for row_y, x1, x2 in [(284, 34, 222), (300, 48, 208), (316, 62, 194), (342, 86, 170)]:
        img[row_y:row_y+6, x1:x2, :3] = 228

    return _save_and_load_rgba("tex_qr_sticker", img, tex_dir)


def generate_notice_paper(name, tex_dir, lines=6, has_box=False, seed=10):
    """Generate a realistic printed A4 paper wall notice."""
    w, h = 512, 384
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 4), dtype=np.uint8) * 242
    img[:, :, 3] = 255
    # Slight warm paper tone + micro paper grain
    noise = rng.integers(-4, 5, size=(h, w, 1))
    img[:, :, 0] = np.clip(244 + noise[:, :, 0], 0, 255)
    img[:, :, 1] = np.clip(241 + noise[:, :, 0], 0, 255)
    img[:, :, 2] = np.clip(234 + noise[:, :, 0], 0, 255)

    # Subtle outer border frame if has_box
    if has_box:
        img[24:28, 28:w-28, :3] = 70
        img[h-28:h-24, 28:w-28, :3] = 70
        img[24:h-24, 28:32, :3] = 70
        img[24:h-24, w-32:w-28, :3] = 70

    # Header bar / title text
    img[64:76, 86:w-86, :3] = 45
    img[92:102, 110:w-110, :3] = 60

    # Body text lines (broken into word-like blocks)
    y = 136
    for i in range(lines):
        x = 64
        end_x = w - 64 - (80 if i == lines - 1 else 0)
        while x < end_x:
            word_w = int(rng.integers(18, 62))
            if x + word_w > end_x:
                word_w = end_x - x
            if word_w > 8:
                img[y:y+8, x:x+word_w, :3] = 52
            x += word_w + int(rng.integers(8, 16))
        y += 24
        if y > h - 60:
            break

    # Footer signature line
    img[h-56:h-50, w-190:w-64, :3] = 85
    return _save_and_load_rgba(name, img, tex_dir)


def generate_door_notice(tex_dir):
    """Generate a vertical poster/notice with small dark graphic block for the back door."""
    w, h = 256, 360
    rng = np.random.default_rng(77)
    img = np.ones((h, w, 4), dtype=np.uint8) * 238
    img[:, :, 3] = 255
    img[:, :, 2] = 232

    # Dark header band
    img[22:54, 22:w-22, :3] = 42
    img[32:44, 48:w-48, :3] = 235

    # Text block
    for r in range(74, 170, 18):
        img[r:r+7, 28:w-28 - int(rng.integers(0, 45)), :3] = 55

    # Diagram / floorplan / icon box
    img[185:315, 34:w-34, :3] = 65
    img[193:307, 42:w-42, :3] = 215
    img[210:290, 60:w-60, :3] = 48
    img[225:275, 76:w-76, :3] = 190
    img[240:260, 96:w-96, :3] = 35

    return _save_and_load_rgba("tex_door_notice", img, tex_dir)


def generate_all_textures(tex_dir):
    """Generate and pack all needed textures, returning a dict of bpy.types.Image."""
    return {
        "qr_sticker": generate_qr_sticker(tex_dir),
        "notice_security": generate_notice_paper("tex_notice_security", tex_dir, lines=5, has_box=False, seed=11),
        "notice_front": generate_notice_paper("tex_notice_front", tex_dir, lines=7, has_box=True, seed=22),
        "notice_door": generate_door_notice(tex_dir),
    }
