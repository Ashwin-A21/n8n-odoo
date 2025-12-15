from odoo import models, fields, api, _
from odoo.exceptions import UserError
import uuid
import logging
import requests

_logger = logging.getLogger(__name__)

STATE_SELECTION = [
    ('draft', 'Draft'),
    ('sent', 'Sent'),
    ('delivered', 'Delivered'),
    ('failed', 'Failed'),
    ('replied', 'Replied'),
    ('received', 'Received'),
    ('done', 'Done'),
]


class WhatsappMessage(models.Model):
    _name = 'whatsapp.message'
    _description = 'WhatsApp Message'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    # =========================== FIELDS ===========================
    name = fields.Char('Description', compute='_compute_name')
    unique_ref = fields.Char('Unique Code', readonly=True, copy=False, index=True)
    customer_id = fields.Many2one('res.partner', 'Customer', tracking=True)
    customer_phone = fields.Char('Customer Phone', tracking=True)
    template_id = fields.Many2one('whatsapp.template', 'Template')
    message_text = fields.Text('Message Text')
    message_id = fields.Char('Message ID')
    response_message = fields.Text('Response Message')
    response_date = fields.Datetime('Response Date')
    state = fields.Selection(STATE_SELECTION, default='draft', tracking=True)
    quote_id = fields.Many2one('sale.order', 'Quote')
    invoice_id = fields.Many2one('account.move', 'Invoice')
    attachment_id = fields.Many2one('ir.attachment', 'Attachment')
    new_number_code = fields.Char('New Number Code')
    external_status_code = fields.Char('External Status Code')
    direction = fields.Selection([('out', 'Outgoing'), ('in', 'Incoming')], default='out')
    created_by = fields.Many2one('res.users', 'Created By', default=lambda self: self.env.user)
    sent_message_id = fields.Char("Sent Message WAMID")
    reply_message_id = fields.Char("Reply Message WAMID")


    # =========================== CREATE ===========================
    @api.model
    def create(self, vals):

        # Assign UUID message ID
        vals.setdefault('message_id', str(uuid.uuid4()))

        # Assign sequence code WT001…
        vals.setdefault('unique_ref', self.env['ir.sequence'].next_by_code('whatsapp.message'))

        record = super().create(vals)

        # Append document number + ref automatically
        record._prepare_final_message()

        # Log creation in chatter
        record._post_creation_log()

        return record

    # =========================== COMPUTE NAME ===========================
    def _compute_name(self):
        for r in self:
            ref = f"[{r.unique_ref}] "
            if r.quote_id:
                r.name = f"{ref}Sale: {r.quote_id.name}"
            elif r.invoice_id:
                r.name = f"{ref}Invoice: {r.invoice_id.name}"
            else:
                r.name = ref + (r.message_id or "WhatsApp Message")

    # =========================== MESSAGE PREP ===========================
    def _prepare_final_message(self):
        """Inject document number + unique ref into message_text."""
        self.ensure_one()

        if not self.message_text:
            return

        doc_number = False
        if self.quote_id:
            doc_number = self.quote_id.name
        elif self.invoice_id:
            doc_number = self.invoice_id.name

        # Insert document number if missing
        if doc_number and doc_number not in self.message_text:
            self.message_text += f"\n\nDocument: {doc_number}"

        # Insert unique reference if missing
        if self.unique_ref not in self.message_text:
            self.message_text += f"\n\nRef: {self.unique_ref}"

    # =========================== CREATION LOG ===========================
    def _post_creation_log(self):
        """Post creation message to related doc."""
        self.ensure_one()

        msg = _(
            "💬 WhatsApp message %s created in %s state.<br/>Message:<br/>%s"
        ) % (self.unique_ref, self.state.capitalize(), (self.message_text or ''))

        if self.quote_id:
            self.quote_id.message_post(body=msg, message_type="comment", subtype_xmlid="mail.mt_note")

        if self.invoice_id:
            self.invoice_id.message_post(body=msg, message_type="comment", subtype_xmlid="mail.mt_note")

        self.message_post(body=msg)

    # =========================== STATUS LOG ===========================
    def action_post_status(self, status):
        for r in self:
            body = _("WhatsApp status updated: %s") % status
            if r.quote_id:
                r.quote_id.message_post(body=body)
            if r.invoice_id:
                r.invoice_id.message_post(body=body)
            r.message_post(body=body)

    # =========================== SEND WHATSAPP ===========================
    def action_send_whatsapp(self):
        for r in self:
            r.ensure_one()

            if not r.customer_phone:
                raise UserError("Customer phone number is missing.")
            if not r.message_text:
                raise UserError("Message text is missing.")

            r._prepare_final_message()

            # HARCODED CONFIGURATION
            n8n_url = "https://n8n.aitsun.space/webhook/send-whatsapp"
            
            # Prepare Headers
            headers = {"Content-Type": "application/json"}

            # Commit Odoo transaction before sending to n8n
            self.env.cr.commit()

            payload = {
                "unique_ref": r.unique_ref,
                "phone": r.customer_phone,
                "message_text": r.message_text,
                "related_type": "sale" if r.quote_id else ("invoice" if r.invoice_id else None),
                "quote_id": r.quote_id.id if r.quote_id else None,
                "invoice_id": r.invoice_id.id if r.invoice_id else None,
                "odoo_message_id": r.id,
                "timestamp": str(fields.Datetime.now()),
                "new_number_code": r.new_number_code or "91",
            }

            try:
                response = requests.post(
                    n8n_url,
                    json=payload,
                    headers=headers,
                    timeout=10
                )

                if response.status_code != 200:
                    raise UserError("n8n returned error: %s" % response.text)

                r.message_post(
                    body=f"📤 WhatsApp message sent to n8n.<br/>Ref: {r.unique_ref}",
                    subtype_xmlid="mail.mt_note"
                )

            except Exception as e:
                raise UserError(f"Failed to send WhatsApp message: {str(e)}")

    def action_fetch_updates(self):
        for r in self:
            r.ensure_one()

            if not r.unique_ref:
                raise UserError("Missing WhatsApp reference.")

            n8n_fetch_url = "https://n8n.aitsun.space/webhook/fetch-whatsapp-status"

            payload = {
                "unique_ref": r.unique_ref,
                "odoo_message_id": r.id,
            }

            try:
                response = requests.post(
                    n8n_fetch_url,
                    json=payload,
                    timeout=10
                )

                if response.status_code != 200:
                    raise UserError(response.text)

                data = response.json()

                if not data:
                    return r._notify("No new updates found.")

                r._apply_whatsapp_update(data)

                r.message_post(
                    body="🔄 WhatsApp updates fetched successfully.",
                    subtype_xmlid="mail.mt_note"
                )

            except Exception as e:
                raise UserError(f"Fetch failed: {str(e)}")

    def _apply_whatsapp_update(self, data):
        """
        Expected n8n response:
        {
            "status": "delivered",
            "response_message": "Yes, approved",
            "reply_wamid": "wamid.xxxx",
            "timestamp": "2025-01-12 10:30:00"
        }
        """
        self.ensure_one()

        updates = {}

        if data.get("status"):
            updates["state"] = data["status"]
            updates["external_status_code"] = data["status"]

        if data.get("response_message"):
            updates["response_message"] = data["response_message"]
            updates["response_date"] = data.get("timestamp", fields.Datetime.now())
            updates["direction"] = "in"
            updates["state"] = "replied"

        if data.get("reply_wamid"):
            updates["reply_message_id"] = data["reply_wamid"]

        if updates:
            self.write(updates)

            self.action_post_status(updates.get("state"))

    def _notify(self, msg):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'WhatsApp',
                'message': msg,
                'sticky': False,
            }
        }