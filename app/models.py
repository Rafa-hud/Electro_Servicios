from . import db, bcrypt, login_manager
from flask_login import UserMixin
from datetime import datetime

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# -----------------------------
# MODELO DE USUARIO
# -----------------------------
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='cliente')  # admin / empleado / cliente
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relaciones
    solicitudes_cliente = db.relationship('Solicitud', backref='cliente', foreign_keys='Solicitud.cliente_id', lazy=True)
    solicitudes_empleado = db.relationship('Solicitud', backref='empleado', foreign_keys='Solicitud.empleado_id', lazy=True)

    # Guardar contraseña encriptada
    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    # Verificar contraseña
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

# -----------------------------
# MODELO DE SERVICIO
# -----------------------------
class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    category = db.Column(db.String(50), nullable=False)  # cliente / empleado
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relación con solicitudes
    solicitudes = db.relationship('Solicitud', backref='service', lazy=True)

# -----------------------------
# MODELO DE SOLICITUD
# -----------------------------
class Solicitud(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    empleado_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    status = db.Column(db.String(30), default='pendiente')  # pendiente / en_progreso / completado
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# -----------------------------
# Función para precargar servicios
# -----------------------------
def cargar_servicios():
    servicios_cliente = [
        "Instalaciones eléctricas industriales", "Diseño y Montaje de Subestaciones",
        "Instalación y Mantenimiento de Transformadores", "Montaje de Tableros",
        "Mantenimiento Preventivo/Predictivo", "Bancos de Capacitores", 
        "Automatización PLC", "Pruebas Eléctricas", "Auditorías",
        "Emergencias 24/7", "Consultoría Técnica"
    ]
    servicios_empleado = [
        "Puesta a tierra", "Maquinaria y motores", "Iluminación", "Ventilación/Clima",
        "Circuitos fuerza/control", "Termografías", "Dispositivos de protección"
    ]

    for s in servicios_cliente:
        if not Service.query.filter_by(title=s).first():
            db.session.add(Service(title=s, category="cliente"))

    for s in servicios_empleado:
        if not Service.query.filter_by(title=s).first():
            db.session.add(Service(title=s, category="empleado"))

    db.session.commit()
