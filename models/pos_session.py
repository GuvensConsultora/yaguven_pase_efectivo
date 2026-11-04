import logging

from odoo import _, fields, models

_logger = logging.getLogger(__name__)


class PosSession(models.Model):
    _inherit = 'pos.session'

    yg_pase_efectivo_ids = fields.One2many('yaguven.pase.efectivo', 'session_id', string='Pase de efectivo')

    def close_session_from_ui(self, payment_method_closing={}):
        res = super().close_session_from_ui(payment_method_closing)
        # Sólo si el cierre terminó bien. El pase nunca frena el cierre: si falla, se revierte
        # sólo el pase (savepoint) y queda el aviso en el chatter de la sesión.
        if isinstance(res, dict) and res.get('status') and self.state == 'closed' and not self.yg_pase_efectivo_ids:
            try:
                with self.env.cr.savepoint():
                    self.env['yaguven.pase.efectivo']._yg_crear_desde_sesion(self)
            except Exception as e:  # noqa: BLE001 — a propósito: el cierre de caja no se frena
                _logger.exception('Pase de efectivo no generado para %s', self.name)
                self.sudo().message_post(body=_(
                    'No se generó el pase de efectivo a Tesorería: %s. El efectivo sigue en la caja; '
                    'se puede pasar a mano desde Conciliación bancaria.', e))
        return res
