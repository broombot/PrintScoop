"""
auteur: Brecht Van Dooren
Datum: 29/09/2025
Versie: 0.1

"""

from symtable import Class


from PySide6 import QtWidgets,QtCore,QtGui
from Scope import Oscilloscope
import pyvisa
import datetime
import sys

class MainWidgets(QtWidgets.QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PrintScoop")
        instructies = QtWidgets.QLabel("Geef het VIA adres van de scope")
        self.via_adres_invoer = QtWidgets.QLineEdit()
        self.via_adres_invoer.setPlaceholderText("USB0::0x2A8D::0x038B::CN63370620::0::INSTR")

        scope_kies_label = QtWidgets.QLabel("selecteer het merk van de ociloscoop")
        self.keysight_knop = QtWidgets.QPushButton("keysight")
        self.rigol_knop    = QtWidgets.QPushButton("rigol")
        self.tektronix_knop= QtWidgets.QPushButton("tektronix")
        self.merk_knopen_box = QtWidgets.QButtonGroup()

        self.keysight_knop.setCheckable(True)
        self.rigol_knop.setCheckable(True)
        self.tektronix_knop.setCheckable(True)

        self.keysight_knop.setChecked(True)

        self.merk_knopen_box.addButton(self.keysight_knop)
        self.merk_knopen_box.addButton(self.rigol_knop)
        self.merk_knopen_box.addButton(self.tektronix_knop)

        self.merk_knopen_box.setExclusive(True)

        conect_knop = QtWidgets.QPushButton("verbindt")
        conect_knop.clicked.connect(self.conect_knop_handelaar)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(instructies)
        layout.addWidget(self.via_adres_invoer)
        layout.addWidget(scope_kies_label)
        for i in self.merk_knopen_box.buttons() :
            layout.addWidget(i)
        layout.addWidget(conect_knop)




    def conect_knop_handelaar(self):
        merk_knop = self.merk_knopen_box.checkedButton()
        try:
            self.scope = Oscilloscope(self.via_adres_invoer.text(),merk_knop.text())
        except RuntimeError as e:
            # FOUT 3 CORRECTIE: Gebruik QMessageBox voor foutmeldingen
            QtWidgets.QMessageBox.critical(
                self,
                "Verbindingsfout",
                f"Fout bij het verbinden: {e}. Controleer het VIA-adres en het geselecteerde merk."
            )
        else:
            self._action_window()

    def _action_window(self):

        self.screenshot_knop = QtWidgets.QPushButton("screenshot")
        naam_screenshot = QtWidgets.QLineEdit()
        naam_screenshot.setPlaceholderText("naam screenshot")
        self.screenshot_knop.connect(self._screenshot_knop_handeler(naam_screenshot.text()))



        layout = QtWidgets.QGridLayout()
        layout.addWidget(self.screenshot_knop)
        layout.addWidget(naam_screenshot)

    def _screenshot_knop_handeler(self,naam_foto):
        if naam_foto != "" or naam_foto != "naam screenshot" :
            self.scope.take_screenshot(naam_foto)
        else:
            self.scope.take_screenshot(f"screenshot_{datetime.date}_{datetime.time}")









def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWidgets()
    w.show()
    w.resize(400,400)
    sys.exit(app.exec())




if __name__ == '__main__':
    main()