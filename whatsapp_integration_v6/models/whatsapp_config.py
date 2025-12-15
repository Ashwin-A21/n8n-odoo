from odoo import models, fields

class WhatsappConfig(models.Model):
    _name = 'whatsapp.config'
    _description = 'WhatsApp API Configuration'

    name = fields.Char(default='WhatsApp API Config')
    api_url = fields.Char('API URL')
    api_key = fields.Char('API Key / Token')
    default_number_code = fields.Char('Default Number Code')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company.id)
