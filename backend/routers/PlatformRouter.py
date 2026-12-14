from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import (
    get_current_user,
    gym_context,
    owner_context,
    platform_admin,
)
from backend.models import (
    Gym,
    GymSubscription,
    PaymentProof,
    PlatformAudit,
    PlatformInvoice,
    PlatformPlan,
    User,
)
from backend.repositories.common import row_dict, save_changes
from backend.schemas.PlatformSchema import (
    ApplicationDecision,
    GymApplicationForm,
    InvoiceForm,
    PlanRequest,
    PlatformPlanForm,
    ProofDecision,
    ReasonForm,
    SubscriptionChange,
)
from backend.services import PlatformService as service
from backend.services import StorageService as storage
from backend.time import now

router = APIRouter(tags=["Platform subscriptions and administration"])


@router.get("/platform/config")
def public_configuration():
    import os
    from backend.config import csrf_cookie_name

    return {
        "testing": os.getenv("APP_ENV") == "testing",
        "csrf_cookie_name": csrf_cookie_name(),
        "registration_open": True,
    }


@router.get("/platform/plans")
def public_plans(db: Session = Depends(get_db)):
    return [
        row_dict(plan)
        for plan in db.query(PlatformPlan)
        .filter(PlatformPlan.is_active.is_(True))
        .order_by(PlatformPlan.sort_order, PlatformPlan.id)
    ]


@router.get("/platform/me")
def my_subscription(user: User = Depends(owner_context), db: Session = Depends(get_db)):
    return service.gym_detail(db, user.gym_id)


@router.patch("/platform/application")
def resubmit(
    form: GymApplicationForm,
    user: User = Depends(owner_context),
    db: Session = Depends(get_db),
):
    return service.submit_application(db, user, form, updating=True)


@router.post("/platform/plan-request")
def request_plan(
    form: PlanRequest,
    user: User = Depends(owner_context),
    db: Session = Depends(get_db),
):
    return service.request_plan(db, user, form)


@router.post("/platform/invoices/{invoice_id}/proof", status_code=201)
def upload_proof(
    invoice_id: int,
    image: UploadFile = File(...),
    reference: str = Form("", max_length=120),
    user: User = Depends(owner_context),
    db: Session = Depends(get_db),
):
    contents = image.file.read(storage.MAX_UPLOAD_BYTES + 1)
    return service.submit_proof(db, user, invoice_id, contents, reference.strip())


@router.get("/platform/proofs/{proof_id}/image")
def proof_image(
    proof_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    proof = db.get(PaymentProof, proof_id)
    if proof is None or not (
        user.role == "platform_admin"
        or (user.role == "owner" and user.gym_id == proof.gym_id)
    ):
        raise HTTPException(404, "Receipt image not found.")
    return Response(
        content=storage.read_receipt(proof.object_key, proof.storage_driver),
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": "inline; filename=receipt.jpg",
        },
    )


@router.get("/platform/access")
def access_status(user: User = Depends(gym_context), db: Session = Depends(get_db)):
    gym = db.get(Gym, user.gym_id)
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == user.gym_id).first()
    )
    return {
        "gym_name": gym.name,
        "contact_phone": gym.contact_phone,
        "status": service.effective_status(subscription),
        "has_access": service.has_access(subscription),
        "note": (
            subscription.public_note
            if subscription
            else "Ask your gym owner to complete registration."
        ),
    }


@router.get("/admin/overview")
def overview(user: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.platform_overview(db)


@router.get("/admin/gyms")
def gyms(
    search: str = Query("", max_length=100),
    status: str = "all",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return service.list_gyms(db, search, status, limit, offset)


@router.get("/admin/gyms/{gym_id}")
def gym(
    gym_id: int, user: User = Depends(platform_admin), db: Session = Depends(get_db)
):
    return service.gym_detail(db, gym_id, admin=True)


@router.post("/admin/gyms/{gym_id}/review")
def review_gym(
    gym_id: int,
    form: ApplicationDecision,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return service.review_application(db, user, gym_id, form)


@router.patch("/admin/gyms/{gym_id}/subscription")
def subscription(
    gym_id: int,
    form: SubscriptionChange,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return service.change_subscription(db, user, gym_id, form)


@router.post("/admin/gyms/{gym_id}/invoices", status_code=201)
def invoice(
    gym_id: int,
    form: InvoiceForm,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return service.issue_invoice(db, user, gym_id, form)


@router.post("/admin/proofs/{proof_id}/review")
def review_proof(
    proof_id: int,
    form: ProofDecision,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return service.review_proof(db, user, proof_id, form)


@router.post("/admin/invoices/{invoice_id}/cancel")
def cancel_invoice(
    invoice_id: int,
    form: ReasonForm,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    invoice = (
        db.query(PlatformInvoice)
        .filter(PlatformInvoice.id == invoice_id)
        .with_for_update()
        .one_or_none()
    )
    if invoice is None:
        raise HTTPException(404, "Payment request not found.")
    if invoice.version != form.version or invoice.status in ("approved", "cancelled"):
        raise HTTPException(
            409, "This payment request has already changed or cannot be cancelled."
        )
    invoice.status = "cancelled"
    invoice.version += 1
    invoice.decision_note = form.reason
    for proof in db.query(PaymentProof).filter(
        PaymentProof.invoice_id == invoice.id, PaymentProof.status == "pending"
    ):
        proof.status = "rejected"
        proof.review_note = form.reason
        proof.reviewed_by = user.id
        proof.reviewed_at = now()
    service.audit(
        db,
        user.id,
        "invoice.cancelled",
        form.reason,
        invoice.gym_id,
        {"invoice_id": invoice.id},
    )
    service.notify(
        db,
        service.gym_owner(db, invoice.gym_id).id,
        "Payment request cancelled",
        form.reason,
        "platform",
    )
    save_changes(db)
    return service.invoice_data(db, invoice)


@router.get("/admin/invoices")
def invoices(
    status: str = "all",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    query = db.query(PlatformInvoice)
    if status != "all":
        query = query.filter(PlatformInvoice.status == status)
    rows = (
        query.add_columns(Gym.name)
        .join(Gym, Gym.id == PlatformInvoice.gym_id)
        .order_by(PlatformInvoice.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = service.invoice_data_many(db, [row[0] for row in rows])
    for item, row in zip(items, rows):
        item["gym_name"] = row[1]
    return {"items": items, "total": query.count()}


@router.get("/admin/plans")
def plans(user: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return [
        row_dict(plan)
        for plan in db.query(PlatformPlan).order_by(
            PlatformPlan.sort_order, PlatformPlan.id
        )
    ]


@router.post("/admin/plans", status_code=201)
def create_plan(
    form: PlatformPlanForm,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    plan = PlatformPlan(**form.model_dump(exclude={"reason", "version"}))
    db.add(plan)
    db.flush()
    service.audit(
        db,
        user.id,
        "plan.created",
        form.reason,
        details={"plan_id": plan.id, "price": str(plan.price)},
    )
    save_changes(db)
    return row_dict(plan)


@router.patch("/admin/plans/{plan_id}")
def update_plan(
    plan_id: int,
    form: PlatformPlanForm,
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    plan = (
        db.query(PlatformPlan)
        .filter(PlatformPlan.id == plan_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if plan is None:
        raise HTTPException(404, "Plan not found.")
    if plan.version != form.version:
        raise HTTPException(409, "This plan has changed. Refresh before saving.")
    before = {
        "name": plan.name,
        "price": str(plan.price),
        "member_limit": plan.member_limit,
        "coach_limit": plan.coach_limit,
    }
    for key, value in form.model_dump(exclude={"reason", "version"}).items():
        setattr(plan, key, value)
    plan.version += 1
    service.audit(
        db,
        user.id,
        "plan.updated",
        form.reason,
        details={"plan_id": plan.id, "before": before},
    )
    save_changes(db)
    return row_dict(plan)


@router.get("/admin/audit")
def audit_history(
    gym_id: int | None = None,
    action: str = Query("", max_length=80),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    query = db.query(PlatformAudit)
    if gym_id is not None:
        query = query.filter(PlatformAudit.gym_id == gym_id)
    if action:
        query = query.filter(PlatformAudit.action == action)
    rows = (
        query.add_columns(User.name, Gym.name)
        .join(User, User.id == PlatformAudit.actor_id)
        .outerjoin(Gym, Gym.id == PlatformAudit.gym_id)
        .order_by(PlatformAudit.id.desc())
        .offset(offset)
        .limit(limit)
    )
    items = []
    for event, actor_name, gym_name in rows:
        item = row_dict(event)
        item["actor_name"] = actor_name
        item["gym_name"] = gym_name if event.gym_id else "Platform"
        items.append(item)
    return {"items": items, "total": query.count()}


@router.get("/admin/storage")
def storage_status(user: User = Depends(platform_admin)):
    return {
        "driver": storage.storage_driver(),
        "configured": storage.storage_ready(),
        "max_upload_bytes": storage.MAX_UPLOAD_BYTES,
        "private": True,
    }


@router.post("/admin/storage/check")
def check_storage(user: User = Depends(platform_admin)):
    return storage.check_connection()
