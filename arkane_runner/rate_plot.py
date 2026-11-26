"""Rate-table parser and native Qt graph for Arkane output.py."""
from dataclasses import dataclass
import math, re
from pathlib import Path
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QToolTip, QVBoxLayout, QWidget

@dataclass(frozen=True)
class RatePoint:
    temperature: float
    tst: float
    factor: float
    corrected: float

def parse_rate_table(path):
    pattern=re.compile(r"^\s*#\s*([0-9.]+)\s+K\s+([0-9.eE+\-]+)\s+([0-9.eE+\-]+)\s+([0-9.eE+\-]+)\s+")
    active=started=False; points=[]
    for line in Path(path).read_text(encoding="utf-8",errors="replace").splitlines():
        if "k (TST)" in line and "Tunneling" in line and "k (TST+T)" in line: active=True; continue
        if not active: continue
        match=pattern.match(line)
        if match:
            values=list(map(float,match.groups()))
            if values[0]>0 and values[1]>0 and values[3]>0: points.append(RatePoint(*values)); started=True
        elif started and "====" in line: break
    if len(points)<2: raise ValueError("No complete forward rate-constant table was found in output.py")
    return sorted(points,key=lambda p:p.temperature)

class RatePlot(QWidget):
    def __init__(self,points,parent=None,units="s⁻¹"):
        super().__init__(parent); self.units=units; self.points=points; self.setMinimumSize(700,430); self.setMouseTracking(True); self.markers=[]
    def paintEvent(self,event):
        q=QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.fillRect(self.rect(),QColor("#242424")); r=QRectF(82,42,self.width()-116,self.height()-108)
        temps=[p.temperature for p in self.points]; logs=[math.log10(v) for p in self.points for v in (p.tst,p.corrected)]; xmin,xmax=min(temps),max(temps); ymin,ymax=math.floor(min(logs)),math.ceil(max(logs)); ymax=max(ymax,ymin+1)
        def xy(t,k): return QPointF(r.left()+(t-xmin)/(xmax-xmin)*r.width(),r.bottom()-(math.log10(k)-ymin)/(ymax-ymin)*r.height())
        q.setPen(QPen(QColor("#42526b"),1))
        for i in range(6):
            ratio=i/5; x=r.left()+ratio*r.width(); q.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom())); q.setPen(QColor("#cbd5e1")); q.drawText(QRectF(x-35,r.bottom()+7,70,22),Qt.AlignCenter,f"{xmin+ratio*(xmax-xmin):g}"); q.setPen(QPen(QColor("#42526b"),1))
        for i in range(6):
            ratio=i/5; y=r.bottom()-ratio*r.height(); q.drawLine(QPointF(r.left(),y),QPointF(r.right(),y)); q.setPen(QColor("#cbd5e1")); q.drawText(QRectF(4,y-11,68,22),Qt.AlignRight|Qt.AlignVCenter,f"10^{ymin+ratio*(ymax-ymin):.1f}"); q.setPen(QPen(QColor("#42526b"),1))
        q.setPen(QColor("#e5e7eb")); q.drawText(QRectF(r.left(),self.height()-38,r.width(),22),Qt.AlignCenter,"Temperature (K)"); q.save(); q.translate(20,r.center().y()); q.rotate(-90); q.drawText(QRectF(-r.height()/2,-14,r.height(),22),Qt.AlignCenter,f"Rate constant ({self.units}, log scale)"); q.restore()
        self.markers=[]
        for attr,color in (("tst","#94a3b8"),("corrected","#6fffe9")):
            path=QPainterPath(); positions=[]
            for i,p in enumerate(self.points):
                pos=xy(p.temperature,getattr(p,attr)); path.moveTo(pos) if i==0 else path.lineTo(pos); positions.append((pos,p))
            q.setBrush(Qt.NoBrush); q.setPen(QPen(QColor(color),2.5)); q.drawPath(path); q.setBrush(QColor(color))
            for pos,p in positions:q.drawEllipse(pos,3.5,3.5)
            if attr=="corrected":self.markers=positions
        q.setPen(QPen(QColor("#94a3b8"),3));q.drawLine(r.right()-270,22,r.right()-240,22);q.setPen(QColor("#e5e7eb"));q.drawText(r.right()-234,27,"Classical TST");q.setPen(QPen(QColor("#6fffe9"),3));q.drawLine(r.right()-130,22,r.right()-100,22);q.setPen(QColor("#e5e7eb"));q.drawText(r.right()-94,27,"TST + tunneling")
    def mouseMoveEvent(self,event):
        if not self.markers:return
        pos,p=min(self.markers,key=lambda item:abs(item[0].x()-event.position().x()))
        if abs(pos.x()-event.position().x())<24:QToolTip.showText(event.globalPosition().toPoint(),f"T = {p.temperature:g} K\nTST = {p.tst:.4e} s⁻¹\nTunneling = {p.factor:.5g}×\nCorrected = {p.corrected:.4e} s⁻¹",self)

class RatePlotDialog(QDialog):
    def __init__(self,output,parent=None):
        super().__init__(parent); self.output=Path(output); self.setWindowTitle("Arkane rate constant graph"); self.resize(850,560); layout=QVBoxLayout(self); title=QLabel("Forward rate constants");title.setStyleSheet("font-size:17px;font-weight:700");layout.addWidget(title);self.graph=RatePlot(parse_rate_table(output));layout.addWidget(self.graph,1);row=QHBoxLayout();row.addWidget(QLabel("Hover over the turquoise curve for exact values"));row.addStretch();save=QPushButton("Save PNG…");save.clicked.connect(self.save_png);close=QPushButton("Close");close.clicked.connect(self.accept);row.addWidget(save);row.addWidget(close);layout.addLayout(row)
    def save_png(self):
        path,_=QFileDialog.getSaveFileName(self,"Save rate graph",str(self.output.parent/"rate-constant-graph.png"),"PNG image (*.png)")
        if path:self.graph.grab().save(path,"PNG")
