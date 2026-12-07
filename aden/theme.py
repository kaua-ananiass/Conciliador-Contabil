"""Identidade visual independente, inspirada nos tons e componentes do FlowDetect."""
STYLE='''
QWidget { background:#08131e; color:#dbeaf0; font-family:'Segoe UI'; font-size:12px; }
QMainWindow { background:#08131e; }
QFrame#Sidebar { background:#0a1924; border-right:1px solid #18303d; }
QLabel#Brand { font-size:24px; font-weight:700; color:#73ead2; padding:12px 8px 0; }
QLabel#BrandSub { color:#7d9aa8; padding:0 8px 14px; }
QLabel#Title { font-size:26px; font-weight:650; color:#e8f5f7; }
QLabel#Subtitle { color:#87a5b3; padding-bottom:12px; }
QLabel#Eyebrow { color:#5eead4; font-size:10px; font-weight:700; letter-spacing:2px; }
QLabel#Metric { font-size:30px; font-weight:650; color:#dffaf3; }
QLabel#Muted { color:#89a4b2; }
QFrame#Card { background:#0d202c; border:1px solid #1c3c49; border-radius:12px; }
QFrame#Card QLabel { background:transparent; }
QListWidget#Navigation { background:transparent; border:0; outline:0; font-size:13px; }
QListWidget#Navigation::item { padding:12px 10px; margin:2px 6px; border-radius:8px; color:#91b0bd; }
QListWidget#Navigation::item:selected { background:#123a43; color:#8ef1db; }
QListWidget#Navigation::item:hover { background:#102a37; }
QPushButton { background:#112632; color:#d1e8ee; border:1px solid #24424e; border-radius:8px; padding:9px 13px; min-height:16px; }
QPushButton:hover { background:#173a45; border-color:#408277; }
QPushButton:pressed { background:#1b4850; }
QPushButton#TopNavigation { background:transparent; border:0; padding:12px 22px; font-size:14px; }
QPushButton#TopNavigation:checked { background:#143d43; color:#8bf0d7; }
QPushButton:disabled { color:#4e6b78; background:#0d1c27; border-color:#172d38; }
QPushButton#Danger { background:#291c24; color:#edb2b7; border-color:#60313d; }
QPushButton#Danger:hover { background:#43232f; border-color:#a65366; }
QPushButton#Danger:disabled { background:#0d1c27; color:#4e6b78; border-color:#172d38; }
QPushButton#Primary { background:#53d6bf; color:#062c2a; border:0; font-weight:700; }
QPushButton#Primary:hover { background:#82ead3; }
QPushButton#Danger { color:#f4a7aa; border-color:#673441; }
QLineEdit,QComboBox,QDateEdit,QSpinBox,QPlainTextEdit,QTextEdit { background:#0d202b; border:1px solid #25434f; border-radius:7px; padding:8px; selection-background-color:#247d79; }
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus { border-color:#53d6bf; }
QComboBox::drop-down { border:0; width:22px; }
QComboBox QAbstractItemView { background:#102936; color:#dbeaf0; selection-background-color:#20514f; }
QTableView,QTableWidget { background:#0a1924; alternate-background-color:#0d202b; gridline-color:#19323f; border:1px solid #1b3a47; border-radius:9px; selection-background-color:#164b50; selection-color:#eafff8; }
QHeaderView::section { background:#112b38; color:#a4d1db; border:0; border-right:1px solid #1e3c48; padding:10px 8px; font-weight:600; }
QScrollBar:vertical { background:#0a1924; width:10px; margin:0; }
QScrollBar::handle:vertical { background:#284a58; min-height:30px; border-radius:5px; }
QScrollBar:horizontal { background:#0a1924; height:10px; }
QScrollBar::handle:horizontal { background:#284a58; min-width:30px; }
QScrollBar::add-line,QScrollBar::sub-line { width:0; height:0; }
QCheckBox { spacing:8px; padding:5px; }
QCheckBox::indicator { width:16px; height:16px; border:1px solid #3b6571; border-radius:4px; background:#0b202b; }
QCheckBox::indicator:checked { background:#53d6bf; border:1px solid #8ff3db; }
QDialog,QMessageBox { background:#0b1b27; }
QTabWidget::pane { border:0; }
QTabBar::tab { background:#10232f; color:#9bb8c5; padding:11px 24px; margin-right:6px; border-radius:7px; }
QTabBar::tab:selected { background:#174540; color:#9bf3dd; }
QTabBar::tab:disabled { color:#526e7a; }
QStatusBar { color:#83a7b4; background:#08131e; border-top:1px solid #18313d; }
QGroupBox { border:1px solid #23424d; border-radius:9px; margin-top:14px; padding:15px; }
QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 5px; color:#87d9cd; }
QToolTip { background:#14323e; color:#dcfff5; border:1px solid #368678; padding:6px; }
'''

# Payment UI: Apple spacing, quiet surfaces and a single interactive blue.
STYLE += '''
QDialog#PaymentDialog { background:#08131e; }
QDialog#PaymentDialog QWidget { font-size:14px; }
QDialog#PaymentDialog QLabel { background:transparent; }
QDialog#PaymentDialog QLabel#PaymentTitle { font-size:25px; font-weight:600; color:#f0f4f8; }
QDialog#PaymentDialog QLabel#PaymentSection { font-size:16px; font-weight:600; color:#e4edf4; }
QDialog#PaymentDialog QLabel#PaymentContext { font-size:12px; color:#8497aa; }
QDialog#PaymentDialog QLabel#PaymentMuted { color:#8da0b1; font-size:12px; }
QDialog#PaymentDialog QLabel#PaymentFieldLabel { color:#b0bdc9; font-size:12px; }
QDialog#PaymentDialog QLabel#PaymentAccountName { color:#8499af; font-size:12px; min-height:18px; }
QDialog#PaymentDialog QLabel#PaymentHistoryPreview { color:#8095aa; font-size:12px; padding:6px 0; }
QDialog#PaymentDialog QLineEdit, QDialog#PaymentDialog QComboBox { background:#101e2c; color:#e5ecf2; border:1px solid #233342; border-radius:8px; padding:9px 11px; min-height:20px; selection-background-color:#0066cc; }
QDialog#PaymentDialog QLineEdit:focus,QDialog#PaymentDialog QComboBox:focus { border:1px solid #2997ff; background:#122234; }
QDialog#PaymentDialog QLineEdit:read-only { color:#a6b6c6; }
QDialog#PaymentDialog QFrame#PaymentAccount { background:#0d1b28; border:0; border-radius:11px; }
QDialog#PaymentDialog QFrame#Card { background:#0d1b28; border:0; border-radius:11px; }
QDialog#PaymentDialog QPushButton { font-size:12px; border-radius:8px; padding:8px 12px; border:1px solid #27394b; background:#122334; color:#cad8e4; }
QDialog#PaymentDialog QPushButton:focus { border:1px solid #2997ff; }
QDialog#PaymentDialog QPushButton:pressed { background:#1b3450; }
QDialog#PaymentDialog QPushButton:disabled { color:#5c7183; background:#0d1b28; border-color:#192a39; }
QDialog#PaymentDialog QPushButton#PaymentLink { background:transparent; color:#58aaff; border:0; padding:8px 10px; }
QDialog#PaymentDialog QPushButton#PaymentLink:pressed { background:#102b45; }
QDialog#PaymentDialog QPushButton#PaymentPrimary { border:0; border-radius:10px; background:#0066cc; color:white; padding:9px 20px; }
QDialog#PaymentDialog QPushButton#PaymentPrimary:pressed { background:#0071e3; }
QDialog#PaymentDialog QPushButton#PaymentSecondary { background:#142538; border:0; border-radius:10px; color:#c4d7e9; padding:9px 20px; }
QDialog#PaymentDialog QPushButton#PaymentDisclosure { text-align:left; background:transparent; border:0; border-top:1px solid #1c2b39; border-radius:0; padding:12px 2px; color:#9ab3ca; font-size:12px; }
QDialog#PaymentDialog QPushButton#PaymentDisclosure:checked { color:#58aaff; }
QDialog#PaymentDialog QFrame#PaymentSummary { background:#0d1b28; border:0; border-radius:11px; }
QDialog#PaymentDialog QLabel#PaymentTotal { color:#b5c8d9; font-size:13px; }
QDialog#PaymentDialog QLabel#PaymentBalance { color:#d1ac70; font-size:12px; }
QDialog#PaymentDialog QLabel#PaymentBalance[balanced="true"] { color:#80c5a8; }
QDialog#PaymentDialog QCheckBox { color:#96adbf; font-size:12px; padding:4px 0; }
QDialog#PaymentDialog QCheckBox::indicator { border:1px solid #486177; background:#101e2c; }
QDialog#PaymentDialog QCheckBox::indicator:checked { background:#0066cc; border-color:#2997ff; }
QDialog#PaymentDialog QTableWidget { background:#0d1b28; alternate-background-color:#101e2c; border:1px solid #233342; border-radius:8px; selection-background-color:#173b60; }
QDialog#PaymentDialog QHeaderView::section { background:#102235; color:#a8bfd1; border:0; padding:10px 8px; }
QDialog#PaymentDialog QMenu { background:#122334; color:#d9e7f2; border:1px solid #27394b; padding:6px; }
QDialog#PaymentDialog QMenu::item { padding:9px 14px; }
QDialog#PaymentDialog QMenu::item:selected { background:#173b60; }
QWidget#PaymentsLedger QPushButton#Primary { background:#0066cc; color:white; font-weight:600; border-radius:10px; }
QWidget#PaymentsLedger QHeaderView::section { background:#102235; color:#9eb6c9; border-right:0; padding:10px 8px; }
QWidget#PaymentsLedger QTableView { gridline-color:#152938; border:0; border-radius:8px; selection-background-color:#173b60; }
QWidget#PaymentsLedger QLineEdit,QWidget#PaymentsLedger QComboBox { background:#101e2c; border-color:#233342; }
'''

STYLE += '''
QDialog#PaymentDialog QPushButton#PaymentPrimary:hover { background:#0071e3; }
QDialog#PaymentDialog QPushButton#PaymentLink:hover { color:#8ac2ff; background:#102235; }
QDialog#PaymentDialog QPushButton#PaymentDisclosure:hover { background:#0d1b28; color:#58aaff; }
'''
