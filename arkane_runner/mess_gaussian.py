"""Strict Gaussian frequency-job to two-well MESS RRHO conversion.

No inferred collision parameters, tunneling, rotors, or separate single points.
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import math
import re
from .gaussian import parse_gaussian

NUMBER = r'[-+]?\d+(?:\.\d*)?(?:[DEde][-+]?\d+)?'

def number(value):
    return float(value.replace('D', 'E').replace('d', 'e'))

@dataclass
class Molecule:
    data: object
    energy: float
    mass: float

def read_molecule(path, transition=False):
    path = Path(path)
    text = path.read_text(errors='replace')
    # A Gaussian opt+freq commonly contains two normal terminations. Use only
    # the final completed frequency job, never combine separate job properties.
    if 'Normal termination of Gaussian' not in text or 'Error termination' in text:
        raise ValueError(f'{path.name}: a successfully completed frequency job is required.')
    tail = text.rsplit('Normal termination of Gaussian', 1)[1]
    if re.search(r'SCF Done|Entering Gaussian|Frequencies --', tail):
        raise ValueError(f'{path.name}: unfinished job after normal termination.')
    chunks=text.split('Normal termination of Gaussian')
    text=chunks[-2]+'Normal termination of Gaussian'
    if len(re.findall(r'Zero-point correction=', text)) != 1:
        raise ValueError(f'{path.name}: exactly one frequency analysis with ZPE is required.')
    data = parse_gaussian(path,text=text)
    energies = re.findall(r'Sum of electronic and zero-point Energies\s*=\s*('+NUMBER+')', text)
    masses = re.findall(r'Molecular mass:\s*('+NUMBER+')', text)
    if len(energies) != 1 or not masses:
        raise ValueError(f'{path.name}: missing electronic + zero-point energy or molecular mass.')
    # Reject unsupported atoms rather than silently dropping them in the shared parser.
    orientations = re.split(r'(?:Standard|Input) orientation:', text)
    table=re.split(r'\n\s*-{5,}\s*\n',orientations[-1])
    rows = re.findall(r'^\s*\d+\s+\d+\s+[-\d]+\s+'+NUMBER+r'\s+'+NUMBER+r'\s+'+NUMBER+r'\s*$', table[2] if len(table)>2 else '', re.M)
    if len(rows) != len(data.atoms):
        raise ValueError(f'{path.name}: unsupported atom or malformed geometry.')
    freqs = [number(x) for row in re.findall(r'Frequencies\s+--\s+([^\n]+)', text) for x in row.split()]
    data.frequencies = freqs
    xyz = [(a.x,a.y,a.z) for a in data.atoms]
    if len(xyz) < 3:
        raise ValueError('This converter currently requires molecules with at least three atoms.')
    vectors = [tuple(b-a for a,b in zip(xyz[0],p)) for p in xyz[1:]]
    base = max(vectors, key=lambda v:sum(x*x for x in v))
    linear = all(sum(x*x for x in (base[1]*v[2]-base[2]*v[1],base[2]*v[0]-base[0]*v[2],base[0]*v[1]-base[1]*v[0])) < 1e-8 for v in vectors)
    expected = 3*len(xyz)-(5 if linear else 6)
    if len(freqs) != expected or any(not math.isfinite(f) or f == 0 for f in freqs):
        raise ValueError(f'{path.name}: expected {expected} finite nonzero frequencies, found {len(freqs)}. Multiple/partial frequency blocks are not supported.')
    if sum(f < 0 for f in freqs) != int(transition):
        raise ValueError(f'{path.name}: expected {int(transition)} imaginary frequencies for this role.')
    if not data.model_chemistry or data.multiplicity < 1:
        raise ValueError(f'{path.name}: missing model chemistry or invalid multiplicity.')
    e,m=number(energies[0]),number(masses[-1])
    if not math.isfinite(e) or not math.isfinite(m) or m <= 0:
        raise ValueError(f'{path.name}: invalid energy or mass.')
    return Molecule(data,e,m)

def generate_mess(paths, symmetry, collision, temperatures, pressures):
    """Return self-contained MESS text. Paths ordered reactant, product, TS."""
    if len(paths)!=3 or len({Path(p).resolve() for p in paths})!=3:
        raise ValueError('Choose three different logs: reactant, product and TS.')
    mols=[read_molecule(p,i==2) for i,p in enumerate(paths)]
    first=mols[0].data
    for mol in mols[1:]:
        d=mol.data
        if Counter(a.symbol for a in d.atoms)!=Counter(a.symbol for a in first.atoms) or d.charge!=first.charge or d.multiplicity!=first.multiplicity:
            raise ValueError('Only same-formula, same-charge, same-spin A ⇌ B isomerizations are supported.')
        if d.model_chemistry.lower()!=first.model_chemistry.lower():
            raise ValueError('All three logs must use the same model chemistry.')
        if abs(mol.mass-mols[0].mass)>0.01:
            raise ValueError('Molecular masses differ. Isotopic substitutions are not supported.')
    # Geometry without isotope labels uses the most abundant isotope in MESS.
    if any(re.search(r'ReadIsotopes|Iso=', Path(p).read_text(errors='replace'),re.I) for p in paths):
        raise ValueError('Explicit isotope specifications are not supported by this converter.')
    energies=[(m.energy-mols[0].energy)*627.509474 for m in mols]
    if energies[2]<=max(energies[:2]):
        raise ValueError('The ZPE-corrected TS must be above both wells. Check files and energies.')
    required=('gas_mass','gas_epsilon','gas_sigma','well_epsilon','well_sigma','factor','power')
    vals=[*symmetry,*temperatures,*pressures,*[collision[k] for k in required]]
    if len(symmetry)!=3 or not temperatures or not pressures or any(not math.isfinite(v) or v<=0 for v in vals):
        raise ValueError('Symmetry, collision parameters, temperatures and pressures must be finite and positive.')
    c=collision
    lines=['# Generated from Gaussian: single-channel A <-> B, RRHO, no tunneling.',
           '# Energies include Gaussian unscaled ZPE. Frequencies unscaled. No hindered rotors.',
           '# Collision values may be default estimates, not Gaussian-derived or validated.',
           '# Review collision values, symmetry and TS connectivity before research use.',
           '# Collision parameters: '+', '.join(f'{k}={collision[k]:g}' for k in required)]
    for label,m in zip(('A','B','TS_AB'),mols):
        lines.append(f'# {label}: {m.data.path.name.replace(chr(10), " ")} E0={m.energy:.12f} hartree')
    lines += ['TemperatureList[K] '+' '.join(f'{v:g}' for v in temperatures),
              'PressureList[bar] '+' '.join(f'{v:g}' for v in pressures),
              'CalculationMethod direct','EnergyStepOverTemperature 0.2','ExcessEnergyOverTemperature 20',
              f'ModelEnergyLimit[kcal/mol] {max(energies)+max(temperatures)*0.00198720426*25:g}',
              'WellCutoff 10','Model','  EnergyRelaxation Exponential',
              f'    Factor[1/cm] {c["factor"]:g}',f'    Power {c["power"]:g}','  End',
              '  CollisionFrequency LennardJones',f'    Epsilons[1/cm] {c["gas_epsilon"]:g} {c["well_epsilon"]:g}',
              f'    Sigmas[angstrom] {c["gas_sigma"]:g} {c["well_sigma"]:g}',
              f'    Masses[amu] {c["gas_mass"]:g} {mols[0].mass:g}','  End']
    for i,(label,m) in enumerate(zip(('A','B','TS_AB'),mols)):
        lines += [f'  Well {label}' if i<2 else '  Barrier TS_AB A B', '    Species RRHO' if i<2 else '    RRHO',f'      Geometry[angstrom] {len(m.data.atoms)}']
        lines += [f'        {a.symbol} {a.x:.9f} {a.y:.9f} {a.z:.9f}' for a in m.data.atoms]
        positive=[f for f in m.data.frequencies if f>0]
        lines += ['      Core RigidRotor',f'        SymmetryFactor {symmetry[i]:g}','      End',
                  f'      Frequencies[1/cm] {len(positive)}','        '+' '.join(f'{f:g}' for f in positive),
                  f'      ZeroEnergy[kcal/mol] {energies[i]:.9f}','      ElectronicLevels[1/cm] 1',
                  f'        0 {m.data.multiplicity}','    End','  End']
    return '\n'.join(lines+['End',''])
