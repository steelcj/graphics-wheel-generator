#!/usr/bin/env python3
"""
Emotion Wheel SVG Generator (v0.1.0)

Reads:
  - layout.yml
  - structure.yml
  - palette.yml
  - translations.yml

and produces a geometry-driven SVG emotion wheel.

This is a minimal skeleton intended as a starting point, not a finished renderer.
"""

import argparse
import math
import pathlib
import sys
from typing import Dict, Any

import yaml


# --------------------------------------------------------------------
# YAML loading
# --------------------------------------------------------------------

def load_yaml(path: pathlib.Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"YAML file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# --------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------

def build_ring_index_map(layout: Dict[str, Any]) -> Dict[str, int]:
    """
    Build mapping:
        ring_key -> ring_index

    Strategy:
      - read layout["rings"] dict
      - sort by inner_radius ascending
      - assign ring_index starting from 1 (r1, r2, r3, ...)
      - r0 is conceptually reserved for center
    """
    rings = layout.get("rings", {})
    if not isinstance(rings, dict) or not rings:
        raise ValueError("layout.yml is missing a non-empty 'rings' mapping")

    # (ring_key, ring_data)
    ring_list = sorted(
        rings.items(),
        key=lambda item: item[1].get("inner_radius", 0)
    )

    reserve_center = (
        layout.get("ring_indexing", {})
        .get("reserve_center_index", True)
    )
    start_index = 1 if reserve_center else 0

    ring_index_map: Dict[str, int] = {}
    for offset, (ring_key, _) in enumerate(ring_list):
        ring_index = start_index + offset
        ring_index_map[ring_key] = ring_index

    return ring_index_map


def polar_to_cartesian(cx: float, cy: float, radius: float, angle_degrees: float) -> (float, float):
    """
    Convert polar coordinates to cartesian, assuming:
      - cx, cy are the SVG center
      - angle_degrees is in logical degrees:
          0° = to the right
         90° = down
        -90° = up (12 o'clock)
    """
    theta = math.radians(angle_degrees)
    x = cx + radius * math.cos(theta)
    y = cy + radius * math.sin(theta)
    return x, y


def build_wedge_path(
    cx: float,
    cy: float,
    inner_radius: float,
    outer_radius: float,
    start_angle: float,
    end_angle: float
) -> str:
    """
    Build a simple wedge path (ring segment) as an SVG path 'd' string.

    This is a minimal implementation:
      - uses SVG arc commands
      - no corner rounding
    """

    # Large-arc flag: 1 if angle span > 180°
    angle_span = (end_angle - start_angle) % 360
    large_arc_flag = 1 if angle_span > 180 else 0
    sweep_flag = 1  # clockwise

    # Outer arc start/end
    x0_outer, y0_outer = polar_to_cartesian(cx, cy, outer_radius, start_angle)
    x1_outer, y1_outer = polar_to_cartesian(cx, cy, outer_radius, end_angle)

    # Inner arc start/end (reverse direction)
    x1_inner, y1_inner = polar_to_cartesian(cx, cy, inner_radius, end_angle)
    x0_inner, y0_inner = polar_to_cartesian(cx, cy, inner_radius, start_angle)

    # Construct path
    d = [
        f"M {x0_outer:.3f} {y0_outer:.3f}",  # move to outer start
        f"A {outer_radius:.3f} {outer_radius:.3f} 0 {large_arc_flag} {sweep_flag} {x1_outer:.3f} {y1_outer:.3f}",
        f"L {x1_inner:.3f} {y1_inner:.3f}",
        f"A {inner_radius:.3f} {inner_radius:.3f} 0 {large_arc_flag} {0 if sweep_flag == 1 else 1} {x0_inner:.3f} {y0_inner:.3f}",
        "Z",
    ]
    return " ".join(d)


# --------------------------------------------------------------------
# Core generation logic
# --------------------------------------------------------------------

def compute_segment_angles(structure: Dict[str, Any], layout: Dict[str, Any]) -> Dict[int, Dict[str, float]]:
    """
    Compute start/end angles for each segment_index based on:
      - structure.segment_order.count
      - structure.segment_order.start_angle_degrees
      - structure.segment_order.direction
    """
    seg_order = structure.get("segment_order", {})
    count = seg_order.get("count")
    if not count:
        raise ValueError("structure.yml: segment_order.count is required")

    start_angle = seg_order.get("start_angle_degrees", -90.0)
    direction = seg_order.get("direction", "clockwise")

    angle_per_segment = 360.0 / count
    angles: Dict[int, Dict[str, float]] = {}

    for s in range(count):
        base_start = start_angle + s * angle_per_segment
        base_end = base_start + angle_per_segment

        if direction == "clockwise":
            seg_start, seg_end = base_start, base_end
        else:
            # Counterclockwise: reverse the direction
            seg_start, seg_end = base_start, base_start - angle_per_segment

        angles[s] = {
            "start": seg_start,
            "end": seg_end,
        }

    return angles


def get_palette_for_slot(
    palette: Dict[str, Any],
    segment_index: int,
    ring_key: str
) -> Dict[str, Any]:
    """
    Look up palette entry for (segment_index, ring_key).
    Falls back to palette.defaults if needed.
    """
    segments = palette.get("segments", {})
    defaults = palette.get("defaults", {})

    key = f"seg_{segment_index}_{ring_key}"
    slot = segments.get(key, {})

    return {
        "fill": slot.get("fill", defaults.get("fill", "#cccccc")),
        "stroke": slot.get("stroke", defaults.get("stroke", "#000000")),
        "stroke_width": slot.get("stroke_width", defaults.get("stroke_width", 1.0)),
        "text_color": slot.get("text_color", defaults.get("text_color", "#000000")),
    }


def get_label_for_slot(
    translations: Dict[str, Any],
    segment_index: int,
    ring_key: str,
    lang: str = "en",
) -> str:
    """
    Look up label:
      seg_{segment_index}_{ring_key}_label
    """
    segments = translations.get("segments", {})
    key = f"seg_{segment_index}_{ring_key}_label"
    slot = segments.get(key, {})
    return slot.get(lang, "")


def generate_svg(
    layout: Dict[str, Any],
    structure: Dict[str, Any],
    palette: Dict[str, Any],
    translations: Dict[str, Any],
    lang: str = "en",
) -> str:
    """
    Generate a full SVG string for the emotion wheel.
    Minimal v0 implementation:
      - full wheel wedges for all rings/segments
      - simple centered labels (no rotation)
    """
    canvas = layout.get("canvas", {})
    width = canvas.get("width", 1200)
    height = canvas.get("height", 1200)
    background_color = canvas.get("background_color", "#ffffff")

    center = layout.get("center", {})
    cx = center.get("x", width / 2)
    cy = center.get("y", height / 2)

    ring_defs = layout.get("rings", {})
    if not ring_defs:
        raise ValueError("layout.yml must define 'rings'")

    ring_index_map = build_ring_index_map(layout)
    segment_angles = compute_segment_angles(structure, layout)

    # Debug options
    debug = layout.get("debug", {})
    show_center_dot = debug.get("show_center_dot", False)
    center_dot_radius = debug.get("center_dot_radius", 3)
    center_dot_color = debug.get("center_dot_color", "#000000")

    # Build SVG
    parts = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">')
    parts.append(f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{background_color}" />')

    # Optional center dot
    if show_center_dot:
        parts.append(
            f'  <circle cx="{cx}" cy="{cy}" r="{center_dot_radius}" fill="{center_dot_color}" />'
        )

    # Draw wedges for each ring and segment
    segments = structure.get("segments", [])
    for seg in segments:
        segment_index = seg.get("segment_index")
        if segment_index is None:
            continue

        angle_info = segment_angles.get(segment_index)
        if not angle_info:
            continue

        base_start = angle_info["start"]
        base_end = angle_info["end"]

        rings_for_segment = seg.get("rings", {})
        for ring_key, slot in rings_for_segment.items():
            ring_def = ring_defs.get(ring_key)
            if not ring_def:
                # Unknown ring; skip
                continue

            inner_radius = ring_def.get("inner_radius", 0)
            outer_radius = ring_def.get("outer_radius", inner_radius)
            label_radius = ring_def.get("label_radius", (inner_radius + outer_radius) / 2.0)

            # Optional angle padding
            gap_deg = layout.get("gaps", {}).get("angle_padding_degrees", 0.0)
            start_angle = base_start + (gap_deg / 2.0)
            end_angle = base_end - (gap_deg / 2.0)

            palette_slot = get_palette_for_slot(palette, segment_index, ring_key)
            fill = palette_slot["fill"]
            stroke = palette_slot["stroke"]
            stroke_width = palette_slot["stroke_width"]
            text_color = palette_slot["text_color"]

            ring_index = ring_index_map[ring_key]

            # Build wedge path
            path_d = build_wedge_path(cx, cy, inner_radius, outer_radius, start_angle, end_angle)
            wedge_id = f"ewheel--shape--wedge--r{ring_index}--s{segment_index}"

            parts.append(
                f'  <path id="{wedge_id}" d="{path_d}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" />'
            )

            # Label: use midpoint angle
            mid_angle = (start_angle + end_angle) / 2.0
            label_x, label_y = polar_to_cartesian(cx, cy, label_radius, mid_angle)
            label_text = get_label_for_slot(translations, segment_index, ring_key, lang=lang)

            label_id = f"ewheel--label--inner--r{ring_index}--s{segment_index}"

            # Very simple horizontally aligned text for now
            parts.append(
                f'  <text id="{label_id}" x="{label_x:.3f}" y="{label_y:.3f}" '
                f'text-anchor="middle" dominant-baseline="middle" '
                f'fill="{text_color}" font-size="{ring_def.get("font_size", 16)}">'
                f'{label_text}'
                f'</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------

def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate an Emotion Wheel SVG from YAML layout/structure/palette/translations."
    )
    parser.add_argument(
        "--config-dir",
        type=str,
        default=".",
        help="Directory containing layout.yml, structure.yml, palette.yml, translations.yml (default: current directory).",
    )
    parser.add_argument(
        "--lang",
        type=str,
        default="en",
        help="Language code for labels (default: en).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="emotion_wheel.svg",
        help="Output SVG file path (default: emotion_wheel.svg).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    config_dir = pathlib.Path(args.config_dir)

    layout_path = config_dir / "layout.yml"
    structure_path = config_dir / "structure.yml"
    palette_path = config_dir / "palette.yml"
    translations_path = config_dir / "translations.yml"

    try:
        layout = load_yaml(layout_path)["layout"]
        structure = load_yaml(structure_path)["structure"]
        palette = load_yaml(palette_path)["palette"]
        translations = load_yaml(translations_path)["translations"]
    except Exception as e:
        print(f"Error loading configuration: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        svg = generate_svg(layout, structure, palette, translations, lang=args.lang)
    except Exception as e:
        print(f"Error generating SVG: {e}", file=sys.stderr)
        sys.exit(1)

    output_path = pathlib.Path(args.output)
    output_path.write_text(svg, encoding="utf-8")
    print(f"SVG written to {output_path}")


if __name__ == "__main__":
    main()

