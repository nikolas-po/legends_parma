# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'log_viewer_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLineEdit,
    QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget)

class Ui_LogViewerDialog(object):
    def setupUi(self, LogViewerDialog):
        if not LogViewerDialog.objectName():
            LogViewerDialog.setObjectName(u"LogViewerDialog")
        LogViewerDialog.resize(900, 600)
        self.dialogLayout = QVBoxLayout(LogViewerDialog)
        self.dialogLayout.setObjectName(u"dialogLayout")
        self.controlLayout = QHBoxLayout()
        self.controlLayout.setObjectName(u"controlLayout")
        self.searchInput = QLineEdit(LogViewerDialog)
        self.searchInput.setObjectName(u"searchInput")

        self.controlLayout.addWidget(self.searchInput)

        self.btn_refresh = QPushButton(LogViewerDialog)
        self.btn_refresh.setObjectName(u"btn_refresh")

        self.controlLayout.addWidget(self.btn_refresh)

        self.btn_export = QPushButton(LogViewerDialog)
        self.btn_export.setObjectName(u"btn_export")

        self.controlLayout.addWidget(self.btn_export)

        self.btn_close = QPushButton(LogViewerDialog)
        self.btn_close.setObjectName(u"btn_close")

        self.controlLayout.addWidget(self.btn_close)


        self.dialogLayout.addLayout(self.controlLayout)

        self.logView = QPlainTextEdit(LogViewerDialog)
        self.logView.setObjectName(u"logView")
        self.logView.setReadOnly(True)

        self.dialogLayout.addWidget(self.logView)


        self.retranslateUi(LogViewerDialog)

        QMetaObject.connectSlotsByName(LogViewerDialog)
    # setupUi

    def retranslateUi(self, LogViewerDialog):
        LogViewerDialog.setWindowTitle(QCoreApplication.translate("LogViewerDialog", u"\u0416\u0443\u0440\u043d\u0430\u043b \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u044f", None))
        self.searchInput.setPlaceholderText(QCoreApplication.translate("LogViewerDialog", u"\u041f\u043e\u0438\u0441\u043a \u043f\u043e \u0436\u0443\u0440\u043d\u0430\u043b\u0443", None))
        self.btn_refresh.setText(QCoreApplication.translate("LogViewerDialog", u"\u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c", None))
        self.btn_export.setText(QCoreApplication.translate("LogViewerDialog", u"\u042d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.btn_close.setText(QCoreApplication.translate("LogViewerDialog", u"\u0417\u0430\u043a\u0440\u044b\u0442\u044c", None))
    # retranslateUi

