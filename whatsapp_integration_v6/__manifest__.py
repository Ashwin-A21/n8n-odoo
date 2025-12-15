{
    "name": "WhatsApp Integration v6 (C3c)",
    "version": "1.5",
    "summary": "WhatsApp send/receive with auto PDF attach, templates and admin views (Odoo 17)",
    "category": "Tools",
    "author": "Concept Solutions",
    "depends": ["base","sale","account","mail"],
    "data": [
        'data/ir_sequence_data.xml',
        "data/whatsapp_templates.xml",
        "security/ir.model.access.csv",
        "views/whatsapp_config_views.xml",
        "views/whatsapp_wizard_views.xml",
        "views/whatsapp_message_views.xml",
        "views/whatsapp_template_views.xml",
        'views/sale_order_whatsapp_button.xml',
        'views/account_move_whatsapp_button.xml',
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3"
}