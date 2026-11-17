"""Gaussian output parsing and conservative bond inference."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import math
import re

_ELEMENTS = {
    1: "H", 2: "He", 3: "Li", 4: "Be", 5: "B", 6: "C", 7: "N", 8: "O",
    9: "F", 10: "Ne", 11: "Na", 12: "Mg", 13: "Al", 14: "Si", 15: "P",
    16: "S", 17: "Cl", 18: "Ar", 19: "K", 20: "Ca", 35: "Br", 53: "I",
}
_RADII = {
    "H": 0.31, "B": 0.84, "C": 0.76, "N": 0.71, "O": 0.66, "F": 0.57,
    "Si": 1.11, "P": 1.07, "S": 1.05, "Cl": 1.02, "Br": 1.20, "I": 1.39,
}
_MAX_VALENCE = {"H": 1, "B": 3, "C": 4, "N": 3, "O": 2, "F": 1,
                "Si": 4, "P": 5, "S": 6, "Cl": 1, "Br": 1, "I": 1}


class GaussianParseError(ValueError):
    pass


@dataclass(slots=True)
class Atom:
    symbol: str
    x: float
    y: float
    z: float


@dataclass(slots=True)
class GaussianData:
    path: Path
    charge: int
    multiplicity: int
    atoms: list[Atom]
    frequencies: list[float] = field(default_factory=list)
    model_chemistry: str = ""
    bonds: dict[str, int] = field(default_factory=dict)
    normal_termination: bool = False
    electronic_energy: float | None = None

    @property
    def imaginary_frequencies(self) -> list[float]:
        return [value for value in self.frequencies if value < 0]


def detect_role(path: Path) -> str:
    name = path.stem.lower()
    if name.startswith(("reag", "reactant")):
        return "Reactant"
    if name.startswith(("prod", "product")):
        return "Product"
    if name.startswith(("ts", "transition")):
        return "TS"
    return "Unassigned"


def _last_geometry(lines: list[str]) -> list[Atom]:
    geometries: list[list[Atom]] = []
    i = 0
    while i < len(lines):
        if "Standard orientation:" not in lines[i] and "Input orientation:" not in lines[i]:
            i += 1
            continue
        i += 1
        dashes = 0
        while i < len(lines):
            if re.match(r"\s*-{5,}\s*$", lines[i]):
                dashes += 1
                i += 1
                if dashes == 2:
                    break
            else:
                i += 1
        atoms: list[Atom] = []
        while i < len(lines) and not re.match(r"\s*-{5,}\s*$", lines[i]):
            cols = lines[i].split()
            if len(cols) >= 6 and cols[0].isdigit() and cols[1].isdigit():
                number = int(cols[1])
                symbol = _ELEMENTS.get(number)
                if symbol:
                    atoms.append(Atom(symbol, float(cols[-3]), float(cols[-2]), float(cols[-1])))
            i += 1
        if atoms:
            geometries.append(atoms)
    return geometries[-1] if geometries else []


def infer_bonds(atoms: list[Atom], scale: float = 1.18) -> dict[str, int]:
    """Infer only plausible single bonds; never invent bond orders from distances."""
    candidates: list[tuple[float, int, int]] = []
    for i, a in enumerate(atoms):
        for j in range(i + 1, len(atoms)):
            b = atoms[j]
            ra, rb = _RADII.get(a.symbol), _RADII.get(b.symbol)
            if ra is None or rb is None:
                continue
            distance = math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
            cutoff = scale * (ra + rb)
            if 0.45 < distance <= cutoff:
                candidates.append((distance / (ra + rb), i, j))
    candidates.sort()
    valence = [0] * len(atoms)
    result: dict[str, int] = {}
    for _, i, j in candidates:
        if valence[i] >= _MAX_VALENCE.get(atoms[i].symbol, 4):
            continue
        if valence[j] >= _MAX_VALENCE.get(atoms[j].symbol, 4):
            continue
        valence[i] += 1
        valence[j] += 1
        result[f"{i + 1}-{j + 1}"] = 1
    return result


def parse_gaussian(path: str | Path, *, text: str | None = None) -> GaussianData:
    path = Path(path)
    try:
        if text is None:
            text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise GaussianParseError(f"Cannot read {path.name}: {exc}") from exc
    charge_matches = re.findall(r"Charge\s*=\s*(-?\d+)\s+Multiplicity\s*=\s*(\d+)", text)
    if not charge_matches:
        raise GaussianParseError(f"{path.name}: charge and multiplicity were not found")
    charge, multiplicity = map(int, charge_matches[-1])
    lines = text.splitlines()
    atoms = _last_geometry(lines)
    if not atoms:
        raise GaussianParseError(f"{path.name}: no Gaussian orientation table was found")
    frequencies = [float(x) for row in re.findall(r"Frequencies\s+--\s+([^\n\r]+)", text)
                   for x in row.split() if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", x)]
    routes = re.findall(r"(?ms)^\s*#([^\n]*(?:\n\s+[^\n#-][^\n]*)*)", text)
    route = " ".join(routes[-1].split()) if routes else ""
    model_match = re.search(r"(?i)(?:r|u|ro)?([A-Z][A-Z0-9+()\-]*)\s*/\s*([A-Z0-9+()*,\-]+)", route)
    model = f"{model_match.group(1)}/{model_match.group(2)}" if model_match else route
    data = GaussianData(path, charge, multiplicity, atoms, frequencies, model,
                        normal_termination=text.rfind("Normal termination of Gaussian") > text.rfind("Error termination"))
    data.bonds = infer_bonds(atoms)
    # A correlated calculation also prints a reference SCF energy. Never use
    # that reference as the CCSD(T) result.
    if 'ccsd(t)' in model.lower():
        values = re.findall(r'^\s*CCSD\(T\)\s*=\s*([-+\d.DEde]+)', text, re.M)
    else:
        values = re.findall(r'SCF Done:.*?=\s*([-+\d.DEde]+)', text)
    if values:
        data.electronic_energy = float(values[-1].replace('D', 'E').replace('d', 'e'))
    return data
