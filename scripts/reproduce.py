"""Run the public demo, or verify the original course JPEGs supplied locally."""
from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import md5, sha1, sha256
from io import BytesIO
import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np
from PIL import Image, ImageDraw

from jpeg_dct import decode

ROOT = Path(__file__).resolve().parents[1]
FREQUENCIES = ((1, 1), (2, 2), (3, 3), (4, 4))


def demo_images(folder):
    """Generate one prior JPEG, a copy-move derivative, and a clean control."""
    folder.mkdir(parents=True, exist_ok=True)
    height, width = 704, 960
    yy, xx = np.mgrid[:height, :width]
    noise = np.random.default_rng(1701).normal(0, 3.7, (height, width))
    cloud = cv2.GaussianBlur(noise, (0, 0), 4) * 17
    rgb = np.stack([76 + xx / 65, 105 + yy / 95, 109 + xx / 76], axis=-1)
    textured = Image.fromarray(np.clip(rgb + (noise + cloud)[..., None], 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(textured)
    draw.rectangle((20, 22, 939, 679), outline="#D6C7AE", width=5)
    draw.text((58, 59), "Synthetic JPEG laboratory", fill="#E1E1DA")
    draw.line((48, 110, 913, 116), fill="#B5BAAF", width=2)
    draw.line((480, 155, 480, 651), fill="#9FAD9F", width=3)
    draw.ellipse((155, 316, 167, 325), fill="#91A49A")
    draw.line((162, 338, 187, 344), fill="#71877A", width=2)

    filenames = {key: folder / (key + ".jpg") for key in ("S1", "Q1", "Q2")}
    textured.save(filenames["S1"], quality=94, subsampling=0)
    with Image.open(filenames["S1"]) as first_jpeg:
        changed = first_jpeg.copy()
    source = (136, 304, 216, 384)
    target = (560, 424)
    changed.paste(changed.crop(source), target)
    changed.save(filenames["Q1"], quality=100, subsampling=0)
    textured.save(filenames["Q2"], quality=100, subsampling=0)

    pair = {"id": "known-copy", "first": [176, 344], "second": [600, 464], "size": 48}
    truth = {
        "Q1": {"operation": "JPEG recompression and copy-move", "source_box": source,
               "destination_top_left": target, "box_convention": "right and bottom excluded"},
        "Q2": {"operation": "single JPEG save of the synthetic input"},
    }
    (folder / "truth.json").write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")
    return filenames, {"Q1": [pair], "Q2": [pair]}


def case_images(directory):
    manifest = json.loads((ROOT / "case_manifest.json").read_text(encoding="utf-8"))
    paths = {}
    for item in manifest["files"]:
        matches = list(directory.rglob(item["filename"]))
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {item['filename']} under {directory}")
        path = matches[0]
        if sha256(path.read_bytes()).hexdigest().upper() != item["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {path}")
        paths[item["id"]] = path
    return paths, manifest["pairs"]


def extract_header(raw):
    """Return ordered JPEG markers and positions before the first entropy scan."""
    labels = {0xC0: "SOF0", 0xC4: "DHT", 0xDB: "DQT", 0xDD: "DRI", 0xDA: "SOS"}
    offset = 2
    markers = []
    while offset + 4 < len(raw) and raw[offset] == 255:
        marker = raw[offset + 1]
        length = int.from_bytes(raw[offset + 2:offset + 4], "big")
        name = f"APP{marker - 224}" if 224 <= marker <= 239 else labels.get(marker, hex(marker))
        markers.append({"marker": name, "offset": offset, "segment_length": length})
        if marker == 0xDA:
            return markers
        offset += length + 2
    raise ValueError("Missing or malformed JPEG scan header")


def patch_stats(rgb, pair):
    height, width = rgb.shape[:2]
    size = pair["size"]

    def window(array, center):
        left, top = (center[0] - size // 2, center[1] - size // 2)
        if not (0 <= left <= width - size and 0 <= top <= height - size):
            raise ValueError(f"Patch is outside the image: {center}")
        return array[top:top + size, left:left + size]

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype("float32")
    residual = gray - cv2.GaussianBlur(gray, (0, 0), 1)
    a, b = (window(rgb, pair[k]) for k in ("first", "second"))
    first, second = (window(residual, pair[k]) for k in ("first", "second"))
    corr = np.corrcoef(first.ravel(), second.ravel())[0, 1] if first.std() and second.std() else np.nan
    return int(np.all(a == b, axis=-1).sum()), float(corr)


def plot_histograms(counts, output):
    ids = [name for name in ("Q1", "Q2", "S1") if name in counts]
    fig, axes = plt.subplots(len(ids), 3, sharex=True, figsize=(11, 2.7 * len(ids)), squeeze=False,
                             layout="constrained")
    bins = list(range(-20, 21))
    for name, row in zip(ids, axes):
        for (u, v), ax in zip(FREQUENCIES[:3], row):
            table = counts[name][u, v]
            ax.bar(bins, [table[value] for value in bins], width=0.9, color="#26678a")
            ax.set_yscale("log")
            ax.set_title(f"{name}  AC({u},{v})", loc="left")
            ax.grid(axis="y", alpha=.25)
            ax.set_xlabel("Quantized coefficient")
            ax.set_ylabel("8 x 8 blocks")
    fig.savefig(output, dpi=145)
    plt.close(fig)


def run(paths, pairs, output):
    output.mkdir(parents=True, exist_ok=True)
    counts = {}
    metadata = {}
    with (output / "dct-counts.csv").open("w", encoding="utf-8", newline="") as fc, \
         (output / "patch-comparison.csv").open("w", encoding="utf-8", newline="") as fp:
        frequency_rows = csv.writer(fc)
        pair_rows = csv.writer(fp)
        frequency_rows.writerow(("image", "u", "v", "quantization_step", "coefficient", "blocks"))
        pair_rows.writerow(("image", "pair", "x1", "y1", "x2", "y2", "side_px", "equal_rgb", "highpass_correlation"))
        for name, path in paths.items():
            raw = path.read_bytes()
            coeff, quant, mae = decode(raw)
            image = Image.open(BytesIO(raw))
            exif = image.getexif()
            camera = exif.get_ifd(34665)
            metadata[name] = {
                "filename": path.name, "size_bytes": len(raw), "size_pixels": image.size,
                "md5": md5(raw).hexdigest(), "sha1": sha1(raw).hexdigest(),
                "sha256": sha256(raw).hexdigest(), "make": exif.get(271), "model": exif.get(272),
                "software": exif.get(305), "date_time": exif.get(306),
                "date_time_original": camera.get(36867), "jpeg_markers": extract_header(raw),
                "num_luminance_blocks": int(coeff.shape[0] * coeff.shape[1]),
                "block_mean_validation_mae": float(mae), "luminance_quant_table": quant.tolist(),
            }
            counts[name] = {}
            for u, v in FREQUENCIES:
                counter = Counter(map(int, coeff[:, :, u * 8 + v].ravel()))
                counts[name][u, v] = counter
                frequency_rows.writerows((name, u, v, quant[u, v], value, n)
                                         for value, n in sorted(counter.items()))
            rgb = np.asarray(image.convert("RGB"))
            for pair in pairs.get(name, ()):
                equal, corr = patch_stats(rgb, pair)
                pair_rows.writerow((name, pair["id"], *pair["first"], *pair["second"],
                                    pair["size"], equal, f"{corr:.6f}"))
            print(f"{name}: {metadata[name]['num_luminance_blocks']:,} luminance blocks")
    (output / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_histograms(counts, output / "dct-histograms.png")


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--case-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        paths, pairs = demo_images(args.output / "input") if args.demo else case_images(args.case_dir)
        run(paths, pairs, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()

