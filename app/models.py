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
    
    # Campos para segmentación según canvas
    tipo = db.Column(db.String(30), default=None)  # emprendedor, pequena_empresa, mediana_empresa, independiente
    telefono = db.Column(db.String(20), nullable=True)
    direccion = db.Column(db.String(200), nullable=True)
    empresa = db.Column(db.String(100), nullable=True)
    
    # Campos de control
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ultimo_acceso = db.Column(db.DateTime, nullable=True)
    activo = db.Column(db.Boolean, default=True)
    
    # Campos para empleados (aliados estratégicos)
    especialidad = db.Column(db.String(100), nullable=True)
    certificaciones = db.Column(db.Text, nullable=True)
    calificacion_promedio = db.Column(db.Float, default=0.0)
    servicios_completados = db.Column(db.Integer, default=0)
    
    # Campos para canvas - aliados estratégicos
    es_proveedor_tecnologico = db.Column(db.Boolean, default=False)
    es_proveedor_materiales = db.Column(db.Boolean, default=False)
    
    # Relaciones
    solicitudes_cliente = db.relationship('Solicitud', backref='cliente', 
                                         foreign_keys='Solicitud.cliente_id', lazy=True)
    solicitudes_empleado = db.relationship('Solicitud', backref='empleado', 
                                          foreign_keys='Solicitud.empleado_id', lazy=True)

    # Guardar contraseña encriptada
    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    # Verificar contraseña
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)
    
    # Métodos para canvas/segmentación
    def get_segmento_display(self):
        if not self.tipo:
            return "No definido"
        segmentos = {
            'emprendedor': 'Emprendedor',
            'pequena_empresa': 'Pequeña Empresa',
            'mediana_empresa': 'Empresa Mediana',
            'independiente': 'Cliente Independiente'
        }
        return segmentos.get(self.tipo, self.tipo)
    
    def es_segmento_prioritario(self):
        """Verifica si pertenece a segmentos prioritarios según canvas"""
        return self.tipo in ['emprendedor', 'pequena_empresa']

# -----------------------------
# MODELO DE SERVICIO
# -----------------------------
class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    category = db.Column(db.String(50), nullable=False)  # cliente / empleado
    
    # Campos descriptivos
    description = db.Column(db.Text, nullable=True)
    icono = db.Column(db.String(50), default='fas fa-plug')  # Icono FontAwesome
    
    # Campos para canvas - estructura de costos
    precio_min = db.Column(db.Float, default=250.0)  # $250 según canvas
    precio_max = db.Column(db.Float, default=1000.0)  # $1,000 según canvas
    margen_estimado = db.Column(db.Float, default=0.25)  # 25% margen promedio
    
    # Campos operativos
    tiempo_estimado_min = db.Column(db.Integer, default=1)  # Días
    tiempo_estimado_max = db.Column(db.Integer, default=5)  # Días
    
    # Campos para canvas - segmentación
    segmentos_recomendados = db.Column(db.String(200), nullable=True)  # emprendedor,pequena_empresa,etc
    prioridad = db.Column(db.String(20), default='normal')  # baja, normal, alta
    
    # Campos de control
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    activo = db.Column(db.Boolean, default=True)
    
    # Relación con solicitudes
    solicitudes = db.relationship('Solicitud', backref='service', lazy=True)
    
    # Métodos para canvas
    def get_precio_display(self):
        return f"${self.precio_min:,.0f} - ${self.precio_max:,.0f}"
    
    def get_margen_display(self):
        return f"{self.margen_estimado * 100:.0f}%"
    
    def es_para_segmento(self, segmento):
        """Verifica si el servicio es recomendado para un segmento específico"""
        if not self.segmentos_recomendados:
            return True
        return segmento in self.segmentos_recomendados.split(',')
    
    def get_icono_segun_tipo(self):
        """Devuelve el icono apropiado según el tipo de servicio"""
        title_lower = self.title.lower()
        if 'industrial' in title_lower:
            return 'fas fa-industry'
        elif 'residencial' in title_lower or 'hogar' in title_lower:
            return 'fas fa-home'
        elif 'mantenimiento' in title_lower:
            return 'fas fa-tools'
        elif 'emergencia' in title_lower or '24/7' in title_lower:
            return 'fas fa-exclamation-triangle'
        elif 'instalación' in title_lower or 'instalacion' in title_lower:
            return 'fas fa-bolt'
        elif 'diseño' in title_lower or 'diseno' in title_lower:
            return 'fas fa-pencil-ruler'
        elif 'consulta' in title_lower or 'asesoría' in title_lower:
            return 'fas fa-comments'
        elif 'auditoría' in title_lower or 'auditoria' in title_lower:
            return 'fas fa-clipboard-check'
        else:
            return self.icono or 'fas fa-plug'

# -----------------------------
# MODELO DE SOLICITUD
# -----------------------------
class Solicitud(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Claves foráneas
    cliente_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    empleado_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    # Estado de la solicitud
    status = db.Column(db.String(30), default='pendiente')  # pendiente / en_progreso / completado / cancelado
    
    # Información detallada de la solicitud
    descripcion = db.Column(db.Text, nullable=True)
    direccion_servicio = db.Column(db.String(500), nullable=True)
    telefono_contacto = db.Column(db.String(20), nullable=True)
    
    # Campos para canvas - segmentación
    segmento_cliente = db.Column(db.String(30), nullable=True)  # Guarda el segmento al momento de la solicitud
    
    # Fechas importantes
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_asignacion = db.Column(db.DateTime, nullable=True)
    fecha_inicio = db.Column(db.DateTime, nullable=True)
    fecha_finalizacion = db.Column(db.DateTime, nullable=True)
    
    # Comunicación y seguimiento
    comentarios_cliente = db.Column(db.Text, nullable=True)
    comentarios_empleado = db.Column(db.Text, nullable=True)
    ultimo_correo = db.Column(db.DateTime, nullable=True)
    
    # Calificación y feedback
    calificacion = db.Column(db.Integer, nullable=True)  # 1-5
    comentario_calificacion = db.Column(db.Text, nullable=True)
    
    # Campos para canvas - costos y facturación
    costo_estimado = db.Column(db.Float, nullable=True)
    costo_final = db.Column(db.Float, nullable=True)
    metodo_pago = db.Column(db.String(30), nullable=True)  # transferencia, tarjeta, efectivo, digital
    facturado = db.Column(db.Boolean, default=False)
    
    # Prioridad según canvas
    prioridad = db.Column(db.String(20), default='normal')  # baja, normal, alta, urgente
    
    # Campos de control
    numero_seguimiento = db.Column(db.String(50), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Métodos para canvas
    def get_estado_display(self):
        estados = {
            'pendiente': 'Pendiente',
            'en_progreso': 'En Progreso',
            'completado': 'Completado',
            'cancelado': 'Cancelado'
        }
        return estados.get(self.status, self.status)
    
    def get_color_estado(self):
        colores = {
            'pendiente': 'warning',
            'en_progreso': 'primary',
            'completado': 'success',
            'cancelado': 'danger'
        }
        return colores.get(self.status, 'secondary')
    
    def calcular_margen(self):
        """Calcula el margen según canvas (20-35%)"""
        if self.costo_estimado and self.costo_final:
            return ((self.costo_final - self.costo_estimado) / self.costo_estimado) * 100
        return None
    
    def generar_numero_seguimiento(self):
        """Genera un número de seguimiento único para canvas"""
        import random
        import string
        
        if not self.numero_seguimiento:
            fecha = self.fecha_creacion.strftime('%y%m%d') if self.fecha_creacion else datetime.utcnow().strftime('%y%m%d')
            random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            self.numero_seguimiento = f'ES-{fecha}-{random_str}'
        
        return self.numero_seguimiento

# -----------------------------
# MODELO DE ALIADO ESTRATÉGICO (Canvas)
# -----------------------------
class AliadoEstrategico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Información del aliado
    nombre = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(30), nullable=False)  # tecnico, proveedor_tecnologico, proveedor_materiales
    contacto = db.Column(db.String(100), nullable=True)
    telefono = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    
    # Campos para canvas
    descripcion = db.Column(db.Text, nullable=True)
    servicios_ofrecidos = db.Column(db.Text, nullable=True)
    certificaciones = db.Column(db.Text, nullable=True)
    
    # Campos de control
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_actualizacion = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_tipo_display(self):
        tipos = {
            'tecnico': 'Técnico Certificado',
            'proveedor_tecnologico': 'Proveedor Tecnológico',
            'proveedor_materiales': 'Proveedor de Materiales'
        }
        return tipos.get(self.tipo, self.tipo)

# -----------------------------
# MODELO DE CANAL (Canvas)
# -----------------------------
class Canal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Información del canal
    nombre = db.Column(db.String(50), nullable=False)  # WhatsApp Business, Facebook, Web, Oficina
    tipo = db.Column(db.String(30), nullable=False)  # digital, presencial
    enlace = db.Column(db.String(200), nullable=True)
    telefono = db.Column(db.String(20), nullable=True)
    horario = db.Column(db.String(100), nullable=True)
    
    # Campos para canvas
    descripcion = db.Column(db.Text, nullable=True)
    prioridad = db.Column(db.Integer, default=1)  # 1-5, mayor es más prioritario
    
    # Estadísticas
    contactos_recibidos = db.Column(db.Integer, default=0)
    conversiones = db.Column(db.Integer, default=0)
    
    # Campos de control
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_actualizacion = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_tasa_conversion(self):
        if self.contactos_recibidos > 0:
            return (self.conversiones / self.contactos_recibidos) * 100
        return 0

# -----------------------------
# MODELO DE ACTIVIDAD CLAVE (Canvas)
# -----------------------------
class ActividadClave(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Información de la actividad
    nombre = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(30), nullable=False)  # desarrollo, gestion, marketing, atencion
    descripcion = db.Column(db.Text, nullable=True)
    
    # Campos para canvas
    responsable = db.Column(db.String(100), nullable=True)
    frecuencia = db.Column(db.String(30), nullable=True)  # diaria, semanal, mensual
    duracion_estimada = db.Column(db.Integer, nullable=True)  # en horas
    
    # Métricas
    completadas = db.Column(db.Integer, default=0)
    eficiencia = db.Column(db.Float, default=0.0)  # 0-100%
    
    # Campos de control
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_actualizacion = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# -----------------------------
# Función para precargar datos iniciales
# -----------------------------
def cargar_datos_iniciales():
    """Carga datos iniciales para el sistema según el canvas"""
    
    # Servicios para clientes (según canvas)
    servicios_cliente = [
        {
            "title": "Instalaciones Eléctricas Industriales",
            "category": "cliente",
            "description": "Instalaciones completas para empresas industriales",
            "precio_min": 1000.0,
            "precio_max": 10000.0,
            "segmentos_recomendados": "mediana_empresa,pequena_empresa",
            "icono": "fas fa-industry"
        },
        {
            "title": "Instalaciones Eléctricas Residenciales",
            "category": "cliente",
            "description": "Soluciones eléctricas para hogares y viviendas",
            "precio_min": 250.0,
            "precio_max": 1000.0,
            "segmentos_recomendados": "independiente,emprendedor",
            "icono": "fas fa-home"
        },
        {
            "title": "Mantenimiento Preventivo",
            "category": "cliente",
            "description": "Revisiones periódicas para prevenir fallas",
            "precio_min": 500.0,
            "precio_max": 2000.0,
            "segmentos_recomendados": "pequena_empresa,emprendedor,mediana_empresa",
            "icono": "fas fa-tools"
        },
        {
            "title": "Servicios de Emergencia 24/7",
            "category": "cliente",
            "description": "Atención inmediata para problemas eléctricos urgentes",
            "precio_min": 500.0,
            "precio_max": 1500.0,
            "segmentos_recomendados": "independiente,pequena_empresa,emprendedor,mediana_empresa",
            "icono": "fas fa-exclamation-triangle"
        },
        {
            "title": "Diseño y Montaje de Subestaciones",
            "category": "cliente",
            "description": "Diseño profesional de sistemas eléctricos",
            "precio_min": 2000.0,
            "precio_max": 15000.0,
            "segmentos_recomendados": "mediana_empresa",
            "icono": "fas fa-pencil-ruler"
        },
        {
            "title": "Consultoría Técnica",
            "category": "cliente",
            "description": "Asesoramiento especializado en sistemas eléctricos",
            "precio_min": 300.0,
            "precio_max": 800.0,
            "segmentos_recomendados": "emprendedor,pequena_empresa",
            "icono": "fas fa-comments"
        }
    ]
    
    # Servicios para empleados
    servicios_empleado = [
        "Puesta a tierra", "Maquinaria y motores", "Iluminación", "Ventilación/Clima",
        "Circuitos fuerza/control", "Termografías", "Dispositivos de protección"
    ]
    
    # Cargar servicios para clientes
    for s in servicios_cliente:
        if not Service.query.filter_by(title=s["title"]).first():
            servicio = Service(
                title=s["title"],
                category=s["category"],
                description=s["description"],
                precio_min=s["precio_min"],
                precio_max=s["precio_max"],
                segmentos_recomendados=s["segmentos_recomendados"],
                icono=s["icono"]
            )
            db.session.add(servicio)
    
    # Cargar servicios para empleados
    for s in servicios_empleado:
        if not Service.query.filter_by(title=s).first():
            db.session.add(Service(title=s, category="empleado"))
    
    # Cargar canales según canvas
    canales = [
        {
            "nombre": "WhatsApp Business",
            "tipo": "digital",
            "enlace": "https://wa.me/5215512345678",
            "telefono": "+52 1 55 1234 5678",
            "descripcion": "Atención directa y rápida a clientes",
            "prioridad": 5
        },
        {
            "nombre": "Página Web",
            "tipo": "digital",
            "enlace": "https://electroservices.com",
            "descripcion": "Solicitudes y consultas 24/7",
            "prioridad": 4
        },
        {
            "nombre": "Facebook",
            "tipo": "digital",
            "enlace": "https://facebook.com/electroservices",
            "descripcion": "Marketing y comunicación con clientes",
            "prioridad": 3
        },
        {
            "nombre": "Oficina Central",
            "tipo": "presencial",
            "direccion": "Av. Principal 123, Ciudad",
            "telefono": "+52 55 9876 5432",
            "horario": "Lunes a Viernes 9:00-18:00",
            "descripcion": "Atención personalizada",
            "prioridad": 2
        }
    ]
    
    for canal_data in canales:
        if not Canal.query.filter_by(nombre=canal_data["nombre"]).first():
            canal = Canal(**canal_data)
            db.session.add(canal)
    
    # Cargar actividades clave según canvas
    actividades = [
        {
            "nombre": "Desarrollo y Mantenimiento del Sistema",
            "tipo": "desarrollo",
            "descripcion": "Mejora continua de la plataforma digital",
            "frecuencia": "continua",
            "duracion_estimada": 40
        },
        {
            "nombre": "Gestión de Servicios Eléctricos",
            "tipo": "gestion",
            "descripcion": "Coordinación y asignación de técnicos",
            "frecuencia": "diaria",
            "duracion_estimada": 8
        },
        {
            "nombre": "Marketing Digital",
            "tipo": "marketing",
            "descripcion": "Promoción en redes sociales y páginas web",
            "frecuencia": "semanal",
            "duracion_estimada": 10
        },
        {
            "nombre": "Atención al Cliente",
            "tipo": "atencion",
            "descripcion": "Respuesta rápida y seguimiento constante",
            "frecuencia": "diaria",
            "duracion_estimada": 8
        }
    ]
    
    for actividad_data in actividades:
        if not ActividadClave.query.filter_by(nombre=actividad_data["nombre"]).first():
            actividad = ActividadClave(**actividad_data)
            db.session.add(actividad)
    
    db.session.commit()
    print("Datos iniciales cargados exitosamente")