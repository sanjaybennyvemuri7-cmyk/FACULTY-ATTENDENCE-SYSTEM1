from datetime import date, datetime

from sqlalchemy import UniqueConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.String(20), primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    branch = db.Column(db.String(100), nullable=False)
    hod_name = db.Column(db.String(100), nullable=False)
    faculty = db.relationship("Faculty", back_populates="department")
    subjects = db.relationship("Subject", back_populates="department")


class Faculty(db.Model):
    __tablename__ = "faculty"

    id = db.Column(db.String(20), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    department_id = db.Column(db.String(20), db.ForeignKey("departments.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Absent")
    initials = db.Column(db.String(10), nullable=False)
    avatar = db.Column(db.String(30), nullable=False, default="lavender")

    department = db.relationship("Department", back_populates="faculty")
    user = db.relationship("User", back_populates="faculty", uselist=False)
    attendance = db.relationship("Attendance", back_populates="faculty", cascade="all, delete-orphan")
    profile = db.relationship(
        "FacultyProfile",
        back_populates="faculty",
        uselist=False,
        cascade="all, delete-orphan",
    )
    subjects = db.relationship("Subject", back_populates="faculty")


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    faculty_id = db.Column(db.String(20), db.ForeignKey("faculty.id"), nullable=True)

    faculty = db.relationship("Faculty", back_populates="user")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Subject(db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.String(20), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    department_id = db.Column(db.String(20), db.ForeignKey("departments.id"), nullable=False)
    faculty_id = db.Column(db.String(20), db.ForeignKey("faculty.id"), nullable=True)

    department = db.relationship("Department", back_populates="subjects")
    faculty = db.relationship("Faculty", back_populates="subjects")


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("faculty_id", "attendance_date", name="uq_faculty_attendance_date"),)

    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.String(20), db.ForeignKey("faculty.id"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    check_in = db.Column(db.String(8), nullable=True)
    check_out = db.Column(db.String(8), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="Absent")

    faculty = db.relationship("Faculty", back_populates="attendance")


class FacultyProfile(db.Model):
    __tablename__ = "faculty_profiles"

    faculty_id = db.Column(db.String(20), db.ForeignKey("faculty.id"), primary_key=True)
    phone = db.Column(db.String(30), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    date_of_birth = db.Column(db.String(10), nullable=True)
    emergency_contact = db.Column(db.String(100), nullable=True)
    qualification = db.Column(db.String(120), nullable=True)
    designation = db.Column(db.String(100), nullable=True)
    gender = db.Column(db.String(30), nullable=True)

    faculty = db.relationship("Faculty", back_populates="profile")


class HODProfile(db.Model):
    __tablename__ = "hod_profiles"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    department_id = db.Column(db.String(20), db.ForeignKey("departments.id"), nullable=False)


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"

    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.String(20), db.ForeignKey("faculty.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    faculty = db.relationship("Faculty")


def seed_database():
    if Department.query.first():
        return

    departments = [
        Department(id="DEP-01", name="Computer Science", branch="Computer Science & Engineering", hod_name="Arjun Kumar"),
        Department(id="DEP-02", name="Mathematics", branch="Science", hod_name="Meera Shah"),
        Department(id="DEP-03", name="Physics", branch="Science", hod_name="Vikas Rao"),
    ]
    db.session.add_all(departments)

    faculty = [
        Faculty(id="FAC-001", name="Sarah Mitchell", department_id="DEP-01", status="Present", initials="SM", avatar="lavender"),
        Faculty(id="FAC-024", name="Robert James", department_id="DEP-02", status="Present", initials="RJ", avatar="peach"),
        Faculty(id="FAC-042", name="Emily Parker", department_id="DEP-03", status="On Leave", initials="EP", avatar="blue-avatar"),
        Faculty(id="FAC-018", name="David Wilson", department_id="DEP-01", status="Absent", initials="DW", avatar="green-avatar"),
    ]
    db.session.add_all(faculty)

    hod = User(name="Arjun Kumar", email="hod@college.edu", role="hod")
    hod.set_password("hod123")
    admin = User(name="System Admin", email="admin@college.edu", role="admin")
    admin.set_password("admin123")
    sarah = User(name="Sarah Mitchell", email="sarah@college.edu", role="faculty", faculty_id="FAC-001")
    sarah.set_password("faculty123")
    robert = User(name="Robert James", email="robert@college.edu", role="faculty", faculty_id="FAC-024")
    robert.set_password("faculty123")
    db.session.add_all([hod, admin, sarah, robert])

    db.session.add_all([
        Subject(id="SUB-101", name="Data Structures", code="CS201", department_id="DEP-01", faculty_id="FAC-001"),
        Subject(id="SUB-102", name="Database Systems", code="CS301", department_id="DEP-01", faculty_id="FAC-024"),
    ])

    today = date.today()
    db.session.add_all([
        Attendance(faculty_id="FAC-001", attendance_date=today, check_in="08:52 AM", check_out="04:30 PM", status="Present"),
        Attendance(faculty_id="FAC-024", attendance_date=today, check_in="09:05 AM", check_out=None, status="Present"),
        Attendance(faculty_id="FAC-042", attendance_date=today, status="On Leave"),
        Attendance(faculty_id="FAC-018", attendance_date=today, status="Absent"),
    ])
    db.session.commit()
