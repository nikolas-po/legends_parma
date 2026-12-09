# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'admin_stats_dialog.ui'
##
## Created by: Qt User Interface Compiler version 6.7.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import QCoreApplication, QMetaObject, QRect, QSize
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout


class Ui_AdminStatsDialog(object):
    def setupUi(self, AdminStatsDialog):
        if not AdminStatsDialog.objectName():
            AdminStatsDialog.setObjectName("AdminStatsDialog")
        AdminStatsDialog.resize(900, 650)
        self.dialogLayout = QVBoxLayout(AdminStatsDialog)
        self.dialogLayout.setObjectName("dialogLayout")

        from PySide6.QtCharts import QChartView

        self.chartView = QChartView(AdminStatsDialog)
        self.chartView.setObjectName("chartView")
        self.chartView.setMinimumSize(QSize(640, 280))
        self.dialogLayout.addWidget(self.chartView)

        self.pieChartView = QChartView(AdminStatsDialog)
        self.pieChartView.setObjectName("pieChartView")
        self.pieChartView.setMinimumSize(QSize(640, 260))
        self.dialogLayout.addWidget(self.pieChartView)

        self.updatedAt = QLabel(AdminStatsDialog)
        self.updatedAt.setObjectName("updatedAt")
        self.dialogLayout.addWidget(self.updatedAt)

        self.btn_refresh = QPushButton(AdminStatsDialog)
        self.btn_refresh.setObjectName("btn_refresh")
        self.dialogLayout.addWidget(self.btn_refresh)

        self.retranslateUi(AdminStatsDialog)

        QMetaObject.connectSlotsByName(AdminStatsDialog)

    def retranslateUi(self, AdminStatsDialog):
        AdminStatsDialog.setWindowTitle(
            QCoreApplication.translate("AdminStatsDialog", "Статистика приложения", None)
        )
        self.updatedAt.setText(
            QCoreApplication.translate("AdminStatsDialog", "Обновление данных\u2026", None)
        )
        self.btn_refresh.setText(
            QCoreApplication.translate("AdminStatsDialog", "Обновить", None)
        )
