from app.services.workflow_engine import WorkflowEngine


class LeasingPropertyManagementWorkflow:
    """Domain facade for residential/commercial tenancies, rent schedules, and statutory fee checks."""

    execute_tenancy_agreement = staticmethod(WorkflowEngine.execute_tenancy_agreement)
    verify_saudi_fees_collected = staticmethod(WorkflowEngine.verify_saudi_fees_collected)
