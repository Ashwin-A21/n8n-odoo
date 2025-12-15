from odoo import models, api, _
import base64, logging
_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_open_whatsapp_wizard(self):
        self.ensure_one()
        wizard = self.env['whatsapp.send.wizard']
        total = self.currency_id.round(self.amount_total) if self.amount_total else self.amount_total
        default_msg = _("Hello,\n\nYour order %s amounting to %s.\nThank you for your trust!\n\nBest regards,\n%s") % (
            self.name or '', total, self.env.user.name
        )

        # Find sale template automatically
        template = self.env['whatsapp.template'].sudo().search([('model_id', '=', 'sale.order')], limit=1)

        # generate pdf and attachment
        attachment = False
        try:
            report = self.env.ref('sale.action_report_saleorder')
            pdf = report._render_qweb_pdf(self.id)[0]
            datas = base64.b64encode(pdf) if isinstance(pdf, bytes) else base64.b64encode(pdf.encode('utf-8'))
            attachment = self.env['ir.attachment'].create({
                'name': f"{self.name}.pdf",
                'type': 'binary',
                'datas': datas,
                'res_model': 'whatsapp.message',
            })
        except Exception as e:
            _logger.exception("Could not generate sale pdf: %s", e)

        wiz = wizard.create({
            'partner_id': self.partner_id.id,
            'phone': self.partner_id.phone or self.partner_id.mobile or False,
            'message': default_msg,
            'quote_id': self.id,
            'model': 'sale.order',
            'attachment_id': attachment.id if attachment else False,
            'template_id': template.id if template else False,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'whatsapp.send.wizard',
            'res_id': wiz.id,
            'view_mode': 'form',
            'target': 'new',
        }
