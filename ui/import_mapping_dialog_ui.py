# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'import_mapping_dialog.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSizePolicy, QSpacerItem, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)

class Ui_ImportMappingDialog(object):
    def setupUi(self, ImportMappingDialog):
        if not ImportMappingDialog.objectName():
            ImportMappingDialog.setObjectName(u"ImportMappingDialog")
        ImportMappingDialog.resize(760, 560)
        self.dialogLayout = QVBoxLayout(ImportMappingDialog)
        self.dialogLayout.setObjectName(u"dialogLayout")
        self.lblSummary = QLabel(ImportMappingDialog)
        self.lblSummary.setObjectName(u"lblSummary")
        self.lblSummary.setWordWrap(True)

        self.dialogLayout.addWidget(self.lblSummary)

        self.fieldLayout = QFormLayout()
        self.fieldLayout.setObjectName(u"fieldLayout")
        self.fieldLayout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.dialogLayout.addLayout(self.fieldLayout)

        self.previewTable = QTableWidget(ImportMappingDialog)
        self.previewTable.setObjectName(u"previewTable")
        self.previewTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        self.dialogLayout.addWidget(self.previewTable)

        self.buttonLayout = QHBoxLayout()
        self.buttonLayout.setObjectName(u"buttonLayout")
        self.buttonSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonLayout.addItem(self.buttonSpacer)

        self.btn_accept = QPushButton(ImportMappingDialog)
        self.btn_accept.setObjectName(u"btn_accept")

        self.buttonLayout.addWidget(self.btn_accept)

        self.btn_cancel = QPushButton(ImportMappingDialog)
        self.btn_cancel.setObjectName(u"btn_cancel")

        self.buttonLayout.addWidget(self.btn_cancel)


        self.dialogLayout.addLayout(self.buttonLayout)


        self.retranslateUi(ImportMappingDialog)

        QMetaObject.connectSlotsByName(ImportMappingDialog)
    # setupUi

    def retranslateUi(self, ImportMappingDialog):
        ImportMappingDialog.setWindowTitle(QCoreApplication.translate("ImportMappingDialog", u"\u0421\u043e\u043f\u043e\u0441\u0442\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u043a\u043e\u043b\u043e\u043d\u043e\u043a", None))
        self.lblSummary.setText(QCoreApplication.translate("ImportMappingDialog", u"\u0421\u043e\u043f\u043e\u0441\u0442\u0430\u0432\u044c\u0442\u0435 \u043f\u043e\u043b\u044f \u0444\u0430\u0439\u043b\u0430 \u0438 \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043f\u0435\u0440\u0432\u044b\u0435 \u0441\u0442\u0440\u043e\u043a\u0438:", None))
        self.btn_accept.setText(QCoreApplication.translate("ImportMappingDialog", u"\u0418\u043c\u043f\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
        self.btn_cancel.setText(QCoreApplication.translate("ImportMappingDialog", u"\u041e\u0442\u043c\u0435\u043d\u0430", None))
    # retranslateUi

