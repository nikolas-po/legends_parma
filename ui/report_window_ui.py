# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'report_window.ui'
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
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)

class Ui_ReportWindow(object):
    def setupUi(self, ReportWindow):
        if not ReportWindow.objectName():
            ReportWindow.setObjectName(u"ReportWindow")
        ReportWindow.resize(500, 400)
        ReportWindow.setWindowTitle(QCoreApplication.translate("ReportWindow", u"Генерация отчётов", None))
        
        self.centralwidget = QWidget(ReportWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        
        self.verticalLayout = QVBoxLayout(self.centralwidget)
        self.verticalLayout.setObjectName(u"verticalLayout")
        
        # Заголовок
        self.lbl_title = QLabel(self.centralwidget)
        self.lbl_title.setObjectName(u"lbl_title")
        self.lbl_title.setText(QCoreApplication.translate("ReportWindow", u"Генерация отчётов", None))
        self.lbl_title.setAlignment(Qt.AlignCenter)
        self.lbl_title.setStyleSheet(u"font-size: 18px; font-weight: bold; color: #2ecc71;")
        self.verticalLayout.addWidget(self.lbl_title)
        
        # Spacer 1
        self.verticalSpacer_1 = QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Expanding)
        self.verticalLayout.addItem(self.verticalSpacer_1)
        
        # Тип отчёта
        self.lbl_report_type = QLabel(self.centralwidget)
        self.lbl_report_type.setObjectName(u"lbl_report_type")
        self.lbl_report_type.setText(QCoreApplication.translate("ReportWindow", u"Тип отчёта:", None))
        self.verticalLayout.addWidget(self.lbl_report_type)
        
        self.cmb_report_type = QComboBox(self.centralwidget)
        self.cmb_report_type.setObjectName(u"cmb_report_type")
        self.cmb_report_type.addItem(QCoreApplication.translate("ReportWindow", u"Статистический отчёт", None))
        self.cmb_report_type.addItem(QCoreApplication.translate("ReportWindow", u"Детальный отчёт по маршрутам", None))
        self.cmb_report_type.addItem(QCoreApplication.translate("ReportWindow", u"Детальный отчёт по турам", None))
        self.cmb_report_type.setStyleSheet(u"QComboBox { padding: 10px 12px; font-size: 10.5pt; border-radius: 4px; border: 1px solid #D4CBBE; background-color: #FFFFFF; color: #2C2A26; } QComboBox:hover { border: 1px solid #B8AE9E; } QComboBox:focus { border: 1px solid #4A6741; }")
        self.verticalLayout.addWidget(self.cmb_report_type)
        
        # Spacer 2
        self.verticalSpacer_2 = QSpacerItem(20, 15, QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.verticalLayout.addItem(self.verticalSpacer_2)
        
        # Формат
        self.lbl_format = QLabel(self.centralwidget)
        self.lbl_format.setObjectName(u"lbl_format")
        self.lbl_format.setText(QCoreApplication.translate("ReportWindow", u"Формат:", None))
        self.verticalLayout.addWidget(self.lbl_format)
        
        self.cmb_format = QComboBox(self.centralwidget)
        self.cmb_format.setObjectName(u"cmb_format")
        self.cmb_format.addItem(QCoreApplication.translate("ReportWindow", u"PDF", None))
        self.cmb_format.addItem(QCoreApplication.translate("ReportWindow", u"Excel", None))
        self.cmb_format.setStyleSheet(u"QComboBox { padding: 10px 12px; font-size: 10.5pt; border-radius: 4px; border: 1px solid #D4CBBE; background-color: #FFFFFF; color: #2C2A26; } QComboBox:hover { border: 1px solid #B8AE9E; } QComboBox:focus { border: 1px solid #4A6741; }")
        self.verticalLayout.addWidget(self.cmb_format)
        
        # Spacer 3
        self.verticalSpacer_3 = QSpacerItem(20, 30, QSizePolicy.Minimum, QSizePolicy.Expanding)
        self.verticalLayout.addItem(self.verticalSpacer_3)
        
        # Кнопки
        self.horizontalLayout = QHBoxLayout()
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        
        self.btn_generate = QPushButton(self.centralwidget)
        self.btn_generate.setObjectName(u"btn_generate")
        self.btn_generate.setText(QCoreApplication.translate("ReportWindow", u"Сгенерировать", None))
        self.btn_generate.setStyleSheet(u"QPushButton { background-color: #2ecc71; color: white; padding: 10px 20px; font-weight: bold; font-size: 14px; border: none; border-radius: 5px; } QPushButton:hover { background-color: #27ae60; } QPushButton:pressed { background-color: #229954; } QPushButton:disabled { background-color: #95a5a6; }")
        self.horizontalLayout.addWidget(self.btn_generate)
        
        self.btn_cancel = QPushButton(self.centralwidget)
        self.btn_cancel.setObjectName(u"btn_cancel")
        self.btn_cancel.setText(QCoreApplication.translate("ReportWindow", u"Отмена", None))
        self.btn_cancel.setStyleSheet(u"QPushButton { background-color: #95a5a6; color: white; padding: 10px 20px; font-size: 14px; border: none; border-radius: 5px; } QPushButton:hover { background-color: #7f8c8d; }")
        self.horizontalLayout.addWidget(self.btn_cancel)
        
        self.verticalLayout.addLayout(self.horizontalLayout)
        
        ReportWindow.setCentralWidget(self.centralwidget)
        
        QMetaObject.connectSlotsByName(ReportWindow)
