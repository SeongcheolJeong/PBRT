from __future__ import annotations

import ast
import json
import math
import os
import re
import struct
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


NUMBER_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def dump_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")


def slugify(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)
    return cleaned.strip("_") or "mesh"


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def path_for_scene(scene_file: Path, target_file: Path) -> str:
    return os.path.relpath(target_file.resolve(), scene_file.parent.resolve())


def _parse_npy(data: bytes) -> list[float]:
    if data[:6] != b"\x93NUMPY":
        raise ValueError("Unsupported npy payload")

    major = data[6]
    if major == 1:
        header_len = struct.unpack("<H", data[8:10])[0]
        start = 10
    elif major in (2, 3):
        header_len = struct.unpack("<I", data[8:12])[0]
        start = 12
    else:
        raise ValueError(f"Unsupported npy version: {major}")

    header = ast.literal_eval(data[start : start + header_len].decode("latin1"))
    if header["fortran_order"]:
        raise ValueError("Fortran-order arrays are not supported")

    shape = header["shape"]
    if len(shape) != 1:
        raise ValueError("Only 1D arrays are supported")

    count = shape[0]
    descr = header["descr"]
    format_map = {
        "<f8": "d",
        "<f4": "f",
        "<i8": "q",
        "<i4": "i",
    }
    if descr not in format_map:
        raise ValueError(f"Unsupported dtype: {descr}")

    fmt = "<" + format_map[descr] * count
    raw = data[start + header_len :]
    return [float(value) for value in struct.unpack(fmt, raw)]


def load_npz_arrays(path: Path) -> dict[str, list[float]]:
    arrays: dict[str, list[float]] = {}
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            arrays[Path(name).stem] = _parse_npy(archive.read(name))
    return arrays


def interpolate_spectrum(
    wavelengths: list[float],
    values: list[float],
    start_nm: int,
    end_nm: int,
    step_nm: int,
) -> tuple[list[float], list[float]]:
    if len(wavelengths) != len(values):
        raise ValueError("Spectrum wavelength and value arrays must have equal length")
    if not wavelengths:
        raise ValueError("Spectrum arrays are empty")

    xs = wavelengths
    ys = values
    out_wavelengths: list[float] = []
    out_values: list[float] = []
    cursor = 0

    for wavelength in range(start_nm, end_nm + 1, step_nm):
        x = float(wavelength)
        out_wavelengths.append(x)
        if x < xs[0] or x > xs[-1]:
            out_values.append(0.0)
            continue

        while cursor + 1 < len(xs) and xs[cursor + 1] < x:
            cursor += 1

        if x == xs[cursor]:
            value = ys[cursor]
        elif cursor + 1 < len(xs):
            x0, x1 = xs[cursor], xs[cursor + 1]
            y0, y1 = ys[cursor], ys[cursor + 1]
            if x1 == x0:
                value = y0
            else:
                t = (x - x0) / (x1 - x0)
                value = y0 + t * (y1 - y0)
        else:
            value = ys[cursor]

        out_values.append(max(0.0, float(value)))

    return out_wavelengths, out_values


def write_spd(path: Path, wavelengths: Iterable[float], values: Iterable[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for wavelength, value in zip(wavelengths, values):
            handle.write(f"{wavelength:.1f} {value:.8f}\n")


def write_generated_spd(path: Path, fn) -> None:
    wavelengths = list(range(360, 831))
    values = [max(0.0, float(fn(wavelength))) for wavelength in wavelengths]
    write_spd(path, wavelengths, values)


def _extract_named_block(text: str, kind: str, name: str) -> str:
    pattern = re.compile(rf"{kind}\s+\"{re.escape(name)}\"\s*\{{")
    match = pattern.search(text)
    if not match:
        raise ValueError(f"Could not find {kind} \"{name}\" block")

    brace_index = text.find("{", match.start())
    depth = 0
    for index in range(brace_index, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[brace_index + 1 : index]
    raise ValueError(f"Unterminated block for {kind} \"{name}\"")


def _extract_array(block: str, typename: str, field_name: str) -> str:
    pattern = re.compile(
        rf"{re.escape(typename)}\[\]\s+{re.escape(field_name)}\s*=\s*\[(.*?)\]",
        re.S,
    )
    match = pattern.search(block)
    if not match:
        raise ValueError(f"Could not find array {typename}[] {field_name}")
    return match.group(1)


def _extract_material_id(block: str) -> str:
    match = re.search(r'custom string simulation:material_id = "([^"]+)"', block)
    return match.group(1) if match else "default_material"


def read_usd_text(path: Path) -> str:
    if path.suffix == ".usda":
        return path.read_text(encoding="utf-8")
    if path.suffix in {".usdc", ".usd"}:
        result = subprocess.run(
            ["usdcat", str(path)],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout
    raise ValueError(f"Unsupported USD extension: {path.suffix}")


@dataclass
class MeshData:
    name: str
    material_id: str
    points: list[tuple[float, float, float]]
    face_vertex_counts: list[int]
    face_vertex_indices: list[int]


def parse_usd_meshes(path: Path, lod_name: str = "LOD0") -> list[MeshData]:
    text = read_usd_text(path)
    scope_body = _extract_named_block(text, "def Scope", lod_name)
    meshes: list[MeshData] = []

    for match in re.finditer(r'def Mesh "([^"]+)"\s*\{', scope_body):
        mesh_name = match.group(1)
        mesh_body = _extract_named_block(scope_body[match.start() :], "def Mesh", mesh_name)
        counts_text = _extract_array(mesh_body, "int", "faceVertexCounts")
        indices_text = _extract_array(mesh_body, "int", "faceVertexIndices")
        points_text = _extract_array(mesh_body, "point3f", "points")
        counts = [int(value) for value in re.findall(r"-?\d+", counts_text)]
        indices = [int(value) for value in re.findall(r"-?\d+", indices_text)]
        point_values = [float(value) for value in NUMBER_RE.findall(points_text)]
        if len(point_values) % 3 != 0:
            raise ValueError(f"Point array for mesh {mesh_name} is malformed")
        points = [
            (point_values[i], point_values[i + 1], point_values[i + 2])
            for i in range(0, len(point_values), 3)
        ]
        meshes.append(
            MeshData(
                name=mesh_name,
                material_id=_extract_material_id(mesh_body),
                points=points,
                face_vertex_counts=counts,
                face_vertex_indices=indices,
            )
        )

    if not meshes:
        raise ValueError(f"No meshes found in {path} for scope {lod_name}")
    return meshes


def write_ascii_ply(path: Path, mesh: MeshData) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("ply\n")
        handle.write("format ascii 1.0\n")
        handle.write(f"comment material_id {mesh.material_id}\n")
        handle.write(f"element vertex {len(mesh.points)}\n")
        handle.write("property float x\n")
        handle.write("property float y\n")
        handle.write("property float z\n")
        handle.write(f"element face {len(mesh.face_vertex_counts)}\n")
        handle.write("property list uchar int vertex_indices\n")
        handle.write("end_header\n")
        for x, y, z in mesh.points:
            handle.write(f"{x:.6f} {y:.6f} {z:.6f}\n")

        offset = 0
        for count in mesh.face_vertex_counts:
            face = mesh.face_vertex_indices[offset : offset + count]
            offset += count
            handle.write(f"{count} {' '.join(str(index) for index in face)}\n")


def pbrt_trianglemesh(mesh: MeshData) -> str:
    indices = " ".join(str(index) for index in mesh.face_vertex_indices)
    points = " ".join(
        f"{x:.6f} {y:.6f} {z:.6f}" for x, y, z in mesh.points
    )
    return (
        'Shape "trianglemesh"\n'
        f'    "integer indices" [ {indices} ]\n'
        f'    "point3 P" [ {points} ]'
    )


def flatten_source_curve_refs(document: dict[str, Any]) -> list[dict[str, Any]]:
    return list(document.get("source_curve_refs", []))


def primary_curve_ref(document: dict[str, Any]) -> dict[str, Any]:
    refs = flatten_source_curve_refs(document)
    if not refs:
        raise ValueError(f"No source_curve_refs found in {document.get('id', '<unknown>')}")
    return refs[0]


def gaussian(center_nm: float, sigma_nm: float):
    def _inner(wavelength: float) -> float:
        exponent = -((wavelength - center_nm) ** 2) / (2.0 * sigma_nm * sigma_nm)
        return math.exp(exponent)

    return _inner


def flat(value: float):
    def _inner(_wavelength: float) -> float:
        return value

    return _inner
