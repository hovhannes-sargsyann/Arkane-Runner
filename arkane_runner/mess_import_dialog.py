"""Explicit, reviewable Gaussian import for the MESS runner."""
from pathlib import Path
import tempfile
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QHBoxLayout,QLabel,
    QPushButton,QDoubleSpinBox,QFileDialog,QMessageBox,QScrollArea,QWidget,
    QTableWidget,QTableWidgetItem,QComboBox,QHeaderView,QAbstractItemView)
from .mess_gaussian import generate_mess
from .gaussian import detect_role

class MessImportDialog(QDialog):
    def __init__(self, parent, temperatures, pressures):
        super().__init__(parent)
        self.setWindowTitle('Gaussian logs → MESS'); self.resize(900,650);self.setAcceptDrops(True)
        self.output_path=None; self.temperatures=temperatures; self.pressures=pressures
        outer=QVBoxLayout(self); scroll=QScrollArea(); scroll.setWidgetResizable(True)
        body=QWidget(); form=QFormLayout(body); scroll.setWidget(body); outer.addWidget(scroll)
        info=QLabel('One reactant ⇌ one product through one TS. Select three completed Gaussian frequency logs. '
                    'Same formula, charge, spin and model chemistry required. RRHO, unscaled frequencies/ZPE, '
                    'no tunneling or hindered rotors. For multiwell or bimolecular networks use a prepared .inp.');info.setWordWrap(True);form.addRow(info)
        self.paths=[]
        actions=QHBoxLayout();add=QPushButton('Add .log files…');add.clicked.connect(self.choose)
        remove=QPushButton('Remove selected');remove.clicked.connect(self.remove_selected)
        actions.addWidget(add);actions.addWidget(remove);actions.addStretch();form.addRow(actions)
        drop=QLabel('Drop logs here or add several at once. Reag*, Prod*, TS* names assign roles automatically.');drop.setWordWrap(True);form.addRow(drop)
        self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['Use','File','Role','Symmetry'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.table.setColumnWidth(0,55);self.table.setColumnWidth(2,145);self.table.setColumnWidth(3,110)
        self.table.setMinimumHeight(205);self.table.cellClicked.connect(self.toggle_use);form.addRow(self.table)
        hint=QLabel('Default collision estimates are filled in automatically (bath-gas mass corresponds to N₂). '
                    'You can leave them unchanged for exploratory runs or edit them below. They are NOT extracted from Gaussian '
                    'or validated for your system; pressure-dependent results are approximate. Both wells share this model. '
                    'Epsilon is in cm⁻¹, not kelvin. Symmetry and TS connectivity still need scientific review.');hint.setWordWrap(True);form.addRow(hint)
        self.params={}
        advanced=QPushButton('Advanced collision settings');advanced.setCheckable(True);form.addRow(advanced)
        panel=QWidget();advanced_form=QFormLayout(panel);panel.hide();advanced.toggled.connect(panel.setVisible);form.addRow(panel)
        for key,label,value in [('gas_mass','Bath gas mass (amu)',28.0134),('gas_epsilon','Bath gas epsilon (cm⁻¹)',100),
            ('gas_sigma','Bath gas sigma (Å)',3.5),('well_epsilon','Well epsilon (cm⁻¹)',200),
            ('well_sigma','Well sigma (Å)',4),('factor','Exponential-down factor (cm⁻¹ at 300 K)',200),('power','Energy-transfer temperature exponent',0.85)]:
            spin=QDoubleSpinBox();spin.setDecimals(4);spin.setRange(0.0001,100000);spin.setValue(value)
            advanced_form.addRow(label,spin);self.params[key]=spin
        condition=QLabel(f'Uses the MESS tab conditions: {temperatures[0]:g}–{temperatures[-1]:g} K, '
                         f'{len(temperatures)} points; pressures: '+', '.join(f'{p:g}' for p in pressures)+' bar.');condition.setWordWrap(True);form.addRow(condition)
        buttons=QHBoxLayout();cancel=QPushButton('Cancel');cancel.clicked.connect(self.reject)
        output_hint=QLabel('A new mess-run folder will be created beside the reactant log. Original logs and previous results are preserved.');output_hint.setWordWrap(True);form.addRow(output_hint)
        self.generate=QPushButton('Run MESS with selected logs')
        self.generate.clicked.connect(self.save)
        buttons.addWidget(cancel);buttons.addWidget(self.generate);outer.addLayout(buttons)

    def choose(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Add Gaussian frequency outputs',str(Path.home()),'Gaussian output (*.log *.LOG *.out *.OUT)')
        self.add_paths(paths)

    def add_paths(self,paths):
        for value in paths:
            path=Path(value).resolve()
            if path in self.paths:continue
            if not path.is_file() or path.suffix.lower() not in ('.log','.out'):continue
            row=self.table.rowCount();self.table.insertRow(row);self.paths.append(path)
            use=QTableWidgetItem('✓');use.setData(Qt.UserRole,True);use.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row,0,use)
            name=QTableWidgetItem(path.name);name.setToolTip(str(path));self.table.setItem(row,1,name)
            role=QComboBox();role.addItems(['Unassigned','Reactant','Product','TS']);role.setCurrentText(detect_role(path));self.table.setCellWidget(row,2,role)
            spin=QDoubleSpinBox();spin.setRange(.001,1000);spin.setDecimals(3);spin.setValue(1)
            spin.setToolTip('Effective rotational symmetry factor; default 1. Review for your molecule.')
            self.table.setCellWidget(row,3,spin);self.table.setRowHeight(row,40)

    def toggle_use(self,row,column):
        if column==0:
            item=self.table.item(row,0);enabled=not item.data(Qt.UserRole)
            item.setData(Qt.UserRole,enabled);item.setText('✓' if enabled else '')

    def remove_selected(self):
        for row in sorted({i.row() for i in self.table.selectionModel().selectedRows()},reverse=True):
            self.table.removeRow(row);self.paths.pop(row)

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() and any(u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in ('.log','.out') for u in event.mimeData().urls()):event.acceptProposedAction()

    def dropEvent(self,event):
        self.add_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]);event.acceptProposedAction()

    def selected_inputs(self):
        selected={}
        for row,path in enumerate(self.paths):
            if not self.table.item(row,0).data(Qt.UserRole):continue
            role=self.table.cellWidget(row,2).currentText()
            if role=='Unassigned':raise ValueError(f'Assign a role to {path.name}, or deselect it.')
            if role in selected:raise ValueError(f'Choose only one {role}. Deselect extra files for this single-channel model.')
            selected[role]=(path,self.table.cellWidget(row,3).value())
        roles=('Reactant','Product','TS')
        if set(selected)!=set(roles):raise ValueError('Select exactly one Reactant, one Product and one TS.')
        return [selected[r][0] for r in roles],[selected[r][1] for r in roles]

    def save(self):
        try:
            paths,symmetry=self.selected_inputs()
            text=generate_mess(paths,symmetry,
                               {k:s.value() for k,s in self.params.items()},self.temperatures,self.pressures)
            folder=Path(tempfile.mkdtemp(prefix='mess-run-',dir=paths[0].parent))
            p=folder/'gaussian-mess.inp'
            p.write_text(text,encoding='utf-8');self.output_path=p;self.accept()
        except (OSError,ValueError) as e:QMessageBox.warning(self,'Cannot generate MESS input',str(e))
