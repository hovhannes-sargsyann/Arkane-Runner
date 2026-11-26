"""Side-by-side Arkane outputs and shared-axis rate comparisons."""
from html import escape
import math
import re
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTabWidget,
    QVBoxLayout, QWidget,
)
from .rate_plot import RatePlot, parse_rate_table


class OverlayPlot(QWidget):
    def __init__(self):
        super().__init__()
        self.series = []
        self.units = ''
        self.setMinimumSize(500, 280)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor('#242424'))
        painter.setPen(QColor('#e5e5e5'))
        if not self.series:
            painter.drawText(self.rect(), Qt.AlignCenter, 'Choose two outputs with matching rate units to overlay their graphs.')
            return
        rect = QRectF(90, 45, self.width() - 125, self.height() - 110)
        temperatures = [t for _, points, _ in self.series for t, k in points]
        values = [math.log10(k) for _, points, _ in self.series for t, k in points]
        low, high = min(temperatures), max(temperatures)
        bottom, top = math.floor(min(values)), math.ceil(max(values))
        high = max(high, low + 1)
        top = max(top, bottom + 1)
        for i in range(6):
            fraction = i / 5
            x = rect.left() + rect.width() * fraction
            y = rect.bottom() - rect.height() * fraction
            painter.setPen(QPen(QColor('#505050'), 1))
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(QColor('#e5e5e5'))
            painter.drawText(QRectF(x - 40, rect.bottom() + 6, 80, 22), Qt.AlignCenter, f'{low + fraction * (high-low):g}')
            painter.drawText(QRectF(0, y - 11, 80, 22), Qt.AlignRight, f'10^{bottom + fraction * (top-bottom):.1f}')
        painter.drawText(QRectF(rect.left(), self.height()-32, rect.width(), 22), Qt.AlignCenter, 'Temperature (K)')
        painter.drawText(QRectF(rect.left(), 8, rect.width(), 24), Qt.AlignLeft, f'Rate constant ({self.units}, log scale)')
        curve_paths = []
        for _, points, _ in self.series:
            curve = QPainterPath()
            for index, (temperature, rate) in enumerate(points):
                position = QPointF(rect.left() + (temperature-low)/(high-low)*rect.width(), rect.bottom() - (math.log10(rate)-bottom)/(top-bottom)*rect.height())
                if index == 0:
                    curve.moveTo(position)
                else:
                    curve.lineTo(position)
            curve_paths.append(curve)
        label_rects = []
        for series_index, (name, points, color) in enumerate(self.series):
            path = QPainterPath()
            for index, (temperature, rate) in enumerate(points):
                position = QPointF(rect.left() + (temperature-low)/(high-low)*rect.width(), rect.bottom() - (math.log10(rate)-bottom)/(top-bottom)*rect.height())
                if index == 0:
                    path.moveTo(position)
                else:
                    path.lineTo(position)
            painter.setPen(QPen(QColor(color), 2.5))
            painter.drawPath(path)
            # Anchor each label to a point on its own curve.
            temperature, rate = points[len(points) // (3 if series_index == 0 else 2)]
            anchor = QPointF(rect.left() + (temperature-low)/(high-low)*rect.width(), rect.bottom() - (math.log10(rate)-bottom)/(top-bottom)*rect.height())
            font = painter.font()
            font.setPointSize(11)
            font.setBold(True)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            text = metrics.elidedText(name, Qt.ElideMiddle, int(rect.width() * 0.48))
            width = metrics.horizontalAdvance(text) + 16
            left = min(anchor.x() + 12, rect.right() - width)
            label = None
            offsets = [-42, 18] + [offset for step in range(2, 30) for offset in (-30 * step, 30 * step)]
            for offset in offsets:
                candidate = QRectF(left, anchor.y() + offset, width, 25)
                clearance = candidate.adjusted(-7, -7, 7, 7)
                if (rect.contains(candidate)
                        and not any(curve.intersects(clearance) for curve in curve_paths)
                        and not any(clearance.intersects(previous) for previous in label_rects)):
                    label = candidate
                    break
            if label is None:
                # Keep crowded plots readable using the colored legend below.
                continue
            label_rects.append(label)
            painter.setPen(QColor(color))
            painter.drawText(label, Qt.AlignCenter, text)


class ComparisonDialog(QDialog):
    def __init__(self, output=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Compare calculations — Arkane')
        self.resize(1250, 850)
        self.results = [None, None]
        self.texts, self.paths, self.graph_layouts = [], [], []
        self.full_paths = []
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        selectors = QHBoxLayout()
        layout.addLayout(selectors)
        outputs = QSplitter(Qt.Horizontal)
        graphs = QSplitter(Qt.Horizontal)
        for index in range(2):
            panel = QWidget()
            column = QVBoxLayout(panel)
            choose = QPushButton(f'Choose output {"A" if index == 0 else "B"}…')
            choose.clicked.connect(lambda checked=False, i=index: self.choose(i))
            label = QLabel('No output selected')
            label.setStyleSheet('font-size:18px;font-weight:600')
            label.setWordWrap(True)
            text = QPlainTextEdit()
            text.setReadOnly(True)
            selector = QVBoxLayout()
            selector.addWidget(choose)
            selector.addWidget(label)
            full_path = QLabel()
            full_path.setWordWrap(True)
            full_path.setTextFormat(Qt.PlainText)
            full_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
            full_path.setStyleSheet("font-size:13px;color:#b0b0b0")
            selector.addWidget(full_path)
            self.full_paths.append(full_path)
            selectors.addLayout(selector)
            column.addWidget(text, 1)
            outputs.addWidget(panel)
            graph_panel = QWidget()
            graph_layout = QVBoxLayout(graph_panel)
            graph_layout.addWidget(QLabel(f'Calculation {"A" if index == 0 else "B"}'))
            graph_layout.addWidget(QLabel('Choose an Arkane output.py using the button above to open its graph.'))
            graphs.addWidget(graph_panel)
            self.texts.append(text)
            self.paths.append(label)
            self.graph_layouts.append(graph_layout)
        self.tabs.addTab(outputs, 'Outputs side by side')
        self.tabs.addTab(graphs, 'Graphs side by side')
        overlay_page = QWidget()
        overlay_layout = QVBoxLayout(overlay_page)
        controls = QHBoxLayout()
        self.curve = QComboBox()
        self.curve.addItems(['TST + tunneling', 'Classical TST'])
        self.curve.currentIndexChanged.connect(self.refresh_overlay)
        controls.addWidget(self.curve)
        overlay_layout.addLayout(controls)
        toggles = QHBoxLayout()
        toggles.addStretch()
        self.visibility = []
        for name in ('A', 'B'):
            color = '#6fffe9' if name == 'A' else '#ff88d1'
            check = QPushButton(f'Show {name}')
            check.setCheckable(True)
            check.setMinimumSize(145, 44)
            check.setStyleSheet(f'QPushButton{{font-size:16px;font-weight:700;color:{color};border:2px solid {color};border-radius:7px;padding:8px 16px}} QPushButton:checked{{background:{color};color:#242424}}')
            check.setToolTip('Click to show or hide this calculation’s curve')
            check.setChecked(True)
            check.toggled.connect(self.refresh_overlay)
            toggles.addWidget(check)
            self.visibility.append(check)
        controls.addStretch()
        save = QPushButton('Save PNG…')
        save.clicked.connect(self.save_png)
        controls.addWidget(save)
        toggles.addStretch()
        overlay_layout.addLayout(toggles)
        self.overlay = OverlayPlot()
        overlay_layout.addWidget(self.overlay, 1)
        self.legend = QLabel()
        self.legend.setAlignment(Qt.AlignCenter)
        self.legend.setWordWrap(True)
        self.legend.setStyleSheet('font-size:16px;font-weight:600')
        overlay_layout.addWidget(self.legend)
        self.tabs.addTab(overlay_page, 'Overlay graphs')
        self.tabs.setCurrentIndex(1)
        layout.addWidget(self.tabs)
        self.status = QLabel('Choose output.py from each calculation. Graphs use the forward rate table.')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        if output and Path(output).is_file():
            self.load(0, Path(output))

    def choose(self, index):
        current = self.results[index]
        folder = str(current[0].parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, 'Choose output.py from a completed Arkane calculation', folder, 'Arkane output (output.py *.py);;All files (*)')
        if path:
            self.load(index, Path(path))

    def load(self, index, path):
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError as error:
            QMessageBox.warning(self, 'Cannot open output', str(error))
            return
        self.texts[index].setPlainText(text)
        name = f'Calculation {"A" if index == 0 else "B"} — {path.parent.name}/{path.name}'
        self.paths[index].setText(f'{chr(65 + index)} — {path.parent.name}/{path.name}')
        self.paths[index].setToolTip(str(path.resolve()))
        self.full_paths[index].setText(str(path.resolve()))
        self.graph_layouts[index].itemAt(0).widget().setText(name)
        graph_layout = self.graph_layouts[index]
        while graph_layout.count() > 1:
            graph_layout.takeAt(1).widget().deleteLater()
        self.results[index] = None
        try:
            points = parse_rate_table(path)
            if any(not math.isfinite(value) for p in points for value in (p.temperature, p.tst, p.corrected)):
                raise ValueError('Rate table contains non-finite values.')
            if len({p.temperature for p in points}) < 2:
                raise ValueError('At least two distinct temperatures are required.')
            match = re.search(r'^\s*#\s*[\d.]+\s+K\s+[\d.eE+\-]+\s+[\d.eE+\-]+\s+[\d.eE+\-]+\s+(\S+)', text, re.M)
            units = match.group(1) if match else ''
            self.results[index] = (path, points, units)
            graph_layout.addWidget(RatePlot(points, units=units), 1)
            self.status.setText('Outputs loaded. Overlay curves share the same temperature and logarithmic rate axes.')
        except ValueError as error:
            graph_layout.addWidget(QLabel(str(error)))
            self.status.setText(f'{path.name} is available as text. {error}')
        self.refresh_overlay()

    def refresh_overlay(self, *_):
        self.overlay.series = []
        if all(self.results):
            units = [result[2] for result in self.results]
            if not units[0] or units[0] != units[1]:
                self.status.setText('Overlay unavailable because rate units differ or could not be identified.')
            else:
                self.overlay.units = units[0]
                attribute = 'corrected' if self.curve.currentIndex() == 0 else 'tst'
                for index, (path, points, unit) in enumerate(self.results):
                    if self.visibility[index].isChecked():
                        color = ('#6fffe9', '#ff88d1')[index]
                        self.overlay.series.append((f'{chr(65 + index)} — {path.parent.name}/{path.name}', [(p.temperature, getattr(p, attribute)) for p in points], color))
        names = [f'{chr(65+i)} — {result[0].resolve()}' if result else f'{chr(65+i)} — choose output above' for i, result in enumerate(self.results)]
        self.legend.setText(f'<span style="color:#6fffe9">● {escape(names[0])}</span><br><span style="color:#ff88d1">● {escape(names[1])}</span>')
        self.overlay.update()

    def save_png(self):
        if not self.overlay.series:
            QMessageBox.information(self, 'Graph unavailable', 'Load two compatible outputs first.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Save comparison graph', 'comparison.png', 'PNG (*.png)')
        if path and not self.tabs.widget(2).grab().save(path, 'PNG'):
            QMessageBox.warning(self, 'Save failed', 'Could not save the comparison image.')
