from flask_wtf import FlaskForm
from wtforms import DateTimeLocalField, PasswordField, SelectMultipleField, StringField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

from .models import utcnow


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=40)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password")])


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired()])


class EventForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(min=3, max=120)])
    description = TextAreaField("Description", validators=[DataRequired(), Length(min=10, max=2000)])
    location = StringField("Location", validators=[Optional(), Length(max=120)])

    start_time = DateTimeLocalField(
        "Start time (optional)",
        format="%Y-%m-%dT%H:%M",
        validators=[Optional()],
    )

    tags = SelectMultipleField("Tags", coerce=int, validators=[DataRequired(message="Select at least one tag")])

    def validate_start_time(self, field):
        if field.data is None:
            return
        # DateTimeLocalField produces naive datetime; utcnow() is naive UTC
        if field.data < utcnow():
            raise ValidationError("Start time must be in the future.")
