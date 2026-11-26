"""PySide6 desktop UI for Arkane Runner."""
from __future__ import annotations
import json, math, platform, re, shlex, shutil, subprocess, sys, time, zipfile
from xml.sax.saxutils import escape
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt, QUrl, QPointF, QRectF
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen, QPixmap, QTextCursor
from PySide6.QtWidgets import (QAbstractSpinBox,QApplication,QCheckBox,QComboBox,QDoubleSpinBox,QFileDialog,QFormLayout,QFrame,QGroupBox,QHBoxLayout,QHeaderView,QInputDialog,QLabel,QLayout,QLineEdit,QListWidget,QListWidgetItem,QMainWindow,QMessageBox,QProgressBar,QPushButton,QScrollArea,QSizePolicy,QSpinBox,QSplitter,QTabWidget,QTableWidget,QTableWidgetItem,QTextEdit,QVBoxLayout,QWidget)
from .gaussian import GaussianParseError, detect_role, parse_gaussian
from .project import Entry, Settings, docker_command, generate_project, validate
from .calculation_compare import ComparisonDialog
from .rate_plot import RatePlotDialog
from .excel_export import export_rate_workbook
from .mess_import_dialog import MessImportDialog
from PySide6.QtWidgets import QDialog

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

# Neutral charcoal surfaces shared by all program tabs and dialogs.
_GREY_PALETTE = {
    "#0b1220": "#242424", "#080e19": "#202020", "#dbe4f0": "#e5e5e5",
    "#94a3b8": "#b0b0b0", "#0e2034": "#303030", "#7dd3fc": "#d4d4d4",
    "#111a2b": "#2b2b2b", "#293750": "#454545", "#334155": "#505050",
    "#aebed2": "#bdbdbd", "#24324a": "#3b3b3b", "#405274": "#5a5a5a",
    "#304361": "#484848", "#6ea8fe": "#909090", "#172033": "#2d2d2d",
    "#64748b": "#858585", "#293548": "#404040", "#182235": "#303030",
    "#3a4a63": "#555555", "#0e1726": "#252525", "#131e30": "#2d2d2d",
    "#26354b": "#444444", "#34425a": "#505050", "#202d43": "#383838",
    "#394963": "#505050", "#445572": "#606060", "#34445d": "#505050",
    "#26344b": "#383838", "#111827": "#242424", "#465873": "#606060",
    "#2b3a51": "#484848", "#2c3d58": "#404040", "#526784": "#666666",
    "#2563eb": "#505050", "#60a5fa": "#aaaaaa", "#1d4ed8": "#505050",
    "#3b82f6": "#777777",
}
for _original, _grey in _GREY_PALETTE.items():
    DARK_THEME = DARK_THEME.replace(_original, _grey)
DARK_THEME += """
QTabWidget::pane{border:1px solid #505050;background:#242424;border-radius:5px}
QTabBar::tab{background:#303030;color:#bdbdbd;border:1px solid #505050;padding:9px 22px;margin-right:3px;border-top-left-radius:5px;border-top-right-radius:5px}
QTabBar::tab:selected{background:#484848;color:#ffffff;border-bottom:2px solid #6fffe9}
QTabBar::tab:hover:!selected{background:#3b3b3b;color:#ffffff}
"""

def card():
    f=QFrame(); f.setObjectName("card"); l=QVBoxLayout(f); l.setContentsMargins(16,14,16,14); l.setSpacing(10); return f,l

def locked_item(text):
    item=QTableWidgetItem(text); item.setFlags(item.flags() & ~Qt.ItemIsEditable); return item

def mess_number(value):
    return float(value.replace("D","E").replace("d","e"))

def parse_mess_rates(text,input_text=""):
    """Read the final T/P grids once, excluding total-loss/self channels."""
    marker="Temperature-Pressure Rate Tables:"
    if marker not in text:raise ValueError("No temperature-pressure rate tables found in this MESS output.")
    wells=set(re.findall(r"^\s*Well\s+(\S+)",input_text,re.M))
    if not wells:
        well_section=text.split("Wells (",1)[-1].split("Well-to-Well Barriers",1)[0] if "Wells (" in text else ""
        for line in well_section.splitlines():
            bits=line.split()
            if len(bits)==3:
                try:mess_number(bits[1]);mess_number(bits[2]);wells.add(bits[0])
                except ValueError:pass
    bimolecular=set(re.findall(r"^\s*Bimolecular\s+(\S+)",input_text,re.M))
    units=re.search(r"Unimolecular Rate Units:\s*([^;\n]+);\s*Bimolecular Rate Units:\s*([^\n]+)",text)
    uni=units.group(1).strip() if units else "1/sec"
    bi=units.group(2).strip() if units else "cm^3/sec"
    pressure_unit=re.search(r"P\((bar|atm|torr)\)",text)
    pressure_factor={"bar":1,"atm":1.01325,"torr":1.01325/760}.get(pressure_unit.group(1) if pressure_unit else "bar",1)
    rows=[]; reaction=None; temperatures=[]
    for line in text.split(marker,1)[1].splitlines():
        bits=line.split()
        if not bits:continue
        match=re.fullmatch(r"\s*(\S+)\s*->\s*(\S+)\s*",line)
        if match:
            source,target=match.groups()
            reaction=(source,target) if source!=target else None; temperatures=[];continue
        if re.fullmatch(r"\s*\S+\s*->\s*",line):reaction=None;temperatures=[];continue
        if bits[0]=="P\\T":
            try:temperatures=[mess_number(v) for v in bits[1:]]
            except ValueError:temperatures=[]
            continue
        if reaction and temperatures and len(bits)==len(temperatures)+1:
            try:
                pressure=None if bits[0]=="O-O" else mess_number(bits[0])*pressure_factor
                values=[None if v in ("***","---") else mess_number(v) for v in bits[1:]]
            except ValueError:continue
            if pressure is not None and (not math.isfinite(pressure) or pressure<=0):continue
            source,target=reaction
            unit=uni if source in wells else bi if source in bimolecular else "unspecified"
            for temperature,rate in zip(temperatures,values):
                if rate is not None and math.isfinite(rate) and rate>=0 and math.isfinite(temperature) and temperature>0:
                    rows.append({"reaction":f"{source}->{target}","temperature":temperature,"pressure":pressure,"rate":rate,"units":unit})
    if not rows:raise ValueError("MESS has not written any readable reaction-rate grids yet.")
    return rows

def mess_run_input(source,temperatures,pressures):
    """Override only global controls; keep all molecular/network data verbatim."""
    lines=source.read_text().splitlines(); split=None
    for index,line in enumerate(lines):
        if re.match(r"^\s*Model(?:\s|$)",line):split=index;break
    if split is None:raise ValueError("The MESS input has no Model section.")
    output_stem=source.stem+".runner"
    directives={"TemperatureList[K]":" ".join(f"{x:.12g}" for x in temperatures),
                "PressureList[bar]":" ".join(f"{x:.12g}" for x in pressures),
                "RateOutput":output_stem+".rate","LogOutput":output_stem+".log"}
    prefix=[]
    for line in lines[:split]:
        key=line.strip().split(maxsplit=1)[0] if line.strip() else ""
        if key in ("RateOutput","LogOutput") or re.match(r"^(TemperatureList|PressureList)\[",key):continue
        prefix.append(line)
    generated=source.with_name(output_stem+".inp")
    generated.write_text("\n".join(["# Generated by Arkane Runner; original input preserved."]+prefix+
        [f"{key} {value}" for key,value in directives.items()]+[""]+lines[split:])+"\n")
    return generated

def export_mess_excel(rows,target):
    """Native Excel scatter charts using OOXML; no extra runtime dependency."""
    main="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg="http://schemas.openxmlformats.org/package/2006/relationships"
    chart_ns="http://schemas.openxmlformats.org/drawingml/2006/chart"
    a="http://schemas.openxmlformats.org/drawingml/2006/main"
    def col(n):
        result=""
        while n:n,k=divmod(n-1,26);result=chr(65+k)+result
        return result
    def label(p):return "High-pressure limit" if p is None else f"{p:g} bar"
    def cell(address,value):
        if isinstance(value,(int,float)):return f'<c r="{address}"><v>{value:.15g}</v></c>'
        return f'<c r="{address}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>'
    def title(text):
        return f'<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>{escape(text)}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>'
    reactions=list(dict.fromkeys(r["reaction"] for r in rows));parts={};sheets=[];overrides=[]
    for index,reaction in enumerate(reactions,1):
        data=[r for r in rows if r["reaction"]==reaction];unit=data[0]["units"]
        temps=sorted({r["temperature"] for r in data});pressures=sorted({r["pressure"] for r in data},key=lambda p:float("inf") if p is None else p)
        sheet=f"Reaction {index}";sheets.append(f'<sheet name="{sheet}" sheetId="{index}" r:id="rId{index}"/>')
        lookup={(r["temperature"],r["pressure"]):r["rate"] for r in data}
        headers=["Temperature (K)"]+[f"{reaction}: k at {label(p)} ({unit})" for p in pressures]
        xml_rows=['<row r="1">'+''.join(cell(f"{col(j)}1",v) for j,v in enumerate(headers,1))+'</row>']
        for rownum,t in enumerate(temps,2):
            values=[t]+[lookup.get((t,p)) for p in pressures]
            xml_rows.append(f'<row r="{rownum}">'+''.join(cell(f"{col(j)}{rownum}",v) for j,v in enumerate(values,1) if v is not None)+'</row>')
        parts[f"xl/worksheets/sheet{index}.xml"]=f'<worksheet xmlns="{main}" xmlns:r="{rel}"><cols><col min="1" max="1" width="20" customWidth="1"/><col min="2" max="{len(headers)}" width="38" customWidth="1"/></cols><sheetData>{"".join(xml_rows)}</sheetData><drawing r:id="rId1"/></worksheet>'
        parts[f"xl/worksheets/_rels/sheet{index}.xml.rels"]=f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/drawing" Target="../drawings/drawing{index}.xml"/></Relationships>'
        parts[f"xl/drawings/drawing{index}.xml"]=f'<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="{a}"><xdr:twoCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{len(temps)+4}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>10</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{len(temps)+25}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to><xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="{index}" name="Rate chart {index}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="{chart_ns}"><c:chart xmlns:c="{chart_ns}" xmlns:r="{rel}" r:id="rId1"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor></xdr:wsDr>'
        parts[f"xl/drawings/_rels/drawing{index}.xml.rels"]=f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/chart" Target="../charts/chart{index}.xml"/></Relationships>'
        series=[]
        for j,p in enumerate(pressures):
            valid=[(t,lookup[(t,p)]) for t in temps if (t,p) in lookup and lookup[(t,p)]>0]
            if not valid:continue
            def cache(values):return f'<c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="{len(values)}"/>'+''.join(f'<c:pt idx="{k}"><c:v>{v:.15g}</c:v></c:pt>' for k,v in enumerate(values) if v is not None)+'</c:numCache>'
            # Every exported value remains in the table; zero rates are omitted from log charts.
            series.append(f'<c:ser><c:idx val="{j}"/><c:order val="{j}"/><c:tx><c:v>{label(p)}</c:v></c:tx><c:marker><c:symbol val="circle"/><c:size val="4"/></c:marker><c:xVal><c:numRef><c:f>\'{sheet}\'!$A$2:$A${len(temps)+1}</c:f>{cache(temps)}</c:numRef></c:xVal><c:yVal><c:numRef><c:f>\'{sheet}\'!${col(j+2)}$2:${col(j+2)}${len(temps)+1}</c:f>{cache([lookup.get((t,p)) if lookup.get((t,p),0)>0 else None for t in temps])}</c:numRef></c:yVal><c:smooth val="0"/></c:ser>')
        chart=f'<c:chartSpace xmlns:c="{chart_ns}" xmlns:a="{a}"><c:chart>{title(reaction)}<c:plotArea><c:layout/><c:scatterChart><c:scatterStyle val="lineMarker"/>{"".join(series)}<c:axId val="1"/><c:axId val="2"/></c:scatterChart><c:valAx><c:axId val="1"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="b"/>{title("Temperature (K)")}<c:crossAx val="2"/><c:crosses val="autoZero"/></c:valAx><c:valAx><c:axId val="2"/><c:scaling><c:logBase val="10"/><c:orientation val="minMax"/></c:scaling><c:axPos val="l"/>{title("Rate constant ("+unit+")")}<c:numFmt formatCode="0.00E+00" sourceLinked="0"/><c:crossAx val="1"/><c:crosses val="autoZero"/></c:valAx></c:plotArea><c:legend><c:legendPos val="b"/></c:legend><c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart></c:chartSpace>'
        parts[f"xl/charts/chart{index}.xml"]=chart
        for part,kind in ((f"/xl/worksheets/sheet{index}.xml","spreadsheetml.worksheet"),(f"/xl/drawings/drawing{index}.xml","drawing"),(f"/xl/charts/chart{index}.xml","drawingml.chart")):
            overrides.append(f'<Override PartName="{part}" ContentType="application/vnd.openxmlformats-officedocument.{kind}+xml"/>')
    parts["[Content_Types].xml"]='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join(overrides)+'</Types>'
    parts["_rels/.rels"]=f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    parts["xl/workbook.xml"]=f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>{"".join(sheets)}</sheets></workbook>'
    parts["xl/_rels/workbook.xml.rels"]=f'<Relationships xmlns="{pkg}">'+''.join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,len(sheets)+1))+'</Relationships>'
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,content in parts.items():archive.writestr(name,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+content)

class MessRateGraph(QWidget):
    COLORS=("#6fffe9","#fee440","#64b5f6","#ee99ee","#04e762","#ff9966")
    def __init__(self,parent=None):
        super().__init__(parent);self.rows=[];self.reaction="";self.pressure="all";self.setMinimumHeight(180)
    def set_data(self,rows,reaction,pressure="all"):
        self.rows=rows;self.reaction=reaction;self.pressure=pressure;self.update()
    def paintEvent(self,event):
        painter=QPainter(self);painter.setRenderHint(QPainter.Antialiasing);painter.fillRect(self.rect(),QColor("#242424"))
        rows=[r for r in self.rows if r["reaction"]==self.reaction and r["rate"]>0 and (self.pressure=="all" or r["pressure"]==self.pressure)]
        painter.setPen(QColor("#e5e5e5"))
        if not rows:
            painter.drawText(self.rect(),Qt.AlignCenter,"Run MESS or load an existing rate output to see its graph.");return
        legend_width=painter.fontMetrics().horizontalAdvance("High-pressure limit")+48
        area=QRectF(90,35,max(1,self.width()-120-legend_width),max(1,self.height()-90))
        xmin=min(r["temperature"] for r in rows);xmax=max(r["temperature"] for r in rows)
        if xmin==xmax:xmin-=1;xmax+=1
        ymin=math.floor(min(math.log10(r["rate"]) for r in rows));ymax=math.ceil(max(math.log10(r["rate"]) for r in rows))
        if ymin==ymax:ymax+=1
        def point(r):return QPointF(area.left()+(r["temperature"]-xmin)/(xmax-xmin)*area.width(),area.bottom()-(math.log10(r["rate"])-ymin)/(ymax-ymin)*area.height())
        painter.drawText(QRectF(90,5,area.width(),25),Qt.AlignCenter,f'{self.reaction} — rate constant ({rows[0]["units"]}), log scale')
        for i in range(6):
            fraction=i/5;x=area.left()+fraction*area.width();y=area.bottom()-fraction*area.height()
            painter.setPen(QPen(QColor("#444444"),1));painter.drawLine(QPointF(x,area.top()),QPointF(x,area.bottom()));painter.drawLine(QPointF(area.left(),y),QPointF(area.right(),y))
            painter.setPen(QColor("#cccccc"));painter.drawText(QRectF(x-35,area.bottom()+5,70,20),Qt.AlignCenter,f"{xmin+fraction*(xmax-xmin):g}")
            painter.drawText(QRectF(0,y-10,82,20),Qt.AlignRight|Qt.AlignVCenter,f"{10**(ymin+fraction*(ymax-ymin)):.1e}")
        painter.drawText(QRectF(area.left(),area.bottom()+28,area.width(),22),Qt.AlignCenter,"Temperature (K)")
        pressures=sorted({r["pressure"] for r in rows},key=lambda p:float("inf") if p is None else p)
        for i,pressure in enumerate(pressures):
            color=QColor(self.COLORS[i%len(self.COLORS)]);painter.setPen(QPen(color,2));painter.setBrush(color)
            points=[point(r) for r in sorted((r for r in rows if r["pressure"]==pressure),key=lambda r:r["temperature"])]
            for first,second in zip(points,points[1:]):painter.drawLine(first,second)
            for p in points:painter.drawEllipse(p,3,3)
        labels=["High-pressure limit" if p is None else f"{p:g} bar" for p in pressures]
        legend_x=area.right()+24
        capacity=max(1,int(area.height()//28))
        shown=len(labels) if len(labels)<=capacity else max(0,capacity-2)
        for i,label in enumerate(labels[:shown]):
            y=area.top()+i*28
            painter.setPen(QPen(QColor(self.COLORS[i%len(self.COLORS)]),2))
            painter.drawLine(QPointF(legend_x,y+12),QPointF(legend_x+18,y+12))
            painter.drawText(QRectF(legend_x+26,y,legend_width-26,25),Qt.AlignLeft|Qt.AlignVCenter,label)
        if shown<len(labels):
            painter.setPen(QColor("#cccccc"))
            painter.drawText(QRectF(legend_x,area.top()+shown*28,legend_width,56),Qt.AlignLeft|Qt.TextWordWrap,
                             f"+{len(labels)-shown} more. Select a pressure above.")

class MessGraphWindow(QDialog):
    """Independent, resizable view of the selected run's rate data."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("MESS — Rate graph")
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)
        self.resize(1100,740);self.rows=[]
        layout=QVBoxLayout(self);selectors=QHBoxLayout()
        self.reaction=QComboBox();self.pressure=QComboBox()
        selectors.addWidget(QLabel("Reaction"));selectors.addWidget(self.reaction,1)
        selectors.addWidget(QLabel("Pressure"));selectors.addWidget(self.pressure,1)
        layout.addLayout(selectors);self.graph=MessRateGraph();layout.addWidget(self.graph,1)
        close=QPushButton("Close");close.clicked.connect(self.close);layout.addWidget(close,0,Qt.AlignRight)
        self.reaction.currentTextChanged.connect(self.refresh_pressures)
        self.pressure.currentIndexChanged.connect(self.draw)

    def set_data(self,rows,reaction="",pressure="all"):
        self.rows=[dict(row) for row in rows]
        self.reaction.blockSignals(True);self.reaction.clear()
        self.reaction.addItems(list(dict.fromkeys(r["reaction"] for r in self.rows)))
        if reaction:self.reaction.setCurrentText(reaction)
        self.reaction.blockSignals(False);self.refresh_pressures()
        index=self.pressure.findData(pressure)
        if index>=0:self.pressure.setCurrentIndex(index)
        self.draw()

    def refresh_pressures(self,*_):
        self.pressure.blockSignals(True);self.pressure.clear();self.pressure.addItem("All pressures","all")
        values={r["pressure"] for r in self.rows if r["reaction"]==self.reaction.currentText()}
        for p in sorted(values,key=lambda v:float('inf') if v is None else v):
            self.pressure.addItem("High-pressure limit" if p is None else f"{p:g} bar",p)
        self.pressure.blockSignals(False);self.draw()

    def draw(self,*_):
        self.graph.set_data(self.rows,self.reaction.currentText(),self.pressure.currentData())

class LargeStepper(QWidget):
    def __init__(self,spin):
        super().__init__(); spin.setButtonSymbols(QAbstractSpinBox.NoButtons); layout=QHBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(5); layout.addWidget(spin,1)
        down=QPushButton("▼"); up=QPushButton("▲")
        for button in (down,up): button.setFixedSize(27,28); button.setAutoRepeat(True); button.setStyleSheet("QPushButton{font-size:11px;font-weight:600;padding:0;background:#404040} QPushButton:hover{background:#555555}")
        down.clicked.connect(spin.stepDown); up.clicked.connect(spin.stepUp); layout.addWidget(down); layout.addWidget(up)

class DropTable(QTableWidget):
    def __init__(self,owner):
        super().__init__(0,9); self.owner=owner; self.setAcceptDrops(True); self.setAlternatingRowColors(True); self.setSelectionBehavior(QTableWidget.SelectRows); self.cellClicked.connect(owner.table_cell_clicked)
        self.setHorizontalHeaderLabels(["","Use","File","Role","Charge / Mult","Frequencies","Model","Bonds","Energy file (optional)"]); self.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch); self.horizontalHeader().setSectionResizeMode(6,QHeaderView.Stretch); self.setColumnWidth(0,38); self.setColumnWidth(1,58); self.setColumnWidth(7,100); self.setColumnWidth(8,240)
    def dragEnterEvent(self,e):
        if self._drop_paths(e): e.acceptProposedAction()
        else: e.ignore()
    def dragMoveEvent(self,e):
        if self._drop_paths(e): e.acceptProposedAction()
        else: e.ignore()
    def _drop_paths(self,e):
        return [Path(u.toLocalFile()) for u in e.mimeData().urls()
                if u.isLocalFile() and (Path(u.toLocalFile()).suffix.lower()=='.log' or Path(u.toLocalFile()).is_dir())]
    def dropEvent(self,e):
        paths=self._drop_paths(e)
        if paths: self.owner.add_paths(paths); e.acceptProposedAction()
        else: e.ignore()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("Arkane Runner"); self.resize(1180,820); self.setAcceptDrops(True); self.project=None; self.entries=[]; self.run_started=0.; self.process_output=""
        self.process=QProcess(self); self.process.setProcessChannelMode(QProcess.MergedChannels); self.process.readyReadStandardOutput.connect(self._read_process); self.process.finished.connect(self._process_finished)
        self.mess_process=QProcess(self); self.mess_process.setProcessChannelMode(QProcess.MergedChannels); self.mess_process.readyReadStandardOutput.connect(self._read_mess); self.mess_process.finished.connect(self._mess_finished)
        self.mess_run_input=None; self.mess_output_before={}; self.mess_active_input=None; self.mess_rates=[]; self.mess_rates_signature=None
        self._build_ui(); self.setMinimumSize(480,320); self._update_results(); self._fit_screen()
        self.mess_results_timer=QTimer(self); self.mess_results_timer.setInterval(1000)
        self.mess_results_timer.timeout.connect(self._update_mess_results)
        self.mess_process.errorOccurred.connect(self._mess_process_error)
    def _build_ui(self):
        c=QWidget(); self.setCentralWidget(c); root=QVBoxLayout(c); root.setSizeConstraint(QLayout.SetNoConstraint); root.setContentsMargins(18,16,18,16); root.setSpacing(12)
        head=QHBoxLayout(); icon=QLabel(); ip=Path(__file__).resolve().parent.parent/"assets"/"arkane-runner-icon.png"
        if ip.exists(): icon.setPixmap(QPixmap(str(ip)).scaled(54,54,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        titles=QVBoxLayout(); title=QLabel("Kinetics Runner"); title.setObjectName("title"); sub=QLabel("Arkane, MESS, KiSThelP and ChemRate workspace"); sub.setObjectName("subtitle"); sub.setWordWrap(True); titles.addWidget(title); titles.addWidget(sub); head.addWidget(icon); head.addLayout(titles); head.addStretch()
        compare = QPushButton("Compare calculations…")
        compare.setObjectName("result")
        compare.setToolTip("Compare two Arkane outputs and overlay their rate graphs")
        compare.clicked.connect(self.compare_calculations)
        head.addWidget(compare)
        root.addLayout(head)
        self.tabs=QTabWidget(); root.addWidget(self.tabs,1); arkane_page=QWidget(); page=QVBoxLayout(arkane_page); page.setContentsMargins(4,8,4,4); page.setSpacing(12); self.tabs.addTab(self._scroll_page(arkane_page),"Arkane")
        pc,p=card(); st=QLabel("STEP 1  ·  PROJECT & GAUSSIAN FILES"); st.setObjectName("step"); p.addWidget(st); row=QHBoxLayout()
        choose=QPushButton("Choose project…"); choose.clicked.connect(self.choose_project); scan=QPushButton("Scan folder"); scan.clicked.connect(self.scan_project); add=QPushButton("Add .log files…"); add.clicked.connect(self.add_dialog); self.folder_label=QLabel("No project selected — choose a folder or drop Gaussian logs below"); self.folder_label.setObjectName("subtitle")
        for w in (choose,scan,add): row.addWidget(w)
        row.addWidget(self.folder_label,1); p.addLayout(row); self.table=DropTable(self); self.table.setMinimumHeight(230); p.addWidget(self.table); page.addWidget(pc,3)
        middle=QSplitter(); sc,s=card(); sc.setMinimumWidth(410); h=QLabel("STEP 2  ·  CALCULATION SETTINGS"); h.setObjectName("step"); s.addWidget(h); form=QFormLayout()
        self.reaction_name=QLineEdit("reaction1"); self.tunnel=QComboBox(); self.tunnel.addItems(["Wigner","Eckart"]); self.tunnel.currentTextChanged.connect(self._tunneling_help); self.tunnel_help=QLabel(); self.tunnel_help.setWordWrap(True); self.tunnel_help.setObjectName("subtitle")
        self.tmin=QDoubleSpinBox(); self.tmin.setRange(1,10000); self.tmin.setValue(300); self.tmin.setSuffix(" K"); self.tmax=QDoubleSpinBox(); self.tmax.setRange(2,20000); self.tmax.setValue(2000); self.tmax.setSuffix(" K"); self.tcount=QSpinBox(); self.tcount.setRange(2,1000); self.tcount.setValue(50); self.thermo=QCheckBox("Generate NASA thermochemistry"); self.thermo.setChecked(True)
        for label,w in (("Reaction name",self.reaction_name),("Tunneling",self.tunnel),("",self.tunnel_help),("Tmin",LargeStepper(self.tmin)),("Tmax",LargeStepper(self.tmax)),("Temperature points",LargeStepper(self.tcount))): form.addRow(label,w)
        s.addLayout(form); s.addWidget(self.thermo); adv=QGroupBox("Advanced Docker settings"); adv.setCheckable(True); adv.setChecked(False); adv.toggled.connect(lambda v:self._advanced(adv,v)); af=QFormLayout(adv); self.image=QLineEdit("reactionmechanismgenerator/rmg:4.0.0"); self.amd64=QCheckBox("Use linux/amd64 compatibility mode"); self.amd64.setChecked(platform.machine().lower() in ("arm64","aarch64")); af.addRow("Docker image",self.image); af.addRow("Platform",self.amd64); s.addWidget(adv); self._advanced(adv,False); s.addStretch(); self._tunneling_help("Wigner")
        rc,r=card(); h=QLabel("STEP 3  ·  RUN & RESULTS"); h.setObjectName("step"); r.addWidget(h); self.status=QLabel("Ready when your files and roles are complete."); self.status.setWordWrap(True); r.addWidget(self.status); self.progress=QProgressBar(); self.progress.setRange(0,100); r.addWidget(self.progress)
        br=QHBoxLayout(); self.run_button=QPushButton("Run Arkane"); self.run_button.setObjectName("primary"); self.run_button.clicked.connect(self.run_arkane); self.cancel_button=QPushButton("Cancel run"); self.cancel_button.setObjectName("danger"); self.cancel_button.clicked.connect(self.process.kill); self.cancel_button.hide(); gen=QPushButton("Generate only"); gen.clicked.connect(self.generate); br.addWidget(self.run_button); br.addWidget(gen); br.addWidget(self.cancel_button); br.addStretch(); r.addLayout(br)
        self.console=QTextEdit(); self.console.setReadOnly(True); self.console.setMinimumHeight(120); self.console.setPlaceholderText("Validation and Arkane output appear here."); r.addWidget(self.console,1); results=QGroupBox("Results"); rl=QHBoxLayout(results); self.result_buttons={}
        for label,name in (("Output","output.py"),("Rate graph",":rate"),("Export to Excel",":excel"),("Arkane log","arkane.log"),("Chemkin","chem.inp"),("Plots","plots"),("Project folder",".")):
            b=QPushButton(label); b.setObjectName("result"); b.clicked.connect(lambda _=False,n=name:self.open_result(n)); rl.addWidget(b); self.result_buttons[name]=b
        r.addWidget(results); middle.addWidget(sc); middle.addWidget(rc); middle.setStretchFactor(1,1); page.addWidget(middle,2)
        self._build_mess_tab(); self._build_kisthelp_tab(); self._build_chemrate_tab()

    def _scroll_page(self,page):
        # Keep tall page layouts from forcing the main window beyond the screen.
        scroll=QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame); scroll.setWidget(page)
        scroll.setMinimumSize(0,0)
        scroll.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        return scroll

    def _fit_screen(self):
        screen=self.screen() or QApplication.primaryScreen()
        if screen is None:return
        area=screen.availableGeometry()
        width=min(1180,max(1,area.width()-48))
        height=min(820,max(1,area.height()-72))
        self.resize(width,height)
        self.move(area.x()+(area.width()-self.width())//2,
                  area.y()+(area.height()-self.height())//2)

    def _mess_pressure_values(self):
        return [self.mess_pressures.item(i).data(Qt.UserRole) for i in range(self.mess_pressures.count())]

    def _set_mess_pressures(self,values):
        self.mess_pressures.clear()
        for value in sorted(set(values)):
            if not math.isfinite(value) or value<=0:continue
            item=QListWidgetItem(f"{value:.10g} bar");item.setData(Qt.UserRole,value);self.mess_pressures.addItem(item)

    def _add_mess_pressure(self):
        values=self._mess_pressure_values();value=self.mess_pressure_value.value()
        if value not in values and len(values)<100:
            self._set_mess_pressures(values+[value]);self.mess_override.setChecked(True)

    def _remove_mess_pressure(self):
        row=self.mess_pressures.currentRow()
        if row>=0:
            self.mess_pressures.takeItem(row);self.mess_override.setChecked(True)

    def _program_header(self,title,description):
        page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(18,18,18,18); layout.setSpacing(12)
        heading=QLabel(title); heading.setObjectName("title"); layout.addWidget(heading); info=QLabel(description); info.setWordWrap(True); info.setObjectName("subtitle"); layout.addWidget(info); return page,layout

    def _build_mess_tab(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(6,4,6,4);layout.setSpacing(4)
        info=QLabel("Choose a MESS input or Gaussian logs to convert.");info.setWordWrap(True);info.setObjectName("subtitle");layout.addWidget(info)
        try:installed=subprocess.run([self._docker(),"image","inspect","arkane-runner/mess:latest"],capture_output=True,timeout=4).returncode==0
        except (OSError,subprocess.TimeoutExpired):installed=False
        status=QLabel("✓ Installed in Docker as arkane-runner/mess:latest" if installed else "Not installed: build tools/mess/Dockerfile to enable MESS."); status.setObjectName("success" if installed else "error"); layout.addWidget(status)
        row=QHBoxLayout();self.mess_input=QLineEdit();self.mess_input.setReadOnly(True);choose=QPushButton("Choose files…");choose.clicked.connect(self.choose_mess_input)
        row.addWidget(QLabel("Input file"));row.addWidget(self.mess_input,1);row.addWidget(choose);layout.addLayout(row)
        self.mess_settings=QGroupBox("Temperature & pressure"); settings=QVBoxLayout(self.mess_settings)
        temperatures=QFormLayout(); self.mess_tmin=QDoubleSpinBox();self.mess_tmin.setRange(1,20000);self.mess_tmin.setValue(300);self.mess_tmin.setSuffix(" K")
        self.mess_tmax=QDoubleSpinBox();self.mess_tmax.setRange(1,20000);self.mess_tmax.setValue(800);self.mess_tmax.setSuffix(" K")
        self.mess_tcount=QSpinBox();self.mess_tcount.setRange(2,200);self.mess_tcount.setValue(3)
        for label,spin in (("Tmin",self.mess_tmin),("Tmax",self.mess_tmax),("Temperature points",self.mess_tcount)):
            control=LargeStepper(spin);control.setMaximumWidth(240);temperatures.addRow(label,control)
        pressures=QFormLayout();self.mess_pressures=QListWidget();self.mess_pressures.setFixedHeight(58);self.mess_pressures.setMaximumWidth(320)
        self._set_mess_pressures([0.1,1,10]);pressures.addRow("Pressures (bar)",self.mess_pressures)
        pressure_row=QHBoxLayout();self.mess_pressure_value=QDoubleSpinBox();self.mess_pressure_value.setDecimals(6);self.mess_pressure_value.setRange(0.000001,1000000);self.mess_pressure_value.setValue(1);self.mess_pressure_value.setSuffix(" bar");self.mess_pressure_value.setMaximumWidth(180)
        add_pressure=QPushButton("Add");remove_pressure=QPushButton("Remove selected");add_pressure.clicked.connect(self._add_mess_pressure);remove_pressure.clicked.connect(self._remove_mess_pressure)
        pressure_row.addWidget(self.mess_pressure_value,1);pressure_row.addWidget(add_pressure);pressure_row.addWidget(remove_pressure);pressure_row.addStretch();pressures.addRow(pressure_row)
        self.mess_override=QCheckBox("Use these conditions for the next run");self.mess_override.setChecked(True);pressures.addRow(self.mess_override)
        for spin in (self.mess_tmin,self.mess_tmax,self.mess_tcount):spin.valueChanged.connect(lambda _:self.mess_override.setChecked(True))
        settings.setContentsMargins(10,14,10,4);settings.setSpacing(4);temperatures.setSpacing(4);pressures.setSpacing(4)
        settings.addLayout(temperatures);settings.addLayout(pressures);settings.addStretch()
        actions=QHBoxLayout(); self.mess_run=QPushButton("Run MESS"); self.mess_run.setObjectName("primary"); self.mess_run.clicked.connect(self.run_mess); self.mess_cancel=QPushButton("Cancel"); self.mess_cancel.setObjectName("danger"); self.mess_cancel.clicked.connect(self.mess_process.kill); self.mess_cancel.hide(); self.mess_folder=QPushButton("Open input folder"); self.mess_folder.clicked.connect(self.open_mess_folder); actions.addWidget(self.mess_run); actions.addWidget(self.mess_cancel); actions.addWidget(self.mess_folder); actions.addStretch()
        self.mess_status=QLabel(); self.mess_status.hide(); self.mess_status.setObjectName("subtitle"); layout.addWidget(self.mess_status); self.mess_console=QTextEdit(); self.mess_console.setReadOnly(True); self.mess_console.setPlaceholderText("MESS output appears here.")
        self.mess_views=QTabWidget();self.mess_views.addTab(self.mess_console,"Console")
        graph_page=QWidget();graph_layout=QVBoxLayout(graph_page);selectors=QHBoxLayout()
        self.mess_reaction=QComboBox();self.mess_plot_pressure=QComboBox();selectors.addWidget(QLabel("Reaction"));selectors.addWidget(self.mess_reaction,1);selectors.addWidget(QLabel("Pressure"));selectors.addWidget(self.mess_plot_pressure,1);graph_layout.addLayout(selectors)
        self.mess_graph=MessRateGraph();graph_layout.addWidget(self.mess_graph,1)
        self.mess_units=QLabel("Rate units are read from MESS output and assigned by the source species type.");self.mess_units.setWordWrap(True);graph_layout.addWidget(self.mess_units)
        self.mess_views.addTab(graph_page,"Rate graph")
        # Input spans the top; settings and live results share the lower area.
        container=QWidget();outer=QVBoxLayout(container);outer.setContentsMargins(4,4,4,4);outer.setSpacing(8)
        page.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Maximum)
        left=QWidget();left_layout=QVBoxLayout(left);left_layout.setContentsMargins(0,0,0,0);left_layout.addWidget(self.mess_settings)
        settings_scroll=self._scroll_page(left);settings_scroll.setMinimumWidth(410)
        self.mess_views.setMinimumHeight(80);self.mess_graph.setMinimumHeight(60)
        self.mess_views.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        lower=QSplitter(Qt.Horizontal);lower.addWidget(settings_scroll);lower.addWidget(self.mess_views);lower.setChildrenCollapsible(False);lower.setStretchFactor(1,1);lower.setSizes([410,710])
        outer.addWidget(page);outer.addWidget(lower,1);outer.addLayout(actions);self.tabs.addTab(container,"MESS")
        self.mess_reaction.currentTextChanged.connect(self._draw_mess_graph);self.mess_plot_pressure.currentIndexChanged.connect(self._draw_mess_graph)
        self.mess_choose=choose
        results=QGroupBox("Results"); result_layout=QHBoxLayout(results)
        self.mess_result_buttons={}
        for label,key in (("Rate output","rate"),("Rate graph","graph"),("Export to Excel","excel"),("MESS log","log"),("Results folder","folder")):
            button=QPushButton(label); button.setObjectName("result")
            button.clicked.connect(lambda _=False,k=key:self.open_mess_result(k))
            result_layout.addWidget(button); self.mess_result_buttons[key]=button
        result_layout.addStretch(); outer.addWidget(results)
        self._update_mess_results()

    def _build_kisthelp_tab(self):
        page,layout=self._program_header("KiSThelP","Conventional or variational TST. Reactants and products can come from frequency outputs; the transition state must be converted into a KiSThelP reaction-path .kinp file.")
        default_jar=self._app_root()/"tools"/"kisthelp"/"kisthelp2025_10_Jan.jar"; bundled_java=self._app_root()/"tools"/"java"/"Contents"/"Home"/"bin"/"java"; installed=default_jar.is_file() and bundled_java.is_file()
        warning=QLabel("✓ KiSThelP 2025 and a private Java runtime are installed." if installed else "KiSThelP is not installed. Choose a trusted JAR and install Java to enable it."); warning.setObjectName("success" if installed else "error"); warning.setWordWrap(True); layout.addWidget(warning)
        req=QGroupBox("Required inputs"); rl=QVBoxLayout(req); rl.addWidget(QLabel("• Reactant and product frequency outputs\n• One-point .kinp for conventional TST\n• Multi-point IRC/reaction-path .kinp for CVT\n• A trusted KiSThelP .jar package and Java runtime")); layout.addWidget(req)
        row=QHBoxLayout(); self.kisthelp_jar=QLineEdit(str(default_jar)); self.kisthelp_jar.setReadOnly(True); pick=QPushButton("Choose another .jar…"); pick.clicked.connect(self.choose_kisthelp); launch=QPushButton("Launch KiSThelP"); launch.setObjectName("primary"); launch.clicked.connect(self.launch_kisthelp); row.addWidget(self.kisthelp_jar,1); row.addWidget(pick); row.addWidget(launch); layout.addLayout(row); layout.addStretch(); self.tabs.addTab(self._scroll_page(page),"KiSThelP")

    def _build_chemrate_tab(self):
        page,layout=self._program_header("ChemRate","Legacy NIST unimolecular-kinetics software. It is a Windows application and cannot execute natively on this Apple Silicon Mac.")
        warning=QLabel("Windows-only execution — use a Windows computer or virtual machine."); warning.setObjectName("error"); layout.addWidget(warning)
        req=QGroupBox("What this tab supports"); rl=QVBoxLayout(req); rl.addWidget(QLabel("The app keeps ChemRate visible as an available workflow and explains its required molecular, barrier and collision data. Direct execution is disabled on macOS to avoid an unreliable Wine/emulation setup.")); layout.addWidget(req)
        open_project=QPushButton("Open current project folder"); open_project.clicked.connect(lambda: self.open_result(".")); layout.addWidget(open_project,0,Qt.AlignLeft); layout.addStretch(); self.tabs.addTab(self._scroll_page(page),"ChemRate")

    def import_mess_gaussian(self,paths=()):
        if self.mess_process.state()!=QProcess.NotRunning:
            QMessageBox.information(self,"MESS is running","Wait for this run to finish or cancel it first.");return
        low,high,count=self.mess_tmin.value(),self.mess_tmax.value(),self.mess_tcount.value()
        pressures=self._mess_pressure_values()
        if high<=low or not pressures:
            QMessageBox.warning(self,"Invalid conditions","Set Tmax greater than Tmin and add at least one pressure.");return
        dialog=MessImportDialog(self,[low+(high-low)*i/(count-1) for i in range(count)],pressures)
        dialog.add_paths(paths)
        if dialog.exec() and dialog.output_path:
            path=dialog.output_path
            self.mess_input.setText(str(path));self.mess_run_input=None;self.mess_output_before={};self.mess_active_input=None
            self.mess_rates=[];self.mess_rates_signature=None;self._set_mess_graph_data([])
            self.mess_override.setChecked(False);self._load_mess_conditions(path);self._update_mess_results()
            self.mess_status.show();self.mess_status.setText("Gaussian model generated. Starting MESS…")
            self.run_mess()

    def choose_mess_input(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Choose MESS input or Gaussian logs",str(self.project or Path.home()),"MESS or Gaussian files (*.inp *.mess *.log *.LOG *.out *.OUT);;Gaussian logs (*.log *.LOG *.out *.OUT);;MESS input (*.inp *.mess)")
        if not paths:return
        suffixes={Path(p).suffix.lower() for p in paths}
        if suffixes <= {'.log','.out'}:
            self.import_mess_gaussian(paths);return
        if len(paths)!=1 or not suffixes <= {'.inp','.mess'}:
            QMessageBox.warning(self,"Choose one input type","Select Gaussian logs together, or one prepared MESS .inp/.mess file. Do not mix them.");return
        path=paths[0]
        if path:
            self.mess_input.setText(path); self.mess_run_input=None; self.mess_output_before={};self.mess_active_input=None;self.mess_rates=[];self.mess_rates_signature=None
            self._load_mess_conditions(Path(path));self._set_mess_graph_data([])
            self.mess_status.show(); self.mess_status.setText("Input selected. MESS will write results beside this file.")
            self._update_mess_results()

    def _mess_output_paths(self):
        """Resolve explicit output names; otherwise check common MESS defaults."""
        text=self.mess_input.text().strip()
        if not text:return {}
        source=Path(self.mess_active_input or text).resolve()
        if not source.is_file():return {}
        names={}
        try:
            for line in source.read_text(errors="replace").splitlines():
                lexer=shlex.shlex(line,posix=True); lexer.whitespace_split=True; lexer.commenters="#!"
                tokens=list(lexer)
                if tokens and tokens[0]=="Model":break
                if len(tokens)>1 and tokens[0] in ("RateOutput","LogOutput"):
                    names[tokens[0]]=tokens[1]
        except (OSError,ValueError):return {"folder":source.parent}
        result={"folder":source.parent}
        for key,directive,suffixes in (("rate","RateOutput",(".out",".rate")),("log","LogOutput",(".log",))):
            if directive in names:
                name=names[directive]; target=Path(name)
                # Translate paths inside the Docker bind mount back to the host.
                if name.startswith("/work/"):target=source.parent/name[6:]
                elif not target.is_absolute():target=source.parent/target
            else:
                candidates=[source.with_suffix(suffix) for suffix in suffixes]
                target=next((p for p in candidates if p.is_file()),candidates[0])
            result[key]=target
        return result

    @staticmethod
    def _mess_file_signature(path):
        try:
            stat=path.stat()
            return (stat.st_mtime_ns,stat.st_size) if path.is_file() else None
        except OSError:return None

    def _mess_result_available(self,key,path):
        if key=="folder":return path.is_dir()
        signature=self._mess_file_signature(path)
        if signature is None:return False
        if self.mess_run_input==self.mess_input.text():
            return signature!=self.mess_output_before.get(str(path))
        return True

    def _update_mess_results(self):
        paths=self._mess_output_paths()
        self._refresh_mess_rates(paths)
        for key,button in getattr(self,"mess_result_buttons",{}).items():
            if key in ("graph","excel"):
                button.setEnabled(bool(self.mess_rates));button.setToolTip("Temperature-dependent rates for all pressures and reaction directions." if self.mess_rates else "No readable rate results available.");continue
            path=paths.get(key); available=bool(path and self._mess_result_available(key,path))
            button.setEnabled(available)
            button.setToolTip(str(path) if available else "No output available for the selected input/current run.")
        self.mess_folder.setEnabled("folder" in paths)

    def open_mess_result(self,key):
        if key=="graph":
            self._update_mess_results()
            if not self.mess_rates:
                QMessageBox.information(self,"MESS graph unavailable","No readable rate results are available for this run yet.");return
            if not hasattr(self,"mess_graph_window"):
                self.mess_graph_window=MessGraphWindow(self)
            self.mess_graph_window.set_data(self.mess_rates,self.mess_reaction.currentText(),self.mess_plot_pressure.currentData())
            self.mess_graph_window.showMaximized();self.mess_graph_window.raise_();self.mess_graph_window.activateWindow()
            return
        if key=="excel":
            self._update_mess_results()
            if not self.mess_rates:return
            default=self._mess_output_paths()["folder"]/"mess-rate-constants.xlsx"
            filename,_=QFileDialog.getSaveFileName(self,"Export MESS rate tables and graphs",str(default),"Excel workbook (*.xlsx)")
            if not filename:return
            target=Path(filename)
            if target.suffix.lower()!=".xlsx":target=target.with_suffix(".xlsx")
            try:
                export_mess_excel(self.mess_rates,target)
                self.mess_console.append(f"Created Excel workbook with rate units and charts: {target}")
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):QMessageBox.information(self,"Excel workbook saved",f"Open this workbook in Excel:\n{target}")
            except (OSError,ValueError) as error:QMessageBox.warning(self,"Excel export failed",str(error))
            return
        path=self._mess_output_paths().get(key)
        if not path or not self._mess_result_available(key,path):
            self._update_mess_results()
            QMessageBox.information(self,"MESS result unavailable","This result has not been created for the selected input/current run.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self,"Could not open result",f"Choose a text editor as the default application for this file type, or open it from the results folder:\n{path}")

    def _mess_process_error(self,error):
        if error==QProcess.FailedToStart:
            self.mess_results_timer.stop(); self.mess_run.setEnabled(True); self.mess_choose.setEnabled(True);self.mess_settings.setEnabled(True); self.mess_cancel.hide()
            self.mess_status.show(); self.mess_status.setText("Could not start Docker. Check that Docker Desktop is installed and running.")
            self.mess_console.append(self.mess_process.errorString()); self._update_mess_results()

    def run_mess(self):
        path=Path(self.mess_input.text())
        if not path.is_file():QMessageBox.warning(self,"MESS input required","Choose an existing MESS .inp file first.");return
        if self.mess_process.state()!=QProcess.NotRunning:return
        docker=self._docker()
        try:check=subprocess.run([docker,"image","inspect","arkane-runner/mess:latest"],capture_output=True,timeout=10)
        except (OSError,subprocess.TimeoutExpired):
            QMessageBox.critical(self,"Docker unavailable","Open Docker Desktop and wait for the engine to start.");return
        if check.returncode:QMessageBox.critical(self,"MESS is not installed","Build the MESS Docker image from tools/mess/Dockerfile first.");return
        try:
            if self.mess_override.isChecked():
                low,high,count=self.mess_tmin.value(),self.mess_tmax.value(),self.mess_tcount.value()
                if high<=low:raise ValueError("Tmax must be greater than Tmin.")
                pressures=self._mess_pressure_values()
                if not pressures or len(pressures)>100 or any(not math.isfinite(v) or v<=0 for v in pressures):raise ValueError("Enter 1–100 finite, positive pressures in bar.")
                temperatures=[low+(high-low)*i/(count-1) for i in range(count)]
                path=mess_run_input(path.resolve(),temperatures,sorted(set(pressures)))
                self.mess_active_input=path
            else:self.mess_active_input=None
        except (OSError,ValueError) as error:QMessageBox.warning(self,"Invalid MESS conditions",str(error));return
        self.mess_run_input=self.mess_input.text()
        self.mess_output_before={str(p):self._mess_file_signature(p) for key,p in self._mess_output_paths().items() if key!="folder"}
        self.mess_rates=[];self.mess_rates_signature=None;self._set_mess_graph_data([])
        self._update_mess_results(); self.mess_choose.setEnabled(False);self.mess_settings.setEnabled(False); self.mess_results_timer.start();self.mess_views.setCurrentIndex(0)
        self.mess_console.clear(); self.mess_console.append(f"Starting MESS with {path.name}…\n"); self.mess_status.show(); self.mess_status.setText("Running MESS…"); self.mess_run.setEnabled(False); self.mess_cancel.show(); self.mess_process.setWorkingDirectory(str(path.parent)); self.mess_process.start(docker,["run","--rm","--platform","linux/amd64","-v",f"{path.parent}:/work","arkane-runner/mess:latest",path.name])
        if self.mess_override.isChecked():self.mess_console.append(f"Conditions: {low:g}–{high:g} K ({count} points); pressures {', '.join(f'{p:g}' for p in sorted(set(pressures)))} bar. Original input preserved.")

    def _read_mess(self):
        out=bytes(self.mess_process.readAllStandardOutput()).decode(errors="replace")
        if out:self.mess_console.moveCursor(QTextCursor.End);self.mess_console.insertPlainText(out)

    def _mess_finished(self,code,_):
        self.mess_results_timer.stop(); self.mess_choose.setEnabled(True);self.mess_settings.setEnabled(True); self._update_mess_results()
        self._read_mess(); self.mess_run.setEnabled(True); self.mess_cancel.hide(); self.mess_status.show(); self.mess_status.setText("MESS completed successfully." if code==0 else f"MESS stopped with exit code {code}. Review the output above."); self.mess_status.setObjectName("success" if code==0 else "error"); self.mess_status.style().unpolish(self.mess_status); self.mess_status.style().polish(self.mess_status)
        if self.mess_rates:
            self.mess_console.append("\nRATE UNITS: "+"; ".join(f"{reaction}: {next(r['units'] for r in self.mess_rates if r['reaction']==reaction)}" for reaction in dict.fromkeys(r['reaction'] for r in self.mess_rates)))
            if code==0:self.mess_views.setCurrentIndex(1)
        elif code==0:self.mess_console.append("MESS finished, but no readable Temperature-Pressure Rate Tables were found. Open Rate output to inspect its format.")

    def _load_mess_conditions(self,path):
        try:
            text=path.read_text(errors="replace").split("\nModel",1)[0]
            temperatures=re.search(r"^\s*TemperatureList\[K\]\s+([^#!\n]+)",text,re.M)
            if temperatures:
                values=[mess_number(v) for v in temperatures.group(1).split()]
                if values and all(math.isfinite(v) and v>0 for v in values):
                    self.mess_tmin.setValue(min(values));self.mess_tmax.setValue(max(values));self.mess_tcount.setValue(len(values))
            pressure=re.search(r"^\s*PressureList\[(bar|atm|torr)\]\s+([^#!\n]+)",text,re.M)
            if pressure:
                factor={"bar":1,"atm":1.01325,"torr":1.01325/760}[pressure.group(1)]
                values=[mess_number(v)*factor for v in pressure.group(2).split()]
                self._set_mess_pressures(values)
            # Preserve nonuniform input grids unless the user explicitly enables overrides.
            self.mess_override.setChecked(False)
        except (OSError,ValueError):pass

    def _refresh_mess_rates(self,paths):
        rate=paths.get("rate")
        if not rate or not self._mess_result_available("rate",rate):
            if self.mess_rates:self.mess_rates=[];self.mess_rates_signature=None;self._set_mess_graph_data([])
            return
        signature=(str(rate),self._mess_file_signature(rate))
        if signature==self.mess_rates_signature:return
        try:
            source=Path(self.mess_active_input or self.mess_input.text())
            rows=parse_mess_rates(rate.read_text(errors="replace"),source.read_text(errors="replace"))
        except (OSError,ValueError):return
        self.mess_rates=rows;self.mess_rates_signature=signature;self._set_mess_graph_data(rows)

    def _set_mess_graph_data(self,rows):
        selected=self.mess_reaction.currentText();self.mess_reaction.blockSignals(True);self.mess_plot_pressure.blockSignals(True)
        self.mess_reaction.clear();self.mess_reaction.addItems(list(dict.fromkeys(r["reaction"] for r in rows)))
        if selected in [self.mess_reaction.itemText(i) for i in range(self.mess_reaction.count())]:self.mess_reaction.setCurrentText(selected)
        self.mess_plot_pressure.clear();self.mess_plot_pressure.addItem("All pressures","all")
        for pressure in sorted({r["pressure"] for r in rows},key=lambda p:float("inf") if p is None else p):
            self.mess_plot_pressure.addItem("High-pressure limit" if pressure is None else f"{pressure:g} bar",pressure)
        self.mess_reaction.blockSignals(False);self.mess_plot_pressure.blockSignals(False);self._draw_mess_graph()

    def _draw_mess_graph(self,*_):
        reaction=self.mess_reaction.currentText();rows=[r for r in self.mess_rates if r["reaction"]==reaction]
        unit=rows[0]["units"] if rows else "—"
        self.mess_units.setText(f"Rate constant: {unit} · Temperature: K · Pressure: bar · Zero rates are omitted from the logarithmic graph.")
        self.mess_graph.set_data(self.mess_rates,reaction,self.mess_plot_pressure.currentData())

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
        try:
            mapping=json.loads((self.project/".arkane-runner.json").read_text()).get("energy_files",{})
        except (OSError,ValueError):mapping={}
        self.add_paths([p for p in paths if p.name not in mapping.values()])
        for entry in self.entries:
            if entry.data.path.name in mapping:
                path=g/mapping[entry.data.path.name]
                try:
                    energy=parse_gaussian(path)
                    from .project import energy_pair_errors
                    errors=energy_pair_errors(entry.data,energy)
                    if errors:raise ValueError("\n".join(errors))
                    entry.energy_data=energy
                except (OSError,ValueError) as exc:self.log(f"Could not restore energy file: {exc}")
        self.refresh_table()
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
            holder=QWidget(); layout=QHBoxLayout(holder); layout.setContentsMargins(2,2,2,2)
            choose=QPushButton(e.energy_data.path.name if e.energy_data else "Choose energy log…")
            choose.setToolTip(f"Energy: {e.energy_data.model_chemistry}\n{e.energy_data.path}" if e.energy_data else "Optional single-point energy log, e.g. CCSD(T). Geometry and frequencies remain from the molecule file.")
            choose.clicked.connect(lambda _=False,r=row:self.choose_energy_file(r)); layout.addWidget(choose)
            if e.energy_data:
                clear=QPushButton("×"); clear.setFixedWidth(25); clear.setToolTip("Use energy from the original molecule log"); clear.clicked.connect(lambda _=False,r=row:self.clear_energy_file(r)); layout.addWidget(clear)
            self.table.setCellWidget(row,8,holder)
    def choose_energy_file(self,row):
        path,_=QFileDialog.getOpenFileName(self,"Choose single-point energy log",str(self.entries[row].data.path.parent),"Gaussian logs (*.log *.LOG)")
        if not path:return
        try:
            from .project import energy_pair_errors
            energy=parse_gaussian(Path(path)); errors=energy_pair_errors(self.entries[row].data,energy)
            if errors:raise ValueError("\n".join(errors))
            self.entries[row].energy_data=energy; self.refresh_table()
            self.log(f"{self.entries[row].label}: energy from {energy.path.name} ({energy.model_chemistry}); geometry and frequencies unchanged.")
        except (OSError,ValueError) as exc:QMessageBox.warning(self,"Cannot use energy file",str(exc))
    def clear_energy_file(self,row):
        self.entries[row].energy_data=None; self.refresh_table()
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
    def compare_calculations(self):
        output = self.project / "output.py" if self.project else None
        self.comparison_window = ComparisonDialog(output, self)
        self.comparison_window.showMaximized()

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
