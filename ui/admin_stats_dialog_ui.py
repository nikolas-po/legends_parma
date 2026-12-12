# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'admin_stats_dialog.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCharts import QChartView
from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QDialog, QLabel, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget)

class Ui_AdminStatsDialog(object):
    def setupUi(self, AdminStatsDialog):
        if not AdminStatsDialog.objectName():
            AdminStatsDialog.setObjectName(u"AdminStatsDialog")
        AdminStatsDialog.resize(900, 650)
        self.dialogLayout = QVBoxLayout(AdminStatsDialog)
        self.dialogLayout.setObjectName(u"dialogLayout")
        self.chartView = QChartView(AdminStatsDialog)
        self.chartView.setObjectName(u"chartView")
        self.chartView.setMinimumSize(QSize(640, 280))

        self.dialogLayout.addWidget(self.chartView)

        self.pieChartView = QChartView(AdminStatsDialog)
        self.pieChartView.setObjectName(u"pieChartView")
        self.pieChartView.setMinimumSize(QSize(640, 260))

        self.dialogLayout.addWidget(self.pieChartView)

        self.updatedAt = QLabel(AdminStatsDialog)
        self.updatedAt.setObjectName(u"updatedAt")

        self.dialogLayout.addWidget(self.updatedAt)

        self.btn_refresh = QPushButton(AdminStatsDialog)
        self.btn_refresh.setObjectName(u"btn_refresh")

        self.dialogLayout.addWidget(self.btn_refresh)


        self.retranslateUi(AdminStatsDialog)

        QMetaObject.connectSlotsByName(AdminStatsDialog)
    # setupUi

    def retranslateUi(self, AdminStatsDialog):
        AdminStatsDialog.setWindowTitle(QCoreApplication.translate("AdminStatsDialog", u"\u0421\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u043a\u0430 \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u044f", None))
        self.updatedAt.setText(QCoreApplication.translate("AdminStatsDialog", u"\u041e\u0431\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u0435 \u0434\u0430\u043d\u043d\u044b\u0445\u2026", None))
        self.btn_refresh.setText(QCoreApplication.translate("AdminStatsDialog", u"\u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c", None))
    # retranslateUi

