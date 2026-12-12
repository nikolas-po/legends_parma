# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'toast_window.ui'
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
from PySide6.QtWidgets import (QApplication, QLabel, QSizePolicy, QVBoxLayout,
    QWidget)

class Ui_ToastWindow(object):
    def setupUi(self, toastFrame):
        if not toastFrame.objectName():
            toastFrame.setObjectName(u"toastFrame")
        toastFrame.setStyleSheet(u"QWidget#toastFrame { background: #416442; border-radius: 6px; }\n"
"QLabel#toastLabel { color: #FFFFFF; padding: 10px 14px; font-size: 10pt; }")
        self.verticalLayout = QVBoxLayout(toastFrame)
        self.verticalLayout.setSpacing(0)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.verticalLayout.setContentsMargins(0, 0, 0, 0)
        self.toastLabel = QLabel(toastFrame)
        self.toastLabel.setObjectName(u"toastLabel")
        self.toastLabel.setMaximumSize(QSize(420, 16777215))
        self.toastLabel.setWordWrap(True)

        self.verticalLayout.addWidget(self.toastLabel)


        self.retranslateUi(toastFrame)

        QMetaObject.connectSlotsByName(toastFrame)
    # setupUi

    def retranslateUi(self, toastFrame):
        pass
    # retranslateUi

