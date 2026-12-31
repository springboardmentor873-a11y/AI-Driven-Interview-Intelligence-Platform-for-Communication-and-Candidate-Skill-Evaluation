import uuid
from sqlalchemy import Column, String, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from app.database.database import Base


class RoleChangeAuditLog(Base):
    """
    Role Change Audit Log:
    Records every administrative user role modification with admin ID,
    affected user ID, previous role, new role, and timestamp.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "role_change_audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    admin_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    affected_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_role = Column(String(50), nullable=False)
    new_role = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    admin = relationship("User", foreign_keys=[admin_id])
    affected_user = relationship("User", foreign_keys=[affected_user_id])

    def __repr__(self):
        return f"<RoleChangeAuditLog id={self.id} user={self.affected_user_id} {self.previous_role}->{self.new_role}>"
