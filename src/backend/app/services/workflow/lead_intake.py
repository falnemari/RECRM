from app.services.workflow_engine import WorkflowEngine


class LeadIntakeWorkflow:
    """Domain facade for customer deduplication, lead assignment, and qualification workflows."""

    find_or_create_customer = staticmethod(WorkflowEngine.find_or_create_customer)
    on_lead_assigned = staticmethod(WorkflowEngine.on_lead_assigned)
    on_lead_qualified = staticmethod(WorkflowEngine.on_lead_qualified)
