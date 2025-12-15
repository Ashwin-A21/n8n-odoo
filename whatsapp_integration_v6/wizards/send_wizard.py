from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)

class WhatsappSendWizard(models.TransientModel):
    _name = 'whatsapp.send.wizard'
    _description = 'WhatsApp Send Wizard'

    partner_id = fields.Many2one('res.partner', 'Customer')
    phone = fields.Char('Phone')
    template_id = fields.Many2one('whatsapp.template', 'Template')
    message = fields.Text('Message', required=True)
    quote_id = fields.Many2one('sale.order', 'Quote')
    invoice_id = fields.Many2one('account.move', 'Invoice')
    model = fields.Char('Source Model')
    attachment_id = fields.Many2one('ir.attachment', 'Attachment')
    new_number_code = fields.Char('New Number Code')

    @api.onchange('template_id')
    def _onchange_template(self):
        if self.template_id:
            rec = False
            if self.quote_id: rec = self.quote_id
            elif self.invoice_id: rec = self.invoice_id
            rendered = self.template_id.render_plain(rec)
            if "Best regards" not in rendered:
                rendered = rendered + "\n\nBest regards,\n" + (self.env.user.name or '')
            self.message = rendered

    def action_send(self):
        self.ensure_one()
        phone = self.phone or (self.partner_id.phone or self.partner_id.mobile) if self.partner_id else self.phone
        if not phone:
            raise ValueError("Please enter a phone number before sending.")

        Whatsapp = self.env['whatsapp.message']
        vals = {
            'customer_id': self.partner_id.id if self.partner_id else False,
            'customer_phone': phone,
            'template_id': self.template_id.id if self.template_id else False,
            'message_text': self.message,
            'direction': 'out',
            'state': 'draft',
            'quote_id': self.quote_id.id if self.quote_id else False,
            'invoice_id': self.invoice_id.id if self.invoice_id else False,
            'new_number_code': self.new_number_code,
        }
        msg = Whatsapp.create(vals)
        if self.attachment_id:
            msg.attachment_id = self.attachment_id.id

        # Use the centralized send logic in the model
        # This uses the config settings and properly formatted payload for n8n
        msg.action_send_whatsapp()

        return {'type': 'ir.actions.act_window_close'}