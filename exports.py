from uuid import uuid4

from flask import abort, g
from kombu.exceptions import OperationalError

from models import Export, db


def start_export(task, profile_id):
    """Queue a CSV export that only the signed-in user can check or download."""
    export = Export(id=str(uuid4()), user_id=g.user.id)
    db.session.add(export)
    db.session.commit()
    try:
        task.apply_async(args=[export.id, profile_id], task_id=export.id)
    except OperationalError:
        export.status = "failed"
        db.session.commit()
        abort(503, description="Exports are unavailable at the moment. Please try again later.")
    return {"message": "Preparing your export.", "task_id": export.id}, 202


def own_export(export_id):
    return Export.query.filter_by(id=export_id, user_id=g.user.id).first_or_404("Export not found.")


def export_status(export_id):
    return {"status": own_export(export_id).status}
