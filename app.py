from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
import os
import requests
import json
from models import db, Usuario, Solicitud  # Asegúrate de importar Solicitud

# Configuración para uploads
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'txt'}
UPLOAD_FOLDER = 'uploads'

app = Flask(__name__)
app.config["SECRET_KEY"] = "clave_super_segura"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///nelly.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Configuración EmailJS - ACTUALIZA ESTOS VALORES CON LOS CORRECTOS
app.config['EMAILJS_PUBLIC_KEY'] = 'TU_PUBLIC_KEY_AQUI'  # Reemplaza con tu public key válida
app.config['EMAILJS_SERVICE_ID'] = 'service_p92apmk'
app.config['EMAILJS_TEMPLATE_ID'] = 'template_ljipzqj'

db.init_app(app)

# Crear directorio de uploads si no existe
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def rol_requerido(roles):
    def decorador(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'rol' not in session:
                return redirect('/login')
            if session['rol'] not in roles:
                return "No tienes permiso para entrar aquí", 403
            return f(*args, **kwargs)
        return wrapper
    return decorador

# RUTAS DE AUTENTICACIÓN
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nombre = request.form['nombre']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        rol = request.form['rol']

        # Verificar si el email ya existe
        if Usuario.query.filter_by(email=email).first():
            return render_template('register.html', error="El email ya está registrado")

        usuario = Usuario(nombre=nombre, email=email, password=password, rol=rol)
        db.session.add(usuario)
        db.session.commit()

        flash('Registro exitoso. Por favor inicia sesión.', 'success')
        return redirect('/login')

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        usuario = Usuario.query.filter_by(email=email).first()

        if usuario and check_password_hash(usuario.password, password):
            session['user_id'] = usuario.id
            session['email'] = usuario.email
            session['rol'] = usuario.rol
            session['nombre'] = usuario.nombre

            # Redirección según rol
            if usuario.rol == "admin":
                return redirect('/admin')
            elif usuario.rol == "empleado":
                return redirect('/empleado')
            else:
                return redirect('/cliente')

        return render_template('login.html', error="Credenciales incorrectas")

    return render_template('login.html')

# RUTAS DE CORREO CON EMAILJS
@app.route('/redactar_correo/<int:solicitud_id>')
@rol_requerido(['admin'])
def redactar_correo(solicitud_id):
    # Obtener la solicitud de la base de datos
    solicitud = Solicitud.query.get_or_404(solicitud_id)
    # Obtener información del cliente
    cliente = Usuario.query.get(solicitud.cliente_id)
    return render_template('redactar_correo.html', 
                         solicitud=solicitud, 
                         cliente=cliente,
                         emailjs_public_key=app.config['EMAILJS_PUBLIC_KEY'],
                         emailjs_service_id=app.config['EMAILJS_SERVICE_ID'],
                         emailjs_template_id=app.config['EMAILJS_TEMPLATE_ID'])

@app.route('/enviar_correo_emailjs', methods=['POST'])
@rol_requerido(['admin'])
def enviar_correo_emailjs():
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['to_email', 'subject', 'message', 'solicitud_id']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Campo requerido faltante: {field}'})
        
        # Preparar datos para EmailJS
        emailjs_data = {
            'service_id': app.config['EMAILJS_SERVICE_ID'],
            'template_id': app.config['EMAILJS_TEMPLATE_ID'],
            'user_id': app.config['EMAILJS_PUBLIC_KEY'],
            'template_params': {
                'to_email': data['to_email'],
                'subject': data['subject'],
                'message': data['message'],
                'from_name': session.get('nombre', 'Administrador'),
                'solicitud_id': str(data['solicitud_id'])
            }
        }
        
        # Enviar correo a través de EmailJS
        response = requests.post(
            'https://api.emailjs.com/api/v1.0/email/send',
            headers={'Content-Type': 'application/json'},
            data=json.dumps(emailjs_data)
        )
        
        if response.status_code == 200:
            # Actualizar estado de la solicitud
            solicitud = Solicitud.query.get(data['solicitud_id'])
            if solicitud:
                solicitud.estado = 'correo_enviado'
                db.session.commit()
            
            return jsonify({'success': True, 'message': 'Correo enviado exitosamente'})
        else:
            return jsonify({'success': False, 'error': f'Error de EmailJS: {response.text}'})
            
    except Exception as e:
        return jsonify({'success': False, 'error': f'Error al enviar el correo: {str(e)}'})

# RUTA ALTERNATIVA CON SMTP (para backup)
@app.route('/enviar_correo_smtp', methods=['POST'])
@rol_requerido(['admin'])
def enviar_correo_smtp():
    try:
        # Obtener datos del formulario
        solicitud_id = request.form.get('solicitud_id')
        cliente_email = request.form.get('cliente_email')
        asunto = request.form.get('asunto')
        mensaje = request.form.get('mensaje')
        
        # Obtener la solicitud para información adicional
        solicitud = Solicitud.query.get(solicitud_id)
        
        if not solicitud:
            flash('Solicitud no encontrada', 'error')
            return redirect(url_for('admin_dashboard'))
        
        # Configuración del correo (usa variables de entorno en producción)
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        port = int(os.getenv('SMTP_PORT', 587))
        sender_email = os.getenv('SMTP_EMAIL', 'tu_email@empresa.com')
        password = os.getenv('SMTP_PASSWORD', 'tu_password')
        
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
                    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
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
        
        # Actualizar estado de la solicitud
        solicitud.estado = 'correo_enviado'
        db.session.commit()
        
        flash('Correo enviado exitosamente', 'success')
        
    except Exception as e:
        flash(f'Error al enviar el correo: {str(e)}', 'error')
    
    return redirect(url_for('admin_dashboard'))

# RUTAS PROTEGIDAS POR ROL
@app.route('/admin')
@rol_requerido(['admin'])
def admin_dashboard():
    usuarios = Usuario.query.all()
    solicitudes = Solicitud.query.all()
    return render_template('admin_dashboard.html', 
                         usuarios=usuarios, 
                         solicitudes=solicitudes,
                         emailjs_public_key=app.config['EMAILJS_PUBLIC_KEY'])

@app.route('/empleado')
@rol_requerido(['empleado', 'admin'])
def empleado_dashboard():
    user_id = session.get('user_id')
    servicios_asignados = Solicitud.query.filter_by(empleado_id=user_id).all()
    return render_template('empleado_dashboard.html', servicios=servicios_asignados)

@app.route('/cliente')
@rol_requerido(['cliente', 'admin'])
def cliente_dashboard():
    user_id = session.get('user_id')
    servicios_cliente = Solicitud.query.filter_by(cliente_id=user_id).all()
    return render_template('cliente_dashboard.html', servicios=servicios_cliente)

# RUTAS ADICIONALES PARA GESTIÓN DE SOLICITUDES
@app.route('/crear_solicitud', methods=['GET', 'POST'])
@rol_requerido(['cliente'])
def crear_solicitud():
    if request.method == 'POST':
        titulo = request.form['titulo']
        descripcion = request.form['descripcion']
        cliente_id = session.get('user_id')
        
        nueva_solicitud = Solicitud(
            titulo=titulo,
            descripcion=descripcion,
            cliente_id=cliente_id,
            estado='pendiente'
        )
        
        db.session.add(nueva_solicitud)
        db.session.commit()
        
        flash('Solicitud creada exitosamente', 'success')
        return redirect('/cliente')
    
    return render_template('crear_solicitud.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Has cerrado sesión exitosamente', 'info')
    return redirect('/login')

# Crear DB si no existe
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)