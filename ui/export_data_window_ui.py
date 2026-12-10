# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'export_data_window.ui'
##
## Created by: Qt User Interface Compiler version 6.9.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QProgressBar, QPushButton, QSizePolicy,
    QSpacerItem, QTabWidget, QVBoxLayout, QWidget)
import login_res_rc

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1172, 673)
        MainWindow.setStyleSheet(u"#centralwidget { background-color: #F5F0E8; }\n"
"#headerFrame { background-color: #2C2A26; border: none; }\n"
"#headerFrame QLabel { color: #F5F0E8; }\n"
"#logout_btn { background-color: transparent; color: #F5F0E8; border: 1px solid rgba(255, 255, 255, 0.25); padding: 3px 10px; font-size: 9pt; border-radius: 4px; }\n"
"#logout_btn:hover { background-color: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.4); }\n"
"#logout_btn:pressed { background-color: rgba(255, 255, 255, 0.12); border: 1px solid rgba(255, 255, 255, 0.5); }\n"
"#logout_btn:focus { border: 1px dashed #F5F0E8; }\n"
"\n"
"#formCard { background-color: #FFFFFF; border: 1px solid #D4CBBE; border-radius: 4px; }\n"
"#lbl_form_title { font-size: 12pt; font-weight: 600; color: #2C2A26; }\n"
"#lbl_dataset, #lbl_format, #lbl_columns, #lbl_path { font-size: 9pt; color: #6B6560; }\n"
"\n"
"QLineEdit, QComboBox { padding: 10px 12px; font-size: 10.5pt; border-radius: 4px; border: 1px solid #D4CBBE; background-color: #FFFFFF; color: #2C2A"
                        "26; }\n"
"QLineEdit:hover, QComboBox:hover { border: 1px solid #B8AE9E; }\n"
"QLineEdit:focus, QComboBox:focus { border: 1px solid #4A6741; }\n"
"QLineEdit[error=\"true\"], QComboBox[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"QLineEdit:disabled, QComboBox:disabled { border: 1px dashed #D4CBBE; color: #A39E94; background-color: #F5F0E8; }\n"
"QComboBox QAbstractItemView { background-color: #FFFFFF; border: 1px solid #D4CBBE; selection-background-color: #E8EDE4; selection-color: #2C2A26; }\n"
"QComboBox QAbstractItemView::item:hover { background-color: #EDE6D9; }\n"
"\n"
"#columnsFrame { background-color: #FFFFFF; border: 1px solid #D4CBBE; border-radius: 4px; }\n"
"QCheckBox { spacing: 6px; font-size: 9pt; color: #6B6560; background: transparent; }\n"
"QCheckBox::indicator { width: 15px; height: 15px; border-radius: 3px; border: 1px solid #D4CBBE; background-color: #FFFFFF; }\n"
"QCheckBox::indicator:hover { border: 1px solid #B8AE9E; }\n"
"QCheckBox::indicator:checked { background-color: #4A6741; borde"
                        "r: 1px solid #4A6741; }\n"
"QCheckBox::indicator:disabled { background-color: #E5DFD4; border: 1px solid #E5DFD4; }\n"
"QCheckBox:disabled { color: #A39E94; }\n"
"\n"
"#btn_export { background-color: #4A6741; color: #FFFFFF; border: none; padding: 11px 16px; font-size: 10.5pt; font-weight: 600; border-radius: 4px; }\n"
"#btn_export:hover { background-color: #3D5636; }\n"
"#btn_export:pressed { background-color: #334A2E; }\n"
"#btn_export:disabled { background-color: #A8B5A0; }\n"
"#btn_export:focus { border: 1px dashed #4A6741; }\n"
"\n"
"#btn_browse { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; padding: 10px 16px; font-size: 10.5pt; border-radius: 4px; }\n"
"#btn_browse:hover { border: 1px solid #4A6741; background-color: #F5F0E8; }\n"
"#btn_browse:pressed { background-color: #EDE6D9; }\n"
"#btn_browse:disabled { background-color: #FFFFFF; color: #A39E94; border: 1px solid #E5DFD4; }\n"
"#btn_browse:focus { border: 1px dashed #4A6741; }\n"
"\n"
"#successBanner { background-color: #E8"
                        "EDE4; border: 1px solid #4A6741; border-radius: 4px; }\n"
"#successBanner QLabel { color: #4A6741; font-size: 9pt; border: none; background: transparent; }\n"
"#errorBanner { background-color: #F5E8E6; border: 1px solid #B54A3A; border-radius: 4px; }\n"
"#errorBanner QLabel { color: #B54A3A; font-size: 9pt; border: none; background: transparent; }\n"
"\n"
"#modeBar { background: transparent; border: none; }\n"
"#btn_mode_import, #btn_mode_export, #btn_mode_gpx { background-color: #FFFFFF; color: #6B6560; border: 1px solid #D4CBBE; padding: 7px 16px; font-size: 9pt; border-radius: 4px; }\n"
"#btn_mode_import:hover, #btn_mode_export:hover, #btn_mode_gpx:hover { color: #2C2A26; border: 1px solid #4A6741; }\n"
"#btn_mode_import:checked, #btn_mode_export:checked, #btn_mode_gpx:checked { background-color: #4A6741; color: #FFFFFF; border: 1px solid #4A6741; font-weight: 600; }\n"
"\n"
"QTabWidget::panel { border: none; background-color: #FFFFFF; }\n"
"QTabBar { background-color: #FFFFFF; border: none; qproperty-drawB"
                        "ase: 0; qproperty-expanding: true; }\n"
"QTabBar::tab { height: 40px; background-color: #FFFFFF; color: #6B6560; font-size: 9pt; font-weight: normal; padding: 0px 30px; border: none; border-bottom: 2px solid transparent; border-top: 1px solid #D4CBBE; text-align: center; }\n"
"QTabBar::tab:hover { color: #2C2A26; }\n"
"QTabBar::tab:selected { color: #2C2A26; font-weight: 600; border-bottom: 2px solid #4A6741; }\n"
"/* \u042f\u0432\u043d\u044b\u0435 \u0446\u0432\u0435\u0442\u0430 \u0442\u0435\u043a\u0441\u0442\u0430: \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u043d\u0435 \u0437\u0430\u0432\u0438\u0441\u0438\u0442 \u043e\u0442 \u0442\u0451\u043c\u043d\u043e\u0439 \u0442\u0435\u043c\u044b \u0441\u0438\u0441\u0442\u0435\u043c\u044b */\n"
"QLabel, QCheckBox, QRadioButton { color: #2C2A26; }\n"
"QLineEdit, QTextEdit, QTextBrowser, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox, QListWidget, QTableWidget { color: #2C2A26; }\n"
"QComboBox QAbstractItemView, QListView, QCalendarWidget"
                        " QAbstractItemView { background-color: #FFFFFF; color: #2C2A26; selection-background-color: #E8EDE4; selection-color: #2C2A26; }\n"
"QTextBrowser { background: transparent; border: none; }\n"
"QToolTip { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; }\n"
"/* \u0421\u043e\u0441\u0442\u043e\u044f\u043d\u0438\u044f, \u043a\u043e\u0442\u043e\u0440\u044b\u0435 \u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0430\u0435\u0442 \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u0447\u0435\u0440\u0435\u0437 \u0441\u0432\u043e\u0439\u0441\u0442\u0432\u0430 \u0432\u0438\u0434\u0436\u0435\u0442\u043e\u0432 */\n"
"QLineEdit[error=\"true\"], QTextEdit[error=\"true\"], QPlainTextEdit[error=\"true\"], QComboBox[error=\"true\"], QSpinBox[error=\"true\"], QDoubleSpinBox[error=\"true\"], QDateEdit[error=\"true\"], QListWidget[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"#status_lb[online=\"true\"] { background-color: #4A6741; border-radius: 3px; }\n"
"#status_lb[online=\"false\"] { back"
                        "ground-color: #B5483A; border-radius: 3px; }\n"
"/* \u041f\u043e\u043b\u043e\u0441\u044b \u043f\u0440\u043e\u043a\u0440\u0443\u0442\u043a\u0438 */\n"
"QScrollBar:vertical { background: #F5F0E8; width: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle:vertical { background: #D4CBBE; min-height: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }\n"
"QScrollBar:horizontal { background: #F5F0E8; height: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle:horizontal { background: #D4CBBE; min-width: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435"
                        "\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] #centralwidget { background-color: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] #headerFrame { background-color: #151412; }\n"
"QMainWindow[theme=\"dark\"] #headerFrame QLabel { color: #F5F0E8; }\n"
"QMainWindow[theme=\"dark\"] #logout_btn { color: #F5F0E8; }\n"
"QMainWindow[theme=\"dark\"] #logout_btn:focus { border: 1px dashed #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] #formCard { background-color: #2B2926; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #lbl_form_title { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] #lbl_dataset, QMainWindow[theme=\"dark\"] #lbl_format, QMainWindow[theme=\"dark\"] #lbl_columns, QMainWindow[theme=\"dark\"] #lbl_path { color: #A8A096; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit, QMainWindow[theme=\"dark\"] QComboBox { border: 1px solid #4A453E; background-color: #2B2926; color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:hover, QMainWindow[theme=\"dark\"] QComboBox:hover { border: 1px solid #5A534"
                        "8; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:focus, QMainWindow[theme=\"dark\"] QComboBox:focus { border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QComboBox[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:disabled, QMainWindow[theme=\"dark\"] QComboBox:disabled { border: 1px dashed #4A453E; color: #8C857B; background-color: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView { background-color: #2B2926; border: 1px solid #4A453E; selection-background-color: #34402F; selection-color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView::item:hover { background-color: #34312C; }\n"
"QMainWindow[theme=\"dark\"] #columnsFrame { background-color: #2B2926; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox { color: #A8A096; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator { border: 1px solid #4A453E; background-color: #2B2926; }\n"
"QMainWindow[t"
                        "heme=\"dark\"] QCheckBox::indicator:hover { border: 1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:checked { background-color: #55794A; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:disabled { background-color: #3A3731; border: 1px solid #3A3731; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox:disabled { color: #8C857B; }\n"
"QMainWindow[theme=\"dark\"] #btn_export { background-color: #55794A; color: #FFFFFF; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:hover { background-color: #4A6A3F; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:pressed { background-color: #3C5733; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:disabled { background-color: #3B4637; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #btn_browse { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #btn_browse:hover { border: 1px solid #6E9462; background-color: #1F1D1"
                        "A; }\n"
"QMainWindow[theme=\"dark\"] #btn_browse:pressed { background-color: #34312C; }\n"
"QMainWindow[theme=\"dark\"] #btn_browse:disabled { background-color: #2B2926; color: #8C857B; border: 1px solid #3A3731; }\n"
"QMainWindow[theme=\"dark\"] #btn_browse:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #successBanner { background-color: #34402F; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #successBanner QLabel { color: #8DB57F; }\n"
"QMainWindow[theme=\"dark\"] #errorBanner { background-color: #3D2622; border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] #errorBanner QLabel { color: #E58476; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import, QMainWindow[theme=\"dark\"] #btn_mode_export, QMainWindow[theme=\"dark\"] #btn_mode_gpx { background-color: #2B2926; color: #A8A096; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import:hover, QMainWindow[theme=\"dark\"] #btn_mode_export:hover, QMainWindow[theme=\"dark\"] #btn_mode_gpx:hover { colo"
                        "r: #ECE7DE; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import:checked, QMainWindow[theme=\"dark\"] #btn_mode_export:checked, QMainWindow[theme=\"dark\"] #btn_mode_gpx:checked { background-color: #55794A; color: #FFFFFF; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QTabWidget::panel { background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QTabBar { background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab { background-color: #2B2926; color: #A8A096; border-top: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab:hover { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab:selected { color: #ECE7DE; border-bottom: 2px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QLabel, QMainWindow[theme=\"dark\"] QCheckBox, QMainWindow[theme=\"dark\"] QRadioButton { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit, QMainWindow[theme=\"dark\"] QTextEdit, QMainWindow[theme=\"dark\"] QTextBrowser, QMainWindow[theme=\"dark\"] QP"
                        "lainTextEdit, QMainWindow[theme=\"dark\"] QSpinBox, QMainWindow[theme=\"dark\"] QDoubleSpinBox, QMainWindow[theme=\"dark\"] QDateEdit, QMainWindow[theme=\"dark\"] QComboBox, QMainWindow[theme=\"dark\"] QListWidget, QMainWindow[theme=\"dark\"] QTableWidget { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView, QMainWindow[theme=\"dark\"] QListView, QMainWindow[theme=\"dark\"] QCalendarWidget QAbstractItemView { background-color: #2B2926; color: #ECE7DE; selection-background-color: #34402F; selection-color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QToolTip { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QPlainTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QComboBox[error=\"true\"], QMainWindow[theme=\"dark\"] QSpinBox[error=\"true\"], QMainWindow[theme=\"dark\"] QDoubleSpinBox[error=\"true\"], QMainWindow[theme=\""
                        "dark\"] QDateEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QListWidget[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] #status_lb[online=\"true\"] { background-color: #55794A; }\n"
"QMainWindow[theme=\"dark\"] #status_lb[online=\"false\"] { background-color: #C55A4A; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar:vertical { background: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar::handle:vertical { background: #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar:horizontal { background: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar::handle:horizontal { background: #4A453E; }\n"
"")
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.verticalLayout = QVBoxLayout(self.centralwidget)
        self.verticalLayout.setSpacing(0)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.verticalLayout.setContentsMargins(0, 0, 0, 0)
        self.headerFrame = QFrame(self.centralwidget)
        self.headerFrame.setObjectName(u"headerFrame")
        self.headerFrame.setMinimumSize(QSize(0, 40))
        self.headerFrame.setMaximumSize(QSize(16777215, 40))
        self.horizontalLayout = QHBoxLayout(self.headerFrame)
        self.horizontalLayout.setSpacing(0)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.horizontalLayout.setContentsMargins(15, 0, 15, 0)
        self.logo = QPushButton(self.headerFrame)
        self.logo.setObjectName(u"logo")
        self.logo.setMinimumSize(QSize(22, 22))
        self.logo.setMaximumSize(QSize(22, 22))
        self.logo.setStyleSheet(u"QPushButton { background: transparent; margin-right: 12px; border: none; }\n"
"")
        icon = QIcon()
        icon.addFile(u":/login/icons/logo.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.logo.setIcon(icon)
        self.logo.setIconSize(QSize(18, 18))

        self.horizontalLayout.addWidget(self.logo)

        self.name = QLabel(self.headerFrame)
        self.name.setObjectName(u"name")
        self.name.setStyleSheet(u"font-size: 9.75pt; font-weight: bold; margin-right: 15px;\n"
"")

        self.horizontalLayout.addWidget(self.name)

        self.name_chart = QLabel(self.headerFrame)
        self.name_chart.setObjectName(u"name_chart")
        self.name_chart.setStyleSheet(u"font-size: 9.75pt; margin-right: 10px;\n"
"")

        self.horizontalLayout.addWidget(self.name_chart)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout.addItem(self.horizontalSpacer)

        self.status_lb = QLabel(self.headerFrame)
        self.status_lb.setObjectName(u"status_lb")
        self.status_lb.setMinimumSize(QSize(7, 7))
        self.status_lb.setMaximumSize(QSize(7, 7))
        self.status_lb.setStyleSheet(u"QLabel#status_lb { background-color: #4A6741; border-radius: 3px; border: none; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#status_lb { background-color: #55794A; }\n"
"")

        self.horizontalLayout.addWidget(self.status_lb)

        self.role_lb = QLabel(self.headerFrame)
        self.role_lb.setObjectName(u"role_lb")
        self.role_lb.setStyleSheet(u"font-size: 9pt; margin-right: 15px;\n"
"")

        self.horizontalLayout.addWidget(self.role_lb)

        self.logout_btn = QPushButton(self.headerFrame)
        self.logout_btn.setObjectName(u"logout_btn")
        self.logout_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.horizontalLayout.addWidget(self.logout_btn)


        self.verticalLayout.addWidget(self.headerFrame)

        self.modeBar = QFrame(self.centralwidget)
        self.modeBar.setObjectName(u"modeBar")
        self.modeLayout = QHBoxLayout(self.modeBar)
        self.modeLayout.setSpacing(8)
        self.modeLayout.setObjectName(u"modeLayout")
        self.modeLayout.setContentsMargins(24, 12, 24, 0)
        self.btn_mode_import = QPushButton(self.modeBar)
        self.btn_mode_import.setObjectName(u"btn_mode_import")
        self.btn_mode_import.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_import.setCheckable(True)
        self.btn_mode_import.setChecked(False)
        self.btn_mode_import.setAutoExclusive(True)

        self.modeLayout.addWidget(self.btn_mode_import)

        self.btn_mode_export = QPushButton(self.modeBar)
        self.btn_mode_export.setObjectName(u"btn_mode_export")
        self.btn_mode_export.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_export.setCheckable(True)
        self.btn_mode_export.setChecked(True)
        self.btn_mode_export.setAutoExclusive(True)

        self.modeLayout.addWidget(self.btn_mode_export)

        self.btn_mode_gpx = QPushButton(self.modeBar)
        self.btn_mode_gpx.setObjectName(u"btn_mode_gpx")
        self.btn_mode_gpx.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_gpx.setCheckable(True)
        self.btn_mode_gpx.setChecked(False)
        self.btn_mode_gpx.setAutoExclusive(True)

        self.modeLayout.addWidget(self.btn_mode_gpx)

        self.modeSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.modeLayout.addItem(self.modeSpacer)


        self.verticalLayout.addWidget(self.modeBar)

        self.centerLayout = QHBoxLayout()
        self.centerLayout.setSpacing(0)
        self.centerLayout.setObjectName(u"centerLayout")
        self.centerLayout.setContentsMargins(24, 24, 24, 24)
        self.leftSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.centerLayout.addItem(self.leftSpacer)

        self.formCard = QFrame(self.centralwidget)
        self.formCard.setObjectName(u"formCard")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.formCard.sizePolicy().hasHeightForWidth())
        self.formCard.setSizePolicy(sizePolicy)
        self.formCard.setMinimumSize(QSize(640, 0))
        self.formCard.setMaximumSize(QSize(640, 16777215))
        self.formLayout = QVBoxLayout(self.formCard)
        self.formLayout.setSpacing(14)
        self.formLayout.setObjectName(u"formLayout")
        self.formLayout.setContentsMargins(24, 24, 24, 24)
        self.lbl_form_title = QLabel(self.formCard)
        self.lbl_form_title.setObjectName(u"lbl_form_title")

        self.formLayout.addWidget(self.lbl_form_title, 0, Qt.AlignHCenter)

        self.datasetLayout = QVBoxLayout()
        self.datasetLayout.setSpacing(5)
        self.datasetLayout.setObjectName(u"datasetLayout")
        self.lbl_dataset = QLabel(self.formCard)
        self.lbl_dataset.setObjectName(u"lbl_dataset")

        self.datasetLayout.addWidget(self.lbl_dataset)

        self.comboDataset = QComboBox(self.formCard)
        self.comboDataset.addItem("")
        self.comboDataset.addItem("")
        self.comboDataset.addItem("")
        self.comboDataset.addItem("")
        self.comboDataset.setObjectName(u"comboDataset")
        self.comboDataset.setMaximumSize(QSize(300, 16777215))

        self.datasetLayout.addWidget(self.comboDataset)


        self.formLayout.addLayout(self.datasetLayout)

        self.formatLayout = QVBoxLayout()
        self.formatLayout.setSpacing(5)
        self.formatLayout.setObjectName(u"formatLayout")
        self.lbl_format = QLabel(self.formCard)
        self.lbl_format.setObjectName(u"lbl_format")

        self.formatLayout.addWidget(self.lbl_format)

        self.comboFormat = QComboBox(self.formCard)
        self.comboFormat.addItem("")
        self.comboFormat.addItem("")
        self.comboFormat.addItem("")
        self.comboFormat.setObjectName(u"comboFormat")
        self.comboFormat.setMaximumSize(QSize(150, 16777215))

        self.formatLayout.addWidget(self.comboFormat)

        self.lbl_csv_encoding = QLabel(self.formCard)
        self.lbl_csv_encoding.setObjectName(u"lbl_csv_encoding")

        self.formatLayout.addWidget(self.lbl_csv_encoding)

        self.csvEncoding = QComboBox(self.formCard)
        self.csvEncoding.addItem("")
        self.csvEncoding.addItem("")
        self.csvEncoding.addItem("")
        self.csvEncoding.setObjectName(u"csvEncoding")

        self.formatLayout.addWidget(self.csvEncoding)

        self.lbl_csv_delimiter = QLabel(self.formCard)
        self.lbl_csv_delimiter.setObjectName(u"lbl_csv_delimiter")

        self.formatLayout.addWidget(self.lbl_csv_delimiter)

        self.csvDelimiter = QComboBox(self.formCard)
        self.csvDelimiter.addItem("")
        self.csvDelimiter.addItem("")
        self.csvDelimiter.addItem("")
        self.csvDelimiter.setObjectName(u"csvDelimiter")

        self.formatLayout.addWidget(self.csvDelimiter)


        self.formLayout.addLayout(self.formatLayout)

        self.columnsLayout = QVBoxLayout()
        self.columnsLayout.setSpacing(5)
        self.columnsLayout.setObjectName(u"columnsLayout")
        self.lbl_columns = QLabel(self.formCard)
        self.lbl_columns.setObjectName(u"lbl_columns")

        self.columnsLayout.addWidget(self.lbl_columns)

        self.columnsFrame = QFrame(self.formCard)
        self.columnsFrame.setObjectName(u"columnsFrame")
        self.columnsFrame.setMinimumSize(QSize(0, 100))
        self.columnsGrid = QGridLayout(self.columnsFrame)
        self.columnsGrid.setSpacing(8)
        self.columnsGrid.setObjectName(u"columnsGrid")
        self.columnsGrid.setContentsMargins(12, 12, 12, 12)
        self.chkCol1 = QCheckBox(self.columnsFrame)
        self.chkCol1.setObjectName(u"chkCol1")
        self.chkCol1.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol1, 0, 0, 1, 1)

        self.chkCol2 = QCheckBox(self.columnsFrame)
        self.chkCol2.setObjectName(u"chkCol2")
        self.chkCol2.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol2, 0, 1, 1, 1)

        self.chkCol3 = QCheckBox(self.columnsFrame)
        self.chkCol3.setObjectName(u"chkCol3")
        self.chkCol3.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol3, 0, 2, 1, 1)

        self.chkCol4 = QCheckBox(self.columnsFrame)
        self.chkCol4.setObjectName(u"chkCol4")
        self.chkCol4.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol4, 1, 0, 1, 1)

        self.chkCol5 = QCheckBox(self.columnsFrame)
        self.chkCol5.setObjectName(u"chkCol5")
        self.chkCol5.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol5, 1, 1, 1, 1)

        self.chkCol6 = QCheckBox(self.columnsFrame)
        self.chkCol6.setObjectName(u"chkCol6")
        self.chkCol6.setChecked(True)

        self.columnsGrid.addWidget(self.chkCol6, 1, 2, 1, 1)


        self.columnsLayout.addWidget(self.columnsFrame)

        self.selectedRoutesOnly = QCheckBox(self.formCard)
        self.selectedRoutesOnly.setObjectName(u"selectedRoutesOnly")

        self.columnsLayout.addWidget(self.selectedRoutesOnly)


        self.formLayout.addLayout(self.columnsLayout)

        self.pathLayout = QVBoxLayout()
        self.pathLayout.setSpacing(5)
        self.pathLayout.setObjectName(u"pathLayout")
        self.lbl_path = QLabel(self.formCard)
        self.lbl_path.setObjectName(u"lbl_path")

        self.pathLayout.addWidget(self.lbl_path)

        self.pathInputLayout = QHBoxLayout()
        self.pathInputLayout.setSpacing(8)
        self.pathInputLayout.setObjectName(u"pathInputLayout")
        self.inputPath = QLineEdit(self.formCard)
        self.inputPath.setObjectName(u"inputPath")

        self.pathInputLayout.addWidget(self.inputPath)

        self.btn_browse = QPushButton(self.formCard)
        self.btn_browse.setObjectName(u"btn_browse")
        self.btn_browse.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.pathInputLayout.addWidget(self.btn_browse)


        self.pathLayout.addLayout(self.pathInputLayout)


        self.formLayout.addLayout(self.pathLayout)

        self.btn_export = QPushButton(self.formCard)
        self.btn_export.setObjectName(u"btn_export")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.btn_export.sizePolicy().hasHeightForWidth())
        self.btn_export.setSizePolicy(sizePolicy1)
        self.btn_export.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.formLayout.addWidget(self.btn_export)

        self.progressExport = QProgressBar(self.formCard)
        self.progressExport.setObjectName(u"progressExport")
        self.progressExport.setVisible(False)
        self.progressExport.setMinimum(0)
        self.progressExport.setMaximum(0)

        self.formLayout.addWidget(self.progressExport)

        self.successBanner = QFrame(self.formCard)
        self.successBanner.setObjectName(u"successBanner")
        self.successBanner.setVisible(False)
        self.successLayout = QHBoxLayout(self.successBanner)
        self.successLayout.setObjectName(u"successLayout")
        self.successLayout.setContentsMargins(12, 8, 12, 8)
        self.lbl_success = QLabel(self.successBanner)
        self.lbl_success.setObjectName(u"lbl_success")

        self.successLayout.addWidget(self.lbl_success)


        self.formLayout.addWidget(self.successBanner)

        self.errorBanner = QFrame(self.formCard)
        self.errorBanner.setObjectName(u"errorBanner")
        self.errorBanner.setVisible(False)
        self.errorLayout = QHBoxLayout(self.errorBanner)
        self.errorLayout.setObjectName(u"errorLayout")
        self.errorLayout.setContentsMargins(12, 8, 12, 8)
        self.lbl_error = QLabel(self.errorBanner)
        self.lbl_error.setObjectName(u"lbl_error")

        self.errorLayout.addWidget(self.lbl_error)


        self.formLayout.addWidget(self.errorBanner)

        # Секция отчётов
        self.reportSection = QFrame(self.formCard)
        self.reportSection.setObjectName(u"reportSection")
        # Без жёстких стилей — используем тему приложения
        
        self.reportLayout = QVBoxLayout(self.reportSection)
        self.reportLayout.setObjectName(u"reportLayout")
        self.reportLayout.setSpacing(10)
        self.reportLayout.setContentsMargins(15, 15, 15, 15)
        
        # Заголовок
        self.lbl_report_title = QLabel(self.reportSection)
        self.lbl_report_title.setObjectName(u"lbl_report_title")
        self.lbl_report_title.setText(QCoreApplication.translate("MainWindow", u"\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u043e\u0442\u0447\u0451\u0442\u043e\u0432", None))
        # Без жёсткого цвета — используем цвет текста темы
        self.lbl_report_title.setStyleSheet(u"QLabel#lbl_report_title { font-size: 12pt; font-weight: bold; }")
        self.reportLayout.addWidget(self.lbl_report_title)
        
        # Тип отчёта
        self.reportTypeLayout = QHBoxLayout()
        self.reportTypeLayout.setObjectName(u"reportTypeLayout")
        
        self.lbl_report_type = QLabel(self.reportSection)
        self.lbl_report_type.setObjectName(u"lbl_report_type")
        self.lbl_report_type.setText(QCoreApplication.translate("MainWindow", u"\u0422\u0438\u043f \u043e\u0442\u0447\u0451\u0442\u0430:", None))
        self.lbl_report_type.setMinimumSize(QSize(100, 0))
        # Без жёсткого цвета
        self.reportTypeLayout.addWidget(self.lbl_report_type)
        
        self.cmb_report_type = QComboBox(self.reportSection)
        self.cmb_report_type.setObjectName(u"cmb_report_type")
        self.cmb_report_type.addItem(QCoreApplication.translate("MainWindow", u"\u0421\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439 \u043e\u0442\u0447\u0451\u0442", None))
        self.cmb_report_type.addItem(QCoreApplication.translate("MainWindow", u"\u0414\u0435\u0442\u0430\u043b\u044c\u043d\u044b\u0439 \u043e\u0442\u0447\u0451\u0442 \u043f\u043e \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u0430\u043c", None))
        self.cmb_report_type.addItem(QCoreApplication.translate("MainWindow", u"\u0414\u0435\u0442\u0430\u043b\u044c\u043d\u044b\u0439 \u043e\u0442\u0447\u0451\u0442 \u043f\u043e \u0442\u0443\u0440\u0430\u043c", None))
        self.reportTypeLayout.addWidget(self.cmb_report_type)
        
        self.reportLayout.addLayout(self.reportTypeLayout)
        
        # Формат
        self.reportFormatLayout = QHBoxLayout()
        self.reportFormatLayout.setObjectName(u"reportFormatLayout")
        
        self.lbl_report_format = QLabel(self.reportSection)
        self.lbl_report_format.setObjectName(u"lbl_report_format")
        self.lbl_report_format.setText(QCoreApplication.translate("MainWindow", u"\u0424\u043e\u0440\u043c\u0430\u0442:", None))
        self.lbl_report_format.setMinimumSize(QSize(100, 0))
        # Без жёсткого цвета
        self.reportFormatLayout.addWidget(self.lbl_report_format)
        
        self.cmb_report_format = QComboBox(self.reportSection)
        self.cmb_report_format.setObjectName(u"cmb_report_format")
        self.cmb_report_format.addItem(QCoreApplication.translate("MainWindow", u"PDF", None))
        self.cmb_report_format.addItem(QCoreApplication.translate("MainWindow", u"Excel (3 \u043b\u0438\u0441\u0442\u0430)", None))
        self.reportFormatLayout.addWidget(self.cmb_report_format)
        
        self.reportLayout.addLayout(self.reportFormatLayout)
        
        # Кнопка генерации
        self.reportButtonLayout = QHBoxLayout()
        self.reportButtonLayout.setObjectName(u"reportButtonLayout")
        
        self.reportSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.reportButtonLayout.addItem(self.reportSpacer)
        
        self.btn_generate_report = QPushButton(self.reportSection)
        self.btn_generate_report.setObjectName(u"btn_generate_report")
        self.btn_generate_report.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_generate_report.setText(QCoreApplication.translate("MainWindow", u"\u0421\u0433\u0435\u043d\u0435\u0440\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u043e\u0442\u0447\u0451\u0442", None))
        # Зелёная кнопка — работает в любой теме
        self.btn_generate_report.setStyleSheet(u"QPushButton#btn_generate_report { background-color: #2ecc71; color: white; border: none; padding: 8px 20px; font-size: 10pt; border-radius: 4px; font-weight: bold; } QPushButton#btn_generate_report:hover { background-color: #27ae60; } QPushButton#btn_generate_report:pressed { background-color: #229954; }")
        self.reportButtonLayout.addWidget(self.btn_generate_report)
        
        self.reportLayout.addLayout(self.reportButtonLayout)
        
        self.formLayout.addWidget(self.reportSection)


        self.centerLayout.addWidget(self.formCard)

        self.rightSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.centerLayout.addItem(self.rightSpacer)


        self.verticalLayout.addLayout(self.centerLayout)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer)

        self.tabWidget = QTabWidget(self.centralwidget)
        self.tabWidget.setObjectName(u"tabWidget")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(1)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.tabWidget.sizePolicy().hasHeightForWidth())
        self.tabWidget.setSizePolicy(sizePolicy2)
        self.tabWidget.setMinimumSize(QSize(0, 44))
        self.tabWidget.setMaximumSize(QSize(16777215, 44))
        self.tabWidget.setTabPosition(QTabWidget.TabPosition.North)
        self.tabWidget.setUsesScrollButtons(False)
        self.tabWidget.setTabsClosable(False)
        self.tabWidget.setDocumentMode(True)
        self.tab_8 = QWidget()
        self.tab_8.setObjectName(u"tab_8")
        self.tabWidget.addTab(self.tab_8, "")
        self.tab_9 = QWidget()
        self.tab_9.setObjectName(u"tab_9")
        self.tabWidget.addTab(self.tab_9, "")
        self.tab_10 = QWidget()
        self.tab_10.setObjectName(u"tab_10")
        self.tabWidget.addTab(self.tab_10, "")
        self.tab_11 = QWidget()
        self.tab_11.setObjectName(u"tab_11")
        self.tabWidget.addTab(self.tab_11, "")
        self.tab_12 = QWidget()
        self.tab_12.setObjectName(u"tab_12")
        self.tabWidget.addTab(self.tab_12, "")
        self.tab_13 = QWidget()
        self.tab_13.setObjectName(u"tab_13")
        self.tabWidget.addTab(self.tab_13, "")
        self.tab_14 = QWidget()
        self.tab_14.setObjectName(u"tab_14")
        self.tabWidget.addTab(self.tab_14, "")

        self.verticalLayout.addWidget(self.tabWidget)

        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)

        self.tabWidget.setCurrentIndex(2)


        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"ExportWindow", None))
        self.logo.setText("")
        self.name.setText(QCoreApplication.translate("MainWindow", u"\u041b\u0435\u0433\u0435\u043d\u0434\u044b \u041f\u0430\u0440\u043c\u044b", None))
        self.name_chart.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 \u0434\u0430\u043d\u043d\u044b\u0445", None))
        self.status_lb.setText("")
        self.role_lb.setText(QCoreApplication.translate("MainWindow", u"\u041f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044c", None))
        self.logout_btn.setText(QCoreApplication.translate("MainWindow", u"\u0412\u044b\u0439\u0442\u0438", None))
        self.btn_mode_import.setText(QCoreApplication.translate("MainWindow", u"\u0418\u043c\u043f\u043e\u0440\u0442", None))
        self.btn_mode_export.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.btn_mode_gpx.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 GPX", None))
        self.lbl_form_title.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 \u0434\u0430\u043d\u043d\u044b\u0445", None))
        self.lbl_dataset.setText(QCoreApplication.translate("MainWindow", u"\u041d\u0430\u0431\u043e\u0440 \u0434\u0430\u043d\u043d\u044b\u0445", None))
        self.comboDataset.setItemText(0, QCoreApplication.translate("MainWindow", u"\u041c\u0430\u0440\u0448\u0440\u0443\u0442\u044b / \u0422\u043e\u0447\u043a\u0438 / \u0417\u0430\u043f\u043e\u0432\u0435\u0434\u043d\u0438\u043a\u0438", None))
        self.comboDataset.setItemText(1, QCoreApplication.translate("MainWindow", u"\u041c\u0430\u0440\u0448\u0440\u0443\u0442\u044b", None))
        self.comboDataset.setItemText(2, QCoreApplication.translate("MainWindow", u"\u0422\u043e\u0447\u043a\u0438", None))
        self.comboDataset.setItemText(3, QCoreApplication.translate("MainWindow", u"\u0417\u0430\u043f\u043e\u0432\u0435\u0434\u043d\u0438\u043a\u0438", None))

        self.lbl_format.setText(QCoreApplication.translate("MainWindow", u"\u0424\u043e\u0440\u043c\u0430\u0442 (CSV / Excel / JSON)", None))
        self.comboFormat.setItemText(0, QCoreApplication.translate("MainWindow", u"CSV", None))
        self.comboFormat.setItemText(1, QCoreApplication.translate("MainWindow", u"Excel", None))
        self.comboFormat.setItemText(2, QCoreApplication.translate("MainWindow", u"JSON", None))

        self.lbl_csv_encoding.setText(QCoreApplication.translate("MainWindow", u"\u041a\u043e\u0434\u0438\u0440\u043e\u0432\u043a\u0430 CSV", None))
        self.csvEncoding.setItemText(0, QCoreApplication.translate("MainWindow", u"UTF-8 \u0441 BOM", None))
        self.csvEncoding.setItemText(1, QCoreApplication.translate("MainWindow", u"UTF-8", None))
        self.csvEncoding.setItemText(2, QCoreApplication.translate("MainWindow", u"Windows-1251", None))

        self.lbl_csv_delimiter.setText(QCoreApplication.translate("MainWindow", u"\u0420\u0430\u0437\u0434\u0435\u043b\u0438\u0442\u0435\u043b\u044c CSV", None))
        self.csvDelimiter.setItemText(0, QCoreApplication.translate("MainWindow", u"\u0422\u043e\u0447\u043a\u0430 \u0441 \u0437\u0430\u043f\u044f\u0442\u043e\u0439", None))
        self.csvDelimiter.setItemText(1, QCoreApplication.translate("MainWindow", u"\u0417\u0430\u043f\u044f\u0442\u0430\u044f", None))
        self.csvDelimiter.setItemText(2, QCoreApplication.translate("MainWindow", u"\u0422\u0430\u0431\u0443\u043b\u044f\u0446\u0438\u044f", None))

        self.lbl_columns.setText(QCoreApplication.translate("MainWindow", u"\u041a\u043e\u043b\u043e\u043d\u043a\u0438", None))
        self.chkCol1.setText(QCoreApplication.translate("MainWindow", u"\u041d\u0430\u0437\u0432\u0430\u043d\u0438\u0435", None))
        self.chkCol2.setText(QCoreApplication.translate("MainWindow", u"\u0422\u0438\u043f", None))
        self.chkCol3.setText(QCoreApplication.translate("MainWindow", u"\u041f\u0440\u043e\u0442\u044f\u0436\u0451\u043d\u043d\u043e\u0441\u0442\u044c", None))
        self.chkCol4.setText(QCoreApplication.translate("MainWindow", u"\u0412\u0440\u0435\u043c\u044f", None))
        self.chkCol5.setText(QCoreApplication.translate("MainWindow", u"\u0420\u0435\u0433\u0438\u043e\u043d", None))
        self.chkCol6.setText(QCoreApplication.translate("MainWindow", u"\u0420\u0435\u0439\u0442\u0438\u043d\u0433", None))
        self.selectedRoutesOnly.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u0442\u043e\u043b\u044c\u043a\u043e \u0432\u044b\u0431\u0440\u0430\u043d\u043d\u044b\u0435 \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u044b", None))
        self.lbl_path.setText(QCoreApplication.translate("MainWindow", u"\u041f\u0443\u0442\u044c \u043a \u0444\u0430\u0439\u043b\u0443", None))
        self.inputPath.setPlaceholderText(QCoreApplication.translate("MainWindow", u"\u0423\u043a\u0430\u0436\u0438\u0442\u0435 \u043f\u0443\u0442\u044c \u0441\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0438\u044f...", None))
        self.btn_browse.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0431\u0437\u043e\u0440...", None))
        self.btn_generate_report.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0442\u0447\u0451\u0442\u044b", None))
        self.btn_export.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
        self.progressExport.setFormat(QCoreApplication.translate("MainWindow", u"\u0412\u044b\u043f\u043e\u043b\u043d\u044f\u0435\u0442\u0441\u044f \u044d\u043a\u0441\u043f\u043e\u0440\u0442\u2026", None))
        self.lbl_success.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 \u0443\u0441\u043f\u0435\u0448\u043d\u043e \u0437\u0430\u0432\u0435\u0440\u0448\u0451\u043d", None))
        self.lbl_error.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0448\u0438\u0431\u043a\u0430 \u0434\u043e\u0441\u0442\u0443\u043f\u0430 \u0438\u043b\u0438 \u043d\u0435\u0442 \u043c\u0435\u0441\u0442\u0430 \u043d\u0430 \u0434\u0438\u0441\u043a\u0435", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_8), QCoreApplication.translate("MainWindow", u"\u041a\u0430\u0442\u0430\u043b\u043e\u0433 \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u043e\u0432", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_9), QCoreApplication.translate("MainWindow", u"\u0422\u0443\u0440\u044b", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_10), QCoreApplication.translate("MainWindow", u"\u0418\u043c\u043f\u043e\u0440\u0442 \u0438 \u044d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_11), QCoreApplication.translate("MainWindow", u"\u0421\u0438\u043d\u0445\u0440\u043e\u043d\u0438\u0437\u0430\u0446\u0438\u044f", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_12), QCoreApplication.translate("MainWindow", u"\u041f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u0438", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_13), QCoreApplication.translate("MainWindow", u"\u0416\u0443\u0440\u043d\u0430\u043b \u0430\u0443\u0434\u0438\u0442\u0430", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_14), QCoreApplication.translate("MainWindow", u"\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 API \u0438 \u043a\u0435\u0448", None))
    # retranslateUi

