import pyvisa
import numpy as np
from PIL import Image
import io
import time


class Oscilloscope:
    """
    Een klasse om verbinding te maken met een oscilloscoop via pyvisa
    en merk-specifieke acties (zoals screenshots) uit te voeren.

    Ondersteunde merken: Rigol, Keysight, Tektronix.
    """

    def __init__(self, visa_resource_string, merk):
        """
        Initialiseer de verbinding met het instrument.

        :param visa_resource_string: De VISA-adresstring van de oscilloscoop
                                     (bijv. 'TCPIP::192.168.1.10::INSTR').
        :param merk: Het merk van de oscilloscoop ('Rigol', 'Keysight', of 'Tektronix').
        """
        self.visa_resource_string = visa_resource_string
        self.merk = merk.lower()  # Zorg ervoor dat het merk in kleine letters wordt opgeslagen voor vergelijking

        # Controleer of het merk ondersteund wordt
        if self.merk not in ["rigol", "keysight", "tektronix"]:
            raise ValueError("Merk moet 'Rigol', 'Keysight', of 'Tektronix' zijn.")

        self.rm = pyvisa.ResourceManager('@py')  # Gebruik de standaard backend
        self.instrument = None
        self._connect()

    def _connect(self):
        """Maak verbinding met het instrument."""
        try:
            self.instrument = self.rm.open_resource(self.visa_resource_string)
            self.instrument.timeout = 5000  # Stelt een timeout van 5 seconden in

            # Reset eventuele binaire instellingen en lees de ID
            self.instrument.write('*CLS')
            self.instrument.write(':WAVEFORM:BYT_NR 1')
            idn = self.instrument.query('*IDN?')
            print(f"Verbonden met: {idn.strip()}")
        except pyvisa.errors.VisaIOError as e:
            print(f"Fout bij verbinden. Zorg ervoor dat het instrument aan is en de VISA-adres correct is: {e}")
            raise RuntimeError("fout bij het optreden bij het verbinden")

    # --- MERK-SPECIFIEKE SCREENSHOT METHODEN ---

    def _screenshot_rigol(self):
        """Implementatie van screenshot voor Rigol oscilloscopen."""
        print("Rigol: Beelddata opvragen met ':DISP:DATA? PNG, SCREEN'")
        self.instrument.write(":DISP:DATA? PNG, SCREEN")
        # Rigol stuurt de binaire data direct na het commando.
        image_data = self.instrument.read_bytes(-1)
        return image_data

    def _screenshot_keysight(self):
        """Implementatie van screenshot voor Keysight oscilloscopen."""
        print("Keysight: Beelddata opvragen met Keysight/Agilent SCPI")

        # 1. Stelt de uitvoer in op PNG-formaat
        self.instrument.write(":DISPlay:DATA:FORMat PNG")
        # 2. Vraagt de display data op
        self.instrument.write(":DISPlay:DATA?")

        # Lees de binaire data (met de IEEE 488.2 block header)
        # Gebruik read_bytes(-1) of query_binary_values
        image_data = self.instrument.read_bytes(-1)

        # Keysight/Agilent formaten bevatten vaak een block header #n<lengte>
        # Het is mogelijk dat we deze header moeten strippen als PIL het niet begrijpt.
        # De meeste moderne PyVISA-implementaties verwerken dit echter automatisch
        # met read_bytes(-1) in combinatie met de write-query-write-read workflow.

        return image_data

    def _screenshot_tektronix(self):
        """Implementatie van screenshot voor Tektronix oscilloscopen."""
        print("Tektronix: Beelddata opvragen met Tektronix SCPI")

        # 1. Stel de hardcopy bestemming en formaat in
        self.instrument.write(":SAVE:IMAGe:FILEFormat PNG")
        self.instrument.write(":SAVE:IMAGe:FORMat SCREEN")

        # 2. Vraag de afbeelding op (de data wordt nu op de VISA-buffer geplaatst)
        self.instrument.write(":SAVe:IMAGe?")

        # 3. Lees de binaire data
        image_data = self.instrument.read_bytes(-1)
        return image_data

    # --- PUBIEK TOEGANKELIJKE METHODEN ---

    def take_screenshot(self, filename="screenshot.png"):
        """
        Vraagt een screenshot op van de oscilloscoop op basis van het ingestelde merk
        en slaat deze op als bestand.

        :param filename: De naam waaronder het screenshot-bestand moet worden opgeslagen.
        :return: True bij succes, anders False.
        """
        if not self.instrument:
            print("Geen verbinding met het instrument.")
            return False

        image_data = None
        try:
            # Dispatch naar de juiste methode op basis van het merk
            if self.merk == "rigol":
                image_data = self._screenshot_rigol()
            elif self.merk == "keysight":
                image_data = self._screenshot_keysight()
            elif self.merk == "tektronix":
                image_data = self._screenshot_tektronix()
            else:
                print(f"Fout: Screenshot functionaliteit is niet geïmplementeerd voor merk: {self.merk.capitalize()}")
                return False

            # --- Universele verwerking van binaire data ---
            if image_data:
                image_stream = io.BytesIO(image_data)

                # Controle of het een geldige afbeelding is (vereist Pillow)
                try:
                    img = Image.open(image_stream)
                    img.save(filename)
                    print(f"Screenshot succesvol opgeslagen als: {filename}")
                    return True
                except IOError:
                    print(
                        "Fout: De ontvangen data kon niet worden herkend als een PNG-afbeelding. Controleer de merk-commando's.")
                    # Optioneel: Sla de onbewerkte data op voor debugging
                    # with open("raw_data.bin", "wb") as f:
                    #     f.write(image_data)
                    return False

            return False

        except pyvisa.errors.VisaIOError as e:
            print(f"Fout bij het nemen van de screenshot ({self.merk.capitalize()}): {e}")
            return False
        except Exception as e:
            print(f"Een onbekende fout is opgetreden: {e}")
            return False

    def set_label(self, channel, label_text):
        """
        Zorgt ervoor dat de labels van een specifiek signaal (kanaal) aangepast worden
        op basis van het merk.

        :param channel: Het kanaalnummer (1, 2, 3, of 4).
        :param label_text: De nieuwe labeltekst (bijv. 'Vout_motor').
        :return: True bij succes, anders False.
        """
        if not self.instrument:
            print("Geen verbinding met het instrument.")
            return False

        if not 1 <= channel <= 4:
            print("Fout: Kanaal moet 1, 2, 3 of 4 zijn.")
            return False

        scpi_command = None

        # Merk-specifieke commando's voor labels
        if self.merk == "rigol":
            # Rigol voorbeeld: :CHAN1:LAB 'NewLabel'
            scpi_command = f":CHAN{channel}:LAB '{label_text}'"
        elif self.merk == "keysight":
            # Keysight/Agilent voorbeeld: :CHANnel1:LABel 'NewLabel'
            # Let op: sommige Keysight modellen hebben ':LABel:NAME'
            scpi_command = f":CHANnel{channel}:LABel '{label_text}'"
        elif self.merk == "tektronix":
            # Tektronix voorbeeld: :CH1:LABel:NAMe 'NewLabel'
            scpi_command = f":CH{channel}:LABel:NAMe '{label_text}'"

        if scpi_command:
            try:
                self.instrument.write(scpi_command)
                # Korte pauze om het instrument de tijd te geven het commando te verwerken
                time.sleep(0.1)
                print(f"Label voor Kanaal {channel} succesvol ingesteld op '{label_text}' ({self.merk.capitalize()}).")
                return True
            except pyvisa.errors.VisaIOError as e:
                print(f"Fout bij het instellen van het label: {e}")
                return False
        return False

    def close(self):
        """Sluit de verbinding met het instrument."""
        if self.instrument:
            self.instrument.close()
            print("Verbinding gesloten.")

    def __enter__(self):
        """Context manager enter-methode."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit-methode: Zorgt ervoor dat de verbinding wordt gesloten."""
        self.close()


#   --- Voorbeeld van hoe de klasse te gebruiken ---
if __name__ == '__main__':
    # *** VERVANG DEZE STRING DOOR HET JUISTE VISA-ADRES VAN JE OSCILLOSCOOP ***
    # Voorbeeld adressen:
    # USB: 'USB0::0x0957::0x17A2::MY44002636::INSTR' (Keysight)
    # LAN: 'TCPIP::192.168.1.10::INSTR'

    SCOPE_RESOURCE = 'TCPIP::192.168.1.10::INSTR'  # Pas dit aan!

    # KIES HET MERK: 'Rigol', 'Keysight', of 'Tektronix'
    GEKOZEN_MERK = 'Rigol'

    try:
        print(f"--- Test met merk: {GEKOZEN_MERK} ---")
        # Gebruik van de klasse met een 'with'-statement om automatische sluiting te garanderen
        with Oscilloscope(SCOPE_RESOURCE, GEKOZEN_MERK) as scope:

            # 1. Stel een label in
            scope.set_label(channel=1, label_text="Input_Test")

            # 2. Maak het screenshot
            scope.take_screenshot(f"screenshot_{GEKOZEN_MERK.lower()}.png")

    except Exception as e:
        print(f"\n[PROGRAMMA AFGESLOTEN] Een kritieke fout is opgetreden: {e}")
