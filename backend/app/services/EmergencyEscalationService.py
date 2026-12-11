"""EmergencyEscalationService: consent-based multi-channel (Email + WhatsApp) escalation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.companion import DeliveryStatus, EmergencyEvent, TrustedContact
from backend.app.models.user import User
from backend.app.services import DeliveryStatusService, EmailService, WhatsAppService
from backend.app.services.notification_service import create_notification


def get_consented_contacts(
    db: Session,
    user_id: int,
    selected_contact_ids: Optional[list[int]] = None,
) -> list[TrustedContact]:
    """Return only contacts with notify_consent=True, optionally filtered to user-selected IDs."""
    query = db.query(TrustedContact).filter(
        TrustedContact.user_id == user_id,
        TrustedContact.notify_consent.is_(True),
    )
    if selected_contact_ids:
        query = query.filter(TrustedContact.id.in_(selected_contact_ids))
    return query.order_by(
        TrustedContact.escalation_order.asc(),
        TrustedContact.is_primary.desc(),
        TrustedContact.id.asc(),
    ).all()


def _channels_for_contact(contact: TrustedContact) -> list[str]:
    pref = (contact.preferred_channels or "email").strip().lower()
    if pref == "both":
        return ["email", "whatsapp"]
    if pref == "whatsapp":
        return ["whatsapp"]
    return ["email"]


def dispatch_to_consented_contacts(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    is_test_mode: bool,
    emergency_event: Optional[EmergencyEvent] = None,
    checkin_id: Optional[int] = None,
    selected_contact_ids: Optional[list[int]] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    maps_url: Optional[str] = None,
) -> list[DeliveryStatus]:
    """Notify consented trusted contacts across selected channels (Email/WhatsApp) without duplicates."""
    consented = get_consented_contacts(db, user_id, selected_contact_ids=selected_contact_ids)
    deliveries: list[DeliveryStatus] = []

    user = db.query(User).filter(User.id == user_id).first()
    user_name = user.full_name if user else "SAATHI AI User"
    email_notifications_enabled = bool(user and user.profile and user.profile.notifications_enabled)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    resolved_maps_url = maps_url or (
        f"https://maps.google.com/?q={latitude:.6f},{longitude:.6f}"
        if latitude is not None and longitude is not None
        else None
    )

    create_notification(
        db=db,
        user_id=user_id,
        title=title,
        message=message,
        notification_type="safety",
        is_test=is_test_mode,
    )

    if not consented:
        deliveries.append(
            DeliveryStatusService.record_delivery(
                db=db,
                user_id=user_id,
                contact_name="No Consented Contacts",
                channel="in_app",
                delivery_state="simulated_test" if is_test_mode else "failed",
                detail=(
                    "In-app alert recorded. No selected trusted contacts have notification consent enabled, "
                    "so no external email or WhatsApp message was sent."
                ),
                emergency_event_id=emergency_event.id if emergency_event else None,
                checkin_id=checkin_id,
            )
        )
        return deliveries

    coords_text = (
        f"{latitude:.6f}, {longitude:.6f}"
        if latitude is not None and longitude is not None
        else "Location unavailable (GPS permission not granted or unsupported)"
    )

    for contact in consented:
        for ch in _channels_for_contact(contact):
            if DeliveryStatusService.has_duplicate_delivery(
                db=db,
                user_id=user_id,
                contact_name=contact.name,
                channel=ch,
                emergency_event_id=emergency_event.id if emergency_event else None,
                checkin_id=checkin_id,
            ):
                continue

            target_addr = contact.email if ch == "email" else contact.phone
            if (
                is_test_mode
                and ch == "email"
                and contact.email
                and email_notifications_enabled
                and get_settings().is_email_configured()
            ):
                test_lines = [
                    "THIS IS A PRACTICE ALERT (TEST). No action is needed.",
                    "",
                    f"Hello {contact.name},",
                    "",
                    f"{user_name} is testing the SAATHI AI SOS button. In a real emergency you would get "
                    "an email like this one, without the word TEST.",
                    f"Time: {now_iso}",
                    f"Location: {coords_text}",
                ]
                if resolved_maps_url:
                    test_lines.append(f"Map: {resolved_maps_url}")
                test_lines += ["", f"Message: {message}", "", "— SAATHI AI"]
                test_html = (
                    "<p style='background:#fff4ce;padding:8px;border-radius:6px'><strong>PRACTICE ALERT (TEST)</strong>"
                    " — no action is needed.</p>"
                    f"<p>Hello <strong>{contact.name}</strong>,</p>"
                    f"<p><strong>{user_name}</strong> is testing the SAATHI AI SOS button. In a real emergency you would "
                    "get an email like this one, without the word TEST.</p>"
                    f"<ul><li><strong>Time:</strong> {now_iso}</li><li><strong>Location:</strong> {coords_text}</li>"
                    + (f"<li><strong>Map:</strong> <a href=\"{resolved_maps_url}\">Open in Google Maps</a></li>" if resolved_maps_url else "")
                    + "</ul>"
                )
                ok, detail = EmailService.send_email(
                    to_email=contact.email,
                    subject=f"[TEST] {title}",
                    text_body="\n".join(test_lines),
                    html_body=test_html,
                )
                deliveries.append(
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=user_id,
                        contact_name=contact.name,
                        recipient_address=contact.email,
                        channel="email",
                        delivery_state="delivered" if ok else "failed",
                        detail=f"PRACTICE (TEST) email: {detail}",
                        emergency_event_id=emergency_event.id if emergency_event else None,
                        checkin_id=checkin_id,
                        trusted_contact_id=contact.id,
                    )
                )
                continue
            if is_test_mode:
                deliveries.append(
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=user_id,
                        contact_name=contact.name,
                        recipient_address=target_addr,
                        channel=ch,
                        delivery_state="simulated_test",
                        detail=(
                            f"Simulated {ch.upper()} test alert prepared for {contact.name} "
                            f"({target_addr or f'no {ch} target set'}). Awaiting human acknowledgement."
                        ),
                        emergency_event_id=emergency_event.id if emergency_event else None,
                        checkin_id=checkin_id,
                        trusted_contact_id=contact.id,
                    )
                )
                continue

            if not contact.is_available and not is_test_mode:
                deliveries.append(
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=user_id,
                        contact_name=contact.name,
                        recipient_address=target_addr,
                        channel=ch,
                        delivery_state="queued",
                        detail=(
                            f"Queued for {contact.name} (currently marked unavailable"
                            + (f"; availability: {contact.availability_preferences}" if contact.availability_preferences else "")
                            + ")."
                        ),
                        emergency_event_id=emergency_event.id if emergency_event else None,
                        checkin_id=checkin_id,
                        trusted_contact_id=contact.id,
                    )
                )
                continue

            if ch == "email":
                if not email_notifications_enabled:
                    deliveries.append(
                        DeliveryStatusService.record_delivery(
                            db=db,
                            user_id=user_id,
                            contact_name=contact.name,
                            recipient_address=contact.email,
                            channel="email",
                            delivery_state="failed",
                            detail="Email notifications are disabled in user settings.",
                            emergency_event_id=emergency_event.id if emergency_event else None,
                            checkin_id=checkin_id,
                            trusted_contact_id=contact.id,
                        )
                    )
                    continue

                if not contact.email:
                    deliveries.append(
                        DeliveryStatusService.record_delivery(
                            db=db,
                            user_id=user_id,
                            contact_name=contact.name,
                            channel="email",
                            delivery_state="failed",
                            detail="No email address on file for this trusted contact; email not sent.",
                            emergency_event_id=emergency_event.id if emergency_event else None,
                            checkin_id=checkin_id,
                            trusted_contact_id=contact.id,
                        )
                    )
                    continue

                text_body = (
                    f"SAATHI AI SOS Alert\n\n"
                    f"Hello {contact.name},\n\n"
                    f"{user_name} has requested assistance via SAATHI AI.\n"
                    f"Alert: {title}\n"
                    f"Timestamp: {now_iso}\n"
                    f"GPS Coordinates: {coords_text}\n"
                    + (f"Google Maps Link: {resolved_maps_url}\n" if resolved_maps_url else "")
                    + f"\nDetails: {message}\n\n"
                    "Note: SAATHI AI does not automatically contact emergency services. "
                    "Please check in directly with them.\n\n— SAATHI AI"
                )
                html_body = (
                    f"<h2>SAATHI AI SOS Alert</h2>"
                    f"<p>Hello <strong>{contact.name}</strong>,</p>"
                    f"<p><strong>{user_name}</strong> has requested assistance.</p>"
                    f"<ul>"
                    f"<li><strong>Timestamp:</strong> {now_iso}</li>"
                    f"<li><strong>GPS Coordinates:</strong> {coords_text}</li>"
                    + (
                        f"<li><strong>Location Map:</strong> <a href=\"{resolved_maps_url}\">{resolved_maps_url}</a></li>"
                        if resolved_maps_url
                        else ""
                    )
                    + f"</ul><p>{message}</p>"
                    "<p><em>SAATHI AI does not automatically call emergency services.</em></p>"
                )
                ok, detail = EmailService.send_email(
                    to_email=contact.email,
                    subject=f"SAATHI AI SOS Alert: {title}",
                    text_body=text_body,
                    html_body=html_body,
                )
                deliveries.append(
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=user_id,
                        contact_name=contact.name,
                        recipient_address=contact.email,
                        channel="email",
                        delivery_state="delivered" if ok else "failed",
                        detail=f"{detail} (Awaiting human acknowledgement.)",
                        emergency_event_id=emergency_event.id if emergency_event else None,
                        checkin_id=checkin_id,
                        trusted_contact_id=contact.id,
                    )
                )

            elif ch == "whatsapp":
                ok, detail = WhatsAppService.send_whatsapp_sos(
                    to_phone=contact.phone,
                    contact_name=contact.name,
                    user_name=user_name,
                    timestamp_str=now_iso,
                    maps_url=resolved_maps_url,
                    notes=message,
                )
                deliveries.append(
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=user_id,
                        contact_name=contact.name,
                        recipient_address=contact.phone,
                        channel="whatsapp",
                        delivery_state="delivered" if ok else "failed",
                        detail=f"{detail} (Awaiting human acknowledgement.)",
                        emergency_event_id=emergency_event.id if emergency_event else None,
                        checkin_id=checkin_id,
                        trusted_contact_id=contact.id,
                    )
                )

    if emergency_event is not None and selected_contact_ids is not None:
        emergency_event.selected_contact_ids_json = json.dumps(selected_contact_ids)
        db.commit()

    return deliveries
