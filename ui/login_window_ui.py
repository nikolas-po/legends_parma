# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'login_window.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QRadioButton, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)
import login_res_rc
import login_res_rc

class Ui_LoginWindow(object):
    def setupUi(self, LoginWindow):
        if not LoginWindow.objectName():
            LoginWindow.setObjectName(u"LoginWindow")
        LoginWindow.resize(819, 561)
        LoginWindow.setStyleSheet(u"QMainWindow {\n"
"    background-color: #F5F0E8;\n"
"    color: #2C2A26;\n"
"}\n"
"/* \u042f\u0432\u043d\u044b\u0435 \u0446\u0432\u0435\u0442\u0430 \u0442\u0435\u043a\u0441\u0442\u0430: \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u043d\u0435 \u0437\u0430\u0432\u0438\u0441\u0438\u0442 \u043e\u0442 \u0442\u0451\u043c\u043d\u043e\u0439 \u0442\u0435\u043c\u044b \u0441\u0438\u0441\u0442\u0435\u043c\u044b */\n"
"QLabel, QCheckBox, QRadioButton { color: #2C2A26; }\n"
"QLineEdit, QTextEdit, QTextBrowser, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox, QListWidget, QTableWidget { color: #2C2A26; }\n"
"QComboBox QAbstractItemView, QListView, QCalendarWidget QAbstractItemView { background-color: #FFFFFF; color: #2C2A26; selection-background-color: #E8EDE4; selection-color: #2C2A26; }\n"
"QTextBrowser { background: transparent; border: none; }\n"
"QToolTip { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; }\n"
"/* \u0421\u043e\u0441\u0442\u043e\u044f\u043d\u0438\u044f"
                        ", \u043a\u043e\u0442\u043e\u0440\u044b\u0435 \u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0430\u0435\u0442 \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u0447\u0435\u0440\u0435\u0437 \u0441\u0432\u043e\u0439\u0441\u0442\u0432\u0430 \u0432\u0438\u0434\u0436\u0435\u0442\u043e\u0432 */\n"
"QLineEdit[error=\"true\"], QTextEdit[error=\"true\"], QPlainTextEdit[error=\"true\"], QComboBox[error=\"true\"], QSpinBox[error=\"true\"], QDoubleSpinBox[error=\"true\"], QDateEdit[error=\"true\"], QListWidget[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"#status_lb[online=\"true\"] { background-color: #4A6741; border-radius: 3px; }\n"
"#status_lb[online=\"false\"] { background-color: #B5483A; border-radius: 3px; }\n"
"\n"
"#lbl_error { background: transparent; color: #B54A3A; font-size: 9pt; }\n"
"/* \u041f\u043e\u043b\u043e\u0441\u044b \u043f\u0440\u043e\u043a\u0440\u0443\u0442\u043a\u0438 */\n"
"QScrollBar:vertical { background: #F5F0E8; width: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle"
                        ":vertical { background: #D4CBBE; min-height: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }\n"
"QScrollBar:horizontal { background: #F5F0E8; height: 12px; margin: 0; border: none; }\n"
"QScrollBar::handle:horizontal { background: #D4CBBE; min-width: 28px; border-radius: 5px; margin: 2px; }\n"
"QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: none; background: transparent; }\n"
"QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] { background-color: #1F1D1A; color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QLabel, QMainWindow[theme=\"dark\"] QCheckBox, QMainWindow[theme=\"dark\"] QRadioButton { color: #ECE7DE; }\n"
"QMai"
                        "nWindow[theme=\"dark\"] QLineEdit, QMainWindow[theme=\"dark\"] QTextEdit, QMainWindow[theme=\"dark\"] QTextBrowser, QMainWindow[theme=\"dark\"] QPlainTextEdit, QMainWindow[theme=\"dark\"] QSpinBox, QMainWindow[theme=\"dark\"] QDoubleSpinBox, QMainWindow[theme=\"dark\"] QDateEdit, QMainWindow[theme=\"dark\"] QComboBox, QMainWindow[theme=\"dark\"] QListWidget, QMainWindow[theme=\"dark\"] QTableWidget { color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QComboBox QAbstractItemView, QMainWindow[theme=\"dark\"] QListView, QMainWindow[theme=\"dark\"] QCalendarWidget QAbstractItemView { background-color: #2B2926; color: #ECE7DE; selection-background-color: #34402F; selection-color: #ECE7DE; }\n"
"QMainWindow[theme=\"dark\"] QToolTip { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QPlainTextEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QComboBox[erro"
                        "r=\"true\"], QMainWindow[theme=\"dark\"] QSpinBox[error=\"true\"], QMainWindow[theme=\"dark\"] QDoubleSpinBox[error=\"true\"], QMainWindow[theme=\"dark\"] QDateEdit[error=\"true\"], QMainWindow[theme=\"dark\"] QListWidget[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] #status_lb[online=\"true\"] { background-color: #55794A; }\n"
"QMainWindow[theme=\"dark\"] #status_lb[online=\"false\"] { background-color: #C55A4A; }\n"
"QMainWindow[theme=\"dark\"] #lbl_error { color: #E58476; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar:vertical { background: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar::handle:vertical { background: #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar:horizontal { background: #1F1D1A; }\n"
"QMainWindow[theme=\"dark\"] QScrollBar::handle:horizontal { background: #4A453E; }\n"
"QComboBox#languageCombo { min-height: 35px; background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; border-radius: 4px; padding: 0 10px; }\n"
"QComboBox#languageCom"
                        "bo:hover { border: 1px solid #B8AE9E; }\n"
"QComboBox#languageCombo:focus { border: 1px solid #4A6741; }\n"
"QComboBox#languageCombo::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 28px; border: none; background: transparent; }\n"
"QMainWindow[theme=\"dark\"] QComboBox#languageCombo { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QComboBox#languageCombo:hover { border: 1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QComboBox#languageCombo:focus { border: 1px solid #6E9462; }\n"
"")
        self.centralwidget = QWidget(LoginWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.mainGlobalLayout = QHBoxLayout(self.centralwidget)
        self.mainGlobalLayout.setSpacing(0)
        self.mainGlobalLayout.setObjectName(u"mainGlobalLayout")
        self.mainGlobalLayout.setContentsMargins(0, 0, 0, 0)
        self.leftPanel = QFrame(self.centralwidget)
        self.leftPanel.setObjectName(u"leftPanel")
        self.leftPanel.setStyleSheet(u"#leftPanel { background-color: #FFFFFF; border: 1px solid #D4CBBE; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] #leftPanel { background-color: #2B2926; border: 1px solid #4A453E; }\n"
"")
        self.leftPanel.setFrameShape(QFrame.Shape.NoFrame)
        self.leftLayout = QVBoxLayout(self.leftPanel)
        self.leftLayout.setSpacing(16)
        self.leftLayout.setObjectName(u"leftLayout")
        self.leftLayout.setContentsMargins(50, 70, 50, 50)
        self.loginsystem = QLabel(self.leftPanel)
        self.loginsystem.setObjectName(u"loginsystem")
        self.loginsystem.setStyleSheet(u"QLabel#loginsystem { background: transparent; font-size:15pt; font-weight:600; color:#2C2A26; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#loginsystem { color: #ECE7DE; }\n"
"")
        self.loginsystem.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.leftLayout.addWidget(self.loginsystem)

        self.topFormSpacer = QSpacerItem(20, 30, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.leftLayout.addItem(self.topFormSpacer)

        self.inputs = QVBoxLayout()
        self.inputs.setSpacing(16)
        self.inputs.setObjectName(u"inputs")
        self.login = QVBoxLayout()
        self.login.setSpacing(5)
        self.login.setObjectName(u"login")
        self.login_lb = QLabel(self.leftPanel)
        self.login_lb.setObjectName(u"login_lb")
        self.login_lb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.login_lb.setStyleSheet(u"QLabel#login_lb { background: transparent; font-size:9pt; color:#6B6560; margin-bottom:5px; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#login_lb { color: #A8A096; }\n"
"")

        self.login.addWidget(self.login_lb)

        self.login_in = QLineEdit(self.leftPanel)
        self.login_in.setObjectName(u"login_in")
        self.login_in.setMinimumSize(QSize(0, 35))
        self.login_in.setStyleSheet(u"QLineEdit { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; border-radius: 4px; padding: 0 10px; width:332px; height:auto; }\n"
"QLineEdit:hover { border: 1px solid #B8AE9E; }\n"
"QLineEdit:focus { border: 1px solid #4A6741; }\n"
"QLineEdit[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"QLineEdit:disabled { border: 1px dashed #D4CBBE; color: #A39E94; background-color: #F5F0E8; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLineEdit { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:hover { border: 1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:focus { border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:disabled { border: 1px dashed #4A453E; color: #8C857B; background-color: #1F1D1A; }\n"
"")

        self.login.addWidget(self.login_in)


        self.inputs.addLayout(self.login)

        self.passw = QVBoxLayout()
        self.passw.setSpacing(5)
        self.passw.setObjectName(u"passw")
        self.pasw_lb = QLabel(self.leftPanel)
        self.pasw_lb.setObjectName(u"pasw_lb")
        self.pasw_lb.setStyleSheet(u"QLabel#pasw_lb { background: transparent; font-size:9pt; color:#6B6560; margin-bottom:5px; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#pasw_lb { color: #A8A096; }\n"
"")

        self.passw.addWidget(self.pasw_lb)

        self.passw_in = QLineEdit(self.leftPanel)
        self.passw_in.setObjectName(u"passw_in")
        self.passw_in.setMinimumSize(QSize(0, 35))
        self.passw_in.setStyleSheet(u"QLineEdit { background-color: #FFFFFF; color: #2C2A26; border: 1px solid #D4CBBE; border-radius: 4px; padding: 0 10px; width:332px; height:auto; }\n"
"QLineEdit:hover { border: 1px solid #B8AE9E; }\n"
"QLineEdit:focus { border: 1px solid #4A6741; }\n"
"QLineEdit[error=\"true\"] { border: 1px solid #B54A3A; }\n"
"QLineEdit:disabled { border: 1px dashed #D4CBBE; color: #A39E94; background-color: #F5F0E8; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLineEdit { background-color: #2B2926; color: #ECE7DE; border: 1px solid #4A453E; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:hover { border: 1px solid #5A5348; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:focus { border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit[error=\"true\"] { border: 1px solid #D9695A; }\n"
"QMainWindow[theme=\"dark\"] QLineEdit:disabled { border: 1px dashed #4A453E; color: #8C857B; background-color: #1F1D1A; }\n"
"")
        self.passw_in.setEchoMode(QLineEdit.EchoMode.Password)

        self.passw.addWidget(self.passw_in)


        self.inputs.addLayout(self.passw)


        self.leftLayout.addLayout(self.inputs)

        self.lbl_error = QLabel(self.leftPanel)
        self.lbl_error.setObjectName(u"lbl_error")
        self.lbl_error.setVisible(False)
        self.lbl_error.setWordWrap(True)

        self.leftLayout.addWidget(self.lbl_error)

        self.checkBox_remember = QCheckBox(self.leftPanel)
        self.checkBox_remember.setObjectName(u"checkBox_remember")
        self.checkBox_remember.setStyleSheet(u"QCheckBox { background: transparent; font-size: 9.75pt; color: #6B6560; }\n"
"QCheckBox::indicator { width: 15px; height: 15px; border: 1px solid #D4CBBE; background-color: #FFFFFF; }\n"
"QCheckBox::indicator:hover { border: 1px solid #3D5636; }\n"
"QCheckBox::indicator:checked { background-color: #4A6741; border: 1px solid #4A6741; }\n"
"QCheckBox::indicator:pressed { background-color: #334A2E; }\n"
"QCheckBox::indicator:disabled { background-color: #E5DFD4; border: 1px solid #E5DFD4; }\n"
"QCheckBox:disabled { color: #A39E94; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QCheckBox { color: #A8A096; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator { border: 1px solid #4A453E; background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:hover { border: 1px solid #7BA56E; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:checked { background-color: #55794A; border: 1px solid #6E9462; }\n"
"QMainWindow[theme=\"dar"
                        "k\"] QCheckBox::indicator:pressed { background-color: #3C5733; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox::indicator:disabled { background-color: #3A3731; border: 1px solid #3A3731; }\n"
"QMainWindow[theme=\"dark\"] QCheckBox:disabled { color: #8C857B; }\n"
"")

        self.leftLayout.addWidget(self.checkBox_remember)

        self.login_btn = QPushButton(self.leftPanel)
        self.login_btn.setObjectName(u"login_btn")
        self.login_btn.setMinimumSize(QSize(0, 32))
        self.login_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.login_btn.setStyleSheet(u"QPushButton { background-color: #4A6741; color: #FFFFFF; font-size: 10.5pt; font-weight: 600; border-radius: 4px; border: none; width:332px; height:auto; }\n"
"QPushButton:hover { background-color: #3D5636; }\n"
"QPushButton:pressed { background-color: #334A2E; }\n"
"QPushButton:disabled { background-color: #A8B5A0; color: #FFFFFF; }\n"
"QPushButton:focus { border: 1px dashed #4A6741; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QPushButton { background-color: #55794A; color: #FFFFFF; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:hover { background-color: #4A6A3F; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:pressed { background-color: #3C5733; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:disabled { background-color: #3B4637; color: #FFFFFF; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:focus { border: 1px dashed #6E9462; }\n"
"")

        self.leftLayout.addWidget(self.login_btn)

        self.link_btns = QVBoxLayout()
        self.link_btns.setObjectName(u"link_btns")
        self.guest_btn = QPushButton(self.leftPanel)
        self.guest_btn.setObjectName(u"guest_btn")
        self.guest_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.guest_btn.setStyleSheet(u"QPushButton { background: transparent; border: none; color: #3D6B4F; text-align: center; font-size: 9.75pt; }\n"
"QPushButton:hover { color: #2F543D; text-decoration: underline; }\n"
"QPushButton:pressed { color: #254432; }\n"
"QPushButton:focus { border: 1px dashed #4A6741; }\n"
"QPushButton:disabled { color: #A39E94; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QPushButton { color: #3D6B4F; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:hover { color: #2F543D; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:pressed { color: #254432; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:disabled { color: #8C857B; }\n"
"")

        self.link_btns.addWidget(self.guest_btn)

        self.reg_btn = QPushButton(self.leftPanel)
        self.reg_btn.setObjectName(u"reg_btn")
        self.reg_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.reg_btn.setStyleSheet(u"QPushButton { background: transparent; border: none; color: #3D6B4F; text-align: center; font-size: 9.75pt; }\n"
"QPushButton:hover { color: #2F543D; text-decoration: underline; }\n"
"QPushButton:pressed { color: #254432; }\n"
"QPushButton:focus { border: 1px dashed #4A6741; }\n"
"QPushButton:disabled { color: #A39E94; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QPushButton { color: #3D6B4F; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:hover { color: #2F543D; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:pressed { color: #254432; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:focus { border: 1px dashed #6E9462; }\n"
"QMainWindow[theme=\"dark\"] QPushButton:disabled { color: #8C857B; }\n"
"")

        self.link_btns.addWidget(self.reg_btn)


        self.leftLayout.addLayout(self.link_btns)

        self.languageLayout = QHBoxLayout()
        self.languageLayout.setObjectName(u"languageLayout")
        self.languageLabel = QLabel(self.leftPanel)
        self.languageLabel.setObjectName(u"languageLabel")

        self.languageLayout.addWidget(self.languageLabel)

        self.languageSwitch = QFrame(self.leftPanel)
        self.languageSwitch.setObjectName(u"languageSwitch")
        self.languageSwitchLayout = QHBoxLayout(self.languageSwitch)
        self.languageSwitchLayout.setSpacing(12)
        self.languageSwitchLayout.setObjectName(u"languageSwitchLayout")
        self.languageSwitchLayout.setContentsMargins(0, 0, 0, 0)
        self.languageRu = QRadioButton(self.languageSwitch)
        self.languageRu.setObjectName(u"languageRu")

        self.languageSwitchLayout.addWidget(self.languageRu)

        self.languageEn = QRadioButton(self.languageSwitch)
        self.languageEn.setObjectName(u"languageEn")

        self.languageSwitchLayout.addWidget(self.languageEn)


        self.languageLayout.addWidget(self.languageSwitch)

        self.languageSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.languageLayout.addItem(self.languageSpacer)


        self.leftLayout.addLayout(self.languageLayout)

        self.leftBottomSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.leftLayout.addItem(self.leftBottomSpacer)


        self.mainGlobalLayout.addWidget(self.leftPanel)

        self.dividerLine = QFrame(self.centralwidget)
        self.dividerLine.setObjectName(u"dividerLine")
        self.dividerLine.setMinimumSize(QSize(1, 0))
        self.dividerLine.setMaximumSize(QSize(1, 16777215))
        self.dividerLine.setStyleSheet(u"#dividerLine { background-color: #D4CBBE; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] #dividerLine { background-color: #4A453E; }\n"
"")
        self.dividerLine.setFrameShape(QFrame.Shape.NoFrame)

        self.mainGlobalLayout.addWidget(self.dividerLine)

        self.rightPanel = QFrame(self.centralwidget)
        self.rightPanel.setObjectName(u"rightPanel")
        self.rightPanel.setStyleSheet(u"#rightPanel { background-color: #EDE6D9; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] #rightPanel { background-color: #34312C; }\n"
"")
        self.rightPanel.setFrameShape(QFrame.Shape.NoFrame)
        self.rightLayout = QVBoxLayout(self.rightPanel)
        self.rightLayout.setSpacing(0)
        self.rightLayout.setObjectName(u"rightLayout")
        self.rightLayout.setContentsMargins(20, 20, 20, 20)
        self.rightTopSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.rightLayout.addItem(self.rightTopSpacer)

        self.gridLayout = QGridLayout()
        self.gridLayout.setObjectName(u"gridLayout")
        self.logo = QLabel(self.rightPanel)
        self.logo.setObjectName(u"logo")
        self.logo.setMinimumSize(QSize(64, 64))
        self.logo.setMaximumSize(QSize(64, 64))
        self.logo.setStyleSheet(u"QLabel { background-color: #FFFFFF; border-radius: 4px; } QLabel:hover { border: 2px solid #B8934A; } QLabel:pressed { border: 2px solid #A6823F; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel { background-color: #2B2926; }\n"
"QMainWindow[theme=\"dark\"] QLabel:hover { border: 2px solid #B8934A; }\n"
"QMainWindow[theme=\"dark\"] QLabel:pressed { border: 2px solid #A6823F; }\n"
"")
        self.logo.setPixmap(QPixmap(u":/login/icons/logo.png"))
        self.logo.setScaledContents(True)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout.addWidget(self.logo, 0, 0, 1, 1, Qt.AlignmentFlag.AlignHCenter)

        self.name = QLabel(self.rightPanel)
        self.name.setObjectName(u"name")
        self.name.setStyleSheet(u"QLabel#name { background: transparent; font-size:19.5pt; font-weight:600; color:#C4A35A }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#name { color: #C4A35A; }\n"
"")
        self.name.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout.addWidget(self.name, 2, 0, 1, 1)

        self.description = QLabel(self.rightPanel)
        self.description.setObjectName(u"description")
        self.description.setStyleSheet(u"QLabel#description { background: transparent; color:#6B6560; font-size:10.5pt; }\n"
"/* \u0422\u0451\u043c\u043d\u0430\u044f \u0442\u0435\u043c\u0430 Windows */\n"
"QMainWindow[theme=\"dark\"] QLabel#description { color: #A8A096; }\n"
"")
        self.description.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout.addWidget(self.description, 3, 0, 1, 1)


        self.rightLayout.addLayout(self.gridLayout)

        self.rightBottomSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.rightLayout.addItem(self.rightBottomSpacer)


        self.mainGlobalLayout.addWidget(self.rightPanel)

        self.mainGlobalLayout.setStretch(0, 1)
        self.mainGlobalLayout.setStretch(2, 1)
        LoginWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(LoginWindow)

        QMetaObject.connectSlotsByName(LoginWindow)
    # setupUi

    def retranslateUi(self, LoginWindow):
        LoginWindow.setWindowTitle(QCoreApplication.translate("LoginWindow", u"LoginWindow", None))
        self.loginsystem.setText(QCoreApplication.translate("LoginWindow", u"\u0412\u0445\u043e\u0434 \u0432 \u0441\u0438\u0441\u0442\u0435\u043c\u0443", None))
        self.login_lb.setText(QCoreApplication.translate("LoginWindow", u"\u041b\u043e\u0433\u0438\u043d", None))
        self.pasw_lb.setText(QCoreApplication.translate("LoginWindow", u"\u041f\u0430\u0440\u043e\u043b\u044c", None))
        self.checkBox_remember.setText(QCoreApplication.translate("LoginWindow", u"\u0417\u0430\u043f\u043e\u043c\u043d\u0438\u0442\u044c \u0432\u0445\u043e\u0434", None))
        self.login_btn.setText(QCoreApplication.translate("LoginWindow", u"\u0412\u043e\u0439\u0442\u0438", None))
        self.guest_btn.setText(QCoreApplication.translate("LoginWindow", u"\u041f\u0440\u043e\u0434\u043e\u043b\u0436\u0438\u0442\u044c \u043a\u0430\u043a \u0433\u043e\u0441\u0442\u044c", None))
        self.reg_btn.setText(QCoreApplication.translate("LoginWindow", u"\u041d\u0435\u0442 \u0430\u043a\u043a\u0430\u0443\u043d\u0442\u0430? \u0417\u0430\u0440\u0435\u0433\u0438\u0441\u0442\u0440\u0438\u0440\u043e\u0432\u0430\u0442\u044c\u0441\u044f", None))
        self.languageLabel.setText(QCoreApplication.translate("LoginWindow", u"\u042f\u0437\u044b\u043a / Language", None))
        self.languageRu.setText(QCoreApplication.translate("LoginWindow", u"RU", None))
        self.languageEn.setText(QCoreApplication.translate("LoginWindow", u"EN", None))
        self.logo.setText("")
        self.name.setText(QCoreApplication.translate("LoginWindow", u"\u041b\u0435\u0433\u0435\u043d\u0434\u044b \u041f\u0430\u0440\u043c\u044b", None))
        self.description.setText(QCoreApplication.translate("LoginWindow", u"\u0423\u0447\u0451\u0442 \u0438 \u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0430\u043d\u0438\u0435 \u0442\u0443\u0440\u0438\u0441\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0445 \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u043e\u0432\n"
"\u0420\u0435\u0441\u043f\u0443\u0431\u043b\u0438\u043a\u0438 \u041a\u043e\u043c\u0438", None))
    # retranslateUi

