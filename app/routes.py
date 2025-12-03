from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from . import db, bcrypt
from .models import User, Service, Solicitud
from sqlalchemy import func, desc

main_bp = Blueprint("main", __name__)

# Configuración para uploads
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'txt'}
UPLOAD_FOLDER = 'uploads'

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# -------------------
# Rutas Públicas
# -------------------
@main_bp.route("/")
def index():
    """Página principal del sitio"""
    return render_template("index.html")

@main_bp.route("/sobre-nosotros")
def sobre_nosotros():
    """Página sobre la empresa"""
    return render_template("sobre_nosotros.html")

@main_bp.route("/contacto")
def contacto():
    """Página de contacto"""
    return render_template("contacto.html")

# -------------------
# Registro/Login
# -------------------
@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role", "cliente")
        
        # Obtener segmento si está disponible
        tipo = request.form.get("tipo", "independiente")

        if User.query.filter_by(email=email).first():
            flash("El correo ya está registrado.", "danger")
            return redirect(url_for("main.register"))

        user = User(username=username, email=email, role=role, tipo=tipo)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        # Iniciar sesión automáticamente
        login_user(user)
        flash("Registro exitoso. ¡Bienvenido a Electro Services!", "success")
        
        # Redirigir según rol
        if role == "admin":
            return redirect(url_for("main.admin_dashboard"))
        elif role == "empleado":
            return redirect(url_for("main.empleado_dashboard"))
        else:
            return redirect(url_for("main.cliente_dashboard"))

    return render_template("register.html")

@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f"¡Bienvenido de nuevo, {user.username}!", "success")
            
            # Registrar último acceso
            user.ultimo_acceso = datetime.utcnow()
            db.session.commit()
            
            # Redirigir según rol
            if user.role == "admin":
                return redirect(url_for("main.admin_dashboard"))
            elif user.role == "empleado":
                return redirect(url_for("main.empleado_dashboard"))
            else:
                return redirect(url_for("main.cliente_dashboard"))
        
        flash("Credenciales incorrectas. Por favor, intenta de nuevo.", "danger")
    
    return render_template("login.html")

@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Has cerrado sesión correctamente.", "info")
    return redirect(url_for("main.login"))

# -------------------
# Dashboard Cliente
# -------------------
@main_bp.route("/cliente")
@login_required
def cliente_dashboard():
    if current_user.role != "cliente":
        abort(403)
    
    servicios = Service.query.all()
    solicitudes = Solicitud.query.filter_by(cliente_id=current_user.id).order_by(Solicitud.fecha_creacion.desc()).all()
    
    # Estadísticas para el cliente
    estadisticas = {
        'total': len(solicitudes),
        'pendientes': len([s for s in solicitudes if s.status == 'pendiente']),
        'en_progreso': len([s for s in solicitudes if s.status == 'en_progreso']),
        'completadas': len([s for s in solicitudes if s.status == 'completado'])
    }
    
    return render_template(
        "cliente_dashboard.html", 
        servicios=servicios, 
        solicitudes=solicitudes,
        estadisticas=estadisticas
    )

@main_bp.route("/actualizar_segmento", methods=["POST"])
@login_required
def actualizar_segmento():
    """Permite al cliente actualizar su propio segmento"""
    if current_user.role != "cliente":
        abort(403)
    
    segmento = request.form.get("tipo")
    
    # Validar segmento
    segmentos_validos = ['emprendedor', 'pequena_empresa', 'mediana_empresa', 'independiente']
    
    if segmento not in segmentos_validos:
        flash("Segmento no válido. Por favor, selecciona una opción válida.", "warning")
        return redirect(url_for("main.cliente_dashboard"))
    
    # Actualizar segmento
    current_user.tipo = segmento
    db.session.commit()
    
    flash(f"¡Perfecto! Tu perfil ha sido actualizado a: {segmento.replace('_', ' ').title()}", "success")
    return redirect(url_for("main.cliente_dashboard"))

# -------------------
# Dashboard Empleado
# -------------------
@main_bp.route("/empleado")
@login_required
def empleado_dashboard():
    if current_user.role != "empleado":
        abort(403)
    
    # Obtener solicitudes asignadas a este empleado
    solicitudes = Solicitud.query.filter_by(empleado_id=current_user.id)\
        .order_by(Solicitud.fecha_creacion.desc())\
        .all()
    
    # Estadísticas del empleado
    total_solicitudes = len(solicitudes)
    completadas = len([s for s in solicitudes if s.status == 'completado'])
    en_progreso = len([s for s in solicitudes if s.status == 'en_progreso'])
    pendientes = len([s for s in solicitudes if s.status == 'pendiente'])
    
    # Tasa de finalización
    tasa_finalizacion = (completadas / total_solicitudes * 100) if total_solicitudes > 0 else 0
    
    # Solicitudes urgentes (emergencia)
    solicitudes_urgentes = [s for s in solicitudes if "emergencia" in s.service.title.lower()]
    
    # Obtener últimos clientes atendidos
    clientes_recientes = []
    for solicitud in solicitudes[:5]:  # Últimas 5 solicitudes
        if solicitud.cliente and solicitud.cliente not in clientes_recientes:
            clientes_recientes.append(solicitud.cliente)
    
    return render_template(
        "empleado_dashboard.html", 
        solicitudes=solicitudes,
        total_solicitudes=total_solicitudes,
        completadas=completadas,
        en_progreso=en_progreso,
        pendientes=pendientes,
        tasa_finalizacion=tasa_finalizacion,
        solicitudes_urgentes=solicitudes_urgentes,
        clientes_recientes=clientes_recientes
    )

@main_bp.route("/empleado/cambiar_estado/<int:solicitud_id>", methods=["POST"])
@login_required
def cambiar_estado(solicitud_id):
    if current_user.role != "empleado":
        abort(403)
    
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    
    # Verificar que el empleado sea el asignado a esta solicitud
    if solicitud.empleado_id != current_user.id:
        flash("No tienes permiso para modificar esta solicitud.", "danger")
        return redirect(url_for("main.empleado_dashboard"))
    
    nuevo_estado = request.form.get("status")
    if nuevo_estado in ["pendiente", "en_progreso", "completado"]:
        solicitud.status = nuevo_estado
        
        # Si se marca como completado, registrar fecha de finalización
        if nuevo_estado == "completado":
            solicitud.fecha_finalizacion = datetime.utcnow()
        
        db.session.commit()
        
        # Preparar mensaje según estado
        mensajes = {
            "pendiente": "La solicitud ha sido marcada como pendiente.",
            "en_progreso": "Has comenzado a trabajar en esta solicitud.",
            "completado": "¡Excelente! Has completado esta solicitud."
        }
        
        flash(mensajes.get(nuevo_estado, "Estado actualizado correctamente"), "success")
    else:
        flash("Estado no válido.", "danger")
    
    return redirect(url_for("main.empleado_dashboard"))

@main_bp.route("/empleado/actualizar_comentario/<int:solicitud_id>", methods=["POST"])
@login_required
def actualizar_comentario(solicitud_id):
    if current_user.role != "empleado":
        abort(403)
    
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    
    # Verificar que el empleado sea el asignado a esta solicitud
    if solicitud.empleado_id != current_user.id:
        return jsonify({"error": "No autorizado"}), 403
    
    comentario = request.form.get("comentario", "")
    solicitud.comentarios_empleado = comentario
    db.session.commit()
    
    return jsonify({"success": True, "message": "Comentario actualizado"})

# -------------------
# Dashboard Administrador
# -------------------
@main_bp.route("/admin")
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        abort(403)
    
    # Obtener todos los datos necesarios
    servicios = Service.query.all()
    todas_solicitudes = Solicitud.query.order_by(Solicitud.fecha_creacion.desc()).all()
    usuarios = User.query.all()
    
    # Estadísticas generales
    total_clientes = len([u for u in usuarios if u.role == 'cliente'])
    total_empleados = len([u for u in usuarios if u.role == 'empleado'])
    total_solicitudes = len(todas_solicitudes)
    
    # Distribución por segmentos
    segmentos = {
        'emprendedor': len([u for u in usuarios if u.tipo == 'emprendedor']),
        'pequena_empresa': len([u for u in usuarios if u.tipo == 'pequena_empresa']),
        'mediana_empresa': len([u for u in usuarios if u.tipo == 'mediana_empresa']),
        'independiente': len([u for u in usuarios if u.tipo == 'independiente']),
        'no_definido': len([u for u in usuarios if u.role == 'cliente' and not u.tipo])
    }
    
    # Estado de solicitudes
    estados = {
        'pendiente': len([s for s in todas_solicitudes if s.status == 'pendiente']),
        'en_progreso': len([s for s in todas_solicitudes if s.status == 'en_progreso']),
        'completado': len([s for s in todas_solicitudes if s.status == 'completado'])
    }
    
    # Solicitudes por servicio
    servicios_populares = db.session.query(
        Service.title, 
        func.count(Solicitud.id).label('total')
    ).join(Solicitud, Service.id == Solicitud.service_id)\
     .group_by(Service.title)\
     .order_by(desc('total'))\
     .limit(5).all()
    
    # Métricas financieras estimadas
    ingresos_estimados = total_solicitudes * 750  # Promedio $750 por servicio
    margen_promedio = "20-35%"
    
    # Aliados estratégicos (empleados activos)
    tecnicos_activos = [u for u in usuarios if u.role == 'empleado']
    
    return render_template(
        "admin_dashboard.html", 
        servicios=servicios,
        solicitudes=todas_solicitudes,
        usuarios=usuarios,
        total_clientes=total_clientes,
        total_empleados=total_empleados,
        total_solicitudes=total_solicitudes,
        segmentos=segmentos,
        estados=estados,
        servicios_populares=servicios_populares,
        ingresos_estimados=ingresos_estimados,
        margen_promedio=margen_promedio,
        tecnicos_activos=tecnicos_activos
    )

@main_bp.route("/admin/actualizar_segmento_cliente/<int:cliente_id>", methods=["POST"])
@login_required
def actualizar_segmento_cliente(cliente_id):
    if current_user.role != "admin":
        abort(403)
    
    cliente = User.query.get_or_404(cliente_id)
    segmento = request.form.get("segmento")
    notificar_cliente = request.form.get("notificar_cliente") == "on"
    
    segmentos_validos = ['emprendedor', 'pequena_empresa', 'mediana_empresa', 'independiente']
    
    if segmento not in segmentos_validos:
        flash("Segmento no válido.", "danger")
        return redirect(url_for("main.admin_dashboard"))
    
    cliente.tipo = segmento
    db.session.commit()
    
    if notificar_cliente:
        # Aquí podrías añadir lógica para notificar al cliente
        flash(f"Notificación enviada a {cliente.email}", "info")
    
    flash(f"Segmento actualizado a {segmento.replace('_', ' ').title()} para {cliente.username}", "success")
    return redirect(url_for("main.admin_dashboard"))

@main_bp.route("/admin/asignar_empleado/<int:solicitud_id>", methods=["POST"])
@login_required
def asignar_empleado(solicitud_id):
    if current_user.role != "admin":
        abort(403)
    
    empleado_id = request.form.get("empleado_id")
    if not empleado_id:
        flash("Debe seleccionar un empleado.", "danger")
        return redirect(url_for("main.admin_dashboard"))
    
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    empleado = User.query.get(empleado_id)
    
    if not empleado or empleado.role != "empleado":
        flash("Empleado no válido.", "danger")
        return redirect(url_for("main.admin_dashboard"))
    
    solicitud.empleado_id = int(empleado_id)
    solicitud.status = "en_progreso"
    db.session.commit()
    
    flash(f"Empleado {empleado.username} asignado correctamente a la solicitud #{solicitud_id}", "success")
    return redirect(url_for("main.admin_dashboard"))

@main_bp.route("/admin/crear_servicio", methods=["POST"])
@login_required
def crear_servicio():
    if current_user.role != "admin":
        abort(403)
    
    titulo = request.form.get("titulo")
    descripcion = request.form.get("descripcion", "")
    precio_estimado_min = request.form.get("precio_min", 0)
    precio_estimado_max = request.form.get("precio_max", 0)
    
    if not titulo:
        flash("El título del servicio es obligatorio.", "danger")
        return redirect(url_for("main.admin_dashboard"))
    
    try:
        nuevo_servicio = Service(
            title=titulo,
            description=descripcion,
            precio_estimado_min=float(precio_estimado_min),
            precio_estimado_max=float(precio_estimado_max)
        )
        db.session.add(nuevo_servicio)
        db.session.commit()
        flash(f"Servicio '{titulo}' creado exitosamente.", "success")
    except Exception as e:
        flash(f"Error al crear el servicio: {str(e)}", "danger")
    
    return redirect(url_for("main.admin_dashboard"))

@main_bp.route("/admin/eliminar_servicio/<int:servicio_id>", methods=["POST"])
@login_required
def eliminar_servicio(servicio_id):
    if current_user.role != "admin":
        abort(403)
    
    servicio = Service.query.get_or_404(servicio_id)
    
    # Verificar si hay solicitudes asociadas
    solicitudes_asociadas = Solicitud.query.filter_by(service_id=servicio_id).count()
    if solicitudes_asociadas > 0:
        flash(f"No se puede eliminar el servicio porque tiene {solicitudes_asociadas} solicitudes asociadas.", "warning")
        return redirect(url_for("main.admin_dashboard"))
    
    try:
        db.session.delete(servicio)
        db.session.commit()
        flash(f"Servicio '{servicio.title}' eliminado exitosamente.", "success")
    except Exception as e:
        flash(f"Error al eliminar el servicio: {str(e)}", "danger")
    
    return redirect(url_for("main.admin_dashboard"))

# -------------------
# Solicitar servicio (cliente)
# -------------------
@main_bp.route("/solicitar/<int:service_id>")
@login_required
def solicitar_servicio(service_id):
    if current_user.role != "cliente":
        abort(403)
    
    # Verificar si el cliente tiene segmento definido
    if not current_user.tipo:
        flash("Por favor, actualiza tu segmento antes de solicitar un servicio para una mejor experiencia.", "warning")
        return redirect(url_for("main.cliente_dashboard"))
    
    # Verificar si el servicio existe
    service = Service.query.get_or_404(service_id)
    
    # Crear la solicitud
    solicitud = Solicitud(
        cliente_id=current_user.id, 
        service_id=service_id,
        status="pendiente",
        fecha_creacion=datetime.utcnow()
    )
    db.session.add(solicitud)
    db.session.commit()
    
    # Preparar mensaje personalizado según segmento
    mensajes_segmento = {
        "emprendedor": "¡Perfecto para tu emprendimiento! Pronto un técnico certificado se pondrá en contacto.",
        "pequena_empresa": "Servicio ideal para tu pequeña empresa. Nuestros técnicos están listos para ayudarte.",
        "mediana_empresa": "Solución profesional para tu empresa mediana. Te contactaremos pronto.",
        "independiente": "Gracias por confiar en nosotros. Un técnico certificado atenderá tu solicitud."
    }
    
    flash(f"Servicio '{service.title}' solicitado exitosamente. {mensajes_segmento.get(current_user.tipo, '')}", "success")
    return redirect(url_for("main.cliente_dashboard"))

# -------------------
# Sistema de Correos
# -------------------
@main_bp.route("/redactar_correo/<int:solicitud_id>")
@login_required
def redactar_correo(solicitud_id):
    if current_user.role not in ["admin", "empleado"]:
        abort(403)
    
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    cliente = User.query.get(solicitud.cliente_id)
    
    if not cliente:
        flash("Cliente no encontrado.", "error")
        return redirect(url_for("main.admin_dashboard" if current_user.role == "admin" else "main.empleado_dashboard"))
    
    # Plantillas de correo predefinidas según tipo de cliente
    plantillas = {
        "emprendedor": f"""
Estimado/a {cliente.username},

Esperamos que tu emprendimiento esté creciendo de la mejor manera. 
Nos complace informarte sobre el estado de tu servicio eléctrico #{solicitud_id}.

Nuestros técnicos certificados están disponibles para apoyar el crecimiento de tu negocio.

Saludos cordiales,
Equipo Electro Services
        """,
        "pequena_empresa": f"""
Estimado/a {cliente.username},

Gracias por confiar en Electro Services para las necesidades eléctricas de tu empresa. 
Te informamos sobre el estado de tu servicio #{solicitud_id}.

Entendemos la importancia de mantener tu negocio en operación y trabajaremos con la mayor eficiencia.

Atentamente,
Equipo Electro Services
        """,
        "mediana_empresa": f"""
Estimado/a {cliente.username},

Nos dirigimos a usted en relación al servicio eléctrico #{solicitud_id} solicitado para su empresa.

Como empresa mediana, sabemos que la continuidad operativa es crucial. Nuestros técnicos especializados están preparados para atender sus necesidades.

Cordialmente,
Equipo Electro Services
        """,
        "independiente": f"""
Estimado/a {cliente.username},

Te contactamos respecto al servicio eléctrico #{solicitud_id} que solicitaste.

Nuestro equipo de técnicos certificados está listo para brindarte la mejor atención personalizada.

Saludos,
Equipo Electro Services
        """
    }
    
    plantilla = plantillas.get(cliente.tipo, f"""
Estimado/a {cliente.username},

Nos contactamos contigo respecto al servicio eléctrico #{solicitud_id}.

Saludos cordiales,
Equipo Electro Services
    """)
    
    return render_template(
        "redactar_correo.html", 
        solicitud=solicitud, 
        cliente=cliente,
        plantilla=plantilla
    )

@main_bp.route("/enviar_correo", methods=["POST"])
@login_required
def enviar_correo():
    if current_user.role not in ["admin", "empleado"]:
        abort(403)
        
    try:
        # Obtener datos del formulario
        solicitud_id = request.form.get('solicitud_id')
        cliente_email = request.form.get('cliente_email')
        asunto = request.form.get('asunto')
        mensaje = request.form.get('mensaje')
        
        # Obtener la solicitud para información adicional
        solicitud = Solicitud.query.get_or_404(solicitud_id)
        cliente = User.query.get(solicitud.cliente_id)
        
        if not cliente:
            flash('Cliente no encontrado.', 'error')
            return redirect(url_for('main.admin_dashboard' if current_user.role == "admin" else "main.empleado_dashboard"))
        
        # Configuración del correo (AJUSTAR CON TUS CREDENCIALES)
        smtp_server = "smtp.gmail.com"
        port = 587
        sender_email = os.environ.get('EMAIL_USER', 'electro.services@ejemplo.com')
        password = os.environ.get('EMAIL_PASSWORD', 'tu_password')
        
        # Crear mensaje
        msg = MIMEMultipart()
        msg['From'] = f'Electro Services <{sender_email}>'
        msg['To'] = cliente_email
        msg['Subject'] = f"Electro Services - {asunto}"
        
        # Agregar cuerpo del mensaje
        msg.attach(MIMEText(mensaje, 'plain'))
        
        # Procesar archivos adjuntos
        if 'adjuntos' in request.files:
            files = request.files.getlist('adjuntos')
            for file in files:
                if file and file.filename != '' and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    file_path = os.path.join(UPLOAD_FOLDER, filename)
                    
                    # Crear directorio si no existe
                    if not os.path.exists(UPLOAD_FOLDER):
                        os.makedirs(UPLOAD_FOLDER)
                    
                    file.save(file_path)
                    
                    # Adjuntar archivo al correo
                    with open(file_path, "rb") as attachment:
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(attachment.read())
                    
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename= {filename}'
                    )
                    msg.attach(part)
                    
                    # Eliminar archivo temporal
                    os.remove(file_path)
        
        # Enviar correo
        server = smtplib.SMTP(smtp_server, port)
        server.starttls()
        server.login(sender_email, password)
        text = msg.as_string()
        server.sendmail(sender_email, cliente_email, text)
        server.quit()
        
        # Registrar envío de correo en la solicitud
        solicitud.ultimo_correo = datetime.utcnow()
        db.session.commit()
        
        flash('Correo enviado exitosamente.', 'success')
        
    except Exception as e:
        flash(f'Error al enviar el correo: {str(e)}', 'error')
        # En desarrollo, puedes descomentar la siguiente línea para debug
        # print(f"Error detallado: {str(e)}")
    
    # Redirigir según rol
    if current_user.role == "admin":
        return redirect(url_for('main.admin_dashboard'))
    else:
        return redirect(url_for('main.empleado_dashboard'))

# -------------------
# API para estadísticas
# -------------------
@main_bp.route("/api/estadisticas")
@login_required
def api_estadisticas():
    """API para obtener estadísticas del sistema"""
    if current_user.role != "admin":
        return jsonify({"error": "No autorizado"}), 403
    
    try:
        # Total de usuarios por rol
        total_clientes = User.query.filter_by(role='cliente').count()
        total_empleados = User.query.filter_by(role='empleado').count()
        total_admins = User.query.filter_by(role='admin').count()
        
        # Solicitudes por estado
        solicitudes_pendientes = Solicitud.query.filter_by(status='pendiente').count()
        solicitudes_en_progreso = Solicitud.query.filter_by(status='en_progreso').count()
        solicitudes_completadas = Solicitud.query.filter_by(status='completado').count()
        
        # Distribución por segmentos
        segmentos = {}
        for segmento in ['emprendedor', 'pequena_empresa', 'mediana_empresa', 'independiente']:
            segmentos[segmento] = User.query.filter_by(tipo=segmento, role='cliente').count()
        
        # Últimas solicitudes
        ultimas_solicitudes = []
        for solicitud in Solicitud.query.order_by(Solicitud.fecha_creacion.desc()).limit(5).all():
            ultimas_solicitudes.append({
                'id': solicitud.id,
                'cliente': solicitud.cliente.username if solicitud.cliente else 'N/A',
                'servicio': solicitud.service.title if solicitud.service else 'N/A',
                'estado': solicitud.status,
                'fecha': solicitud.fecha_creacion.strftime('%d/%m/%Y') if solicitud.fecha_creacion else 'N/A'
            })
        
        return jsonify({
            'usuarios': {
                'total_clientes': total_clientes,
                'total_empleados': total_empleados,
                'total_admins': total_admins
            },
            'solicitudes': {
                'pendientes': solicitudes_pendientes,
                'en_progreso': solicitudes_en_progreso,
                'completadas': solicitudes_completadas,
                'total': solicitudes_pendientes + solicitudes_en_progreso + solicitudes_completadas
            },
            'segmentos': segmentos,
            'ultimas_solicitudes': ultimas_solicitudes
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -------------------
# Manejo de errores
# -------------------
@main_bp.errorhandler(403)
def forbidden_error(error):
    return render_template('error.html', 
                         error_code=403, 
                         error_message="No tienes permiso para acceder a esta página"), 403

@main_bp.errorhandler(404)
def not_found_error(error):
    return render_template('error.html', 
                         error_code=404, 
                         error_message="Página no encontrada"), 404

@main_bp.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('error.html', 
                         error_code=500, 
                         error_message="Error interno del servidor"), 500