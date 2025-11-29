from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from . import db, bcrypt
from .models import User, Service, Solicitud

main_bp = Blueprint("main", __name__)

# Configuración para uploads
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'txt'}
UPLOAD_FOLDER = 'uploads'

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# -------------------
# Registro/Login
# -------------------
@main_bp.route("/")
def index():
    return render_template("index.html")

@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")

        if User.query.filter_by(email=email).first():
            flash("El correo ya está registrado.", "danger")
            return redirect(url_for("main.register"))

        user = User(username=username, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Registro exitoso", "success")
        return redirect(url_for("main.login"))

    return render_template("register.html")

@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            if user.role == "admin":
                return redirect(url_for("main.admin_dashboard"))
            elif user.role == "empleado":
                return redirect(url_for("main.empleado_dashboard"))
            else:
                return redirect(url_for("main.cliente_dashboard"))
        flash("Credenciales incorrectas", "danger")
    return render_template("login.html")

@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.login"))

# -------------------
# Dashboards según rol
# -------------------
@main_bp.route("/admin")
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        return "No autorizado", 403
    servicios = Service.query.all()
    solicitudes = Solicitud.query.all()
    usuarios = User.query.all()  # necesario para asignar empleados
    return render_template("admin_dashboard.html", servicios=servicios, solicitudes=solicitudes, usuarios=usuarios)

@main_bp.route("/empleado")
@login_required
def empleado_dashboard():
    if current_user.role not in ["empleado", "admin"]:
        return "No autorizado", 403
    servicios = Service.query.filter_by(category="empleado").all()
    solicitudes = Solicitud.query.filter_by(empleado_id=current_user.id).all()
    return render_template("empleado_dashboard.html", servicios=servicios, solicitudes=solicitudes)

@main_bp.route("/cliente")
@login_required
def cliente_dashboard():
    if current_user.role not in ["cliente", "admin"]:
        return "No autorizado", 403
    servicios = Service.query.filter_by(category="cliente").all()
    solicitudes = Solicitud.query.filter_by(cliente_id=current_user.id).all()
    return render_template("cliente_dashboard.html", servicios=servicios, solicitudes=solicitudes)

# -------------------
# Solicitar servicio (cliente)
# -------------------
@main_bp.route("/solicitar/<int:service_id>")
@login_required
def solicitar_servicio(service_id):
    if current_user.role != "cliente":
        return "No autorizado", 403
    solicitud = Solicitud(cliente_id=current_user.id, service_id=service_id)
    db.session.add(solicitud)
    db.session.commit()
    flash("Servicio solicitado", "success")
    return redirect(url_for("main.cliente_dashboard"))

# -------------------
# Asignar empleado a solicitud (admin)
# -------------------
@main_bp.route("/asignar/<int:solicitud_id>", methods=["POST"])
@login_required
def asignar_empleado(solicitud_id):
    if current_user.role != "admin":
        return "No autorizado", 403
    empleado_id = request.form.get("empleado_id")
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    solicitud.empleado_id = int(empleado_id)
    solicitud.status = "en_progreso"
    db.session.commit()
    flash("Empleado asignado correctamente", "success")
    return redirect(url_for("main.admin_dashboard"))

# -------------------
# Cambiar estado de solicitud (empleado)
# -------------------
@main_bp.route("/cambiar_estado/<int:solicitud_id>", methods=["POST"])
@login_required
def cambiar_estado(solicitud_id):
    if current_user.role != "empleado":
        return "No autorizado", 403
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    solicitud.status = request.form["status"]
    db.session.commit()
    flash("Estado actualizado", "success")
    return redirect(url_for("main.empleado_dashboard"))

# -------------------
# Sistema de Correos (Admin)
# -------------------
@main_bp.route("/redactar_correo/<int:solicitud_id>")
@login_required
def redactar_correo(solicitud_id):
    if current_user.role != "admin":
        return "No autorizado", 403
    
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    # Obtener el cliente asociado a la solicitud
    cliente = User.query.get(solicitud.cliente_id)
    
    return render_template("redactar_correo.html", solicitud=solicitud, cliente=cliente)

@main_bp.route("/enviar_correo", methods=["POST"])
@login_required
def enviar_correo():
    if current_user.role != "admin":
        return "No autorizado", 403
        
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
            flash('Cliente no encontrado', 'error')
            return redirect(url_for('main.admin_dashboard'))
        
        # Configuración del correo (deberías usar variables de entorno en producción)
        smtp_server = "smtp.gmail.com"  # Cambiar según tu proveedor
        port = 587
        sender_email = "tu_empresa@gmail.com"  # Configurar en variables de entorno
        password = "tu_password_app"  # Configurar en variables de entorno
        
        # Crear mensaje
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = cliente_email
        msg['Subject'] = asunto
        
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
        
        flash('Correo enviado exitosamente', 'success')
        
    except Exception as e:
        flash(f'Error al enviar el correo: {str(e)}', 'error')
        # En desarrollo, puedes descomentar la siguiente línea para debug
        # print(f"Error detallado: {str(e)}")
    
    return redirect(url_for('main.admin_dashboard'))