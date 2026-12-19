"""Universal dynamic project-domain detection and cross-domain checklist composition."""

import re
from dataclasses import dataclass

from app.schemas import ProjectType, QuestionPriority, RequirementCategory


@dataclass(frozen=True)
class DomainDefinition:
    """Metadata and detection cues for any client project domain."""

    key: str
    label: str
    pattern: re.Pattern[str]
    extraction_guidance: str


_DOMAIN_DEFINITIONS: tuple[DomainDefinition, ...] = (
    DomainDefinition(
        key="ai_ml",
        label="AI / Machine Learning",
        pattern=re.compile(
            r"\b(?:ai\s+model|machine\s+learning|ml\s+model|deep\s+learning|neural\s+network|"
            r"nlp|computer\s+vision|llm|rag|training\s+data|dataset|inference|classification\s+model|"
            r"prediction\s+model|fine-?tun(?:e|ing)|accuracy|f1\s+score|roc|precision|recall)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="dataset source/size, expected outputs, evaluation metrics, latency/accuracy targets, and model deployment",
    ),
    DomainDefinition(
        key="cybersecurity",
        label="Cybersecurity",
        pattern=re.compile(
            r"\b(?:cybersecurity|penetration\s+test|pentest|vulnerability\s+assessment|"
            r"security\s+audit|soc\s*2|iso\s*27001|threat\s+model|owasp|siem|firewall|remediation)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="systems in scope, threat model, testing authorisation, compliance goals, reporting, and remediation",
    ),
    DomainDefinition(
        key="iot_hardware",
        label="Hardware / IoT",
        pattern=re.compile(
            r"\b(?:iot|internet\s+of\s+things|hardware|sensor|sensors|microcontroller|esp32|"
            r"arduino|raspberry\s+pi|firmware|pcb|mqtt|ble|bluetooth|zigbee|lora|battery|power\s+supply|enclosure)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="devices/sensors, connectivity protocol, firmware, power/battery constraints, and physical deployment environment",
    ),
    DomainDefinition(
        key="digital_marketing",
        label="Digital Marketing",
        pattern=re.compile(
            r"\b(?:digital\s+marketing|social\s+media\s+campaign|seo|sem|google\s+ads|meta\s+ads|"
            r"instagram\s+ads|ad\s+campaign|lead\s+generation|content\s+calendar|roas|ctr|kpi|impressions)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="target audience, marketing channels, campaign deliverables, campaign duration, budget/ad spend, and KPIs/reporting",
    ),
    DomainDefinition(
        key="data_analytics",
        label="Data Analytics / BI",
        pattern=re.compile(
            r"\b(?:data\s+analytics|power\s+bi|tableau|looker|etl|data\s+warehouse|bigquery|"
            r"snowflake|kpi\s+dashboard|reporting\s+pipeline|data\s+visualization)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="data sources, ETL/refresh cadence, KPI metrics, dashboard views, and access permissions",
    ),
    DomainDefinition(
        key="ecommerce",
        label="E-Commerce",
        pattern=re.compile(
            r"\b(?:e-?commerce|online\s+store|shopping\s+cart|checkout|inventory|product\s+catalog|"
            r"shopify|woocommerce|sku|order\s+tracking|shipping\s+rates)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="product catalog, cart/checkout, payment methods, shipping/delivery rules, and order management",
    ),
    DomainDefinition(
        key="mobile_app",
        label="Mobile Application",
        pattern=re.compile(
            r"\b(?:mobile\s+app|android|ios|iphone|ipad|flutter|react\s+native|play\s+store|app\s+store|apk|ipa)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="iOS/Android platforms, screens, user journeys, device permissions, push/offline behavior, APIs, and store publishing",
    ),
    DomainDefinition(
        key="design_branding",
        label="Design & Branding",
        pattern=re.compile(
            r"\b(?:brand(?:ing)?|logo|business\s+card|packaging|templates?|figma|wireframes?|"
            r"mockups?|ui/ux|ui\s+design|ux\s+design|graphic\s+design|brochure|poster|flyer|brand\s+kit|style\s+guide)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="design objective, brand identity, audience, deliverables, quantities, dimensions, file formats, colours/typography, and revision rounds",
    ),
    DomainDefinition(
        key="software",
        label="Software Development",
        pattern=re.compile(
            r"\b(?:software|desktop\s+app|erp|crm|saas\s+platform|backend\s+service|microservice|"
            r"cli\s+tool|internal\s+tool|inventory\s+system|management\s+system|hr\s+portal)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="modules, user roles, workflows, architecture, integrations, security, testing, and deployment",
    ),
    DomainDefinition(
        key="website",
        label="Website Development",
        pattern=re.compile(
            r"\b(?:website|web\s+site|landing\s+page|web\s+portal|wordpress|webflow|wix|home\s+page|web\s+pages?)\b",
            re.IGNORECASE,
        ),
        extraction_guidance="website purpose, pages/navigation, functional features, content ownership, responsive behavior, hosting/domain, and launch criteria",
    ),
)

_FALLBACK_DOMAIN_MAP: dict[ProjectType, tuple[str, str]] = {
    ProjectType.WEBSITE: ("website", "Website Development"),
    ProjectType.MOBILE_APP: ("mobile_app", "Mobile Application"),
    ProjectType.DESIGN_PROJECT: ("design_branding", "Design & Branding"),
}


def detect_domains_from_request(
    request_text: str,
    selected_project_type: ProjectType,
) -> tuple[list[str], list[str], str]:
    """
    Dynamically detect relevant domains from the client's actual request text.
    Never assumes mobile-app or website domains when the text has no domain cues;
    uses a neutral 'general' domain when the request domain is unspecified.

    Returns (domain_keys, domain_labels, extraction_guidance).
    """
    text = request_text or ""
    matched_defs = [d for d in _DOMAIN_DEFINITIONS if d.pattern.search(text)]

    if not matched_defs:
        if not text.strip():
            fb_key, fb_label = _FALLBACK_DOMAIN_MAP[selected_project_type]
            return [fb_key], [fb_label], ""
        if selected_project_type == ProjectType.MOBILE_APP and re.search(r"\bapps?\b", text, re.IGNORECASE):
            return ["mobile_app"], ["Mobile Application"], _DOMAIN_DEFINITIONS[6].extraction_guidance
        if selected_project_type == ProjectType.DESIGN_PROJECT and re.search(r"\bdesigns?\b", text, re.IGNORECASE):
            return ["design_branding"], ["Design & Branding"], _DOMAIN_DEFINITIONS[7].extraction_guidance
        return (
            ["general"],
            ["General Project"],
            "project purpose, deliverables, quantities, scope, constraints, content/assets, timeline, budget, responsibilities, and acceptance criteria",
        )

    keys = [d.key for d in matched_defs]
    labels = [d.label for d in matched_defs]
    guidance = "; ".join(f"{d.label}: {d.extraction_guidance}" for d in matched_defs[:3])
    return keys, labels, guidance
