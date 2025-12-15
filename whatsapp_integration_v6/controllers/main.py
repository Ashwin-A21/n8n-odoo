from odoo import http, fields
from odoo.http import request
from odoo import _
import logging

_logger = logging.getLogger(__name__)

class WhatsappController(http.Controller):


    # ==============================================================================================
    # EXISTING WEBHOOK (Preserved)
    # ==============================================================================================
    @http.route(['/whatsapp/webhook'], type='json', auth='none', methods=['POST'], csrf=False)
    def whatsapp_webhook(self, **post):
        try:
            payload = request.jsonrequest
        except Exception:
            payload = post

        new_code = payload.get('new_number_code')
        phone = payload.get('phone') or payload.get('customer_phone')
        message_text = payload.get('message_text') or payload.get('text')
        external_msg_id = payload.get('message_id') or payload.get('ext_message_id')
        status = (payload.get('status') or '').lower()
        timestamp = payload.get('timestamp')

        msg = None
        if external_msg_id:
            msg = request.env['whatsapp.message'].sudo().search([('message_id','=', external_msg_id)], limit=1)
        if not msg and new_code:
            msg = request.env['whatsapp.message'].sudo().search([('new_number_code','=', new_code)], limit=1)
        if not msg and phone:
            msg = request.env['whatsapp.message'].sudo().search([('customer_phone','=', phone)], limit=1)

        if status in ('delivered','failed','sent'):
            if msg:
                msg.sudo().write({
                    'external_status_code': status,
                    'state': 'delivered' if status == 'delivered' else ('sent' if status=='sent' else 'failed')
                })
                msg.sudo().message_post(body=_("Delivery update from WhatsApp: %s") % status)
            return {"result": "updated"}

        if not msg:
            vals = {
                'customer_phone': phone,
                'message_text': False,
                'response_message': message_text,
                'response_date': timestamp or fields.Datetime.now(),
                'state': 'received',
                'direction': 'in',
                'new_number_code': new_code,
                'message_id': external_msg_id or None,
            }
            msg = request.env['whatsapp.message'].sudo().create(vals)
            msg.sudo().message_post(body=_("New incoming WhatsApp message:\n\n%s") % (message_text or ''))
            return {"result":"created", "id": msg.id}

        if msg and message_text:
            msg.sudo().write({
                'response_message': message_text,
                'response_date': timestamp or fields.Datetime.now(),
                'state': 'replied',
            })
            try:
                if msg.quote_id:
                    request.env['sale.order'].sudo().browse(msg.quote_id.id).message_post(body=_("WhatsApp reply:\n\n%s") % message_text)
            except Exception:
                _logger.exception("post to sale failed")
            try:
                if msg.invoice_id:
                    request.env['account.move'].sudo().browse(msg.invoice_id.id).message_post(body=_("WhatsApp reply:\n\n%s") % message_text)
            except Exception:
                _logger.exception("post to invoice failed")

            msg.sudo().message_post(body=_("Incoming reply:\n\n%s") % message_text)
            return {"result": "replied"}
        return {"result":"no_action"}

    # ==============================================================================================
    # NEW ENDPOINT: Delivery Status Update
    # ==============================================================================================
    @http.route('/whatsapp/update_status', type='json', auth='public', methods=['POST'], csrf=False)
    def whatsapp_update_status(self, unique_ref=None, status=None, **kwargs):
        """
        Receives delivery status updates from n8n using unique_ref.
        Expected JSON: { "unique_ref": "WT013", "status": "delivered" }
        """
        # 1. Validation
        if not unique_ref or not status:
            return {'success': False, 'message': 'Missing unique_ref or status'}

        # 2. Search for the message
        # We use sudo() to ensure we can find and update the record regardless of permissions
        msg = request.env['whatsapp.message'].sudo().search([('unique_ref', '=', unique_ref)], limit=1)

        if not msg:
            return {'success': False, 'message': 'Invalid unique_ref'}

        # 3. Update the message state
        vals = {}
        status_lower = str(status).lower()

        if status_lower == 'delivered':
            vals['state'] = 'delivered'
        elif status_lower == 'failed':
            vals['state'] = 'failed'
        
        # Always update the external status code for reference
        vals['external_status_code'] = status

        msg.write(vals)

        # 4. Log in chatter using the existing helper method
        msg.action_post_status(status)

        return {'success': True, 'message': 'Status updated'}