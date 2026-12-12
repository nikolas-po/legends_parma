# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'report_window.ui'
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
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)

class Ui_ReportWindow(object):
    def setupUi(self, ReportWindow):
        if not ReportWindow.objectName():
            ReportWindow.setObjectName(u"ReportWindow")
        ReportWindow.resize(500, 400)
        self.centralwidget = QWidget(ReportWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.verticalLayout = QVBoxLayout(self.centralwidget)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.lbl_title = QLabel(self.centralwidget)
        self.lbl_title.setObjectName(u"lbl_title")
        self.lbl_title.setAlignment(Qt.AlignCenter)

        self.verticalLayout.addWidget(self.lbl_title)

        self.verticalSpacer_1 = QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer_1)

        self.lbl_report_type = QLabel(self.centralwidget)
        self.lbl_report_type.setObjectName(u"lbl_report_type")

        self.verticalLayout.addWidget(self.lbl_report_type)

        self.cmb_report_type = QComboBox(self.centralwidget)
        self.cmb_report_type.addItem("")
        self.cmb_report_type.addItem("")
        self.cmb_report_type.addItem("")
        self.cmb_report_type.setObjectName(u"cmb_report_type")

        self.verticalLayout.addWidget(self.cmb_report_type)

        self.verticalSpacer_2 = QSpacerItem(20, 15, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer_2)

        self.lbl_format = QLabel(self.centralwidget)
        self.lbl_format.setObjectName(u"lbl_format")

        self.verticalLayout.addWidget(self.lbl_format)

        self.cmb_format = QComboBox(self.centralwidget)
        self.cmb_format.addItem("")
        self.cmb_format.addItem("")
        self.cmb_format.setObjectName(u"cmb_format")

        self.verticalLayout.addWidget(self.cmb_format)

        self.verticalSpacer_3 = QSpacerItem(20, 30, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer_3)

        self.horizontalLayout = QHBoxLayout()
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.btn_generate = QPushButton(self.centralwidget)
        self.btn_generate.setObjectName(u"btn_generate")

        self.horizontalLayout.addWidget(self.btn_generate)

        self.btn_cancel = QPushButton(self.centralwidget)
        self.btn_cancel.setObjectName(u"btn_cancel")

        self.horizontalLayout.addWidget(self.btn_cancel)


        self.verticalLayout.addLayout(self.horizontalLayout)

        ReportWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(ReportWindow)

        QMetaObject.connectSlotsByName(ReportWindow)
    # setupUi

    def retranslateUi(self, ReportWindow):
        ReportWindow.setWindowTitle(QCoreApplication.translate("ReportWindow", u"\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u043e\u0442\u0447\u0451\u0442\u043e\u0432", None))
        self.lbl_title.setText(QCoreApplication.translate("ReportWindow", u"\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u043e\u0442\u0447\u0451\u0442\u043e\u0432", None))
        self.lbl_title.setStyleSheet(QCoreApplication.translate("ReportWindow", u"font-size: 18px; font-weight: bold; color: #2ecc71;", None))
        self.lbl_report_type.setText(QCoreApplication.translate("ReportWindow", u"\u0422\u0438\u043f \u043e\u0442\u0447\u0451\u0442\u0430:", None))
        self.cmb_report_type.setItemText(0, QCoreApplication.translate("ReportWindow", u"\u0421\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439 \u043e\u0442\u0447\u0451\u0442", None))
        self.cmb_report_type.setItemText(1, QCoreApplication.translate("ReportWindow", u"\u0414\u0435\u0442\u0430\u043b\u044c\u043d\u044b\u0439 \u043e\u0442\u0447\u0451\u0442 \u043f\u043e \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u0430\u043c", None))
        self.cmb_report_type.setItemText(2, QCoreApplication.translate("ReportWindow", u"\u0414\u0435\u0442\u0430\u043b\u044c\u043d\u044b\u0439 \u043e\u0442\u0447\u0451\u0442 \u043f\u043e \u0442\u0443\u0440\u0430\u043c", None))

        self.lbl_format.setText(QCoreApplication.translate("ReportWindow", u"\u0424\u043e\u0440\u043c\u0430\u0442:", None))
        self.cmb_format.setItemText(0, QCoreApplication.translate("ReportWindow", u"PDF", None))
        self.cmb_format.setItemText(1, QCoreApplication.translate("ReportWindow", u"Excel", None))

        self.btn_generate.setText(QCoreApplication.translate("ReportWindow", u"\u0421\u0433\u0435\u043d\u0435\u0440\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
        self.btn_generate.setStyleSheet(QCoreApplication.translate("ReportWindow", u"QPushButton { background-color: #2ecc71; color: white; padding: 10px 20px; font-weight: bold; font-size: 14px; border: none; border-radius: 5px; } QPushButton:hover { background-color: #27ae60; } QPushButton:pressed { background-color: #229954; } QPushButton:disabled { background-color: #95a5a6; }", None))
        self.btn_cancel.setText(QCoreApplication.translate("ReportWindow", u"\u041e\u0442\u043c\u0435\u043d\u0430", None))
        self.btn_cancel.setStyleSheet(QCoreApplication.translate("ReportWindow", u"QPushButton { background-color: #95a5a6; color: white; padding: 10px 20px; font-size: 14px; border: none; border-radius: 5px; } QPushButton:hover { background-color: #7f8c8d; }", None))
    # retranslateUi

