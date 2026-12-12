# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'shortcut_settings_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QHBoxLayout,
    QKeySequenceEdit, QLabel, QPushButton, QSizePolicy,
    QSpacerItem, QVBoxLayout, QWidget)

class Ui_ShortcutSettingsDialog(object):
    def setupUi(self, ShortcutSettingsDialog):
        if not ShortcutSettingsDialog.objectName():
            ShortcutSettingsDialog.setObjectName(u"ShortcutSettingsDialog")
        ShortcutSettingsDialog.resize(560, 390)
        self.dialogLayout = QVBoxLayout(ShortcutSettingsDialog)
        self.dialogLayout.setObjectName(u"dialogLayout")
        self.shortcutForm = QFormLayout()
        self.shortcutForm.setObjectName(u"shortcutForm")
        self.lbl_save = QLabel(ShortcutSettingsDialog)
        self.lbl_save.setObjectName(u"lbl_save")

        self.shortcutForm.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lbl_save)

        self.shortcutSave = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutSave.setObjectName(u"shortcutSave")

        self.shortcutForm.setWidget(0, QFormLayout.ItemRole.FieldRole, self.shortcutSave)

        self.lbl_find = QLabel(ShortcutSettingsDialog)
        self.lbl_find.setObjectName(u"lbl_find")

        self.shortcutForm.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lbl_find)

        self.shortcutFind = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutFind.setObjectName(u"shortcutFind")

        self.shortcutForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.shortcutFind)

        self.lbl_import = QLabel(ShortcutSettingsDialog)
        self.lbl_import.setObjectName(u"lbl_import")

        self.shortcutForm.setWidget(2, QFormLayout.ItemRole.LabelRole, self.lbl_import)

        self.shortcutImport = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutImport.setObjectName(u"shortcutImport")

        self.shortcutForm.setWidget(2, QFormLayout.ItemRole.FieldRole, self.shortcutImport)

        self.lbl_export = QLabel(ShortcutSettingsDialog)
        self.lbl_export.setObjectName(u"lbl_export")

        self.shortcutForm.setWidget(3, QFormLayout.ItemRole.LabelRole, self.lbl_export)

        self.shortcutExport = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutExport.setObjectName(u"shortcutExport")

        self.shortcutForm.setWidget(3, QFormLayout.ItemRole.FieldRole, self.shortcutExport)

        self.lbl_sync = QLabel(ShortcutSettingsDialog)
        self.lbl_sync.setObjectName(u"lbl_sync")

        self.shortcutForm.setWidget(4, QFormLayout.ItemRole.LabelRole, self.lbl_sync)

        self.shortcutSync = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutSync.setObjectName(u"shortcutSync")

        self.shortcutForm.setWidget(4, QFormLayout.ItemRole.FieldRole, self.shortcutSync)

        self.lbl_cache = QLabel(ShortcutSettingsDialog)
        self.lbl_cache.setObjectName(u"lbl_cache")

        self.shortcutForm.setWidget(5, QFormLayout.ItemRole.LabelRole, self.lbl_cache)

        self.shortcutCache = QKeySequenceEdit(ShortcutSettingsDialog)
        self.shortcutCache.setObjectName(u"shortcutCache")

        self.shortcutForm.setWidget(5, QFormLayout.ItemRole.FieldRole, self.shortcutCache)


        self.dialogLayout.addLayout(self.shortcutForm)

        self.buttonLayout = QHBoxLayout()
        self.buttonLayout.setObjectName(u"buttonLayout")
        self.buttonSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonLayout.addItem(self.buttonSpacer)

        self.btn_save = QPushButton(ShortcutSettingsDialog)
        self.btn_save.setObjectName(u"btn_save")

        self.buttonLayout.addWidget(self.btn_save)

        self.btn_cancel = QPushButton(ShortcutSettingsDialog)
        self.btn_cancel.setObjectName(u"btn_cancel")

        self.buttonLayout.addWidget(self.btn_cancel)


        self.dialogLayout.addLayout(self.buttonLayout)


        self.retranslateUi(ShortcutSettingsDialog)

        QMetaObject.connectSlotsByName(ShortcutSettingsDialog)
    # setupUi

    def retranslateUi(self, ShortcutSettingsDialog):
        ShortcutSettingsDialog.setWindowTitle(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0413\u043e\u0440\u044f\u0447\u0438\u0435 \u043a\u043b\u0430\u0432\u0438\u0448\u0438", None))
        self.lbl_save.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043c\u0430\u0440\u0448\u0440\u0443\u0442", None))
        self.lbl_find.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0424\u043e\u043a\u0443\u0441 \u043d\u0430 \u043f\u043e\u0438\u0441\u043a\u0435", None))
        self.lbl_import.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0412\u044b\u0431\u0440\u0430\u0442\u044c \u0444\u0430\u0439\u043b \u0434\u043b\u044f \u0438\u043c\u043f\u043e\u0440\u0442\u0430", None))
        self.lbl_export.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0412\u044b\u043f\u043e\u043b\u043d\u0438\u0442\u044c \u044d\u043a\u0441\u043f\u043e\u0440\u0442", None))
        self.lbl_sync.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0417\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u044c \u0441\u0438\u043d\u0445\u0440\u043e\u043d\u0438\u0437\u0430\u0446\u0438\u044e", None))
        self.lbl_cache.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u041e\u0447\u0438\u0441\u0442\u0438\u0442\u044c \u043a\u0435\u0448", None))
        self.btn_save.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c", None))
        self.btn_cancel.setText(QCoreApplication.translate("ShortcutSettingsDialog", u"\u041e\u0442\u043c\u0435\u043d\u0430", None))
    # retranslateUi

