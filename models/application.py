from clock import today

from . import db


class Application(db.Model):
    __tablename__ = "applications"
    __table_args__ = (db.UniqueConstraint("student_id", "job_id", name="uq_application_student_job"),)
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("drives.id"), nullable=False)
    date_applied = db.Column(db.Date, default=today, nullable=False)
    status = db.Column(db.String(30), default="applied")
    feedback = db.Column(db.Text, nullable=True)
    interview_schedule = db.Column(db.Date, nullable=True)
    offer_letter_path = db.Column(db.String(255), nullable=True)
    student = db.relationship("Student", backref="my_applications")
    drive = db.relationship("Drive", backref="all_applications")
