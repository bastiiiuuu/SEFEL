"""Single packaged entry point for central service and offline maintenance."""
import sys
from api_server import main as serve
from provision_maria import main as provision
from migrate_to_maria import main as migrate
from server_backup import main as backup
from upgrade_maria import main as upgrade


def main():
    commands={'serve':serve,'provision':provision,'migrate':migrate,'backup':backup,'upgrade':upgrade}
    if len(sys.argv)<2 or sys.argv[1] not in commands:
        raise SystemExit('Usa: SEFEL-Servidor.exe serve|provision|migrate|backup|upgrade [argumentos]')
    command=commands[sys.argv.pop(1)];command()


if __name__=='__main__':main()
