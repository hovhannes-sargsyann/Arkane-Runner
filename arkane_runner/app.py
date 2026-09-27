"""PySide6 desktop UI for Arkane Runner."""
from __future__ import annotations
import json, platform, shutil, subprocess, sys, time
from pathlib import Path
from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import (QAbstractSpinBox,QApplication,QCheckBox,QComboBox,QDoubleSpinBox,QFileDialog,QFormLayout,QFrame,QGroupBox,QHBoxLayout,QHeaderView,QInputDialog,QLabel,QLineEdit,QMainWindow,QMessageBox,QProgressBar,QPushButton,QSpinBox,QSplitter,QTabWidget,QTableWidget,QTableWidgetItem,QTextEdit,QVBoxLayout,QWidget)
from .gaussian import GaussianParseError, detect_role, parse_gaussian
from .project import Entry, Settings, docker_command, generate_project, validate
from .rate_plot import RatePlotDialog
from .excel_export import export_rate_workbook

DARK_THEME="""
QWidget{background:#0b1220;color:#e5e7eb;font-size:13px} QMainWindow{background:#080e19} QLabel{background:transparent;color:#dbe4f0}
QLabel#title{font-size:24px;font-weight:700;color:#f8fafc} QLabel#subtitle{color:#94a3b8} QLabel#step{color:#7dd3fc;font-size:12px;font-weight:700} QLabel#success{color:#86efac;font-weight:600} QLabel#error{color:#fca5a5;font-weight:600}
QLabel#dropzone{background:#0e2034;color:#7dd3fc;border:1px dashed #3b82f6;border-radius:8px;padding:10px;font-weight:600}
QFrame#card{background:#111a2b;border:1px solid #293750;border-radius:10px} QGroupBox{border:1px solid #334155;border-radius:7px;margin-top:12px;padding-top:9px;color:#aebed2} QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 5px}
QPushButton{background:#24324a;border:1px solid #405274;border-radius:7px;padding:8px 13px;color:#f3f7ff} QPushButton:hover{background:#304361;border-color:#6ea8fe} QPushButton:disabled{background:#172033;color:#64748b;border-color:#293548} QPushButton#primary{background:#2563eb;border-color:#60a5fa;font-size:15px;font-weight:700;padding:11px 24px} QPushButton#danger{background:#7f1d1d;border-color:#dc2626}
QPushButton#result{background:#6fffe9;color:#07141c;border-color:#6fffe9;font-weight:700} QPushButton#result:hover{background:#9dfff0;border-color:#c1fff6} QPushButton#result:pressed{background:#50dbc7} QPushButton#result:disabled{background:#18343a;color:#56827f;border-color:#285158}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QTextEdit{background:#182235;color:#f1f5f9;border:1px solid #3a4a63;border-radius:6px;padding:6px 8px;selection-background-color:#2563eb} QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QTextEdit:focus{border-color:#60a5fa} QComboBox QAbstractItemView{background:#182235;color:#f1f5f9;selection-background-color:#2563eb}
QTableWidget{background:#0e1726;alternate-background-color:#131e30;gridline-color:#26354b;border:1px solid #34425a;border-radius:7px;selection-background-color:#1d4ed8} QHeaderView::section{background:#202d43;color:#e8eef8;border:none;border-right:1px solid #394963;border-bottom:1px solid #445572;padding:7px;font-weight:600}
QProgressBar{background:#182235;border:1px solid #34445d;border-radius:6px;text-align:center;height:18px} QProgressBar::chunk{background:#2563eb;border-radius:5px} QCheckBox{background:transparent;spacing:7px} QToolTip{background:#26344b;color:#f8fafc;border:1px solid #64748b;padding:4px} QScrollBar:vertical,QScrollBar:horizontal{background:#111827;border:none} QScrollBar::handle:vertical,QScrollBar::handle:horizontal{background:#465873;border-radius:5px;min-height:24px;min-width:24px} QScrollBar::add-line,QScrollBar::sub-line{width:0;height:0} QSplitter::handle{background:#2b3a51}
QSpinBox::up-button,QDoubleSpinBox::up-button{width:30px;min-height:16px;background:#2c3d58;border-left:1px solid #526784;border-bottom:1px solid #526784;border-top-right-radius:5px} QSpinBox::down-button,QDoubleSpinBox::down-button{width:30px;min-height:16px;background:#2c3d58;border-left:1px solid #526784;border-top:1px solid #526784;border-bottom-right-radius:5px} QSpinBox::up-button:hover,QSpinBox::down-button:hover,QDoubleSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover{background:#3b82f6} QSpinBox::up-arrow,QSpinBox::down-arrow,QDoubleSpinBox::up-arrow,QDoubleSpinBox::down-arrow{width:13px;height:13px}
"""

def card():
    f=QFrame(); f.setObjectName("card"); l=QVBoxLayout(f); l.setContentsMargins(16,14,16,14); l.setSpacing(10); return f,l

def locked_item(text):
    item=QTableWidgetItem(text); item.setFlags(item.flags() & ~Qt.ItemIsEditable); return item

class LargeStepper(QWidget):
    def __init__(self,spin):
        super().__init__(); spin.setButtonSymbols(QAbstractSpinBox.NoButtons); layout=QHBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(5); layout.addWidget(spin,1)
        down=QPushButton("▼"); up=QPushButton("▲")
        for button in (down,up): button.setFixedSize(27,28); button.setAutoRepeat(True); button.setStyleSheet("QPushButton{font-size:11px;font-weight:600;padding:0;background:#2c3d58} QPushButton:hover{background:#3b82f6}")
        down.clicked.connect(spin.stepDown); up.clicked.connect(spin.stepUp); layout.addWidget(down); layout.addWidget(up)

class DropTable(QTableWidget):
    def __init__(self,owner):
        super().__init__(0,8); self.owner=owner; self.setAcceptDrops(True); self.setAlternatingRowColors(True); self.setSelectionBehavior(QTableWidget.SelectRows); self.cellClicked.connect(owner.table_cell_clicked)
        self.setHorizontalHeaderLabels(["","Use","File","Role","Charge / Mult","Frequencies","Model","Bonds"]); self.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch); self.horizontalHeader().setSectionResizeMode(6,QHeaderView.Stretch); self.setColumnWidth(0,38); self.setColumnWidth(1,58); self.setColumnWidth(7,100)
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()
    def dropEvent(self,e): self.owner.add_paths([Path(u.toLocalFile()) for u in e.mimeData().urls()]); e.acceptProposedAction()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("Arkane Runner"); self.resize(1180,820); self.setAcceptDrops(True); self.project=None; self.entries=[]; self.run_started=0.; self.process_output=""
        self.process=QProcess(self); self.process.setProcessChannelMode(QProcess.MergedChannels); self.process.readyReadStandardOutput.connect(self._read_process); self.process.finished.connect(self._process_finished)
        self.mess_process=QProcess(self); self.mess_process.setProcessChannelMode(QProcess.MergedChannels); self.mess_process.readyReadStandardOutput.connect(self._read_mess); self.mess_process.finished.connect(self._mess_finished)
        self._build_ui(); self._update_results()
    def _build_ui(self):
        c=QWidget(); self.setCentralWidget(c); root=QVBoxLayout(c); root.setContentsMargins(18,16,18,16); root.setSpacing(12)
        head=QHBoxLayout(); icon=QLabel(); ip=Path(__file__).resolve().parent.parent/"assets"/"arkane-runner-icon.png"
        if ip.exists(): icon.setPixmap(QPixmap(str(ip)).scaled(54,54,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        titles=QVBoxLayout(); title=QLabel("Kinetics Runner"); title.setObjectName("title"); sub=QLabel("Arkane, MESS, KiSThelP and ChemRate workspace"); sub.setObjectName("subtitle"); titles.addWidget(title); titles.addWidget(sub); head.addWidget(icon); head.addLayout(titles); head.addStretch(); root.addLayout(head)
        self.tabs=QTabWidget(); root.addWidget(self.tabs,1); arkane_page=QWidget(); page=QVBoxLayout(arkane_page); page.setContentsMargins(4,8,4,4); page.setSpacing(12); self.tabs.addTab(arkane_page,"Arkane")
        pc,p=card(); st=QLabel("STEP 1  ·  PROJECT & GAUSSIAN FILES"); st.setObjectName("step"); p.addWidget(st); row=QHBoxLayout()
        choose=QPushButton("Choose project…"); choose.clicked.connect(self.choose_project); scan=QPushButton("Scan folder"); scan.clicked.connect(self.scan_project); add=QPushButton("Add .log files…"); add.clicked.connect(self.add_dialog); self.folder_label=QLabel("No project selected — choose a folder or drop Gaussian logs below"); self.folder_label.setObjectName("subtitle")
        for w in (choose,scan,add): row.addWidget(w)
        row.addWidget(self.folder_label,1); p.addLayout(row); self.table=DropTable(self); self.table.setMinimumHeight(230); p.addWidget(self.table); page.addWidget(pc,3)
        drop_hint=QLabel("↓  Drop Gaussian .log / .LOG files here from Finder or the Desktop"); drop_hint.setObjectName("dropzone"); drop_hint.setAlignment(Qt.AlignCenter); p.insertWidget(2,drop_hint)
        middle=QSplitter(); sc,s=card(); sc.setMinimumWidth(410); h=QLabel("STEP 2  ·  CALCULATION SETTINGS"); h.setObjectName("step"); s.addWidget(h); form=QFormLayout()
        self.reaction_name=QLineEdit("reaction1"); self.tunnel=QComboBox(); self.tunnel.addItems(["Wigner","Eckart"]); self.tunnel.currentTextChanged.connect(self._tunneling_help); self.tunnel_help=QLabel(); self.tunnel_help.setWordWrap(True); self.tunnel_help.setObjectName("subtitle")
        self.tmin=QDoubleSpinBox(); self.tmin.setRange(1,10000); self.tmin.setValue(300); self.tmin.setSuffix(" K"); self.tmax=QDoubleSpinBox(); self.tmax.setRange(2,20000); self.tmax.setValue(2000); self.tmax.setSuffix(" K"); self.tcount=QSpinBox(); self.tcount.setRange(2,1000); self.tcount.setValue(50); self.thermo=QCheckBox("Generate NASA thermochemistry"); self.thermo.setChecked(True)
        for label,w in (("Reaction name",self.reaction_name),("Tunneling",self.tunnel),("",self.tunnel_help),("Tmin",LargeStepper(self.tmin)),("Tmax",LargeStepper(self.tmax)),("Temperature points",LargeStepper(self.tcount))): form.addRow(label,w)
        s.addLayout(form); s.addWidget(self.thermo); adv=QGroupBox("Advanced Docker settings"); adv.setCheckable(True); adv.setChecked(False); adv.toggled.connect(lambda v:self._advanced(adv,v)); af=QFormLayout(adv); self.image=QLineEdit("reactionmechanismgenerator/rmg:4.0.0"); self.amd64=QCheckBox("Use linux/amd64 compatibility mode"); self.amd64.setChecked(platform.machine().lower() in ("arm64","aarch64")); af.addRow("Docker image",self.image); af.addRow("Platform",self.amd64); s.addWidget(adv); self._advanced(adv,False); s.addStretch(); self._tunneling_help("Wigner")
        rc,r=card(); h=QLabel("STEP 3  ·  RUN & RESULTS"); h.setObjectName("step"); r.addWidget(h); self.status=QLabel("Ready when your files and roles are complete."); self.status.setWordWrap(True); r.addWidget(self.status); self.progress=QProgressBar(); self.progress.setRange(0,100); r.addWidget(self.progress)
        br=QHBoxLayout(); self.run_button=QPushButton("Run Arkane"); self.run_button.setObjectName("primary"); self.run_button.clicked.connect(self.run_arkane); self.cancel_button=QPushButton("Cancel run"); self.cancel_button.setObjectName("danger"); self.cancel_button.clicked.connect(self.process.kill); self.cancel_button.hide(); gen=QPushButton("Generate only"); gen.clicked.connect(self.generate); br.addWidget(self.run_button); br.addWidget(gen); br.addWidget(self.cancel_button); br.addStretch(); r.addLayout(br)
        self.console=QTextEdit(); self.console.setReadOnly(True); self.console.setMinimumHeight(120); self.console.setPlaceholderText("Validation and Arkane output appear here."); r.addWidget(self.console,1); results=QGroupBox("Results"); rl=QHBoxLayout(results); self.result_buttons={}
        for label,name in (("Output","output.py"),("Rate graph",":rate"),("Excel graph",":excel"),("Arkane log","arkane.log"),("Chemkin","chem.inp"),("Plots","plots"),("Project folder",".")):
            b=QPushButton(label); b.setObjectName("result"); b.clicked.connect(lambda _=False,n=name:self.open_result(n)); rl.addWidget(b); self.result_buttons[name]=b
        r.addWidget(results); middle.addWidget(sc); middle.addWidget(rc); middle.setStretchFactor(1,1); page.addWidget(middle,2)
        self._build_mess_tab(); self._build_kisthelp_tab(); self._build_chemrate_tab()

    def _program_header(self,title,description):
        page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(18,18,18,18); layout.setSpacing(12)
        heading=QLabel(title); heading.setObjectName("title"); layout.addWidget(heading); info=QLabel(description); info.setWordWrap(True); info.setObjectName("subtitle"); layout.addWidget(info); return page,layout

    def _build_mess_tab(self):
        page,layout=self._program_header("MESS","Pressure-dependent and multiwell kinetics. Select a prepared MESS input file containing wells, barriers, collision parameters, temperatures and pressures.")
        try:installed=subprocess.run([self._docker(),"image","inspect","arkane-runner/mess:latest"],capture_output=True,timeout=4).returncode==0
        except (OSError,subprocess.TimeoutExpired):installed=False
        status=QLabel("✓ Installed in Docker as arkane-runner/mess:latest" if installed else "Not installed: build tools/mess/Dockerfile to enable MESS."); status.setObjectName("success" if installed else "error"); layout.addWidget(status)
        box=QGroupBox("MESS input"); form=QFormLayout(box); self.mess_input=QLineEdit(); self.mess_input.setReadOnly(True); choose=QPushButton("Choose .inp file…"); choose.clicked.connect(self.choose_mess_input); row=QHBoxLayout(); row.addWidget(self.mess_input,1); row.addWidget(choose); form.addRow("Input file",row); layout.addWidget(box)
        actions=QHBoxLayout(); self.mess_run=QPushButton("Run MESS"); self.mess_run.setObjectName("primary"); self.mess_run.clicked.connect(self.run_mess); self.mess_cancel=QPushButton("Cancel"); self.mess_cancel.setObjectName("danger"); self.mess_cancel.clicked.connect(self.mess_process.kill); self.mess_cancel.hide(); self.mess_folder=QPushButton("Open input folder"); self.mess_folder.clicked.connect(self.open_mess_folder); actions.addWidget(self.mess_run); actions.addWidget(self.mess_cancel); actions.addWidget(self.mess_folder); actions.addStretch(); layout.addLayout(actions)
        self.mess_status=QLabel("Ready — choose a complete MESS input file."); self.mess_status.setObjectName("subtitle"); layout.addWidget(self.mess_status); self.mess_console=QTextEdit(); self.mess_console.setReadOnly(True); self.mess_console.setPlaceholderText("MESS output appears here."); layout.addWidget(self.mess_console,1); self.tabs.addTab(page,"MESS")

    def _build_kisthelp_tab(self):
        page,layout=self._program_header("KiSThelP","Conventional or variational TST. Reactants and products can come from frequency outputs; the transition state must be converted into a KiSThelP reaction-path .kinp file.")
        default_jar=self._app_root()/"tools"/"kisthelp"/"kisthelp2025_10_Jan.jar"; bundled_java=self._app_root()/"tools"/"java"/"Contents"/"Home"/"bin"/"java"; installed=default_jar.is_file() and bundled_java.is_file()
        warning=QLabel("✓ KiSThelP 2025 and a private Java runtime are installed." if installed else "KiSThelP is not installed. Choose a trusted JAR and install Java to enable it."); warning.setObjectName("success" if installed else "error"); warning.setWordWrap(True); layout.addWidget(warning)
        req=QGroupBox("Required inputs"); rl=QVBoxLayout(req); rl.addWidget(QLabel("• Reactant and product frequency outputs\n• One-point .kinp for conventional TST\n• Multi-point IRC/reaction-path .kinp for CVT\n• A trusted KiSThelP .jar package and Java runtime")); layout.addWidget(req)
        row=QHBoxLayout(); self.kisthelp_jar=QLineEdit(str(default_jar)); self.kisthelp_jar.setReadOnly(True); pick=QPushButton("Choose another .jar…"); pick.clicked.connect(self.choose_kisthelp); launch=QPushButton("Launch KiSThelP"); launch.setObjectName("primary"); launch.clicked.connect(self.launch_kisthelp); row.addWidget(self.kisthelp_jar,1); row.addWidget(pick); row.addWidget(launch); layout.addLayout(row); layout.addStretch(); self.tabs.addTab(page,"KiSThelP")

    def _build_chemrate_tab(self):
        page,layout=self._program_header("ChemRate","Legacy NIST unimolecular-kinetics software. It is a Windows application and cannot execute natively on this Apple Silicon Mac.")
        warning=QLabel("Windows-only execution — use a Windows computer or virtual machine."); warning.setObjectName("error"); layout.addWidget(warning)
        req=QGroupBox("What this tab supports"); rl=QVBoxLayout(req); rl.addWidget(QLabel("The app keeps ChemRate visible as an available workflow and explains its required molecular, barrier and collision data. Direct execution is disabled on macOS to avoid an unreliable Wine/emulation setup.")); layout.addWidget(req)
        open_project=QPushButton("Open current project folder"); open_project.clicked.connect(lambda: self.open_result(".")); layout.addWidget(open_project,0,Qt.AlignLeft); layout.addStretch(); self.tabs.addTab(page,"ChemRate")

    def choose_mess_input(self):
        path,_=QFileDialog.getOpenFileName(self,"Choose MESS input",str(self.project or Path.home()),"MESS input (*.inp *.mess);;All files (*)")
        if path:self.mess_input.setText(path);self.mess_status.setText("Input selected. MESS will write results beside this file.")

    def run_mess(self):
        path=Path(self.mess_input.text())
        if not path.is_file():QMessageBox.warning(self,"MESS input required","Choose an existing MESS .inp file first.");return
        if self.mess_process.state()!=QProcess.NotRunning:return
        docker=self._docker(); check=subprocess.run([docker,"image","inspect","arkane-runner/mess:latest"],capture_output=True)
        if check.returncode:QMessageBox.critical(self,"MESS is not installed","Build the MESS Docker image from tools/mess/Dockerfile first.");return
        self.mess_console.clear(); self.mess_console.append(f"Starting MESS with {path.name}…\n"); self.mess_status.setText("Running MESS…"); self.mess_run.setEnabled(False); self.mess_cancel.show(); self.mess_process.setWorkingDirectory(str(path.parent)); self.mess_process.start(docker,["run","--rm","--platform","linux/amd64","-v",f"{path.parent}:/work","arkane-runner/mess:latest",path.name])

    def _read_mess(self):
        out=bytes(self.mess_process.readAllStandardOutput()).decode(errors="replace")
        if out:self.mess_console.moveCursor(QTextCursor.End);self.mess_console.insertPlainText(out)

    def _mess_finished(self,code,_):
        self._read_mess(); self.mess_run.setEnabled(True); self.mess_cancel.hide(); self.mess_status.setText("MESS completed successfully." if code==0 else f"MESS stopped with exit code {code}. Review the output above."); self.mess_status.setObjectName("success" if code==0 else "error"); self.mess_status.style().unpolish(self.mess_status); self.mess_status.style().polish(self.mess_status)

    def open_mess_folder(self):
        path=Path(self.mess_input.text())
        if path.is_file():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    def choose_kisthelp(self):
        path,_=QFileDialog.getOpenFileName(self,"Choose trusted KiSThelP package",str(Path.home()),"Java archives (*.jar)")
        if path:self.kisthelp_jar.setText(path)

    def _app_root(self):return Path(__file__).resolve().parent.parent
    def _java(self):
        bundled=self._app_root()/"tools"/"java"/"Contents"/"Home"/"bin"/"java"
        return str(bundled) if bundled.is_file() else shutil.which("java") or "/usr/bin/java"

    def launch_kisthelp(self):
        jar=Path(self.kisthelp_jar.text())
        if not jar.is_file():QMessageBox.warning(self,"KiSThelP package required","Choose the official KiSThelP .jar file first.");return
        java=self._java(); result=subprocess.run([java,"-version"],capture_output=True)
        if result.returncode:QMessageBox.warning(self,"Java required","Install a Java runtime before launching KiSThelP.");return
        QProcess.startDetached(java,["-jar",str(jar)])
    def _advanced(self,box,checked):
        for w in box.findChildren(QWidget): w.setVisible(checked)
        box.setFlat(not checked); box.setMaximumHeight(16777215 if checked else 28); box.setStyleSheet("" if checked else "QGroupBox{border:0;margin-top:0;padding-top:0} QGroupBox::title{subcontrol-origin:margin;left:0;padding:0}")
    def _tunneling_help(self,v): self.tunnel_help.setText("Fast frequency-based approximation; safest default." if v=="Wigner" else "Uses both barrier heights; TS must be above reactants and products.")
    def choose_project(self):
        v=QFileDialog.getExistingDirectory(self,"Choose Arkane project folder");
        if v: self.set_project(Path(v)); self.scan_project()
    def set_project(self,path):
        self.project=path.resolve(); self.folder_label.setText(str(self.project)); cfg=self.project/".arkane-runner.json"
        if cfg.exists():
            try:
                d=json.loads(cfg.read_text()); self.tunnel.setCurrentText(d.get("tunneling","Wigner")); self.tmin.setValue(d.get("tmin",300)); self.tmax.setValue(d.get("tmax",2000)); self.tcount.setValue(d.get("tcount",50)); self.image.setText(d.get("docker_image",self.image.text())); self.amd64.setChecked(d.get("force_amd64",self.amd64.isChecked())); self.thermo.setChecked(d.get("thermochemistry",True)); self.reaction_name.setText(d.get("reaction_label","reaction1"))
            except (OSError,ValueError) as e:self.log(f"Could not load settings: {e}")
        self._update_results()
    def scan_project(self):
        if not self.project:return self.choose_project()
        paths=sorted(p for p in self.project.iterdir() if p.is_file() and p.suffix.lower()==".log" and p.name.lower() not in ("arkane.log","arkane-runner-docker.log")); g=self.project/"gaussian"
        if not paths and g.exists():paths=sorted(p for p in g.iterdir() if p.is_file() and p.suffix.lower()==".log")
        self.add_paths(paths)
    def add_dialog(self):
        fs,_=QFileDialog.getOpenFileNames(self,"Choose Gaussian outputs",str(self.project or Path.home()),"Gaussian logs (*.log *.LOG)"); self.add_paths([Path(x) for x in fs])
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() and any(Path(u.toLocalFile()).suffix.lower()==".log" or Path(u.toLocalFile()).is_dir() for u in event.mimeData().urls()):event.acceptProposedAction()
    def dropEvent(self,event):
        self.add_paths([Path(u.toLocalFile()) for u in event.mimeData().urls()]);event.acceptProposedAction()
    def add_paths(self,paths):
        cand=[]
        for p in paths:
            if p.is_dir():cand.extend(x for x in p.iterdir() if x.suffix.lower()==".log")
            elif p.suffix.lower()==".log":cand.append(p)
        known={e.data.path.resolve() for e in self.entries}
        for p in cand:
            if p.resolve() in known:continue
            try:
                d=parse_gaussian(p); self.entries.append(Entry(d,detect_role(p),p.stem)); known.add(p.resolve()); self.log(f"Loaded {p.name}: {len(d.atoms)} atoms, {len(d.frequencies)} frequencies, {'complete' if d.normal_termination else 'INCOMPLETE'}.")
            except GaussianParseError as e:self.log(f"ERROR: {e}")
        self.refresh_table()
    def remove_selected(self):
        rows=sorted({index.row() for index in self.table.selectionModel().selectedRows()},reverse=True)
        if not rows:
            QMessageBox.information(self,"Select molecules","Select one or more table rows to remove from the workspace.");return
        names=[self.entries[row].data.path.name for row in rows]
        for row in rows:self.entries.pop(row)
        self.refresh_table();self.log("Removed from workspace: "+", ".join(reversed(names))+". Original files were not deleted.");self._status(f"Removed {len(rows)} molecule file{'s' if len(rows)!=1 else ''} from this workspace.")
    def refresh_table(self):
        self.table.clearContents()
        self.table.setRowCount(len(self.entries))
        for row,e in enumerate(self.entries):
            remove=QPushButton("×"); remove.setFixedSize(25,25); remove.setToolTip(f"Remove {e.data.path.name} from this workspace (original file is kept)"); remove.setStyleSheet("QPushButton{background:#3b1d2a;color:#fca5a5;border:1px solid #7f1d1d;border-radius:5px;font-size:14px;padding:0} QPushButton:hover{background:#7f1d1d;color:white}"); remove.clicked.connect(lambda _=False,r=row:self.remove_row(r)); holder=QWidget(); holder_layout=QHBoxLayout(holder); holder_layout.setContentsMargins(4,2,4,2); holder_layout.addWidget(remove,0,Qt.AlignCenter); self.table.setCellWidget(row,0,holder)
            use=locked_item("✓" if e.enabled else ""); use.setTextAlignment(Qt.AlignCenter); use.setToolTip("Click anywhere in this cell to include or exclude this molecule"); self.table.setItem(row,1,use); file_item=locked_item(e.data.path.name); file_item.setToolTip("Gaussian terminated normally" if e.data.normal_termination else "Warning: normal Gaussian termination was not found"); self.table.setItem(row,2,file_item)
            role=QComboBox(); role.addItems(["Unassigned","Reactant","Product","TS"]); role.setCurrentText(e.role); self._role_color(role,e.role); role.currentTextChanged.connect(lambda v,r=row,c=role:(self._set_role(r,v),self._role_color(c,v))); self.table.setCellWidget(row,3,role)
            self.table.setItem(row,4,locked_item(f"{e.data.charge} / {e.data.multiplicity}")); self.table.setItem(row,5,locked_item(f"{len(e.data.frequencies)} · {len(e.data.imaginary_frequencies)} imag")); self.table.setItem(row,6,locked_item(e.data.model_chemistry or "Unknown")); b=QPushButton(f"Edit… ({len(e.data.bonds)})"); b.clicked.connect(lambda _=False,r=row:self.edit_bonds(r)); self.table.setCellWidget(row,7,b)
    def table_cell_clicked(self,row,column):
        if column!=1:return
        self.entries[row].enabled=not self.entries[row].enabled; self.table.item(row,1).setText("✓" if self.entries[row].enabled else ""); self._status(f"{self.entries[row].label} will {'be used' if self.entries[row].enabled else 'not be used'} in the calculation.")
    def remove_row(self,row):
        name=self.entries[row].data.path.name; self.entries.pop(row); self.refresh_table(); self.log(f"Removed from workspace: {name}. Original file was not deleted."); self._status(f"Removed {name} from this workspace.")
    def _role_color(self,c,r):c.setStyleSheet(f"QComboBox{{background:{ {'Reactant':'#fee440','Product':'#04e762','TS':'#64dfdf','Unassigned':'#edede9'}[r]};color:#050505;font-weight:700}}")
    def edit_bonds(self,row):
        e=self.entries[row]; cur=", ".join(f"{k}:{v}" for k,v in sorted(e.data.bonds.items())); value,ok=QInputDialog.getMultiLineText(self,f"Edit bonds — {e.label}","Comma-separated atom pairs and orders (1-2:1, 2-3:2)",cur)
        if not ok:return
        try:
            parsed={}
            for part in filter(None,(p.strip() for p in value.split(","))): pair,sep,order=part.partition(":"); parsed[pair.strip()]=int(order) if sep else 1
            e.data.bonds=parsed; self.refresh_table()
        except ValueError:QMessageBox.warning(self,"Invalid bonds","Use entries such as 1-2:1, 2-3:2")
    def _enable(self,r,s):self.entries[r].enabled=s==Qt.Checked.value
    def _set_role(self,r,v):self.entries[r].role=v
    def settings(self):return Settings(self.tunnel.currentText(),self.tmin.value(),self.tmax.value(),self.tcount.value(),"docker",self.image.text().strip(),self.amd64.isChecked(),self.thermo.isChecked(),self.reaction_name.text().strip())
    def generate(self):
        if not self.project:QMessageBox.warning(self,"Project required","Choose a project folder first.");return False
        errors=validate(self.entries,self.settings())
        if errors:self._status("Please fix the project issues.",True);self.log("VALIDATION FAILED:\n• "+"\n• ".join(errors));QMessageBox.warning(self,"Cannot generate","\n".join(errors));return False
        try:path=generate_project(self.project,self.entries,self.settings())
        except (OSError,ValueError) as e:self._status(str(e),True);return False
        self.log(f"Generated {path.name} and {len([e for e in self.entries if e.enabled])} species files.");self.progress.setValue(20);return True
    def _docker(self):return shutil.which("docker") or next((p for p in ("/usr/local/bin/docker","/opt/homebrew/bin/docker","/Applications/Docker.app/Contents/Resources/bin/docker") if Path(p).is_file()),"docker")
    def run_arkane(self):
        if self.process.state()!=QProcess.NotRunning or not self.generate():return
        program,args=docker_command(self.project,self.settings());program=self._docker() if program=="docker" else program
        try:
            check=subprocess.run([program,"info"],capture_output=True,text=True,timeout=8)
            if check.returncode:raise OSError
        except (OSError,subprocess.TimeoutExpired):QMessageBox.critical(self,"Docker is not ready","Open Docker Desktop and wait until its engine is running.");self._status("Docker Desktop is not running.",True);return
        self.run_started=time.time();self.process_output="";self._disable_results();self.console.clear();self.log(f"Starting Docker image {self.settings().docker_image}…\n");self.progress.setValue(30);self._status("Starting Docker…")
        try:(self.project/"arkane-runner-docker.log").write_text(f"Starting Docker image {self.settings().docker_image}\n",encoding="utf-8")
        except OSError:pass
        self.run_button.setEnabled(False);self.cancel_button.show();self.process.setWorkingDirectory(str(self.project));self.process.start(program,args)
    def _read_process(self):
        out=bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        if not out:return
        self.process_output+=out;self.console.moveCursor(QTextCursor.End);self.console.insertPlainText(out)
        if "Loading species" in out:self.progress.setValue(50);self._status("Loading species and statistical mechanics…")
        if "Saving kinetics" in out:self.progress.setValue(85);self._status("Fitting reaction kinetics…")
        try:
            with (self.project/"arkane-runner-docker.log").open("a",encoding="utf-8") as f:f.write(out)
        except OSError:pass
    def _process_finished(self,code,_):
        self._read_process();self.run_button.setEnabled(True);self.cancel_button.hide();self._update_results()
        if code==0:self.progress.setValue(100);self._status(f"Calculation completed successfully in {time.time()-self.run_started:.1f} seconds.",success=True);self.log("\n✓ Arkane finished successfully.")
        else:self.progress.setValue(0);msg=self._friendly_error(self.process_output);self._status(msg,True);self.log(f"\nArkane stopped with exit code {code}. {msg}")
    def _friendly_error(self,o):
        if "barrier heights" in o and "Eckart" in o:return "Eckart needs positive forward and reverse barriers. Try Wigner and verify the TS."
        if "cannot execute binary file" in o:return "Container architecture mismatch. Keep linux/amd64 enabled on Apple Silicon."
        if "permission denied" in o.lower() and "mount" in o.lower():return "Docker cannot access this folder. Enable Desktop sharing in Docker settings."
        return "Arkane did not complete. Review the final traceback in the console."
    def _status(self,text,error=False,success=False):self.status.setText(text);self.status.setObjectName("error" if error else "success" if success else "subtitle");self.status.style().unpolish(self.status);self.status.style().polish(self.status)
    def _disable_results(self):
        for n,b in self.result_buttons.items():b.setEnabled(n==".")
    def _update_results(self):
        for n,b in getattr(self,"result_buttons",{}).items():
            file_name="output.py" if n in (":rate",":excel") else n; path=self.project/file_name if self.project and file_name!="." else self.project
            fresh=bool(path and path.exists() and (not self.run_started or path.stat().st_mtime>=self.run_started-1))
            b.setEnabled(bool(self.project and (n=="." or fresh)))
    def log(self,m):self.console.append(m)
    def open_result(self,n):
        if not self.project:return
        if n==":rate":
            try:RatePlotDialog(self.project/"output.py",self).exec()
            except (OSError,ValueError) as error:QMessageBox.warning(self,"Rate graph unavailable",str(error))
            return
        if n==":excel":
            target=self.project/"rate-constants.xlsx"
            try:
                export_rate_workbook(self.project/"output.py",target)
                self._status("Excel workbook created with the rate table and graph.",success=True);self.log(f"Created {target.name} with an editable Excel chart.")
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
            except (OSError,ValueError) as error:QMessageBox.warning(self,"Excel export unavailable",str(error))
            return
        p=self.project if n=="." else self.project/n
        if not p.exists():QMessageBox.information(self,"Not available",f"{n} has not been created yet.");return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion");app.setStyleSheet(DARK_THEME);w=MainWindow();w.show();sys.exit(app.exec())
if __name__=="__main__":main()
