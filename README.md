# Arkane Runner

Arkane Runner is a PySide6 desktop MVP for turning Gaussian output files into an Arkane reaction project and running Arkane 4.0.0 in Docker. It scans or accepts dropped `.log`/`.LOG` files, detects `Reag*`, `Prod*`, and `TS*` names, and permits manual role changes. Arkane species labels are derived automatically from filenames.

The desktop interface uses a high-contrast dark theme designed for long-running scientific workflows. Program tabs separate the Arkane, MESS, KiSThelP, and ChemRate workflows so their different input requirements are not mixed together.

## What it does

- Parses the last Standard/Input orientation, final charge/multiplicity, all frequency blocks, and route/model chemistry.
- Accepts Gaussian logs by file picker, folder scan, or drag-and-drop from Finder/Desktop anywhere on the window.
- Makes the entire **Use** cell clickable for calculation inclusion/exclusion and provides a per-row remove button on the far left; removing a row never deletes its original file.
- Infers a conservative single-bond graph using covalent radii and valence caps. The bond field is editable before generation using entries such as `1-2:1, 2-3:2`. It deliberately does **not** guess double/triple/aromatic bond orders.
- Validates one or more reactants, one or more products, exactly one TS, unique labels, sensible temperatures, and one imaginary TS frequency.
- Rejects Gaussian files without normal termination and detects inconsistent model chemistries.
- Copies source logs into `gaussian/`, then writes `species/*.py`, `input.py`, and `.arkane-runner.json`.
- Writes the detected common `modelChemistry` and places Wigner/Eckart tunneling on the Arkane reaction definition, as required by Arkane 4.0.0.
- Provides reaction naming, optional NASA thermochemistry, staged progress, readable common-error summaries, and run-specific result buttons.
- Runs Docker without a shell on the host and streams combined stdout/stderr live.
- Opens common Arkane outputs directly from the application.
- Opens an interactive rate-constant graph beside the Output button, comparing classical TST with tunneling-corrected rates on a logarithmic scale; graphs can be saved as PNG.
- Exports the same data to `rate-constants.xlsx`, including an editable native Excel graph and columns for temperature, classical TST rate, tunneling factor, and corrected rate.
- Runs prepared MESS inputs in an isolated `arkane-runner/mess:latest` Docker image with live output and cancellation.
- Launches an official KiSThelP JAR using a private bundled Java runtime when those optional tools are installed.
- Explains ChemRate's Windows-only status instead of attempting unreliable execution on Apple Silicon.

## Optional kinetics programs

The **MESS** tab expects a complete `.inp`/`.mess` file. Build its isolated image with:

```bash
docker build --platform linux/amd64 -t arkane-runner/mess:latest tools/mess
```

On macOS, both MESS and KiSThelP can be installed from their official sources with:

```bash
bash tools/install_optional_tools.sh
```

The **KiSThelP** tab looks for `tools/kisthelp/kisthelp2025_10_Jan.jar` and a private Java runtime at `tools/java/Contents/Home/bin/java`. External binaries are intentionally excluded from Git; obtain KiSThelP from its official University of Reims download page and Java from Eclipse Adoptium. You may also choose another trusted JAR in the tab.

ChemRate is retained as a documented workflow tab but must be run on Windows or in a Windows virtual machine.

## Install and run

Install Python 3.10+ and Docker Desktop/Engine. In this folder:

```bash
python -m venv .venv
```

Activate it on macOS/Linux with `source .venv/bin/activate`, or on Windows PowerShell with `.venv\Scripts\Activate.ps1`. Then:

```bash
python -m pip install -e .
arkane-runner
```

You can also use `python run.py`. Choose an existing folder for the Arkane project; source Gaussian logs may live there or be added from elsewhere.

## Docker and Arkane 4.0.0

The default image is `reactionmechanismgenerator/rmg:4.0.0`; change it in the UI if your Arkane 4.0.0 image has another name. The container receives the project at `/work`, explicitly uses `/usr/bin/bash` as its entrypoint, and executes:

```text
/usr/bin/bash -lc "conda run -n rmg_env python /rmg/RMG-Py/Arkane.py input.py"
```

Apple Silicon automatically enables `--platform linux/amd64`. The checkbox is visible so it can be overridden. Linux normally leaves it off. Windows uses the same argument list and a Docker volume path supplied by Qt/Python; Docker Desktop must be allowed to share the selected drive/folder. The application discovers Docker automatically, including standard Docker Desktop locations on macOS.

## Workflow and validation

1. Choose a project folder and scan, drag files onto the table, or use **Add Gaussian logs**.
2. Review **Use**, role, label, charge/multiplicity, frequency count, and the editable inferred bond list.
3. Choose Eckart or Wigner and the temperature range.
4. Generate inputs, review `species/` if needed, then run Arkane.

Rows with filenames that do not start with a recognized prefix remain Unassigned. Parsing failures and validation problems appear in the console and a dialog. Arkane/Docker failures retain their output and exit code in the console.

## Tests

```bash
python -m pip install -e '.[dev]'
pytest
```

## Packaging

Build on each target operating system; PyInstaller does not cross-compile:

```bash
pyinstaller --noconfirm --windowed --name ArkaneRunner --collect-all PySide6 run.py
```

- Windows output: `dist/ArkaneRunner/ArkaneRunner.exe`. Optionally wrap it with Inno Setup or WiX.
- macOS output: `dist/ArkaneRunner.app`. Sign and notarize it for distribution outside your machine.
- Linux output: `dist/ArkaneRunner/ArkaneRunner`. Package that directory as an archive, AppImage, or distro package.

Docker and the Arkane image are runtime prerequisites and are intentionally not bundled. Test the packaged app with a small known reaction before production use.

## Current MVP boundaries

Bond inference is intentionally conservative; bond lists can be edited in the table before generation. Gaussian variants that omit orientation tables or charge/multiplicity are rejected explicitly. Generated Arkane syntax targets Arkane/RMG 4.0.0 and should be reviewed when using a customized image or nonstandard electronic-structure workflow.
