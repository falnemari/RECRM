from app.services.workflow_engine import WorkflowEngine


class SalesLifecycleWorkflow:
    """Domain facade for viewings, commercial offers, earnest reservations, and sales contracts."""

    submit_commercial_offer = staticmethod(WorkflowEngine.submit_commercial_offer)
    record_offer_decision = staticmethod(WorkflowEngine.record_offer_decision)
    create_unit_reservation = staticmethod(WorkflowEngine.create_unit_reservation)
    verify_reservation_deposit = staticmethod(WorkflowEngine.verify_reservation_deposit)
    initiate_contract_draft = staticmethod(WorkflowEngine.initiate_contract_draft)
    advance_contract_lifecycle = staticmethod(WorkflowEngine.advance_contract_lifecycle)
