"""Project validation and Arkane input generation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import re
import shutil
import math

from .gaussian import GaussianData


@dataclass(slots=True)
class Entry:
    data: GaussianData
    role: str
    label: str
    enabled: bool = True
    energy_data: GaussianData | None = None


def energy_pair_errors(data: GaussianData, energy: GaussianData) -> list[str]:
    errors = []
    if not energy.normal_termination or energy.electronic_energy is None:
        errors.append('Energy file must contain a completed calculation and a supported electronic energy.')
    if not energy.model_chemistry or '/' not in energy.model_chemistry:
        errors.append('Cannot identify the energy method and basis set.')
    if (data.charge, data.multiplicity) != (energy.charge, energy.multiplicity):
        errors.append('Energy and frequency files have different charge or multiplicity.')
    if [a.symbol for a in data.atoms] != [a.symbol for a in energy.atoms]:
        errors.append('Energy and frequency files must have the same atoms in the same order.')
    else:
        def distance(a, b):
            return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
        if any(abs(distance(a, b) - distance(energy.atoms[i], energy.atoms[j])) > 0.001
               for i, a in enumerate(data.atoms) for j, b in enumerate(data.atoms[:i])):
            errors.append('Energy geometry differs from the frequency geometry (tolerance 0.001 Å). Use a single-point calculation on the optimized geometry.')
    return errors


@dataclass(slots=True)
class Settings:
    tunneling: str = "Eckart"
    tmin: float = 300.0
    tmax: float = 2000.0
    tcount: int = 50
    docker_executable: str = "docker"
    docker_image: str = "reactionmechanismgenerator/rmg:4.0.0"
    force_amd64: bool = False
    thermochemistry: bool = True
    reaction_label: str = "reaction1"


def safe_label(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", value.strip())
    if not cleaned or cleaned[0].isdigit():
        cleaned = "sp_" + cleaned
    return cleaned


def validate(entries: list[Entry], settings: Settings) -> list[str]:
    active = [e for e in entries if e.enabled]
    errors: list[str] = []
    for role in ("Reactant", "Product"):
        if not any(e.role == role for e in active):
            errors.append(f"At least one {role.lower()} is required.")
    ts = [e for e in active if e.role == "TS"]
    if len(ts) != 1:
        errors.append(f"Exactly one transition state is required (currently {len(ts)}).")
    if any(e.role == "Unassigned" for e in active):
        errors.append("Every included file must have a role.")
    for entry in active:
        if len(entry.data.atoms) > 1 and not entry.data.frequencies:
            errors.append(f'{entry.label}: load the geometry/frequency log as the molecule, then attach the single-point log using Energy file.')
        if entry.energy_data:
            errors.extend(f'{entry.label}: {message}' for message in energy_pair_errors(entry.data, entry.energy_data))
        if not entry.data.normal_termination:
            errors.append(f"{entry.data.path.name} does not contain a normal Gaussian termination.")
    labels = [safe_label(e.label) for e in active]
    if len(labels) != len(set(labels)):
        errors.append("Included species labels must be unique.")
    for entry in active:
        atom_count = len(entry.data.atoms)
        for key, order in entry.data.bonds.items():
            match = re.fullmatch(r"(\d+)-(\d+)", key)
            if not match or not (1 <= int(match.group(1)) <= atom_count and 1 <= int(match.group(2)) <= atom_count):
                errors.append(f"{entry.label}: invalid bond '{key}'. Use atom numbers such as 1-2.")
            if order not in (1, 2, 3):
                errors.append(f"{entry.label}: bond {key} must have order 1, 2, or 3.")
    if settings.tmin <= 0 or settings.tmax <= settings.tmin:
        errors.append("Tmax must be greater than a positive Tmin.")
    if settings.tcount < 2:
        errors.append("Tcount must be at least 2.")
    if ts and len(ts[0].data.imaginary_frequencies) != 1:
        errors.append("The transition state should contain exactly one imaginary frequency.")
    models = {e.data.model_chemistry.lower() for e in active if e.data.model_chemistry.strip()}
    if not models:
        errors.append("Model chemistry could not be detected from the Gaussian route sections.")
    elif len(models) > 1:
        errors.append("Included files use different model chemistries: " + ", ".join(sorted(models)))
    if not settings.reaction_label.strip():
        errors.append("Reaction name cannot be empty.")
    energy_models = {(e.energy_data or e.data).model_chemistry.lower() for e in active}
    if len(energy_models) > 1:
        errors.append('Use the same energy method for all included molecules; attach an energy file to each molecule for a composite calculation.')
    return errors


def _species_text(entry: Entry, log_name: str, energy_name: str | None = None) -> str:
    bonds = ", ".join(f"'{key}': {value}" for key, value in sorted(entry.data.bonds.items()))
    return (
        f"# Generated by Arkane Runner from {entry.data.path.name}\n"
        f"# Model chemistry detected: {entry.data.model_chemistry or 'unknown'}\n"
        f"energy = Log({('../gaussian/' + (energy_name or log_name))!r})\n"
        f"geometry = Log({('../gaussian/' + log_name)!r})\n"
        f"frequencies = Log({('../gaussian/' + log_name)!r})\n"
        f"spinMultiplicity = {entry.data.multiplicity}\n"
        "opticalIsomers = 1\n"
        f"bonds = {{{bonds}}}\n"
    )


def generate_project(root: Path, entries: list[Entry], settings: Settings) -> Path:
    errors = validate(entries, settings)
    if errors:
        raise ValueError("\n".join(errors))
    species_dir = root / "species"
    logs_dir = root / "gaussian"
    species_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    active = [e for e in entries if e.enabled]
    sources = {}
    for entry in active:
        for data in (entry.data, entry.energy_data):
            if data is None:
                continue
            key = data.path.name.casefold()
            if key in sources and sources[key] != data.path.resolve():
                raise ValueError(f'Different source files share the filename {data.path.name}. Rename one before generating.')
            sources[key] = data.path.resolve()
    for entry in active:
        label = safe_label(entry.label)
        target = logs_dir / entry.data.path.name
        if entry.data.path.resolve() != target.resolve():
            shutil.copy2(entry.data.path, target)
        if entry.energy_data:
            energy_target = logs_dir / entry.energy_data.path.name
            if entry.energy_data.path.resolve() != energy_target.resolve():
                shutil.copy2(entry.energy_data.path, energy_target)
        (species_dir / f"{label}.py").write_text(_species_text(entry, target.name, entry.energy_data.path.name if entry.energy_data else None), encoding="utf-8")
    reactants = [safe_label(e.label) for e in active if e.role == "Reactant"]
    products = [safe_label(e.label) for e in active if e.role == "Product"]
    ts = next(safe_label(e.label) for e in active if e.role == "TS")
    reaction_label = safe_label(settings.reaction_label)
    model_chemistry = next(e.data.model_chemistry for e in active if e.data.model_chemistry.strip()).lower()
    if any(e.energy_data for e in active):
        energy_model = (active[0].energy_data or active[0].data).model_chemistry.lower()
        model_chemistry = energy_model + '//' + model_chemistry
    declarations = []
    for e in active:
        label = safe_label(e.label)
        kind = "transitionState" if e.role == "TS" else "species"
        declarations.append(f"{kind}('{label}', 'species/{label}.py')")
    if settings.thermochemistry:
        jobs = [f"thermo('{safe_label(e.label)}', 'NASA')" for e in active if e.role != "TS"]
        jobs.append(f"statmech('{ts}')")
    else:
        jobs = [f"statmech('{safe_label(e.label)}')" for e in active]
    statmech = "\n".join(jobs)
    input_text = (
        f"modelChemistry = '{model_chemistry}'\n\n"
        "useHinderedRotors = True\n"
        "useBondCorrections = False\n"
        "useAtomCorrections = False\n"
        "checkSymmetry = False\n\n"
        + "\n".join(declarations) + "\n\n" + statmech + "\n\n" +
        "reaction(\n"
        f"    label='{reaction_label}',\n"
        f"    reactants={reactants!r},\n"
        f"    products={products!r},\n"
        f"    transitionState='{ts}',\n"
        f"    tunneling='{settings.tunneling}',\n"
        ")\n\n"
        "kinetics(\n"
        f"    label='{reaction_label}',\n"
        f"    Tmin=({settings.tmin:g}, 'K'),\n"
        f"    Tmax=({settings.tmax:g}, 'K'),\n"
        f"    Tcount={settings.tcount},\n"
        ")\n"
    )
    input_path = root / "input.py"
    input_path.write_text(input_text, encoding="utf-8")
    (root / ".arkane-runner.json").write_text(json.dumps({
        "tunneling": settings.tunneling, "tmin": settings.tmin,
        "tmax": settings.tmax, "tcount": settings.tcount,
        "docker_executable": settings.docker_executable,
        "docker_image": settings.docker_image, "force_amd64": settings.force_amd64,
        "thermochemistry": settings.thermochemistry,
        "reaction_label": settings.reaction_label,
        "energy_files": {e.data.path.name: e.energy_data.path.name for e in active if e.energy_data},
    }, indent=2), encoding="utf-8")
    return input_path


def docker_command(root: Path, settings: Settings) -> tuple[str, list[str]]:
    args = ["run", "--rm"]
    if settings.force_amd64:
        args += ["--platform", "linux/amd64"]
    args += ["-v", f"{root.resolve()}:/work", "-w", "/work",
             "--entrypoint", "/usr/bin/bash", settings.docker_image,
             "-lc", "conda run -n rmg_env python /rmg/RMG-Py/Arkane.py input.py"]
    return settings.docker_executable, args
