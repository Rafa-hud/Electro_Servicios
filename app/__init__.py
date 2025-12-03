from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from dotenv import load_dotenv
import os

# Configuración para archivos subidos
UPLOAD_FOLDER = 'uploads'
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max

# Inicializar extensiones
db = SQLAlchemy()
login_manager = LoginManager()
bcrypt = Bcrypt()
migrate = Migrate()

def create_app():
    """Factory function para crear la aplicación Flask"""
    load_dotenv()
    
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Configuración básica
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Configuración de base de datos
    database_url = os.getenv('DATABASE_URL')
    if database_url:
        # Para PostgreSQL en producción
        app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    else:
        # SQLite para desarrollo
        instance_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
        if not os.path.exists(instance_path):
            os.makedirs(instance_path)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(instance_path, 'electro_services.db')
    
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # Configuración para archivos subidos
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
    app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH
    
    # Configuración para emails (canvas - canales de comunicación)
    app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
    app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'True') == 'True'
    app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', '')
    app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', '')
    app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER', 'noreply@electroservices.com')
    
    # Configuración para WhatsApp Business (canvas - canales)
    app.config['WHATSAPP_BUSINESS_NUMBER'] = os.getenv('WHATSAPP_BUSINESS_NUMBER', '+5215512345678')
    app.config['WHATSAPP_BUSINESS_API_KEY'] = os.getenv('WHATSAPP_BUSINESS_API_KEY', '')
    
    # Configuración para el canvas - precios
    app.config['PRECIO_MIN_SERVICIO'] = float(os.getenv('PRECIO_MIN_SERVICIO', 250.0))
    app.config['PRECIO_MAX_SERVICIO'] = float(os.getenv('PRECIO_MAX_SERVICIO', 1000.0))
    app.config['PRECIO_MIN_INDUSTRIAL'] = float(os.getenv('PRECIO_MIN_INDUSTRIAL', 1000.0))
    app.config['PRECIO_MAX_INDUSTRIAL'] = float(os.getenv('PRECIO_MAX_INDUSTRIAL', 10000.0))
    
    # Configuración para el canvas - márgenes
    app.config['MARGEN_MIN'] = float(os.getenv('MARGEN_MIN', 0.20))  # 20%
    app.config['MARGEN_MAX'] = float(os.getenv('MARGEN_MAX', 0.35))  # 35%
    
    # Configuración para el canvas - segmentos prioritarios
    app.config['SEGMENTOS_PRIORITARIOS'] = os.getenv('SEGMENTOS_PRIORITARIOS', 'emprendedor,pequena_empresa').split(',')
    
    # Configuración de paginación
    app.config['ITEMS_PER_PAGE'] = int(os.getenv('ITEMS_PER_PAGE', 10))

    # Crear directorio de uploads si no existe
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    # Inicializar extensiones con la app
    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)  # Habilitar render_as_batch para SQLite
    
    # Configuración de Flask-Login
    login_manager.login_view = "main.login"
    login_manager.login_message = "Por favor inicia sesión para acceder a esta página."
    login_manager.login_message_category = "info"
    login_manager.refresh_view = "main.login"
    login_manager.needs_refresh_message = "Tu sesión ha expirado. Por favor inicia sesión nuevamente."
    login_manager.needs_refresh_message_category = "warning"

    # Registrar blueprints
    from .routes import main_bp
    app.register_blueprint(main_bp)
    
    # Registrar blueprints de API si existen
    try:
        from .api import api_bp
        app.register_blueprint(api_bp, url_prefix='/api')
    except ImportError:
        pass
    
    # Registrar contexto de aplicación para el canvas
    @app.context_processor
    def inject_canvas_data():
        """Inyecta datos del canvas en todas las plantillas"""
        from .models import Canal, ActividadClave
        
        with app.app_context():
            canales = Canal.query.filter_by(activo=True).order_by(Canal.prioridad.desc()).all()
            actividades = ActividadClave.query.filter_by(activo=True).all()
            
            # Métricas del canvas
            canvas_data = {
                'canales_activos': canales,
                'actividades_clave': actividades,
                'segmentos_prioritarios': app.config['SEGMENTOS_PRIORITARIOS'],
                'precio_min_servicio': app.config['PRECIO_MIN_SERVICIO'],
                'precio_max_servicio': app.config['PRECIO_MAX_SERVICIO'],
                'margen_min': app.config['MARGEN_MIN'],
                'margen_max': app.config['MARGEN_MAX'],
                'whatsapp_number': app.config['WHATSAPP_BUSINESS_NUMBER']
            }
            return canvas_data
    
    # Filtros personalizados para plantillas
    @app.template_filter('format_currency')
    def format_currency_filter(value):
        """Formatea un valor como moneda"""
        try:
            return f"${float(value):,.2f}"
        except (ValueError, TypeError):
            return f"${value}"
    
    @app.template_filter('format_percentage')
    def format_percentage_filter(value):
        """Formatea un valor como porcentaje"""
        try:
            return f"{float(value) * 100:.1f}%"
        except (ValueError, TypeError):
            return f"{value}"
    
    @app.template_filter('segmento_display')
    def segmento_display_filter(segmento):
        """Muestra el nombre legible del segmento"""
        segmentos = {
            'emprendedor': 'Emprendedor',
            'pequena_empresa': 'Pequeña Empresa',
            'mediana_empresa': 'Empresa Mediana',
            'independiente': 'Cliente Independiente',
            None: 'Sin definir'
        }
        return segmentos.get(segmento, segmento)
    
    @app.template_filter('estado_display')
    def estado_display_filter(estado):
        """Muestra el nombre legible del estado"""
        estados = {
            'pendiente': 'Pendiente',
            'en_progreso': 'En Progreso',
            'completado': 'Completado',
            'cancelado': 'Cancelado'
        }
        return estados.get(estado, estado)
    
    @app.template_filter('color_estado')
    def color_estado_filter(estado):
        """Devuelve el color Bootstrap para un estado"""
        colores = {
            'pendiente': 'warning',
            'en_progreso': 'primary',
            'completado': 'success',
            'cancelado': 'danger'
        }
        return colores.get(estado, 'secondary')

    # Crear tablas y cargar datos iniciales
    with app.app_context():
        from . import models
        
        # Crear todas las tablas si no existen
        db.create_all()
        
        # Cargar datos iniciales según el canvas
        try:
            models.cargar_datos_iniciales()
            app.logger.info("Datos iniciales del canvas cargados exitosamente")
        except Exception as e:
            app.logger.warning(f"No se pudieron cargar datos iniciales: {str(e)}")
        
        # Verificar si hay al menos un admin
        from .models import User
        admin_exists = User.query.filter_by(role='admin').first()
        if not admin_exists:
            app.logger.warning("No hay usuarios administradores. Crea uno manualmente.")
            
            # Crear un admin por defecto si está en modo desarrollo
            if app.debug:
                admin = User(
                    username='admin',
                    email='admin@electroservices.com',
                    role='admin',
                    tipo='independiente'
                )
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                app.logger.info("Usuario admin creado: admin@electroservices.com / admin123")

    # Manejo de errores
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('error.html', 
                             error_code=404, 
                             error_message="Página no encontrada",
                             error_title="404 - No encontrado"), 404
    
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template('error.html', 
                             error_code=403, 
                             error_message="No tienes permiso para acceder a esta página",
                             error_title="403 - Acceso denegado"), 403
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('error.html', 
                             error_code=500, 
                             error_message="Error interno del servidor",
                             error_title="500 - Error del servidor"), 500
    
    # Importar render_template aquí para usarlo en los handlers de error
    from flask import render_template
    
    return app

# Variables globales para el canvas
def get_canvas_config():
    """Devuelve la configuración del canvas"""
    app = create_app()
    with app.app_context():
        return {
            'segmentos_prioritarios': app.config['SEGMENTOS_PRIORITARIOS'],
            'margen_estimado': f"{app.config['MARGEN_MIN']*100:.0f}-{app.config['MARGEN_MAX']*100:.0f}%",
            'precios_servicios': {
                'min': app.config['PRECIO_MIN_SERVICIO'],
                'max': app.config['PRECIO_MAX_SERVICIO']
            },
            'precios_industriales': {
                'min': app.config['PRECIO_MIN_INDUSTRIAL'],
                'max': app.config['PRECIO_MAX_INDUSTRIAL']
            }
        }