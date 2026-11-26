"""Gym verification, subscription entitlements and manual payment approval.

Every administrator decision is audited. A payment screenshot is evidence for
review; only an explicit administrator decision activates a paid subscription.
"""

from datetime import timedelta, datetime, time
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import func, or_, and_
from Backend.models import (
    Gym,
    User,
    PlatformPlan,
    GymApplication,
    GymSubscription,
    PlatformInvoice,
    PaymentProof,
    PlatformAudit,
)
from Backend.repositories.common import row_dict, save_changes
from Backend.services.NotificationService import notify
from Backend.services.SessionService import aware
from Backend.services import StorageService as storage
from Backend.time import now, today, GYM_TIMEZONE


def audit(db, actor_id, action, reason, gym_id=None, details=None):
    db.add(
        PlatformAudit(
            actor_id=actor_id,
            gym_id=gym_id,
            action=action,
            reason=reason,
            details=details or {},
        )
    )


def notify_admins(db, title, message):
    for admin in db.query(User).filter(
        User.role == "platform_admin", User.is_active.is_(True)
    ):
        notify(db, admin.id, title, message, "platform")


def gym_owner(db, gym_id):
    return (
        db.query(User)
        .join(GymApplication, GymApplication.owner_id == User.id)
        .filter(GymApplication.gym_id == gym_id, User.role == "owner")
        .one()
    )


def effective_status(subscription):
    if subscription is None:
        return "pending"
    if (
        subscription.status == "active"
        and subscription.current_period_end
        and aware(subscription.current_period_end) <= now()
    ):
        return "past_due"
    return subscription.status


def has_access(subscription):
    return effective_status(subscription) == "active"


def subscription_data(db, subscription):
    result = row_dict(subscription)
    if result is None:
        return None
    result["effective_status"] = effective_status(subscription)
    result["has_access"] = has_access(subscription)
    result["plan"] = row_dict(db.get(PlatformPlan, subscription.plan_id))
    return result


def application_data(db, application, admin=False):
    result = row_dict(application)
    if result is None:
        return None
    if not admin:
        result.pop("internal_note", None)
    result["requested_plan"] = row_dict(
        db.get(PlatformPlan, application.requested_plan_id)
    )
    return result


def proof_data(proof):
    result = row_dict(proof)
    for field in ("object_key", "sha256", "storage_driver"):
        result.pop(field, None)
    result["image_url"] = "/api/v1/platform/proofs/" + str(proof.id) + "/image"
    return result


def invoice_data_many(db, invoices):
    if not invoices:
        return []
    proofs = {invoice.id: [] for invoice in invoices}
    for proof in (
        db.query(PaymentProof)
        .filter(PaymentProof.invoice_id.in_(proofs))
        .order_by(PaymentProof.uploaded_at.desc(), PaymentProof.id.desc())
    ):
        proofs[proof.invoice_id].append(proof_data(proof))
    results = []
    for invoice in invoices:
        result = row_dict(invoice)
        result["is_overdue"] = (
            invoice.status in ("awaiting_payment", "rejected")
            and aware(invoice.due_at) <= now()
        )
        result["proofs"] = proofs[invoice.id]
        results.append(result)
    return results


def invoice_data(db, invoice):
    return invoice_data_many(db, [invoice])[0]


def account_data(db, user):
    result = row_dict(user)
    result["is_platform_admin"] = user.role == "platform_admin"
    result["can_access_gym"] = False
    result["subscription_status"] = None
    if user.gym_id:
        row = (
            db.query(GymSubscription, PlatformPlan.name)
            .join(PlatformPlan, PlatformPlan.id == GymSubscription.plan_id)
            .filter(GymSubscription.gym_id == user.gym_id)
            .first()
        )
        sub = row[0] if row else None
        result["can_access_gym"] = has_access(sub)
        result["subscription_status"] = effective_status(sub)
        if sub:
            result["member_limit"] = sub.member_limit
            result["coach_limit"] = sub.coach_limit
            result["platform_plan_name"] = row[1]
    return result


def lock_gym(db, gym_id):
    gym = (
        db.query(Gym)
        .filter(Gym.id == gym_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if gym is None:
        raise HTTPException(404, "Gym not found.")
    return gym


def plan_or_404(db, plan_id, active=False):
    plan = db.get(PlatformPlan, plan_id)
    if plan is None or (active and not plan.is_active):
        raise HTTPException(422, "Choose an available platform subscription plan.")
    return plan


def gym_detail(db, gym_id, admin=False):
    gym = db.get(Gym, gym_id)
    if gym is None:
        raise HTTPException(404, "Gym not found.")
    application = (
        db.query(GymApplication).filter(GymApplication.gym_id == gym_id).first()
    )
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == gym_id).first()
    )
    owner = gym_owner(db, gym_id)
    invoices = (
        db.query(PlatformInvoice)
        .filter(PlatformInvoice.gym_id == gym_id)
        .order_by(PlatformInvoice.id.desc())
        .limit(50)
        .all()
    )
    return {
        "gym": row_dict(gym),
        "owner": row_dict(owner),
        "application": application_data(db, application, admin),
        "subscription": subscription_data(db, subscription),
        "invoices": invoice_data_many(db, invoices),
        "storage_ready": storage.storage_ready(),
    }


def submit_application(db, owner, form, updating=False, new_branch=False):
    if owner.role != "owner":
        raise HTTPException(403, "Only an owner can register a gym or branch.")
    if updating and owner.gym_id:
        lock_gym(db, owner.gym_id)
    account = (
        db.query(User)
        .filter(User.id == owner.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    plan = plan_or_404(db, form.platform_plan_id, active=True)
    if account.gym_id and not updating and not new_branch:
        raise HTTPException(409, "Your gym registration has already been submitted.")
    gym_fields = {
        key: getattr(form, key)
        for key in ("name", "address", "contact_phone", "description")
    }
    if updating:
        if not account.gym_id:
            raise HTTPException(404, "Submit your gym registration first.")
        gym = lock_gym(db, account.gym_id)
        application = (
            db.query(GymApplication).filter(GymApplication.gym_id == gym.id).one()
        )
        if application.status not in (
            "pending_review",
            "changes_requested",
            "rejected",
        ):
            raise HTTPException(
                409,
                "Your registration is already verified. Contact support to change legal registration details.",
            )
        for key, value in gym_fields.items():
            setattr(gym, key, value)
        application.version += 1
    else:
        gym = Gym(**gym_fields, member_limit=plan.member_limit)
        db.add(gym)
        db.flush()
        if not account.gym_id:
            account.gym_id = gym.id
        application = GymApplication(gym_id=gym.id, owner_id=account.id)
        db.add(application)
        db.add(
            GymSubscription(
                gym_id=gym.id,
                plan_id=plan.id,
                member_limit=plan.member_limit,
                coach_limit=plan.coach_limit,
                billing_price=plan.price,
                billing_currency=plan.currency,
                billing_duration_days=plan.duration_days,
            )
        )
    application.requested_plan_id = plan.id
    for key in (
        "legal_name",
        "registration_number",
        "business_email",
        "city",
        "country",
        "website",
        "owner_statement",
    ):
        setattr(application, key, str(getattr(form, key)))
    application.status = "pending_review"
    application.public_note = "Your registration has been received. The platform team will verify your details."
    application.updated_at = now()
    notify_admins(
        db,
        "Gym registration needs review",
        gym.name + " submitted a registration for " + plan.name + ".",
    )
    notify(
        db,
        owner.id,
        "Registration submitted",
        "Your gym is pending review. Track its status in Platform subscription.",
        "platform",
    )
    audit(
        db,
        owner.id,
        "application.resubmitted" if updating else "application.submitted",
        "Gym details submitted by owner.",
        gym.id,
    )
    save_changes(db)
    return gym_detail(db, gym.id)


def activate(db, subscription, plan, actor_id, note, duration_days=None, paid=False):
    old_end = subscription.current_period_end
    was_active = has_access(subscription)
    start = now()
    subscription.status = "active"
    subscription.plan_id = plan.id
    subscription.billing_price = plan.price
    subscription.billing_currency = plan.currency
    subscription.billing_duration_days = plan.duration_days
    subscription.member_limit = plan.member_limit
    subscription.coach_limit = plan.coach_limit
    subscription.public_note = note
    subscription.updated_by = actor_id
    subscription.updated_at = now()
    subscription.version += 1
    if plan.price == 0 and not paid:
        subscription.current_period_start = start
        subscription.current_period_end = None
    else:
        base = (
            aware(old_end)
            if was_active and old_end and aware(old_end) > start
            else start
        )
        if not (was_active and old_end and aware(old_end) > start):
            subscription.current_period_start = start
        subscription.current_period_end = base + timedelta(
            days=duration_days or plan.duration_days
        )
    db.get(Gym, subscription.gym_id).member_limit = subscription.member_limit


def review_application(db, admin, gym_id, form):
    gym = lock_gym(db, gym_id)
    application = db.query(GymApplication).filter(GymApplication.gym_id == gym_id).one()
    if application.version != form.version:
        raise HTTPException(
            409, "This application changed. Refresh it before making a decision."
        )
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == gym_id).one()
    )
    application.public_note = form.public_note
    application.internal_note = form.internal_note
    application.version += 1
    application.updated_at = now()
    if form.decision == "verify":
        if not form.fact_checked:
            raise HTTPException(
                422,
                "Confirm that you independently checked the gym and contact details.",
            )
        application.status = "verified"
        application.verified_by = admin.id
        application.verified_at = now()
        plan = plan_or_404(db, application.requested_plan_id, active=True)
        if plan.price == 0:
            activate(db, subscription, plan, admin.id, form.public_note)
            audit(
                db,
                admin.id,
                "subscription.free_approved",
                form.public_note,
                gym_id,
                {"plan_id": plan.id},
            )
    elif form.decision == "request_changes":
        application.status = "changes_requested"
    else:
        application.status = "rejected"
        subscription.status = "suspended"
        subscription.public_note = form.public_note
        subscription.updated_by = admin.id
        subscription.updated_at = now()
        subscription.version += 1
    notify(
        db,
        application.owner_id,
        "Gym registration updated",
        form.public_note,
        "platform",
    )
    audit(
        db,
        admin.id,
        "application." + form.decision,
        form.public_note,
        gym_id,
        {"application_version": application.version, "fact_checked": form.fact_checked},
    )
    save_changes(db)
    return gym_detail(db, gym_id, admin=True)


def issue_invoice(db, admin, gym_id, form):
    gym = lock_gym(db, gym_id)
    application = db.query(GymApplication).filter(GymApplication.gym_id == gym_id).one()
    if application.status != "verified":
        raise HTTPException(
            409, "Verify the gym's registration before sending a payment link."
        )
    plan = plan_or_404(db, form.plan_id, active=True)
    if plan.price <= 0:
        raise HTTPException(
            422,
            "Free plans do not need a payment link. Use the subscription controls to approve the free plan.",
        )
    if form.due_at.tzinfo is None or aware(form.due_at) <= now():
        raise HTTPException(422, "Choose a future payment deadline with a time zone.")
    pending = (
        db.query(PlatformInvoice)
        .filter(
            PlatformInvoice.gym_id == gym_id,
            PlatformInvoice.status.in_(
                ["awaiting_payment", "proof_submitted", "rejected"]
            ),
        )
        .with_for_update()
        .populate_existing()
        .all()
    )
    if any(invoice.status == "proof_submitted" for invoice in pending):
        raise HTTPException(
            409,
            "Review the submitted payment evidence before issuing another payment link.",
        )
    for old in pending:
        old.status = "cancelled"
        old.version += 1
        old.decision_note = "Replaced by a new payment request: " + form.reason
    invoice = PlatformInvoice(
        gym_id=gym_id,
        plan_id=plan.id,
        plan_name=plan.name,
        amount=plan.price,
        currency=plan.currency,
        duration_days=plan.duration_days,
        member_limit=plan.member_limit,
        coach_limit=plan.coach_limit,
        payment_url=form.payment_url,
        instructions=form.instructions,
        due_at=aware(form.due_at),
        created_by=admin.id,
    )
    db.add(invoice)
    db.flush()
    notify(
        db,
        application.owner_id,
        "Ready for payment",
        "Your "
        + plan.name
        + " payment link is ready. Open Platform subscription to pay and upload your receipt.",
        "platform",
    )
    audit(
        db,
        admin.id,
        "invoice.issued",
        form.reason,
        gym_id,
        {"invoice_id": invoice.id, "amount": str(invoice.amount), "plan_id": plan.id},
    )
    save_changes(db)
    return invoice_data(db, invoice)


def submit_proof(db, owner, invoice_id, contents, reference):
    invoice = (
        db.query(PlatformInvoice)
        .filter(
            PlatformInvoice.id == invoice_id, PlatformInvoice.gym_id == owner.gym_id
        )
        .with_for_update()
        .populate_existing()
        .first()
    )
    if invoice is None:
        raise HTTPException(404, "Payment request not found.")
    if invoice.status not in ("awaiting_payment", "rejected"):
        raise HTTPException(
            409, "This payment request is not accepting another receipt."
        )
    if aware(invoice.due_at) <= now():
        raise HTTPException(
            409,
            "This payment link has expired. Ask the platform team for a new request before paying.",
        )
    clean, checksum = storage.normalize_receipt(contents)
    driver = storage.storage_driver()
    key = (
        "receipts/gym-"
        + str(owner.gym_id)
        + "/invoice-"
        + str(invoice.id)
        + "/"
        + uuid4().hex
        + ".jpg"
    )
    storage.put_receipt(key, clean, driver)
    try:
        proof = PaymentProof(
            invoice_id=invoice.id,
            gym_id=owner.gym_id,
            uploaded_by=owner.id,
            object_key=key,
            storage_driver=driver,
            size_bytes=len(clean),
            sha256=checksum,
            reference=reference,
        )
        db.add(proof)
        invoice.status = "proof_submitted"
        invoice.version += 1
        notify_admins(
            db,
            "Payment receipt needs review",
            invoice.invoice_number + " has a receipt awaiting verification.",
        )
        audit(
            db,
            owner.id,
            "proof.submitted",
            "Owner submitted payment evidence.",
            owner.gym_id,
            {"invoice_id": invoice.id, "sha256": checksum},
        )
        save_changes(db)
        return invoice_data(db, invoice)
    except Exception:
        db.rollback()
        storage.remove_receipt(key, driver)
        raise


def review_proof(db, admin, proof_id, form):
    proof = db.get(PaymentProof, proof_id)
    if proof is None:
        raise HTTPException(404, "Receipt not found.")
    # Every approval locks the gym before the invoice to serialize entitlements.
    lock_gym(db, proof.gym_id)
    invoice = (
        db.query(PlatformInvoice)
        .filter(PlatformInvoice.id == proof.invoice_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    db.refresh(proof)
    if (
        invoice.version != form.version
        or invoice.status != "proof_submitted"
        or proof.status != "pending"
    ):
        raise HTTPException(
            409,
            "This payment review has already changed. Refresh before making a decision.",
        )
    proof.reviewed_by = admin.id
    proof.reviewed_at = now()
    proof.review_note = form.reason
    invoice.version += 1
    invoice.decision_note = form.reason
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == proof.gym_id).one()
    )
    if form.decision == "approve":
        if not form.payment_verified:
            raise HTTPException(
                422,
                "Verify the payment with your bank or payment provider; the screenshot alone is not payment confirmation.",
            )
        application = (
            db.query(GymApplication).filter(GymApplication.gym_id == proof.gym_id).one()
        )
        if application.status != "verified":
            raise HTTPException(
                409, "Verify the gym registration before approving payment."
            )
        if subscription.status in ("suspended", "cancelled"):
            raise HTTPException(
                409,
                "Resolve the gym suspension or cancellation before approving this payment.",
            )
        plan = db.get(PlatformPlan, invoice.plan_id)
        activate(
            db,
            subscription,
            plan,
            admin.id,
            form.reason,
            invoice.duration_days,
            paid=True,
        )
        # The purchased invoice keeps the entitlements quoted at issuance.
        subscription.billing_price = invoice.amount
        subscription.billing_currency = invoice.currency
        subscription.billing_duration_days = invoice.duration_days
        subscription.member_limit = invoice.member_limit
        subscription.coach_limit = invoice.coach_limit
        db.get(Gym, proof.gym_id).member_limit = invoice.member_limit
        proof.status = "approved"
        invoice.status = "approved"
        invoice.approved_by = admin.id
        invoice.approved_at = now()
    else:
        proof.status = "rejected"
        invoice.status = "rejected"
    owner = gym_owner(db, proof.gym_id)
    notify(
        db,
        owner.id,
        "Payment " + ("approved" if form.decision == "approve" else "needs attention"),
        form.reason,
        "platform",
    )
    audit(
        db,
        admin.id,
        "proof." + form.decision,
        form.reason,
        proof.gym_id,
        {
            "proof_id": proof.id,
            "invoice_id": invoice.id,
            "payment_verified": form.payment_verified,
        },
    )
    save_changes(db)
    return gym_detail(db, proof.gym_id, admin=True)


def change_subscription(db, admin, gym_id, form):
    lock_gym(db, gym_id)
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == gym_id).one()
    )
    application = db.query(GymApplication).filter(GymApplication.gym_id == gym_id).one()
    if subscription.version != form.version:
        raise HTTPException(409, "The subscription has changed. Refresh before saving.")
    plan = plan_or_404(db, form.plan_id)
    before = {
        "status": subscription.status,
        "plan_id": subscription.plan_id,
        "period_end": (
            subscription.current_period_end.isoformat()
            if subscription.current_period_end
            else None
        ),
    }
    if form.status == "active":
        if application.status != "verified":
            raise HTTPException(
                409, "Independently verify the registration before enabling access."
            )
        if plan.price > 0 and (
            form.period_end is None
            or form.period_end.tzinfo is None
            or aware(form.period_end) <= now()
        ):
            raise HTTPException(
                422,
                "A paid-plan manual activation needs a future period end with a time zone.",
            )
        subscription.current_period_start = subscription.current_period_start or now()
        subscription.current_period_end = (
            aware(form.period_end) if plan.price > 0 else None
        )
    elif form.period_end is not None:
        if form.period_end.tzinfo is None:
            raise HTTPException(422, "Supply a time zone for the period end.")
        subscription.current_period_end = aware(form.period_end)
    subscription.plan_id = plan.id
    subscription.billing_price = plan.price
    subscription.billing_currency = plan.currency
    subscription.billing_duration_days = plan.duration_days
    subscription.status = form.status
    subscription.member_limit = plan.member_limit
    subscription.coach_limit = plan.coach_limit
    subscription.public_note = form.public_note or form.reason
    subscription.updated_by = admin.id
    subscription.updated_at = now()
    subscription.version += 1
    db.get(Gym, gym_id).member_limit = plan.member_limit
    audit(
        db,
        admin.id,
        "subscription.changed",
        form.reason,
        gym_id,
        {
            "before": before,
            "after": {"status": form.status, "plan_id": plan.id},
            "manual_override": True,
        },
    )
    notify(
        db,
        application.owner_id,
        "Subscription updated",
        subscription.public_note,
        "platform",
    )
    save_changes(db)
    return gym_detail(db, gym_id, admin=True)


def request_plan(db, owner, form):
    lock_gym(db, owner.gym_id)
    application = (
        db.query(GymApplication).filter(GymApplication.gym_id == owner.gym_id).one()
    )
    plan = plan_or_404(db, form.plan_id, active=True)
    application.requested_plan_id = plan.id
    application.version += 1
    audit(
        db,
        owner.id,
        "subscription.plan_requested",
        form.note or "Owner requested a platform plan review.",
        owner.gym_id,
        {"plan_id": plan.id},
    )
    notify_admins(
        db,
        "Subscription plan request",
        db.get(Gym, owner.gym_id).name + " requested " + plan.name + ". " + form.note,
    )
    save_changes(db)
    return gym_detail(db, owner.gym_id)


def list_gyms(db, search, status, limit, offset):
    query = (
        db.query(Gym, GymApplication, GymSubscription, User, PlatformPlan)
        .join(GymApplication, GymApplication.gym_id == Gym.id)
        .join(GymSubscription, GymSubscription.gym_id == Gym.id)
        .join(User, User.id == GymApplication.owner_id)
        .join(PlatformPlan, PlatformPlan.id == GymSubscription.plan_id)
    )
    if search:
        query = query.filter(
            or_(
                Gym.name.ilike("%" + search + "%"),
                User.email.ilike("%" + search + "%"),
                GymApplication.legal_name.ilike("%" + search + "%"),
            )
        )
    if status in ("pending_review", "changes_requested", "verified", "rejected"):
        query = query.filter(GymApplication.status == status)
    elif status == "active":
        query = query.filter(
            GymSubscription.status == "active",
            or_(
                GymSubscription.current_period_end.is_(None),
                GymSubscription.current_period_end > now(),
            ),
        )
    elif status == "past_due":
        query = query.filter(
            or_(
                GymSubscription.status == "past_due",
                and_(
                    GymSubscription.status == "active",
                    GymSubscription.current_period_end <= now(),
                ),
            )
        )
    elif status in ("pending", "suspended", "cancelled"):
        query = query.filter(GymSubscription.status == status)
    total = query.count()
    rows = query.order_by(Gym.id.desc()).offset(offset).limit(limit).all()
    gym_ids = [row[0].id for row in rows]
    member_counts = (
        dict(
            db.query(User.gym_id, func.count(User.id))
            .filter(
                User.gym_id.in_(gym_ids),
                User.role == "member",
                User.is_active.is_(True),
            )
            .group_by(User.gym_id)
            .all()
        )
        if gym_ids
        else {}
    )
    items = []
    for gym, application, sub, account, plan in rows:
        items.append(
            {
                "id": gym.id,
                "name": gym.name,
                "city": application.city,
                "owner_name": account.name,
                "owner_email": account.email,
                "avatar_seed": account.avatar_seed,
                "application_status": application.status,
                "subscription_status": effective_status(sub),
                "plan_name": plan.name,
                "submitted_at": application.submitted_at,
                "member_count": member_counts.get(gym.id, 0),
            }
        )
    return {"items": items, "total": total}


def platform_overview(db):
    # Scalar subqueries keep independent counters in one database round trip.
    total = db.query(func.count(GymApplication.id)).scalar_subquery()
    active = (
        db.query(func.count(GymSubscription.id))
        .filter(
            GymSubscription.status == "active",
            or_(
                GymSubscription.current_period_end.is_(None),
                GymSubscription.current_period_end > now(),
            ),
        )
        .scalar_subquery()
    )
    registrations = (
        db.query(func.count(GymApplication.id))
        .filter(GymApplication.status == "pending_review")
        .scalar_subquery()
    )
    payments = (
        db.query(func.count(PlatformInvoice.id))
        .filter(PlatformInvoice.status == "proof_submitted")
        .scalar_subquery()
    )
    revenue = (
        db.query(func.coalesce(func.sum(PlatformInvoice.amount), 0))
        .filter(
            PlatformInvoice.status == "approved",
            PlatformInvoice.approved_at
            >= aware(datetime.combine(today().replace(day=1), time.min, GYM_TIMEZONE)),
        )
        .scalar_subquery()
    )
    counts = db.query(total, active, registrations, payments, revenue).one()
    return {
        "total_gyms": counts[0],
        "active_gyms": counts[1],
        "pending_registrations": counts[2],
        "pending_payments": counts[3],
        "monthly_revenue": float(counts[4]),
        "storage_ready": storage.storage_ready(),
        "storage_driver": storage.storage_driver(),
    }
