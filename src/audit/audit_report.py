from collections import Counter

from audit.audit_events import RISK_ASSESSMENT
from audit.audit_log import AuditLog
from models.audit_level import AuditLevel
from models.risk_level import RiskLevel


class AuditReport:
    """Builds reports from audit log entries only."""

    def __init__(self, audit_log):
        if not isinstance(audit_log, AuditLog):
            raise ValueError("audit_log must be an instance of AuditLog")
        self._audit_log = audit_log

    def suspicious_operations(self):
        return [entry for entry in self._audit_log.filter(event=RISK_ASSESSMENT)
                if entry.details["suspicious"] is True]

    def suspicious_actions(self):
        return [entry for entry in self._audit_log.entries
                if entry.event != RISK_ASSESSMENT and entry.details.get("suspicious") is True]

    def client_risk_profile(self, client_id):
        client_entries = self._audit_log.filter(client_id=client_id)
        assessments = [entry for entry in client_entries if entry.event == RISK_ASSESSMENT]
        levels = Counter(entry.details["risk_level"] for entry in assessments)
        factors = Counter(factor for entry in assessments for factor in entry.details["factors"])
        return {
            "client_id": client_id,
            "operations": len(assessments),
            "risk_levels": {level: levels[level] for level in RiskLevel},
            "blocked": sum(1 for entry in assessments if entry.details["blocked"]),
            "factors": dict(factors.most_common()),
            "suspicious_actions": sum(1 for entry in self.suspicious_actions() if entry.client_id == client_id),
            "risk_level": max(levels, key=lambda level: level.severity, default=RiskLevel.LOW),
        }

    def error_statistics(self):
        errors = [entry for entry in self._audit_log.filter(min_level=AuditLevel.ERROR)
                  if "error_type" in entry.details]
        return {
            "total": len(errors),
            "by_type": dict(Counter(entry.details["error_type"] for entry in errors).most_common()),
            "by_event": dict(Counter(entry.event for entry in errors).most_common()),
        }
