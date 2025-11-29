from app import create_app, db
from app.models import User

app = create_app()

with app.app_context():
    users = User.query.all()
    print("Usuarios registrados:")
    for u in users:
        print(f"- ID: {u.id}, username: {u.username}, email: {u.email}")
