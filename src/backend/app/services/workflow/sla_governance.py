from app.services.workflow_engine import WorkflowEngine


class SlaGovernanceWorkflow:
    """Domain facade for task completion outcomes, SLA escalation sweeps, and reservation expiry."""

    spawn_task_from_template = staticmethod(WorkflowEngine.spawn_task_from_template)
    complete_task_with_outcome = staticmethod(WorkflowEngine.complete_task_with_outcome)
    evaluate_sla_escalations = staticmethod(WorkflowEngine.evaluate_sla_escalations)
    process_expired_reservations = staticmethod(WorkflowEngine.process_expired_reservations)
