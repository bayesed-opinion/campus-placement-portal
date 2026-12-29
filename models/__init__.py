from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# The models need db, so they are imported after it is created.
from .application import Application  # noqa: E402
from .company import Company  # noqa: E402
from .drive import Drive  # noqa: E402
from .export import Export  # noqa: E402
from .placement import Placement  # noqa: E402
from .student import Student  # noqa: E402
from .user import User  # noqa: E402

__all__ = ["Application", "Company", "Drive", "Export", "Placement", "Student", "User", "db"]
