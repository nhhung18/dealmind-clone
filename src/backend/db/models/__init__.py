"""Nạp mọi model để Base.metadata đủ bảng cho Alembic autogenerate."""

from backend.db.models.knowledge import DocChunk, Document, Project, Tenant
from backend.db.models.notifications import Notification
from backend.db.models.org import (
    AuthSession,
    RubricAxis,
    RubricVersion,
    Team,
    TeamProject,
    TenantSettings,
    User,
)
from backend.db.models.platform import (
    ActivationToken,
    AvatarSession,
    CompanyProfile,
    LoginThrottle,
    NoticeRead,
    PlatformAudit,
    PlatformJob,
    PlatformNotice,
    PlatformPayment,
    ServiceHealth,
    ServicePlan,
    ServiceRate,
    TenantSubscription,
    UsageEvent,
    UserSecurity,
)
from backend.db.models.practice import (
    AuditEntry,
    FactCheck,
    Feedback,
    PracticeSession,
    ReviewItem,
    ScoreEvidence,
    ScoreOverride,
    SessionAxisScore,
    SessionScore,
    SessionTurn,
)
from backend.db.models.scenario import (
    CustomerPersona,
    GateReport,
    NodeClaim,
    Scenario,
    ScenarioClaim,
    ScenarioVersion,
    TreeEdge,
    TreeNode,
)
from backend.db.models.training import (
    Assignment,
    Certification,
    DocumentRead,
    LessonCompletion,
    StageLesson,
    TrainingStage,
)

__all__ = [
    "Notification",
    "TenantSubscription",
    "AvatarSession", "NoticeRead", "PlatformJob", "ServiceHealth",
    "ActivationToken", "CompanyProfile", "LoginThrottle", "PlatformAudit", "PlatformNotice", "PlatformPayment",
    "ServicePlan", "ServiceRate", "UsageEvent", "UserSecurity",
    "Assignment", "AuthSession", "AuditEntry", "Certification", "CustomerPersona", "DocChunk", "Document", "DocumentRead",
    "FactCheck", "Feedback", "GateReport", "LessonCompletion", "NodeClaim", "PracticeSession", "Project",
    "ReviewItem", "RubricAxis", "RubricVersion", "Scenario", "ScenarioClaim", "ScenarioVersion", "ScoreEvidence",
    "ScoreOverride", "SessionAxisScore", "SessionScore", "SessionTurn", "StageLesson", "Team", "Tenant",
    "TeamProject", "TenantSettings", "TrainingStage", "TreeEdge", "TreeNode", "User",
]

from backend.services.platform_events import install as _install

_install()
