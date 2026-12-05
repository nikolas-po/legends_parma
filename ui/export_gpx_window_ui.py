# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'export_gpx_window.ui'
##
## Created by: Qt User Interface Compiler version 6.12.0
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
    QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QSizePolicy, QSpacerItem, QTabWidget,
    QVBoxLayout, QWidget)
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
"#modalFrame { background-color: #FFFFFF; border: 1px solid #D4CBBE; border-radius: 4px; }\n"
"#lbl_modal_title { font-size: 12pt; font-weight: 600; color: #2C2A26; }\n"
"#lbl_route, #lbl_options, #lbl_path { font-size: 9pt; color: #6B6560; }\n"
"#lbl_error_hint { font-size: 9pt; color: #B54A3A; }\n"
"\n"
"QComboBox, QLineEdit { padding: 10px 12px; font-size: 10.5pt; border-radius: 4px; border: 1px solid #D4C"
                        "BBE; background-color: #FFFFFF; color: #2C2A26; }\n"
"QComboBox:hover, QLineEdit:hover { border: 1px solid #B8AE9E; }\n"
"QComboBox:focus, QLineEdit:focus { border: 1px solid #4A6741; }\n"
"QComboBox[error=\"true\"], QLineEdit[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"QComboBox:disabled, QLineEdit:disabled { border: 1px dashed #D4CBBE; color: #A39E94; background-color: #F5F0E8; }\n"
"QComboBox QAbstractItemView { background-color: #FFFFFF; border: 1px solid #D4CBBE; selection-background-color: #E8EDE4; selection-color: #2C2A26; }\n"
"\n"
"QCheckBox { spacing: 6px; font-size: 9pt; color: #6B6560; background: transparent; }\n"
"QCheckBox::indicator { width: 15px; height: 15px; border-radius: 3px; border: 1px solid #D4CBBE; background-color: #FFFFFF; }\n"
"QCheckBox::indicator:hover { border: 1px solid #B8AE9E; }\n"
"QCheckBox::indicator:checked { background-color: #4A6741; border: 1px solid #4A6741; }\n"
"QCheckBox::indicator:disabled { background-color: #E5DFD4; border: 1px solid #E5DFD4; }\n"
"QCheckB"
                        "ox:disabled { color: #A39E94; }\n"
"\n"
"#btn_export { background-color: #4A6741; color: #FFFFFF; border: none; padding: 11px 16px; font-size: 10.5pt; font-weight: 600; border-radius: 4px; }\n"
"#btn_export:hover { background-color: #3D5636; }\n"
"#btn_export:pressed { background-color: #334A2E; }\n"
"#btn_export:disabled { background-color: #A8B5A0; }\n"
"#btn_export:focus { border: 1px dashed #4A6741; }\n"
"\n"
"#btn_cancel, #btn_browse { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; padding: 11px 16px; font-size: 10.5pt; font-weight: 600; border-radius: 4px; }\n"
"#btn_cancel:hover, #btn_browse:hover { background-color: #F5F0E8; border: 1px solid #4A6741; }\n"
"#btn_cancel:pressed, #btn_browse:pressed { background-color: #EDE6D9; }\n"
"#btn_cancel:disabled, #btn_browse:disabled { background-color: #FFFFFF; color: #A39E94; border: 1px solid #E5DFD4; }\n"
"#btn_cancel:focus, #btn_browse:focus { border: 1px dashed #4A6741; }\n"
"\n"
"#successBanner { background-color: #E8EDE4; border: 1"
                        "px solid #4A6741; border-radius: 4px; }\n"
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
"QTabBar { background-color: #FFFFFF; border: none; qproperty-drawBase: 0; qproper"
                        "ty-expanding: true; }\n"
"QTabBar::tab { height: 40px; background-color: #FFFFFF; color: #6B6560; font-size: 9pt; font-weight: normal; padding: 0px 30px; border: none; border-bottom: 2px solid transparent; border-top: 1px solid #D4CBBE; text-align: center; }\n"
"QTabBar::tab:hover { color: #2C2A26; }\n"
"QTabBar::tab:selected { color: #2C2A26; font-weight: 600; border-bottom: 2px solid #4A6741; }\n"
"/* \u042f\u0432\u043d\u044b\u0435 \u0446\u0432\u0435\u0442\u0430 \u0442\u0435\u043a\u0441\u0442\u0430: \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u043d\u0435 \u0437\u0430\u0432\u0438\u0441\u0438\u0442 \u043e\u0442 \u0442\u0451\u043c\u043d\u043e\u0439 \u0442\u0435\u043c\u044b \u0441\u0438\u0441\u0442\u0435\u043c\u044b */\n"
"QLabel, QCheckBox, QRadioButton { color: #2C2A26; }\n"
"QLineEdit, QTextEdit, QTextBrowser, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox, QListWidget, QTableWidget { color: #2C2A26; }\n"
"QComboBox QAbstractItemView, QListView, QCalendarWidget QAbstractItemV"
                        "iew { background-color: #FFFFFF; color: #2C2A26; selection-background-color: #E8EDE4; selection-color: #2C2A26; }\n"
"QTextBrowser { background: transparent; border: none; }\n"
"QToolTip { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; }\n"
"/* \u0421\u043e\u0441\u0442\u043e\u044f\u043d\u0438\u044f, \u043a\u043e\u0442\u043e\u0440\u044b\u0435 \u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0430\u0435\u0442 \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u0447\u0435\u0440\u0435\u0437 \u0441\u0432\u043e\u0439\u0441\u0442\u0432\u0430 \u0432\u0438\u0434\u0436\u0435\u0442\u043e\u0432 */\n"
"QLineEdit[error=\"true\"], QTextEdit[error=\"true\"], QPlainTextEdit[error=\"true\"], QComboBox[error=\"true\"], QSpinBox[error=\"true\"], QDoubleSpinBox[error=\"true\"], QDateEdit[error=\"true\"], QListWidget[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"#status_lb[online=\"true\"] { background-color: #4A6741; border-radius: 3px; }\n"
"#status_lb[online=\"false\"] { background-color: #"
                        "B5483A; border-radius: 3px; }\n"
"/* \u041f\u043e\u043b\u043e\u0441\u044b \u043f\u0440\u043e\u043a\u0440\u0443\u0442\u043a\u0438 */\n"
"QScrollBar:vertical { background: #F5F0E8; width: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle:vertical { background: #D4CBBE; min-height: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }\n"
"QScrollBar:horizontal { background: #F5F0E8; height: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle:horizontal { background: #D4CBBE; min-width: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430"
                        " Windows */\n"
"QMainWindow[theme=\"dark\"] #centralwidget { background-color: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] #headerFrame { background-color: #151412; }\n"
"QMainWindow[theme=\"dark\"] #headerFrame QLabel { color: #F5F0E8; }\n"
"QMainWindow[theme=\"dark\"] #logout_btn { color: #F5F0E8; }\n"
"QMainWindow[theme=\"dark\"] #logout_btn:focus { border: 1px dashed #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] #modalFrame { background-color: #2B2926; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #lbl_modal_title { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] #lbl_route, QMainWindow[theme=\"dark\"] #lbl_options, QMainWindow[theme=\"dark\"] #lbl_path { color: #A8A096; }\n"
"QMainWindow[theme=\"dark\"] #lbl_error_hint { color: #E58476; }\n"
"QMainWindow[theme=\"dark\"] QComboBox, QMainWindow[theme=\"dark\"] QLineEdit { border: 1px solid #4A453E; background-color: #2B2926; color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QComboBox:hover, QMainWindow[theme=\"dark\"] QLineEdit:hover { border: "
                        "1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QComboBox:focus, QMainWindow[theme=\"dark\"] QLineEdit:focus { border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QComboBox[error=\"true\"], QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] QComboBox:disabled, QMainWindow[theme=\"dark\"] QLineEdit:disabled { border: 1px dashed #4A453E; color: #8C857B; background-color: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView { background-color: #2B2926; border: 1px solid #4A453E; selection-background-color: #34402F; selection-color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox { color: #A8A096; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator { border: 1px solid #4A453E; background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:hover { border: 1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:checked { background-color: #55794A; border: 1px solid #6E9462; }"
                        "\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:disabled { background-color: #3A3731; border: 1px solid #3A3731; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox:disabled { color: #8C857B; }\n"
"QMainWindow[theme=\"dark\"] #btn_export { background-color: #55794A; color: #FFFFFF; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:hover { background-color: #4A6A3F; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:pressed { background-color: #3C5733; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:disabled { background-color: #3B4637; }\n"
"QMainWindow[theme=\"dark\"] #btn_export:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #btn_cancel, QMainWindow[theme=\"dark\"] #btn_browse { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #btn_cancel:hover, QMainWindow[theme=\"dark\"] #btn_browse:hover { background-color: #1F1D1A; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #btn_cancel:pressed, QMainWindow[theme=\"dark\"] #btn_browse:press"
                        "ed { background-color: #34312C; }\n"
"QMainWindow[theme=\"dark\"] #btn_cancel:disabled, QMainWindow[theme=\"dark\"] #btn_browse:disabled { background-color: #2B2926; color: #8C857B; border: 1px solid #3A3731; }\n"
"QMainWindow[theme=\"dark\"] #btn_cancel:focus, QMainWindow[theme=\"dark\"] #btn_browse:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #successBanner { background-color: #34402F; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #successBanner QLabel { color: #8DB57F; }\n"
"QMainWindow[theme=\"dark\"] #errorBanner { background-color: #3D2622; border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] #errorBanner QLabel { color: #E58476; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import, QMainWindow[theme=\"dark\"] #btn_mode_export, QMainWindow[theme=\"dark\"] #btn_mode_gpx { background-color: #2B2926; color: #A8A096; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import:hover, QMainWindow[theme=\"dark\"] #btn_mode_export:hover, QMainWindow"
                        "[theme=\"dark\"] #btn_mode_gpx:hover { color: #ECE7DE; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] #btn_mode_import:checked, QMainWindow[theme=\"dark\"] #btn_mode_export:checked, QMainWindow[theme=\"dark\"] #btn_mode_gpx:checked { background-color: #55794A; color: #FFFFFF; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QTabWidget::panel { background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QTabBar { background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab { background-color: #2B2926; color: #A8A096; border-top: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab:hover { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QTabBar::tab:selected { color: #ECE7DE; border-bottom: 2px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QLabel, QMainWindow[theme=\"dark\"] QCheckBox, QMainWindow[theme=\"dark\"] QRadioButton { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit, QMainWindow[theme=\"dark\"] QTextEdit, QMainWindow[theme=\"dark\"] Q"
                        "TextBrowser, QMainWindow[theme=\"dark\"] QPlainTextEdit, QMainWindow[theme=\"dark\"] QSpinBox, QMainWindow[theme=\"dark\"] QDoubleSpinBox, QMainWindow[theme=\"dark\"] QDateEdit, QMainWindow[theme=\"dark\"] QComboBox, QMainWindow[theme=\"dark\"] QListWidget, QMainWindow[theme=\"dark\"] QTableWidget { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView, QMainWindow[theme=\"dark\"] QListView, QMainWindow[theme=\"dark\"] QCalendarWidget QAbstractItemView { background-color: #2B2926; color: #ECE7DE; selection-background-color: #34402F; selection-color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QToolTip { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QPlainTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QComboBox[error=\"true\"], QMainWindow[theme=\"dark\"] QSpinBox[error=\"true\"], QMainWindow[theme=\"dark\"] QDoubleS"
                        "pinBox[error=\"true\"], QMainWindow[theme=\"dark\"] QDateEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QListWidget[error=\"true\"] { border: 1px solid #D9695A; }\n"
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
        self.btn_mode_export.setChecked(False)
        self.btn_mode_export.setAutoExclusive(True)

        self.modeLayout.addWidget(self.btn_mode_export)

        self.btn_mode_gpx = QPushButton(self.modeBar)
        self.btn_mode_gpx.setObjectName(u"btn_mode_gpx")
        self.btn_mode_gpx.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_gpx.setCheckable(True)
        self.btn_mode_gpx.setChecked(True)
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

        self.modalFrame = QFrame(self.centralwidget)
        self.modalFrame.setObjectName(u"modalFrame")
        self.modalFrame.setMinimumSize(QSize(440, 0))
        self.modalFrame.setMaximumSize(QSize(440, 16777215))
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.modalFrame.sizePolicy().hasHeightForWidth())
        self.modalFrame.setSizePolicy(sizePolicy)
        self.modalLayout = QVBoxLayout(self.modalFrame)
        self.modalLayout.setSpacing(14)
        self.modalLayout.setObjectName(u"modalLayout")
        self.modalLayout.setContentsMargins(28, 24, 28, 24)
        self.lbl_modal_title = QLabel(self.modalFrame)
        self.lbl_modal_title.setObjectName(u"lbl_modal_title")

        self.modalLayout.addWidget(self.lbl_modal_title, 0, Qt.AlignHCenter)

        self.routeLayout = QVBoxLayout()
        self.routeLayout.setSpacing(5)
        self.routeLayout.setObjectName(u"routeLayout")
        self.lbl_route = QLabel(self.modalFrame)
        self.lbl_route.setObjectName(u"lbl_route")

        self.routeLayout.addWidget(self.lbl_route)

        self.comboRoute = QComboBox(self.modalFrame)
        self.comboRoute.addItem("")
        self.comboRoute.addItem("")
        self.comboRoute.setObjectName(u"comboRoute")

        self.routeLayout.addWidget(self.comboRoute)


        self.modalLayout.addLayout(self.routeLayout)

        self.optionsLayout = QVBoxLayout()
        self.optionsLayout.setSpacing(6)
        self.optionsLayout.setObjectName(u"optionsLayout")
        self.lbl_options = QLabel(self.modalFrame)
        self.lbl_options.setObjectName(u"lbl_options")

        self.optionsLayout.addWidget(self.lbl_options)

        self.chkWaypoints = QCheckBox(self.modalFrame)
        self.chkWaypoints.setObjectName(u"chkWaypoints")

        self.optionsLayout.addWidget(self.chkWaypoints)

        self.chkElevations = QCheckBox(self.modalFrame)
        self.chkElevations.setObjectName(u"chkElevations")

        self.optionsLayout.addWidget(self.chkElevations)


        self.modalLayout.addLayout(self.optionsLayout)

        self.lbl_error_hint = QLabel(self.modalFrame)
        self.lbl_error_hint.setObjectName(u"lbl_error_hint")

        self.modalLayout.addWidget(self.lbl_error_hint)

        self.pathLayout = QVBoxLayout()
        self.pathLayout.setSpacing(5)
        self.pathLayout.setObjectName(u"pathLayout")
        self.lbl_path = QLabel(self.modalFrame)
        self.lbl_path.setObjectName(u"lbl_path")

        self.pathLayout.addWidget(self.lbl_path)

        self.pathInputLayout = QHBoxLayout()
        self.pathInputLayout.setSpacing(8)
        self.pathInputLayout.setObjectName(u"pathInputLayout")
        self.inputPath = QLineEdit(self.modalFrame)
        self.inputPath.setObjectName(u"inputPath")

        self.pathInputLayout.addWidget(self.inputPath)

        self.btn_browse = QPushButton(self.modalFrame)
        self.btn_browse.setObjectName(u"btn_browse")
        self.btn_browse.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.pathInputLayout.addWidget(self.btn_browse)


        self.pathLayout.addLayout(self.pathInputLayout)


        self.modalLayout.addLayout(self.pathLayout)

        self.buttonsLayout = QHBoxLayout()
        self.buttonsLayout.setSpacing(8)
        self.buttonsLayout.setObjectName(u"buttonsLayout")
        self.btn_export = QPushButton(self.modalFrame)
        self.btn_export.setObjectName(u"btn_export")
        self.btn_export.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.buttonsLayout.addWidget(self.btn_export)

        self.btn_cancel = QPushButton(self.modalFrame)
        self.btn_cancel.setObjectName(u"btn_cancel")
        self.btn_cancel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.buttonsLayout.addWidget(self.btn_cancel)

        self.buttonsSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonsLayout.addItem(self.buttonsSpacer)


        self.modalLayout.addLayout(self.buttonsLayout)

        self.successBanner = QFrame(self.modalFrame)
        self.successBanner.setObjectName(u"successBanner")
        self.successBanner.setVisible(False)
        self.successLayout = QHBoxLayout(self.successBanner)
        self.successLayout.setObjectName(u"successLayout")
        self.successLayout.setContentsMargins(12, 8, 12, 8)
        self.lbl_success = QLabel(self.successBanner)
        self.lbl_success.setObjectName(u"lbl_success")

        self.successLayout.addWidget(self.lbl_success)


        self.modalLayout.addWidget(self.successBanner)

        self.errorBanner = QFrame(self.modalFrame)
        self.errorBanner.setObjectName(u"errorBanner")
        self.errorBanner.setVisible(False)
        self.errorLayout = QHBoxLayout(self.errorBanner)
        self.errorLayout.setObjectName(u"errorLayout")
        self.errorLayout.setContentsMargins(12, 8, 12, 8)
        self.lbl_error = QLabel(self.errorBanner)
        self.lbl_error.setObjectName(u"lbl_error")

        self.errorLayout.addWidget(self.lbl_error)


        self.modalLayout.addWidget(self.errorBanner)


        self.centerLayout.addWidget(self.modalFrame)

        self.rightSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.centerLayout.addItem(self.rightSpacer)


        self.verticalLayout.addLayout(self.centerLayout)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer)

        self.tabWidget = QTabWidget(self.centralwidget)
        self.tabWidget.setObjectName(u"tabWidget")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(1)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.tabWidget.sizePolicy().hasHeightForWidth())
        self.tabWidget.setSizePolicy(sizePolicy1)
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
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"ExportGPX_Window", None))
        self.logo.setText("")
        self.name.setText(QCoreApplication.translate("MainWindow", u"\u041b\u0435\u0433\u0435\u043d\u0434\u044b \u041f\u0430\u0440\u043c\u044b", None))
        self.name_chart.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 GPX", None))
        self.status_lb.setText("")
        self.role_lb.setText(QCoreApplication.translate("MainWindow", u"\u041f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044c", None))
        self.logout_btn.setText(QCoreApplication.translate("MainWindow", u"\u0412\u044b\u0439\u0442\u0438", None))
        self.btn_mode_import.setText(QCoreApplication.translate("MainWindow", u"\u0418\u043c\u043f\u043e\u0440\u0442", None))
        self.btn_mode_export.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.btn_mode_gpx.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 GPX", None))
        self.lbl_modal_title.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442 \u0432 GPX", None))
        self.lbl_route.setText(QCoreApplication.translate("MainWindow", u"\u041c\u0430\u0440\u0448\u0440\u0443\u0442", None))
        self.comboRoute.setItemText(0, QCoreApplication.translate("MainWindow", u"\u041b\u0435\u0441\u043d\u0430\u044f \u0442\u0440\u043e\u043f\u0430", None))
        self.comboRoute.setItemText(1, QCoreApplication.translate("MainWindow", u"\u0412\u043e\u0434\u043d\u044b\u0439 \u043f\u0443\u0442\u044c", None))

        self.lbl_options.setText(QCoreApplication.translate("MainWindow", u"\u041e\u043f\u0446\u0438\u0438", None))
        self.chkWaypoints.setText(QCoreApplication.translate("MainWindow", u"\u041f\u0443\u0442\u0435\u0432\u044b\u0435 \u0442\u043e\u0447\u043a\u0438", None))
        self.chkElevations.setText(QCoreApplication.translate("MainWindow", u"\u0412\u044b\u0441\u043e\u0442\u044b", None))
        self.lbl_error_hint.setText(QCoreApplication.translate("MainWindow", u"\u0411\u0435\u0437 \u0442\u043e\u0447\u0435\u043a \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u0430 \u044d\u043a\u0441\u043f\u043e\u0440\u0442 \u043d\u0435\u0432\u043e\u0437\u043c\u043e\u0436\u0435\u043d", None))
        self.lbl_path.setText(QCoreApplication.translate("MainWindow", u"\u041f\u0443\u0442\u044c \u043a \u0444\u0430\u0439\u043b\u0443", None))
        self.inputPath.setPlaceholderText(QCoreApplication.translate("MainWindow", u"\u0423\u043a\u0430\u0436\u0438\u0442\u0435 \u043f\u0443\u0442\u044c \u0441\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0438\u044f...", None))
        self.btn_browse.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0431\u0437\u043e\u0440...", None))
        self.btn_export.setText(QCoreApplication.translate("MainWindow", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
        self.btn_cancel.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0442\u043c\u0435\u043d\u0430", None))
        self.lbl_success.setText(QCoreApplication.translate("MainWindow", u"\u0424\u0430\u0439\u043b \u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d", None))
        self.lbl_error.setText(QCoreApplication.translate("MainWindow", u"\u041d\u0435\u0442 \u0434\u043e\u0441\u0442\u0443\u043f\u0430 \u0438\u043b\u0438 \u043c\u0435\u0441\u0442\u0430 \u043d\u0430 \u0434\u0438\u0441\u043a\u0435. \u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0434\u0440\u0443\u0433\u0443\u044e \u043f\u0430\u043f\u043a\u0443.", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_8), QCoreApplication.translate("MainWindow", u"\u041a\u0430\u0442\u0430\u043b\u043e\u0433 \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u043e\u0432", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_9), QCoreApplication.translate("MainWindow", u"\u0422\u0443\u0440\u044b", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_10), QCoreApplication.translate("MainWindow", u"\u0418\u043c\u043f\u043e\u0440\u0442 \u0438 \u044d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_11), QCoreApplication.translate("MainWindow", u"\u0421\u0438\u043d\u0445\u0440\u043e\u043d\u0438\u0437\u0430\u0446\u0438\u044f", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_12), QCoreApplication.translate("MainWindow", u"\u041f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u0438", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_13), QCoreApplication.translate("MainWindow", u"\u0416\u0443\u0440\u043d\u0430\u043b \u0430\u0443\u0434\u0438\u0442\u0430", None))
        self.tabWidget.setTabText(self.tabWidget.indexOf(self.tab_14), QCoreApplication.translate("MainWindow", u"\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 API \u0438 \u043a\u0435\u0448", None))
    # retranslateUi

