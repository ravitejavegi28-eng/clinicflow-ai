"""Multilingual notification preview engine for ClinicFlow AI.

Supports English, Hindi, and Telugu for patient bookings, cancellations,
waitlist offers, emergency changes, and manager approvals.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class NotificationPreview:
    """Structured representation of a generated notification preview."""

    recipient_name: str
    recipient_phone: str
    language: str
    channel: str  # e.g., "WhatsApp", "SMS"
    message_text: str
    template_name: str
    parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Convert the notification preview to a serializable dictionary."""
        return asdict(self)


# Localization templates for the clinical notifications
TEMPLATES = {
    "English": {
        "confirmation": (
            "Hello {patient_name}, your blood test ({service_name}) is confirmed for {date_str} "
            "at {time_str}. Technician {technician_name} has been assigned to you. "
            "Thank you for choosing ClinicFlow AI!"
        ),
        "cancelled": (
            "Hello {patient_name}, your blood test ({service_name}) scheduled for {date_str} "
            "at {time_str} has been successfully cancelled. We hope to serve you again soon."
        ),
        "waitlist_offer": (
            "Good news {patient_name}! A slot has opened up for your {service_name} on {date_str} "
            "at {time_str}. Please reply YES to confirm and accept this booking."
        ),
        "emergency_change": (
            "Hello {patient_name}, due to an unexpected technician absence, your {service_name} "
            "on {date_str} has been rescheduled from {old_time} to {new_time}. "
            "Technician {technician_name} will be assisting you. We apologize for the inconvenience."
        ),
        "manager_approval": (
            "Hello {manager_name}, a schedule repair proposal is pending your approval. "
            "Details: {change_details}. Please review and approve in the ClinicFlow dashboard."
        ),
    },
    "Hindi": {
        "confirmation": (
            "नमस्ते {patient_name}, आपका रक्त परीक्षण ({service_name}) {date_str} को {time_str} पर कन्फर्म "
            "हो गया है। तकनीशियन {technician_name} को आपके लिए नियुक्त किया गया है। "
            "क्लीनिकफ्लो एआई को चुनने के लिए धन्यवाद!"
        ),
        "cancelled": (
            "नमस्ते {patient_name}, आपका रक्त परीक्षण ({service_name}) जो {date_str} को {time_str} पर "
            "होना था, उसे सफलतापूर्वक रद्द कर दिया गया है। हम जल्द ही आपकी सेवा करने की उम्मीद करते हैं।"
        ),
        "waitlist_offer": (
            "अच्छी खबर है {patient_name}! {date_str} को {time_str} पर आपके {service_name} के लिए "
            "एक स्लॉट खाली हो गया है। इस बुकिंग को कन्फर्म करने और स्वीकार करने के लिए कृपया YES लिखकर उत्तर दें।"
        ),
        "emergency_change": (
            "नमस्ते {patient_name}, तकनीशियन की अचानक अनुपस्थिति के कारण, {date_str} को होने वाला आपका "
            "{service_name} का समय {old_time} से बदलकर {new_time} कर दिया गया है। "
            "तकनीशियन {technician_name} आपकी सहायता करेंगे। असुविधा के लिए हमें खेद है।"
        ),
        "manager_approval": (
            "नमस्ते {manager_name}, एक आपातकालीन समय-सारणी मरम्मत प्रस्ताव आपकी मंजूरी के लिए लंबित है। "
            "विवरण: {change_details}। कृपया क्लीनिकफ्लो डैशबोर्ड पर जाकर इसकी समीक्षा करें और मंजूरी दें।"
        ),
    },
    "Telugu": {
        "confirmation": (
            "నమస్కారం {patient_name}, మీ రక్త పరీక్ష ({service_name}) {date_str} తేదీన {time_str} సమయానికి "
            "ఖరారైంది. ల్యాబ్ టెక్నీషియన్ {technician_name} మీకు కేటాయించబడ్డారు. "
            "క్లినిక్‌ఫ్లో ఎఐని ఎంచుకున్నందుకు ధన్యవాదాలు!"
        ),
        "cancelled": (
            "నమస్కారం {patient_name}, {date_str} తేదీన {time_str} సమయానికి జరగాల్సిన మీ "
            "రక్త పరీక్ష ({service_name}) విజయవంతంగా రద్దయింది. మళ్లీ మీ సేవలో పాల్గొనేందుకు ఆశిస్తున్నాము."
        ),
        "waitlist_offer": (
            "మంచి వార్త {patient_name}! {date_str} తేదీన {time_str} సమయానికి మీ {service_name} "
            "పరీక్ష కోసం ఖాళీ సమయం లభించింది. ఈ బుకింగ్‌ను ఖరారు చేయడానికి దయచేసి YES అని సమాధానం ఇవ్వండి."
        ),
        "emergency_change": (
            "నమస్కారం {patient_name}, ల్యాబ్ టెక్నీషియన్ ఆకస్మిక సెలవు కారణంగా, {date_str} తేదీన జరగాల్సిన "
            "మీ {service_name} పరీక్ష సమయం {old_time} నుండి {new_time} సమయానికి మార్చబడింది. "
            "ల్యాబ్ టెక్నీషియన్ {technician_name} మీకు సహాయం చేస్తారు. మీకు కలిగిన అసౌకర్యానికి క్షమించండి."
        ),
        "manager_approval": (
            "నమస్కారం {manager_name}, ఒక అత్యవసర సమయ-సవరణ ప్రతిపాదన మీ ఆమోదం కొరకు వేచి ఉంది. "
            "వివరాలు: {change_details}. దయచేసి క్లినిక్‌ఫ్లో డ్యాష్‌బోర్డ్ ద్వారా సమీక్షించి ఆమోదించండి."
        ),
    },
}


def appointment_confirmation(
    patient_name: str,
    phone: str,
    service_name: str,
    date_str: str,
    time_str: str,
    technician_name: str,
    language: str = "English",
) -> NotificationPreview:
    """Generate a preview of the appointment confirmation message."""
    lang = language if language in TEMPLATES else "English"
    template = TEMPLATES[lang]["confirmation"]
    msg = template.format(
        patient_name=patient_name,
        service_name=service_name,
        date_str=date_str,
        time_str=time_str,
        technician_name=technician_name,
    )
    return NotificationPreview(
        recipient_name=patient_name,
        recipient_phone=phone,
        language=lang,
        channel="WhatsApp",
        message_text=msg,
        template_name="appointment_confirmation",
        parameters={
            "patient_name": patient_name,
            "service_name": service_name,
            "date_str": date_str,
            "time_str": time_str,
            "technician_name": technician_name,
        },
    )


def appointment_cancelled(
    patient_name: str,
    phone: str,
    service_name: str,
    date_str: str,
    time_str: str,
    language: str = "English",
) -> NotificationPreview:
    """Generate a preview of the appointment cancellation message."""
    lang = language if language in TEMPLATES else "English"
    template = TEMPLATES[lang]["cancelled"]
    msg = template.format(
        patient_name=patient_name,
        service_name=service_name,
        date_str=date_str,
        time_str=time_str,
    )
    return NotificationPreview(
        recipient_name=patient_name,
        recipient_phone=phone,
        language=lang,
        channel="WhatsApp",
        message_text=msg,
        template_name="appointment_cancelled",
        parameters={
            "patient_name": patient_name,
            "service_name": service_name,
            "date_str": date_str,
            "time_str": time_str,
        },
    )


def waitlist_offer(
    patient_name: str,
    phone: str,
    service_name: str,
    date_str: str,
    time_str: str,
    language: str = "English",
) -> NotificationPreview:
    """Generate a preview of the waitlist offer/upgrade message."""
    lang = language if language in TEMPLATES else "English"
    template = TEMPLATES[lang]["waitlist_offer"]
    msg = template.format(
        patient_name=patient_name,
        service_name=service_name,
        date_str=date_str,
        time_str=time_str,
    )
    return NotificationPreview(
        recipient_name=patient_name,
        recipient_phone=phone,
        language=lang,
        channel="WhatsApp",
        message_text=msg,
        template_name="waitlist_offer",
        parameters={
            "patient_name": patient_name,
            "service_name": service_name,
            "date_str": date_str,
            "time_str": time_str,
        },
    )


def emergency_schedule_change(
    patient_name: str,
    phone: str,
    service_name: str,
    date_str: str,
    old_time: str,
    new_time: str,
    technician_name: str,
    language: str = "English",
) -> NotificationPreview:
    """Generate a preview of the emergency rescheduling notification."""
    lang = language if language in TEMPLATES else "English"
    template = TEMPLATES[lang]["emergency_change"]
    msg = template.format(
        patient_name=patient_name,
        service_name=service_name,
        date_str=date_str,
        old_time=old_time,
        new_time=new_time,
        technician_name=technician_name,
    )
    return NotificationPreview(
        recipient_name=patient_name,
        recipient_phone=phone,
        language=lang,
        channel="WhatsApp",
        message_text=msg,
        template_name="emergency_schedule_change",
        parameters={
            "patient_name": patient_name,
            "service_name": service_name,
            "date_str": date_str,
            "old_time": old_time,
            "new_time": new_time,
            "technician_name": technician_name,
        },
    )


def manager_approval_pending(
    manager_name: str,
    manager_phone: str,
    change_details: str,
    language: str = "English",
) -> NotificationPreview:
    """Generate a preview of the manager approval pending notification."""
    lang = language if language in TEMPLATES else "English"
    template = TEMPLATES[lang]["manager_approval"]
    msg = template.format(
        manager_name=manager_name,
        change_details=change_details,
    )
    return NotificationPreview(
        recipient_name=manager_name,
        recipient_phone=manager_phone,
        language=lang,
        channel="WhatsApp",
        message_text=msg,
        template_name="manager_approval_pending",
        parameters={
            "manager_name": manager_name,
            "change_details": change_details,
        },
    )
