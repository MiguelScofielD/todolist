from flask import Flask, flash, render_template, request, redirect, url_for
from flask_bootstrap import Bootstrap5
from forms import AddTaskForm, CreateListForm, RegisterForm, LoginForm
from dotenv import load_dotenv
from flask_login import (
    UserMixin,
    login_required,
    login_user,
    LoginManager,
    current_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, Text, ForeignKey
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import os

load_dotenv()  # Load environment variables from .env file

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("YOUR_SECRET_KEY")
bootstrap = Bootstrap5(app)

# Configure Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)


class Base(DeclarativeBase):
    pass


@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, int(user_id))


#### Database setup ####
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
db = SQLAlchemy(model_class=Base)
db.init_app(app)


class User(db.Model, UserMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(1000), nullable=False)

    todolists: Mapped[list["TodoList"]] = relationship(
        "TodoList",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class TodoList(db.Model):
    __tablename__ = "todolists"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    user: Mapped["User"] = relationship("User", back_populates="todolists")
    tasks: Mapped[list["Task"]] = relationship(
        "Task", back_populates="todolist", cascade="all, delete-orphan"
    )


class Task(db.Model):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    todolist_id: Mapped[int] = mapped_column(Integer, ForeignKey("todolists.id"))
    todolist: Mapped["TodoList"] = relationship("TodoList", back_populates="tasks")


with app.app_context():
    db.create_all()


@app.route("/")
def index():

    if current_user.is_authenticated:

        return render_template("index.html", todolists=current_user.todolists)

    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if db.session.execute(
            db.select(User).where(User.email == form.email.data)
        ).scalar():
            flash("You've already signed up with that email, log in instead!")
            return redirect(url_for("login"))
        hashed_password = generate_password_hash(
            form.password.data, method="pbkdf2:sha256", salt_length=8
        )
        new_user = User(
            email=form.email.data,
            password=hashed_password,
            name=form.name.data,
        )
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for("index"))
    return render_template("sign-up.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data
        password = form.password.data
        user = db.session.execute(db.select(User).where(User.email == email)).scalar()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("index"))
        else:
            flash("Invalid email or password.")
    return render_template("login.html", form=form)


@app.route("/new-list", methods=["GET", "POST"])
@login_required
def create_list():

    form = CreateListForm()

    if form.validate_on_submit():

        new_list = TodoList(name=form.name.data, user=current_user)

        db.session.add(new_list)
        db.session.commit()

        return redirect(url_for("index"))

    return render_template("create_list.html", form=form)


@app.route("/list/<int:list_id>", methods=["GET", "POST"])
@login_required
def view_list(list_id):

    current_list = db.get_or_404(TodoList, list_id)

    # segurança
    if current_list.user != current_user:
        flash("Access denied.")
        return redirect(url_for("index"))

    form = AddTaskForm()

    if form.validate_on_submit():

        task = Task(name=form.name.data, todolist=current_list)

        db.session.add(task)
        db.session.commit()

        return redirect(url_for("view_list", list_id=list_id))

    return render_template(
        "tasks.html",
        todolists=current_user.todolists,
        current_list=current_list,
        form=form,
    )


if __name__ == "__main__":
    app.run(debug=True)
