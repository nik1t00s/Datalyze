"""Local desktop theme; no downloads or additional dependencies required."""
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QLabel, QScrollArea, QVBoxLayout, QWidget

STYLE = """
QWidget { background: #101722; color: #e7edf7; font-family: 'Segoe UI'; font-size: 13px; }
QMainWindow, QDialog { background: #101722; }
QWidget#studioHeader { background: #182536; border: 1px solid #2b3b50; border-radius: 14px; }
QLabel#studioTitle { color: #f1f6ff; font-size: 25px; font-weight: 700; background: transparent; }
QLabel#studioSubtitle { color: #a7bbd1; font-size: 13px; background: transparent; }
QLabel { background: transparent; }
QLabel#sectionTitle { color: #88a3be; font-size: 12px; font-weight: 600; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit,
QListWidget, QTableView, QTreeView { background: #182231; color: #e7edf7;
 border: 1px solid #304056; border-radius: 8px; padding: 8px;
 selection-background-color: #345775; selection-color: #ffffff; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
 border: 1px solid #60c9b3; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1e2c3e; color: #e7edf7; selection-background-color: #345775; }
QPushButton, QToolButton { background: #213247; color: #e7edf7; border: 1px solid #354a62;
 border-radius: 8px; padding: 9px 14px; font-weight: 600; }
QPushButton:hover, QToolButton:hover { background: #2d435c; border-color: #7394b3; }
QPushButton:pressed, QToolButton:pressed { background: #162436; }
QPushButton:disabled, QToolButton:disabled { color: #8997a8; background: #182231; border-color: #273547; }
QPushButton[primary="true"], QPushButton#primaryButton { background: #65d6bb; color: #0d2924; border-color: #65d6bb; }
QPushButton[primary="true"]:hover, QPushButton#primaryButton:hover { background: #87e4ce; }
QPushButton[primary="true"]:disabled, QPushButton#primaryButton:disabled { background: #254f48; color: #8aafa7; }
QGroupBox { background: #151f2e; border: 1px solid #2b3b50; border-radius: 10px;
 margin-top: 18px; padding: 18px 12px 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; color: #a7bbd1; padding: 0 5px; }
QCheckBox, QRadioButton { background: transparent; spacing: 8px; padding: 3px 0; }
QCheckBox::indicator { width: 17px; height: 17px; border: 1px solid #7394b3; background: #182231; border-radius: 4px; }
QCheckBox::indicator:checked { background: #65d6bb; border-color: #65d6bb; }
QRadioButton::indicator { width: 16px; height: 16px; border: 1px solid #7394b3; border-radius: 8px; background: #182231; }
QRadioButton::indicator:checked { background: #65d6bb; border: 3px solid #345775; }
QSlider { background: transparent; }
QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: #304056; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; border-radius: 7px; background: #65d6bb; }
QTabWidget::pane { border: 1px solid #2b3b50; border-radius: 10px; background: #151f2e; padding: 6px; }
QTabBar::tab { background: #151f2e; color: #9aafc5; padding: 10px 18px; margin: 0 4px 4px 0; border-radius: 7px; }
QTabBar::tab:selected { background: #264438; color: #9af0d8; font-weight: 600; }
QTabBar::tab:hover { color: #ffffff; background: #243549; }
QListWidget::item { padding: 10px; margin: 2px; border-radius: 6px; }
QListWidget::item:selected { background: #2b4862; color: #ffffff; }
QHeaderView::section { background: #213247; color: #aec0d3; border: none; border-right: 1px solid #304056; padding: 9px; }
QTableView { gridline-color: #2b3b50; alternate-background-color: #1c2839; }
QProgressBar { background: #182231; border: 1px solid #304056; border-radius: 7px; text-align: center; min-height: 18px; }
QProgressBar::chunk { background: #65d6bb; border-radius: 6px; }
QScrollBar:vertical { background: #151f2e; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #405770; border-radius: 5px; min-height: 28px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: #151f2e; height: 10px; }
QScrollBar::handle:horizontal { background: #405770; border-radius: 5px; min-width: 28px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QMenu { background: #182231; border: 1px solid #304056; padding: 6px; }
QMenu::item { padding: 8px 24px; }
QMenu::item:selected { background: #345775; }
QToolTip { color: #e7edf7; background: #213247; border: 1px solid #7394b3; padding: 6px; }
QMenuBar { background: #151f2e; color: #e7edf7; }
QMenuBar::item:selected { background: #345775; }
QMenuBar { background: #151f2e; color: #e7edf7; }
QMenuBar::item:selected { background: #345775; }
QStatusBar { color: #a7bbd1; background: #151f2e; }
QSplitter::handle { background: #101722; }
"""


def apply_theme(window, title, subtitle, primary_names=()):
    app = QApplication.instance()
    app.setStyle('Fusion')
    app.setFont(QFont('Segoe UI', 10))
    app.setStyleSheet(STYLE)
    window.setStyleSheet(STYLE)
    central = window.centralWidget()
    layout = central.layout() if central else None
    if central is not None and not isinstance(layout, QVBoxLayout):
        content = window.takeCentralWidget()
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(content, 1)
        window.setCentralWidget(central)
    if central is not None and not isinstance(layout, QVBoxLayout):
        content = window.takeCentralWidget()
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(content, 1)
        window.setCentralWidget(central)
    if isinstance(layout, QVBoxLayout):
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        header = QWidget()
        header.setObjectName('studioHeader')
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(20, 16, 20, 16)
        heading = QLabel(title)
        heading.setObjectName('studioTitle')
        description = QLabel(subtitle)
        description.setObjectName('studioSubtitle')
        description.setWordWrap(True)
        header_layout.addWidget(heading)
        header_layout.addWidget(description)
        if title in ('Compresso', 'VpnWatch', 'Windows · новый старт'):
            content = window.takeCentralWidget()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setWidget(content)
            outer = QWidget()
            outer_layout = QVBoxLayout(outer)
            outer_layout.setContentsMargins(20, 20, 20, 20)
            outer_layout.setSpacing(14)
            layout.setContentsMargins(0, 0, 0, 0)
            outer_layout.addWidget(header)
            outer_layout.addWidget(scroll, 1)
            window.setCentralWidget(outer)
            window.resize(max(window.width(), 760), min(window.height(), 860))
        else:
            layout.insertWidget(0, header)
    for name in primary_names:
        button = getattr(window, name, None)
        if button is not None:
            button.setProperty('primary', True)
            button.style().unpolish(button)
            button.style().polish(button)
