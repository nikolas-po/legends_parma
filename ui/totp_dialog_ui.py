# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'totp_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)

class Ui_TotpDialog(object):
    def setupUi(self, TotpDialog):
        if not TotpDialog.objectName():
            TotpDialog.setObjectName(u"TotpDialog")
        TotpDialog.setMinimumSize(QSize(460, 520))
        self.verticalLayout = QVBoxLayout(TotpDialog)
        self.verticalLayout.setSpacing(12)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.verticalLayout.setContentsMargins(24, 20, 24, 20)
        self.lbl_title = QLabel(TotpDialog)
        self.lbl_title.setObjectName(u"lbl_title")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout.addWidget(self.lbl_title)

        self.lbl_instructions = QLabel(TotpDialog)
        self.lbl_instructions.setObjectName(u"lbl_instructions")
        self.lbl_instructions.setWordWrap(True)

        self.verticalLayout.addWidget(self.lbl_instructions)

        self.lbl_setup_hint = QLabel(TotpDialog)
        self.lbl_setup_hint.setObjectName(u"lbl_setup_hint")
        self.lbl_setup_hint.setWordWrap(True)

        self.verticalLayout.addWidget(self.lbl_setup_hint)

        self.lbl_qr = QLabel(TotpDialog)
        self.lbl_qr.setObjectName(u"lbl_qr")
        self.lbl_qr.setMinimumSize(QSize(220, 220))
        self.lbl_qr.setMaximumSize(QSize(220, 220))
        self.lbl_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout.addWidget(self.lbl_qr)

        self.lbl_secret = QLabel(TotpDialog)
        self.lbl_secret.setObjectName(u"lbl_secret")
        self.lbl_secret.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_secret.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout.addWidget(self.lbl_secret)

        self.btn_copy = QPushButton(TotpDialog)
        self.btn_copy.setObjectName(u"btn_copy")

        self.verticalLayout.addWidget(self.btn_copy)

        self.input_code = QLineEdit(TotpDialog)
        self.input_code.setObjectName(u"input_code")
        self.input_code.setMaxLength(6)
        self.input_code.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout.addWidget(self.input_code)

        self.lbl_error = QLabel(TotpDialog)
        self.lbl_error.setObjectName(u"lbl_error")
        self.lbl_error.setVisible(False)
        self.lbl_error.setWordWrap(True)

        self.verticalLayout.addWidget(self.lbl_error)

        self.buttonLayout = QHBoxLayout()
        self.buttonLayout.setObjectName(u"buttonLayout")
        self.buttonSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonLayout.addItem(self.buttonSpacer)

        self.btn_cancel = QPushButton(TotpDialog)
        self.btn_cancel.setObjectName(u"btn_cancel")

        self.buttonLayout.addWidget(self.btn_cancel)

        self.btn_verify = QPushButton(TotpDialog)
        self.btn_verify.setObjectName(u"btn_verify")

        self.buttonLayout.addWidget(self.btn_verify)


        self.verticalLayout.addLayout(self.buttonLayout)


        self.retranslateUi(TotpDialog)

        QMetaObject.connectSlotsByName(TotpDialog)
    # setupUi

    def retranslateUi(self, TotpDialog):
        TotpDialog.setWindowTitle(QCoreApplication.translate("TotpDialog", u"\u0414\u0432\u0443\u0445\u0444\u0430\u043a\u0442\u043e\u0440\u043d\u0430\u044f \u0430\u0443\u0442\u0435\u043d\u0442\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u044f", None))
        self.lbl_title.setText(QCoreApplication.translate("TotpDialog", u"\u041f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u0435 \u0432\u0445\u043e\u0434\u0430", None))
        self.lbl_instructions.setText(QCoreApplication.translate("TotpDialog", u"\u0412\u0432\u0435\u0434\u0438\u0442\u0435 \u0448\u0435\u0441\u0442\u0438\u0437\u043d\u0430\u0447\u043d\u044b\u0439 \u043a\u043e\u0434 \u0438\u0437 \u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u044f-\u0430\u0443\u0442\u0435\u043d\u0442\u0438\u0444\u0438\u043a\u0430\u0442\u043e\u0440\u0430.", None))
        self.lbl_setup_hint.setText(QCoreApplication.translate("TotpDialog", u"\u0412 Google Authenticator \u0434\u043e\u0431\u0430\u0432\u044c\u0442\u0435 \u0430\u043a\u043a\u0430\u0443\u043d\u0442 \u043f\u043e \u043a\u043b\u044e\u0447\u0443 \u043d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438:", None))
        self.lbl_qr.setText("")
        self.lbl_secret.setText("")
        self.btn_copy.setText(QCoreApplication.translate("TotpDialog", u"\u0421\u043a\u043e\u043f\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u043a\u043b\u044e\u0447 \u043d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438", None))
        self.input_code.setPlaceholderText(QCoreApplication.translate("TotpDialog", u"\u0428\u0435\u0441\u0442\u0438\u0437\u043d\u0430\u0447\u043d\u044b\u0439 \u043a\u043e\u0434", None))
        self.lbl_error.setText("")
        self.btn_cancel.setText(QCoreApplication.translate("TotpDialog", u"\u041e\u0442\u043c\u0435\u043d\u0430", None))
        self.btn_verify.setText(QCoreApplication.translate("TotpDialog", u"\u041f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u044c", None))
    # retranslateUi

