import serial
import time

# --- CONFIGURATION ---
# Remplace par le bon port COM ou /dev/ttyUSB0
PORT_SERIE = '/dev/ttyUSB0' 
BAUDRATE = 115200

# --- DEFINITIONS DU PROTOCOLE ---
START_BYTE = 0x3A
END_BYTE = 0x0D

# Identifiant de la nouvelle carte IO
SLAVE_IO = 6

# Commandes IO
CMD_IO_DROPPER_ACTION = 1
CMD_IO_TORPEDO_ACTION = 2

# Données (Port vs Starboard)
DATA_IO_DROPPER_PORT = 0
DATA_IO_DROPPER_STARBOARD = 1
DATA_IO_TORPEDO_PORT = 0
DATA_IO_TORPEDO_STARBOARD = 1

def calculate_checksum(slave, cmd, nb_byte, data_bytes):
    checksum = START_BYTE + slave + cmd + nb_byte + END_BYTE
    for b in data_bytes:
        checksum += b
    return checksum

def send_command(ser, slave, cmd, data_bytes=[]):
    nb_byte = len(data_bytes)
    checksum = calculate_checksum(slave, cmd, nb_byte, data_bytes)
    
    chk_msb = (checksum >> 8) & 0xFF
    chk_lsb = checksum & 0xFF
    
    frame = bytearray([START_BYTE, slave, cmd, nb_byte])
    frame.extend(data_bytes)
    frame.extend([chk_msb, chk_lsb, END_BYTE])
    
    print(f"-> Envoi de la trame : {[hex(x) for x in frame]}")
    ser.write(frame)

def receive_command(data_bytes):
    # Sécurité basique si la trame est incomplète
    if len(data_bytes) < 7:
        print("MSG: ERROR (Trame trop courte)")
        return

    nb_byte_payload = data_bytes[3]
    end_data = 4 + nb_byte_payload
    
    # Vérification que la trame lue est assez longue pour extraire les données
    if len(data_bytes) < end_data + 3:
        print("MSG: ERROR (Trame tronquée)")
        return

    start_byte = data_bytes[0]
    slave = data_bytes[1]
    cmd = data_bytes[2]
    data = data_bytes[4:end_data]
    checksum = (data_bytes[end_data] * 256) + data_bytes[end_data+1]
    end_byte = data_bytes[end_data+2]

    test_result = True
    print("==================================")

    if start_byte == START_BYTE and end_byte == END_BYTE:
        print("    Encapsulation (Start/End) OK")
    else:
        print("    Encapsulation ERROR")
        test_result = False

    if slave == SLAVE_IO:
        print("    Addr byte OK (SLAVE_IO)")
    else:
        print("    Addr byte ERROR")
        test_result = False

    # Identification de la commande retournée
    if cmd == CMD_IO_DROPPER_ACTION:
        side = "Starboard" if data[0] == DATA_IO_DROPPER_STARBOARD else "Port"
        print(f"    CMD OK : Action Dropper ({side})")
    elif cmd == CMD_IO_TORPEDO_ACTION:
        side = "Starboard" if data[0] == DATA_IO_TORPEDO_STARBOARD else "Port"
        print(f"    CMD OK : Action Torpedo ({side})")
    else:
        print(f"    CMD ERROR: {cmd}")
        test_result = False

    expected_checksum = calculate_checksum(slave, cmd, nb_byte_payload, data)
    if checksum == expected_checksum:
        print("    Checksum byte OK")
    else:
        print("    Checksum byte ERROR")
        test_result = False

    if test_result:
        print("MSG: OK - La carte a confirmé l'action")
    else:
        print("MSG: ERROR")
    print("==================================")

def main():
    # Séquence de test : (Commande, Donnée, Nom lisible)
    sequence_test = [
        (CMD_IO_DROPPER_ACTION, [DATA_IO_DROPPER_PORT], "Test Dropper PORT"),
        (CMD_IO_DROPPER_ACTION, [DATA_IO_DROPPER_STARBOARD], "Test Dropper STARBOARD"),
        (CMD_IO_TORPEDO_ACTION, [DATA_IO_TORPEDO_PORT], "Test Torpedo PORT"),
        (CMD_IO_TORPEDO_ACTION, [DATA_IO_TORPEDO_STARBOARD], "Test Torpedo STARBOARD")
    ]

    try:
        with serial.Serial(PORT_SERIE, BAUDRATE, timeout=1) as ser:
            print(f"Port {PORT_SERIE} ouvert avec succès à {BAUDRATE} bauds.")
            
            while True:
                for cmd, data, nom_test in sequence_test:
                    print(f"\n--- {nom_test} ---")
                    send_command(ser, SLAVE_IO, cmd, data)
                    
                    time.sleep(0.1) # Laisser le temps au STM32 de répondre
                    
                    if ser.in_waiting > 0:
                        response = ser.read(ser.in_waiting)
                        print(f"<- Réponse brute : {[hex(x) for x in response]}")
                        receive_command(response)
                    else:
                        print("<- Aucune réponse de la carte. Vérifiez les branchements ou le KillSwitch.")
                    
                    # Pause de 2 secondes avant de tester l'actionneur suivant
                    # (Laisse le temps de voir la LED/le relais s'activer pendant les 500ms du code C++)
                    time.sleep(2) 

    except serial.SerialException as e:
        print(f"Erreur d'ouverture du port série : {e}")
    except KeyboardInterrupt:
        print("\nTest arrêté par l'utilisateur.")

if __name__ == "__main__":
    main()