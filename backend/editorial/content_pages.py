"""Starting content of the policy pages and the About page. Staff change it in Wagtail."""

from __future__ import annotations

import json
import re
from typing import Any

from django.utils.html import escape

# Only headings: the owner writes the text. {{names}} are filled in by cms.policy_values.
POLICIES: dict[str, tuple[str, list[str]]] = {
    "shipping": (
        "Shipping Policy",
        [
            "Where we deliver",
            "Dispatch",
            "Delivery time",
            "Charges",
            "Tracking",
            "Damaged or missing parcels",
        ],
    ),
    "returns": (
        "Returns and Refunds Policy",
        [
            "Return period",
            "What can be returned",
            "What cannot be returned",
            "How to return an item",
            "Inspection and refund",
            "Cancelled orders",
        ],
    ),
    "privacy": (
        "Privacy Policy",
        [
            "Who is responsible",
            "What we collect",
            "Why we use it",
            "Who receives it",
            "How long we keep it",
            "Your rights",
            "Cookies",
            "Complaints",
        ],
    ),
    "terms": (
        "Terms and Conditions",
        [
            "Who we are",
            "Orders",
            "Prices and payment",
            "Cancelling an order",
            "Custom 3D printing",
            "Returns and warranty",
            "Liability",
            "Law and disputes",
            "Complaints",
        ],
    ),
}

ABOUT: dict[str, Any] = {
    "title": "About Us",
    "slug": "about",
    "hero_title": "From a spool to a finished part",
    "hero_text": (
        "AVN Nexora sells 3D printing filament and prints custom parts for makers and "
        "businesses across India, from Bengaluru."
    ),
    "hero_picture_alt": "3D printer building a blue vase from a spool of filament",
    "who_title": "Who we are",
    "who_text": (
        "<p>Good filament should come with clear facts. Every product page gives the "
        "temperature, speed and print surface to use.</p>"
        "<p>No printer? Send us your 3D model. We check it, tell you the price, and print it "
        "in the material that fits the job.</p>"
    ),
    "who_picture_alt": "Close view of red filament wound on a spool",
    "points": [
        {"type": "point", "value": "Delivery across India, with the cost shown before you pay"},
        {"type": "point", "value": "Email and ticket support, Monday to Saturday"},
    ],
    "services": [
        {
            "type": "service",
            "value": {
                "title": "Filaments",
                "text": "PLA, PETG, ABS, TPU and carbon-fibre filament on 1 kg spools.",
                "link_label": "Shop filaments",
                "href": "/shop",
                "picture": "",
            },
        },
        {
            "type": "service",
            "value": {
                "title": "Custom 3D printing",
                "text": "Upload a model, choose the material and ask for a price.",
                "link_label": "Start a custom print",
                "href": "/custom-print",
                "picture": "",
            },
        },
        {
            "type": "service",
            "value": {
                "title": "Corporate orders",
                "text": "Value packs and batches of parts for schools, print farms and teams.",
                "link_label": "Ask for an offer",
                "href": "/b2b",
                "picture": "",
            },
        },
    ],
}


SERVICES: dict[str, Any] = {
    "title": "Services",
    "slug": "services",
    "hero_title": "From your idea to a part in your hand",
    "hero_text": (
        "Send a 3D model and we check it, tell you the price and print it. "
        "One piece or a small batch, delivered across India."
    ),
    "services": [
        {"type": "service", "value": {"picture": "", **value}}
        for value in (
            {
                "visible": True,
                "title": "Custom 3D printing",
                "text": "Upload your model, choose the material and colour, and ask for a price. "
                "We print it layer by layer in PLA, PETG, ABS or TPU.",
                "link_label": "Upload a model",
                "href": "/custom-print",
            },
            {
                "visible": True,
                "title": "Prototypes",
                "text": "Check the shape, size and fit of a new product before you pay for "
                "tooling. Change the design and print it again.",
                "link_label": "Print a prototype",
                "href": "/custom-print",
            },
            {
                "visible": True,
                "title": "Small batches",
                "text": "The same part many times, for companies, schools and print farms. "
                "Tell us the quantity and we send an offer.",
                "link_label": "Ask for an offer",
                "href": "/b2b",
            },
            {
                "visible": True,
                "title": "Models and miniatures",
                "text": "Display models, figures and gifts printed from your file, in the colour "
                "you choose.",
                "link_label": "Send your file",
                "href": "/custom-print",
            },
            {
                "visible": False,
                "title": "Resin printing (SLA)",
                "text": "Fine detail and smooth surfaces for miniatures, jewellery patterns and "
                "dental or engineering models.",
                "link_label": "Ask us",
                "href": "/support",
            },
            {
                "visible": False,
                "title": "3D scanning",
                "text": "We scan a real object and give you a 3D model to print or change.",
                "link_label": "Ask us",
                "href": "/support",
            },
            {
                "visible": False,
                "title": "3D design",
                "text": "No model yet? Send a sketch or photo with sizes, and we draw it for you.",
                "link_label": "Ask us",
                "href": "/support",
            },
            {
                "visible": False,
                "title": "Architectural models",
                "text": "Scale models of buildings and sites from your drawings.",
                "link_label": "Ask us",
                "href": "/support",
            },
        )
    ],
    "steps": [
        {"type": "step", "value": {"title": title, "text": text}}
        for title, text in (
            ("Send your file", "Upload an STL, 3MF, OBJ or STEP file and choose the material."),
            ("Get the price", "We check the model and send you a quote."),
            ("Accept and pay", "We start to print when you accept the quote."),
            ("Receive it", "We pack the parts and send them to your address."),
        )
    ],
}


def services_values() -> dict[str, Any]:
    """SERVICES with its lists as the JSON text that a StreamField reads."""
    return {
        key: json.dumps(value) if isinstance(value, list) else value
        for key, value in SERVICES.items()
    }


def headings_html(headings: list[str]) -> str:
    return "".join(f"<h2>{escape(text)}</h2><p></p>" for text in headings)


def text_to_html(text: str) -> str:
    """A policy text from Django admin (“1. Heading”, “- item”, lines) as rich text."""
    parts: list[str] = []
    items: list[str] = []

    def close_list() -> None:
        if items:
            parts.append("<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>")
            items.clear()

    for raw in text.splitlines():
        line = raw.strip()
        bullet = re.match(r"^[-*]\s+(.*)", line)
        if bullet:
            items.append(escape(bullet[1]))
            continue
        close_list()
        if not line:
            continue
        if heading := re.match(r"^#{1,6}\s+(.*)", line):
            parts.append(f"<h2>{escape(heading[1])}</h2>")
        elif re.match(r"^\d+[.)]\s+", line):
            parts.append(f"<h2>{escape(line)}</h2>")
        else:
            parts.append(f"<p>{escape(line.lstrip('> '))}</p>")
    close_list()
    return "".join(parts)


def about_values() -> dict[str, Any]:
    """ABOUT with its lists as the JSON text that a StreamField reads."""
    return {
        key: json.dumps(value) if isinstance(value, list) else value for key, value in ABOUT.items()
    }
