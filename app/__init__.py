
import calendar
import re
from datetime import date, datetime
from flask import Flask, render_template, request, jsonify, session, redirect
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text, or_
from sqlalchemy.exc import SQLAlchemyError

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)

    app.config.from_object("config.Config")
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = "faculty-attendance-development-key"

    db.init_app(app)
    from app.models import (
        Attendance,
        Department,
        Faculty,
        FacultyProfile,
        HODProfile,
        LeaveRequest,
        Subject,
        User,
        seed_database,
    )

    with app.app_context():
        db.create_all()
        seed_database()
        for person in Faculty.query.all():
            if not person.profile:
                db.session.add(FacultyProfile(faculty_id=person.id))
        seeded_hod = User.query.filter_by(role="hod").first()
        if seeded_hod and not HODProfile.query.filter_by(user_id=seeded_hod.id).first():
            department = Department.query.filter_by(hod_name=seeded_hod.name).first()
            if department:
                db.session.add(HODProfile(user_id=seeded_hod.id, department_id=department.id))
        db.session.commit()

    def hod_department_id():
        assigned = session.get("department_id")
        if assigned:
            return assigned
        department = Department.query.filter_by(hod_name=session.get("name")).first()
        return department.id if department else None

    def text_value(data, key):
        value = data.get(key, "")
        return value.strip() if isinstance(value, str) else ""

    def valid_email(value):
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))

    def faculty_profile_data(person):
        profile = person.profile
        return {
            "id": person.id,
            "name": person.name,
            "department": person.department.name,
            "email": person.user.email if person.user else "",
            "phone": profile.phone or "" if profile else "",
            "address": profile.address or "" if profile else "",
            "date_of_birth": profile.date_of_birth or "" if profile else "",
            "emergency_contact": profile.emergency_contact or "" if profile else "",
            "qualification": profile.qualification or "" if profile else "",
            "designation": profile.designation or "" if profile else "",
            "gender": profile.gender or "" if profile else "",
        }

    def faculty_record(person):
        attendance = Attendance.query.filter_by(
            faculty_id=person.id,
            attendance_date=datetime.now().date(),
        ).first()
        check_in = attendance.check_in if attendance else ""
        check_out = attendance.check_out if attendance else ""
        status = attendance.status if attendance else "Absent"
        return {
            "id": person.id,
            "name": person.name,
            "department": person.department.name,
            "check_in": check_in,
            "check_out": check_out,
            "status": status,
            "initials": person.initials,
            "avatar": person.avatar,
        }

    @app.route("/")
    def home():
        if session.get("role") == "admin":
            return redirect("/admin")
        if session.get("role") == "hod":
            return redirect("/hod")
        if session.get("role") == "faculty":
            return redirect("/faculty")
        return render_template("login.html")

    @app.route("/admin")
    def admin_dashboard():
        if session.get("role") != "admin":
            return redirect("/")
        today = date.today()
        people = Faculty.query.order_by(Faculty.name).all()
        attendance = Attendance.query.filter_by(attendance_date=today).all()
        statuses = {record.faculty_id: record.status for record in attendance}
        present_count = sum(status == "Present" for status in statuses.values())
        leave_count = sum(status in ("On Leave", "Leave") for status in statuses.values())
        recent_attendance = (
            Attendance.query.filter_by(attendance_date=today)
            .order_by(Attendance.check_in.desc())
            .all()
        )
        return render_template(
            "admin_dashboard.html",
            total_faculty=len(people),
            present_count=present_count,
            absent_count=max(len(people) - present_count - leave_count, 0),
            department_count=Department.query.count(),
            faculties=people,
            accounts=User.query.order_by(User.role, User.name).all(),
            departments=Department.query.order_by(Department.name).all(),
            recent_attendance=recent_attendance,
        )

    @app.route("/hod")
    def hod_dashboard():
        if session.get("role") != "hod":
            return redirect("/")
        department_id = hod_department_id()
        if not department_id:
            return render_template("dashboard.html", department=None, faculty=[], leave_requests=[])
        department = db.session.get(Department, department_id)
        people = Faculty.query.filter_by(department_id=department_id).order_by(Faculty.name).all()
        today = date.today()
        today_records = Attendance.query.filter_by(attendance_date=today).all()
        statuses = {record.faculty_id: record.status for record in today_records}
        leave_requests = (
            LeaveRequest.query.join(Faculty)
            .filter(Faculty.department_id == department_id)
            .order_by(LeaveRequest.submitted_at.desc())
            .all()
        )
        present_count = sum(statuses.get(person.id) == "Present" for person in people)
        leave_count = sum(statuses.get(person.id) in ("On Leave", "Leave") for person in people)
        return render_template(
            "dashboard.html",
            department=department,
            faculty=people,
            present_count=present_count,
            absent_count=max(len(people) - present_count - leave_count, 0),
            leave_count=leave_count,
            leave_requests=leave_requests,
            today_records={record.faculty_id: record for record in today_records},
        )

    @app.route("/faculty")
    def faculty_dashboard():
        if session.get("role") != "faculty":
            return redirect("/")
        person = db.session.get(Faculty, session.get("faculty_id"))
        if not person:
            session.clear()
            return redirect("/login")
        today = date.today()
        today_attendance = Attendance.query.filter_by(
            faculty_id=person.id,
            attendance_date=today,
        ).first()
        attendance_history = (
            Attendance.query.filter_by(faculty_id=person.id)
            .order_by(Attendance.attendance_date.desc())
            .limit(30)
            .all()
        )
        month_start = today.replace(day=1)
        month_records = Attendance.query.filter(
            Attendance.faculty_id == person.id,
            Attendance.attendance_date >= month_start,
            Attendance.attendance_date <= today,
        ).all()
        present_days = sum(record.status == "Present" for record in month_records)
        leave_days = sum(record.status in ("On Leave", "Leave") for record in month_records)
        working_days = sum(
            date(today.year, today.month, number).weekday() < 5
            for number in range(1, today.day + 1)
        )
        absent_days = max(working_days - present_days - leave_days, 0)
        percentage = round(present_days / working_days * 100) if working_days else 0
        leave_requests = (
            LeaveRequest.query.filter_by(faculty_id=person.id)
            .order_by(LeaveRequest.submitted_at.desc())
            .all()
        )
        return render_template(
            "faculty_dashboard.html",
            faculty=person,
            profile=faculty_profile_data(person),
            today_attendance=today_attendance,
            attendance_history=attendance_history,
            present_days=present_days,
            absent_days=absent_days,
            attendance_percentage=percentage,
            working_hours="—",
            leave_requests=leave_requests,
            today_date=today.isoformat(),
        )

    @app.route("/login", methods=["POST"])
    def login():
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.is_active or not user.check_password(password):
            return render_template("login.html", error="Invalid email or password.")

        session.clear()
        session["role"] = user.role
        session["name"] = user.name
        session["email"] = email
        if user.role == "faculty":
            session["faculty_id"] = user.faculty_id
        elif user.role == "hod":
            assignment = HODProfile.query.filter_by(user_id=user.id).first()
            if assignment:
                session["department_id"] = assignment.department_id
        return jsonify({"success": True, "role": user.role}) if request.is_json else redirect("/")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect("/login")

    @app.route("/login")
    def login_page():
        return render_template("login.html")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.route("/api/attendance/check-in", methods=["POST"])
    def check_in():
        now = datetime.now()
        faculty_id = session.get("faculty_id")
        if session.get("role") != "faculty" or not faculty_id:
            return jsonify({"error": "Faculty account required"}), 403

        record = Attendance.query.filter_by(
            faculty_id=faculty_id,
            attendance_date=now.date(),
        ).first()
        if record and record.status in ("On Leave", "Leave"):
            return jsonify({"error": "You are recorded as on leave today"}), 409
        if record and record.check_in:
            return jsonify({"error": "You have already checked in today"}), 409
        if not record:
            record = Attendance(faculty_id=faculty_id, attendance_date=now.date())
            db.session.add(record)
        record.check_in = now.strftime("%I:%M %p")
        record.status = "Present"
        person = db.session.get(Faculty, faculty_id)
        if not person:
            return jsonify({"error": "Faculty account not found"}), 404
        person.status = "Present"
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Attendance marked successfully",
            "check_in": record.check_in,
        })

    @app.route("/api/attendance/check-out", methods=["POST"])
    def check_out():
        now = datetime.now()
        faculty_id = session.get("faculty_id")
        if session.get("role") != "faculty" or not faculty_id:
            return jsonify({"error": "Faculty account required"}), 403

        record = Attendance.query.filter_by(
            faculty_id=faculty_id,
            attendance_date=now.date(),
        ).first()
        if not record:
            return jsonify({"error": "Check in before checking out"}), 409
        if not record.check_in:
            return jsonify({"error": "Check in before checking out"}), 409
        if record.check_out:
            return jsonify({"error": "You have already checked out today"}), 409
        person = db.session.get(Faculty, faculty_id)
        if not person:
            return jsonify({"error": "Faculty account not found"}), 404
        record.check_out = now.strftime("%I:%M %p")
        record.status = "Present"
        person.status = "Present"
        db.session.commit()

        if request.is_json:
            return jsonify({
                "success": True,
                "message": "Check-out recorded successfully",
                "check_out": record.check_out,
                "status": record.status,
            })
        return redirect("/faculty")

    @app.route("/api/faculty")
    def faculty_list():
        if session.get("role") not in ("admin", "hod"):
            return jsonify({"error": "Unauthorized"}), 403
        query = request.args.get("q", "").strip().lower()
        department = request.args.get("department", "").strip().lower()
        status = request.args.get("status", "").strip().lower()

        people_query = Faculty.query
        if session.get("role") == "hod":
            department_id = hod_department_id()
            if not department_id:
                return jsonify({"error": "HOD account has no assigned department"}), 403
            people_query = people_query.filter_by(department_id=department_id)
        results = [faculty_record(person) for person in people_query.all()]
        if query:
            results = [person for person in results if query in person["name"].lower() or query in person["id"].lower()]
        if department:
            results = [person for person in results if department in person["department"].lower()]
        if status:
            results = [person for person in results if status in person["status"].lower()]

        return jsonify(results)

    @app.route("/api/admin/overview")
    def admin_overview():
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        return jsonify({
            "departments": [
                {"id": item.id, "name": item.name, "branch": item.branch, "hod": item.hod_name}
                for item in Department.query.all()
            ],
            "subjects": [
                {"id": item.id, "name": item.name, "code": item.code,
                 "faculty": item.faculty.name if item.faculty else ""}
                for item in Subject.query.all()
            ],
            "faculty": [faculty_record(person) for person in Faculty.query.all()],
            "faculty_profiles": [faculty_profile_data(person) for person in Faculty.query.all()],
            "users": [
                {"name": item.name, "email": item.email, "role": item.role.title(),
                 "status": "Active" if item.is_active else "Inactive"}
                for item in User.query.all()
            ],
        })

    @app.route("/api/faculty/profile")
    def faculty_profile():
        if session.get("role") != "faculty" or not session.get("faculty_id"):
            return jsonify({"error": "Faculty account required"}), 403
        person = db.session.get(Faculty, session["faculty_id"])
        if not person:
            return jsonify({"error": "Faculty account not found"}), 404
        return jsonify(faculty_profile_data(person))

    @app.route("/api/faculty/leave", methods=["GET", "POST"])
    def faculty_leave():
        if session.get("role") != "faculty" or not session.get("faculty_id"):
            return jsonify({"error": "Faculty account required"}), 403
        faculty_id = session["faculty_id"]
        if request.method == "GET":
            requests = (
                LeaveRequest.query.filter_by(faculty_id=faculty_id)
                .order_by(LeaveRequest.submitted_at.desc())
                .all()
            )
            return jsonify([{
                "id": item.id,
                "start_date": item.start_date.isoformat(),
                "end_date": item.end_date.isoformat(),
                "reason": item.reason,
                "status": item.status,
            } for item in requests])

        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400
        try:
            start_date = date.fromisoformat(data.get("start_date", ""))
            end_date = date.fromisoformat(data.get("end_date", ""))
        except (TypeError, ValueError):
            return jsonify({"error": "Provide valid start and end dates"}), 400
        reason = text_value(data, "reason")
        if start_date < date.today():
            return jsonify({"error": "Leave cannot start in the past"}), 400
        if end_date < start_date:
            return jsonify({"error": "End date must be on or after the start date"}), 400
        if not reason or len(reason) > 500:
            return jsonify({"error": "Reason is required and must be 500 characters or fewer"}), 400
        overlapping = LeaveRequest.query.filter(
            LeaveRequest.faculty_id == faculty_id,
            LeaveRequest.status.in_(("Pending", "Approved")),
            LeaveRequest.start_date <= end_date,
            LeaveRequest.end_date >= start_date,
        ).first()
        if overlapping:
            return jsonify({"error": "This request overlaps an existing pending or approved leave"}), 409
        leave = LeaveRequest(
            faculty_id=faculty_id,
            start_date=start_date,
            end_date=end_date,
            reason=reason,
        )
        db.session.add(leave)
        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Leave request submitted for approval",
            "leave": {
                "id": leave.id,
                "start_date": leave.start_date.isoformat(),
                "end_date": leave.end_date.isoformat(),
                "status": leave.status,
                "reason": leave.reason,
            },
        }), 201

    @app.route("/api/hod/leave-requests")
    def hod_leave_requests():
        if session.get("role") not in ("hod", "admin"):
            return jsonify({"error": "Unauthorized"}), 403
        query = LeaveRequest.query.join(Faculty)
        if session.get("role") == "hod":
            department_id = hod_department_id()
            if not department_id:
                return jsonify({"error": "HOD account has no assigned department"}), 403
            query = query.filter(Faculty.department_id == department_id)
        if request.args.get("status"):
            query = query.filter(LeaveRequest.status == request.args["status"].title())
        items = query.order_by(LeaveRequest.submitted_at.desc()).all()
        return jsonify([{
            "id": item.id,
            "faculty_id": item.faculty_id,
            "faculty_name": item.faculty.name,
            "department": item.faculty.department.name,
            "start_date": item.start_date.isoformat(),
            "end_date": item.end_date.isoformat(),
            "reason": item.reason,
            "status": item.status,
        } for item in items])

    @app.route("/api/hod/leave-requests/<int:request_id>", methods=["PUT"])
    def review_leave_request(request_id):
        if session.get("role") not in ("hod", "admin"):
            return jsonify({"error": "Unauthorized"}), 403
        leave = db.session.get(LeaveRequest, request_id)
        if not leave:
            return jsonify({"error": "Leave request not found"}), 404
        if session.get("role") == "hod":
            department_id = hod_department_id()
            if not department_id or leave.faculty.department_id != department_id:
                return jsonify({"error": "You can only review requests from your department"}), 403
        if leave.status != "Pending":
            return jsonify({"error": "This request has already been reviewed"}), 409
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400
        decision = text_value(data, "status").title()
        if decision not in ("Approved", "Rejected"):
            return jsonify({"error": "Status must be Approved or Rejected"}), 400
        if decision == "Approved":
            day = leave.start_date
            while day <= leave.end_date:
                if day.weekday() < 5:
                    attendance = Attendance.query.filter_by(
                        faculty_id=leave.faculty_id,
                        attendance_date=day,
                    ).first()
                    if attendance and (attendance.status == "Present" or attendance.check_in):
                        return jsonify({
                            "error": "Cannot approve leave on a day with recorded attendance"
                        }), 409
                day = date.fromordinal(day.toordinal() + 1)
            day = leave.start_date
            while day <= leave.end_date:
                if day.weekday() < 5:
                    attendance = Attendance.query.filter_by(
                        faculty_id=leave.faculty_id,
                        attendance_date=day,
                    ).first()
                    if not attendance:
                        attendance = Attendance(
                            faculty_id=leave.faculty_id,
                            attendance_date=day,
                        )
                        db.session.add(attendance)
                    attendance.status = "On Leave"
                day = date.fromordinal(day.toordinal() + 1)
        leave.status = decision
        db.session.commit()
        return jsonify({"success": True, "status": leave.status})

    @app.route("/api/admin/attendance/monthly")
    def admin_monthly_attendance():
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403

        month_value = request.args.get("month", datetime.now().strftime("%Y-%m"))
        try:
            month_start = datetime.strptime(month_value, "%Y-%m").date().replace(day=1)
        except ValueError:
            return jsonify({"error": "Month must use YYYY-MM format"}), 400
        if month_start.strftime("%Y-%m") != month_value:
            return jsonify({"error": "Month must use YYYY-MM format"}), 400

        month_end = month_start.replace(day=calendar.monthrange(month_start.year, month_start.month)[1])
        today = date.today()
        if month_start > today:
            return jsonify({"error": "Future months do not have attendance records yet"}), 400
        reporting_end = min(month_end, today) if month_start.year == today.year and month_start.month == today.month else month_end
        working_days = sum(
            1 for day_number in range(1, reporting_end.day + 1)
            if date(month_start.year, month_start.month, day_number).weekday() < 5
        )

        records = Attendance.query.filter(
            Attendance.attendance_date >= month_start,
            Attendance.attendance_date <= reporting_end,
        ).all()
        attendance_by_faculty = {}
        for record in records:
            if record.attendance_date.weekday() >= 5:
                continue
            counts = attendance_by_faculty.setdefault(
                record.faculty_id,
                {"present": 0, "leave": 0},
            )
            if record.status == "Present":
                counts["present"] += 1
            elif record.status in ("On Leave", "Leave"):
                counts["leave"] += 1

        report = []
        for person in Faculty.query.order_by(Faculty.name).all():
            counts = attendance_by_faculty.get(person.id, {"present": 0, "leave": 0})
            absent_days = max(working_days - counts["present"] - counts["leave"], 0)
            report.append({
                "id": person.id,
                "name": person.name,
                "department": person.department.name,
                "working_days": working_days,
                "present_days": counts["present"],
                "leave_days": counts["leave"],
                "absent_days": absent_days,
                "attendance_percent": round(counts["present"] / working_days * 100, 1) if working_days else 0,
            })

        return jsonify({
            "month": month_start.strftime("%Y-%m"),
            "working_days": working_days,
            "records": report,
        })

    @app.route("/api/admin/faculty", methods=["POST"])
    def admin_add_faculty():
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400
        name = text_value(data, "name")
        department = text_value(data, "department")
        email = text_value(data, "email").lower()
        password = data.get("password", "")
        if not name or not department or not email or not password:
            return jsonify({"error": "Name, department, email, and password are required"}), 400
        if not valid_email(email):
            return jsonify({"error": "Enter a valid email address"}), 400
        if not isinstance(password, str) or len(password) < 6 or len(password) > 128:
            return jsonify({"error": "Password must be between 6 and 128 characters"}), 400
        if len(name) > 100 or len(email) > 150:
            return jsonify({"error": "Name or email exceeds the allowed length"}), 400
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "A user account already exists with this email"}), 409
        department_record = Department.query.filter(
            or_(Department.name == department, Department.id == department)
        ).first()
        if not department_record:
            return jsonify({"error": "Department not found"}), 400
        profile_fields = {
            "phone": (text_value(data, "phone"), 30),
            "address": (text_value(data, "address"), 300),
            "emergency_contact": (text_value(data, "emergency_contact"), 100),
            "qualification": (text_value(data, "qualification"), 120),
            "designation": (text_value(data, "designation"), 100),
            "gender": (text_value(data, "gender"), 30),
        }
        if any(len(value) > max_length for value, max_length in profile_fields.values()):
            return jsonify({"error": "One or more profile fields exceed the allowed length"}), 400
        date_of_birth = text_value(data, "date_of_birth")
        if date_of_birth:
            try:
                birth_date = date.fromisoformat(date_of_birth)
            except ValueError:
                return jsonify({"error": "Date of birth must use YYYY-MM-DD format"}), 400
            if birth_date.isoformat() != date_of_birth:
                return jsonify({"error": "Date of birth must use YYYY-MM-DD format"}), 400
            if birth_date > date.today():
                return jsonify({"error": "Date of birth cannot be in the future"}), 400
        next_number = len(Faculty.query.all()) + 1
        faculty_id = f"FAC-{next_number:03d}"
        while db.session.get(Faculty, faculty_id):
            next_number += 1
            faculty_id = f"FAC-{next_number:03d}"
        record = Faculty(
            id=faculty_id,
            name=name,
            department_id=department_record.id,
            status="Absent",
            initials="".join(part[0] for part in name.split()[:2]).upper(),
            avatar="lavender",
        )
        db.session.add(record)
        db.session.flush()

        faculty_user = User(
            name=name,
            email=email,
            role="faculty",
            is_active=True,
            faculty_id=record.id,
        )
        faculty_user.set_password(password)
        db.session.add(faculty_user)
        db.session.add(FacultyProfile(
            faculty_id=record.id,
            phone=profile_fields["phone"][0] or None,
            address=profile_fields["address"][0] or None,
            date_of_birth=date_of_birth or None,
            emergency_contact=profile_fields["emergency_contact"][0] or None,
            qualification=profile_fields["qualification"][0] or None,
            designation=profile_fields["designation"][0] or None,
            gender=profile_fields["gender"][0] or None,
        ))
        db.session.commit()
        return jsonify({
            "success": True,
            "faculty": faculty_profile_data(record),
            "credentials": {"email": email, "role": "faculty"},
        }), 201

    @app.route("/api/admin/hod", methods=["POST"])
    def admin_add_hod():
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400
        name = text_value(data, "name")
        email = text_value(data, "email").lower()
        password = data.get("password", "")
        department_value = text_value(data, "department")
        if not name or not email or not password or not department_value:
            return jsonify({"error": "Name, department, email, and password are required"}), 400
        if not valid_email(email):
            return jsonify({"error": "Enter a valid email address"}), 400
        if not isinstance(password, str) or len(password) < 6 or len(password) > 128:
            return jsonify({"error": "Password must be between 6 and 128 characters"}), 400
        if len(name) > 100 or len(email) > 150:
            return jsonify({"error": "Name or email exceeds the allowed length"}), 400
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "A user account already exists with this email"}), 409
        department = Department.query.filter(
            or_(Department.name == department_value, Department.id == department_value)
        ).first()
        if not department:
            return jsonify({"error": "Department not found"}), 400
        assigned_hod = (
            User.query.join(HODProfile, HODProfile.user_id == User.id)
            .filter(HODProfile.department_id == department.id)
            .first()
        )
        if assigned_hod:
            return jsonify({"error": "This department already has an HOD account"}), 409
        user = User(name=name, email=email, role="hod", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        db.session.add(HODProfile(user_id=user.id, department_id=department.id))
        department.hod_name = name
        db.session.commit()
        return jsonify({
            "success": True,
            "account": {"name": name, "email": email, "role": "HOD", "department": department.name},
        }), 201

    @app.route("/api/admin/faculty/<faculty_id>", methods=["DELETE"])
    def admin_delete_faculty(faculty_id):
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        person = db.session.get(Faculty, faculty_id)
        if not person:
            return jsonify({"error": "Faculty not found"}), 404
        if person.user:
            db.session.delete(person.user)
        LeaveRequest.query.filter_by(faculty_id=person.id).delete(synchronize_session=False)
        db.session.delete(person)
        db.session.commit()
        return jsonify({"success": True})

    @app.route("/api/admin/faculty/<faculty_id>", methods=["PUT"])
    def admin_update_faculty(faculty_id):
        if session.get("role") != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        person = db.session.get(Faculty, faculty_id)
        if not person:
            return jsonify({"error": "Faculty not found"}), 404
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400
        name = text_value(data, "name")
        if name:
            if len(name) > 100:
                return jsonify({"error": "Name must be 100 characters or fewer"}), 400
            person.name = name
            person.initials = "".join(part[0] for part in person.name.split()[:2]).upper()
        if person.user:
            person.user.name = person.name
        if text_value(data, "department"):
            department = Department.query.filter(
                or_(Department.name == text_value(data, "department"), Department.id == text_value(data, "department"))
            ).first()
            if not department:
                return jsonify({"error": "Department not found"}), 400
            person.department_id = department.id
        email = text_value(data, "email").lower()
        if email and not valid_email(email):
            return jsonify({"error": "Enter a valid email address"}), 400
        if len(email) > 150:
            return jsonify({"error": "Email must be 150 characters or fewer"}), 400
        existing = User.query.filter_by(email=email).first() if email else None
        if existing and (not person.user or existing.id != person.user.id):
            return jsonify({"error": "A user account already exists with this email"}), 409
        password = data.get("password", "")
        if not isinstance(password, str) or (password and (len(password) < 6 or len(password) > 128)):
            return jsonify({"error": "Password must be between 6 and 128 characters"}), 400
        if not person.user and (not email or not password):
            return jsonify({"error": "Provide an email and password to create this faculty login"}), 400
        if person.user:
            if email:
                person.user.email = email
            if password:
                person.user.set_password(password)
        else:
            user = User(name=person.name, email=email, role="faculty", is_active=True, faculty_id=person.id)
            user.set_password(password)
            db.session.add(user)
        if not person.profile:
            person.profile = FacultyProfile(faculty_id=person.id)
        profile_fields = {
            "phone": (text_value(data, "phone"), 30),
            "address": (text_value(data, "address"), 300),
            "emergency_contact": (text_value(data, "emergency_contact"), 100),
            "qualification": (text_value(data, "qualification"), 120),
            "designation": (text_value(data, "designation"), 100),
            "gender": (text_value(data, "gender"), 30),
        }
        if any(len(value) > max_length for value, max_length in profile_fields.values()):
            return jsonify({"error": "One or more profile fields exceed the allowed length"}), 400
        date_of_birth = text_value(data, "date_of_birth")
        if date_of_birth:
            try:
                parsed_birth_date = date.fromisoformat(date_of_birth)
            except ValueError:
                return jsonify({"error": "Date of birth must use YYYY-MM-DD format"}), 400
            if parsed_birth_date.isoformat() != date_of_birth or parsed_birth_date > date.today():
                return jsonify({"error": "Date of birth must be a valid past date in YYYY-MM-DD format"}), 400
        for field, (value, _) in profile_fields.items():
            setattr(person.profile, field, value or None)
        person.profile.date_of_birth = date_of_birth or None
        db.session.commit()
        return jsonify({"success": True, "faculty": faculty_profile_data(person)})

    @app.route("/db-test")
    def database_test():
        try:
            db.session.execute(text("SELECT 1"))
            return "Database Connected Successfully!"
        except SQLAlchemyError:
            db.session.rollback()
            app.logger.exception("Database connection failed")
            return "Database connection failed. Check your configuration.", 500

    return app
