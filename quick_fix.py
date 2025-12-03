# quick_fix.py
import sqlite3
import os

# Buscar el archivo de base de datos
db_files = ['instance/electro_services.db', 'nelly.db', 'instance/nelly.db']
db_file = None

for file in db_files:
    if os.path.exists(file):
        db_file = file
        break

if db_file:
    print(f"🗑️  Eliminando base de datos existente: {db_file}")
    os.remove(db_file)
else:
    print("ℹ️  No se encontró base de datos existente")

# Crear estructura de directorios
if not os.path.exists('instance'):
    os.makedirs('instance')
    print("📁 Creado directorio 'instance'")

print("\n✅ Listo! Ahora ejecuta:")
print("   python run.py")
print("\n   La aplicación creará una nueva base de datos automáticamente.")