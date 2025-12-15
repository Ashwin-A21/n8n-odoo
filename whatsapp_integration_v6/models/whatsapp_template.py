from odoo import models, fields, api, _
import re

class WhatsappTemplate(models.Model):
    _name = 'whatsapp.template'
    _description = 'WhatsApp Template'

    name = fields.Char('Name', required=True)
    model_id = fields.Many2one(
        'ir.model',
        string='Applies To',
        ondelete='set null'
    )

    subject = fields.Char('Subject')
    body_html = fields.Text('Message Content (HTML)')

    # WhatsApp Config
    from_number = fields.Char('From WhatsApp Number', help="Sender WhatsApp number")
    to_number = fields.Char('To WhatsApp Number', help="Default receiver WhatsApp number (optional)")

    def render_plain(self, record):
        """Render ${object.field} and ${user.field} in text body."""
        text = self.body_html or ''
        if record:
            def repl(match):
                expr = match.group(1).strip()
                try:
                    if expr.startswith('object.'):
                        val = record
                        for attr in expr[7:].split('.'):
                            val = getattr(val, attr, '')
                            if callable(val):
                                val = val()
                        return str(val or '')
                    elif expr.startswith('user.'):
                        user = self.env.user
                        val = user
                        for attr in expr[5:].split('.'):
                            val = getattr(val, attr, '')
                        return str(val or '')
                except Exception:
                    return ''
                return match.group(0)
            text = re.sub(r'\$\{([^}]+)\}', repl, text)
        text = re.sub('<[^<]+?>', '', text)  # remove HTML tags
        return text
