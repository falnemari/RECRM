"""
Modular Domain-Oriented Workflow Package (`app.services.workflow`).
Splits workflow orchestration cleanly across 4 domain facades while maintaining
100% backward compatibility with `WorkflowEngine`.
"""
from app.services.workflow_engine import WorkflowEngine
from app.services.workflow.lead_intake import LeadIntakeWorkflow
from app.services.workflow.sales_lifecycle import SalesLifecycleWorkflow
from app.services.workflow.leasing_pm import LeasingPropertyManagementWorkflow
from app.services.workflow.sla_governance import SlaGovernanceWorkflow

__all__ = [
    "WorkflowEngine",
    "LeadIntakeWorkflow",
    "SalesLifecycleWorkflow",
    "LeasingPropertyManagementWorkflow",
    "SlaGovernanceWorkflow",
]
